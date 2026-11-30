"""Frozen visual preprocessing matching media-neural-v1."""
import io,json,subprocess
import numpy as np
from PIL import Image,ImageOps
MAX_PIXELS=12_000_000
VIDEO_FRAMES=6
def image_array(im,size):
    if im.width*im.height>MAX_PIXELS or getattr(im,"n_frames",1)!=1:raise ValueError("IMAGE_LIMIT")
    im=ImageOps.exif_transpose(im).convert("RGB").resize((size,size),Image.Resampling.BILINEAR)
    return np.ascontiguousarray(np.asarray(im,dtype=np.float32).transpose(2,0,1)/127.5-1.)

def image(path,size):
    with Image.open(path) as im:
        if im.format not in ("PNG","JPEG"):raise ValueError("Unexpected image type")
        return image_array(im,size)

def command(args,timeout=15,limit=2*1024*1024):
    # Only local reviewed files. Commands use explicit formats and no network protocols.
    p=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                     check=True,timeout=timeout)
    if len(p.stdout)>limit:raise ValueError("Decoder output exceeds limit")
    return p.stdout

def video(path):
    opts=["-protocol_whitelist","file,pipe","-f","mov","-enable_drefs","0","-use_absolute_path","0"]
    raw=command(["ffprobe","-v","error",*opts,"-show_entries","format=duration:stream=codec_type,width,height","-of","json",str(path)],timeout=3,limit=65536)
    meta=json.loads(raw)
    duration=float(meta["format"]["duration"])
    streams=[s for s in meta.get("streams",[]) if s.get("codec_type")=="video"]
    if not 1<=duration<=10 or not streams or streams[0]["width"]*streams[0]["height"]>MAX_PIXELS:raise ValueError("Unsupported video")
    frames=[]
    for t in np.linspace(.05,.85,VIDEO_FRAMES)*duration:
        raw=command(["ffmpeg","-nostdin","-v","error","-threads","1",*opts,"-ss",str(t),"-i",str(path),
                     "-map","0:v:0","-frames:v","1","-vf","scale=64:64","-threads","1",
                     "-f","image2pipe","-vcodec","png","pipe:1"],timeout=2,limit=65536)
        with Image.open(io.BytesIO(raw)) as im:frames.append(image_array(im,64))
    return np.stack(frames)

