#!/usr/bin/env python3
"""Authenticated media integration, local fixtures only. No external media or URLs."""
import argparse
import io
import json
import subprocess
import wave
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from smoke import ROOT, base_url, wait_ready, account, request, require

def upload(base, data, token=None):
    headers = {"Content-Type": "application/octet-stream"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request(base + "/api/media/inspect", data=data, headers=headers, method="POST")
    try:
        with urlopen(req, timeout=55) as response:
            return response.status, response.read()
    except HTTPError as exc:
        return exc.code, exc.read()

def pdf():
    stream = b'BT /F1 18 Tf 40 700 Td (Act now and pay an upfront fee) Tj ET'
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
        b'<< /Length '+str(len(stream)).encode()+b' >>\nstream\n'+stream+b'\nendstream']
    data = bytearray(b'%PDF-1.4\n'); offsets = [0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(data));data.extend(str(i).encode()+b' 0 obj\n'+obj+b'\nendobj\n')
    xref=len(data);data.extend(b'xref\n0 6\n0000000000 65535 f \n')
    for offset in offsets[1:]:data.extend(f'{offset:010d} 00000 n \n'.encode())
    data.extend(f'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    return bytes(data)

def wav():
    out=io.BytesIO()
    with wave.open(out,'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b'\0\0'*16000)
    return out.getvalue()

def fixture(code):
    return subprocess.check_output(["docker","compose","exec","-T","media","python","-c",code],cwd=ROOT,timeout=30)

def compose(*args):
    subprocess.run(["docker","compose",*args],cwd=ROOT,check=True)

def inspect(base,data,token,kind):
    status,body=upload(base,data,token)
    require(status==200,"Media inspection HTTP "+str(status)+" for "+kind)
    report=json.loads(body)
    require(report["format"]==kind and report["authenticity"]=="NOT_ASSESSED","False authenticity claim or wrong format")
    require(report["method"]=="media-inspection-v1" and "score" not in report,"Misleading scalar score")
    require(isinstance(report.get("authenticityAssessments"),list),"Missing authenticity detector states")
    tasks={a["task"] for a in report["authenticityAssessments"]}
    expected={"image_generated","face_manipulation"} if kind in ("PNG","JPEG") else {"synthetic_voice"} if kind in ("WAV","MP3") else set()
    if kind=="MP4":
        if report.get("videoFramesSampled"):expected.add("video_manipulation")
        if report.get("audioSampleSeconds"):expected.add("synthetic_voice")
    require(tasks==expected,"Wrong authenticity detector tasks")
    for a in report["authenticityAssessments"]:
        if a["status"]=="MODEL_NOT_ACTIVE":require(a["score"] is None and a["modelVersion"] is None,"Inactive model returned a score")
    return report

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--outage",action="store_true");args=parser.parse_args()
    base=base_url();wait_ready(base)
    _,tokens=account(base);token=tokens["accessToken"]
    try:
        require(upload(base,wav())[0]==401,"Anonymous upload accepted")
        for data in (b'',b'not media',b'%PDF-1.4\nbroken',b'\x89PNG\r\n\x1a\nbroken'):
            require(upload(base,data,token)[0]==400,"Malformed file accepted")
        require(upload(base,b'x'*(8*1024*1024+1),token)[0]==413,"Upload size guard failed")
        report=inspect(base,pdf(),token,"PDF")
        require(report["pages"]==1 and "Upfront-fee language" in report["evidence"],"PDF text detection failed")
        require("Act now and pay" not in json.dumps(report),"Raw PDF text leaked")
        qr=fixture("import cv2,sys; q=cv2.QRCodeEncoder_create().encode('http://example.invalid/fixture-secret'); q=cv2.copyMakeBorder(q,4,4,4,4,cv2.BORDER_CONSTANT,value=255); q=cv2.resize(q,None,fx=8,fy=8,interpolation=cv2.INTER_NEAREST); sys.stdout.buffer.write(cv2.imencode('.png',q)[1].tobytes())")
        report=inspect(base,qr,token,"PNG")
        require(report["qrDecoded"] and "QR uses unencrypted HTTP" in report["evidence"],"QR not analyzed")
        require("fixture-secret" not in json.dumps(report),"Raw QR leaked")
        jpeg=fixture("from PIL import Image,ImageDraw; import sys; i=Image.new('RGB',(640,160),'white'); ImageDraw.Draw(i).text((20,60),'Act now and pay an upfront fee',fill='black',font_size=30); i.save(sys.stdout.buffer,format='JPEG',quality=95)")
        report=inspect(base,jpeg,token,"JPEG")
        require("Urgent language" in report["evidence"],"Image OCR not analyzed")
        print("PASS: upload authentication, size and format validation, PDF, OCR, QR and redaction",flush=True)
        report=inspect(base,wav(),token,"WAV")
        require(report["audioRms"]==0 and report["audioSampleSeconds"]==1,"Audio sample wrong")
        for kind,source,codec,fmt in [("MP3","sine=frequency=440:duration=1","-c:a libmp3lame","mp3"),("MP4","color=c=blue:s=320x240:d=1","-c:v libx264","mp4")]:
            cmd=["ffmpeg","-v","error","-f","lavfi","-i",source,*codec.split(),"-f",fmt,"-y"]
            code="import tempfile,subprocess,sys; from pathlib import Path\nwith tempfile.TemporaryDirectory() as d:\n p=str(Path(d)/'fixture');subprocess.run("+repr(cmd)+"+[p],check=True);sys.stdout.buffer.write(Path(p).read_bytes())"
            report=inspect(base,fixture(code),token,kind)
            require(report["durationSeconds"]>0,"Missing duration")
            require(report["videoFramesSampled"]==1 if kind=="MP4" else report["audioRms"]>0,"Missing sampled media evidence")
        status,body=request(base,"/api/scans?limit=20",token=token)
        require(status==200 and json.loads(body)==[],"Media report persisted into scan history")
        print("PASS: WAV, MP3, MP4, explicit unassessed authenticity and unsaved reports",flush=True)
        if args.outage:
            compose("stop","media")
            try:
                require(upload(base,wav(),token)[0]==503,"Media outage not explicit")
                require(request(base,"/api/scans",{"type":"TEXT","content":"Act now and pay an upfront fee"},token)[0]==201,"Media outage affected text scan")
            finally:
                compose("up","-d","--wait","--wait-timeout","120","media")
            inspect(base,wav(),token,"WAV")
            print("PASS: media outage isolation and recovery",flush=True)
    finally:
        request(base,"/api/auth/logout",token=token,method="POST")
if __name__=="__main__":main()
