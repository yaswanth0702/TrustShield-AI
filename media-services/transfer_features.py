"""Shared, bounded preprocessing for the v3 image and v2 video candidates."""
import io,json,subprocess
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps,ImageFilter

IMAGE_ARCH="efficientnet-b0-highpass-v3"
VIDEO_ARCH="resnet18-face-lstm-v2"
PREPROCESS="media-transfer-v1"
SHAPES={IMAGE_ARCH:[1,3,224,224],VIDEO_ARCH:[1,6,3,112,112]}
MEAN=np.array([.485,.456,.406],dtype=np.float32)[:,None,None]
STD=np.array([.229,.224,.225],dtype=np.float32)[:,None,None]
MAX_PIXELS=12_000_000
Image.MAX_IMAGE_PIXELS=MAX_PIXELS

def normalize(im,size):
    x=np.asarray(im.resize((size,size),Image.Resampling.BILINEAR),dtype=np.float32).transpose(2,0,1)/255.
    return np.ascontiguousarray((x-MEAN)/STD,dtype=np.float32)

def augment_image(im,rng):
    if rng.random()<.5:im=ImageOps.mirror(im)
    if rng.random()<.35:
        tmp=io.BytesIO();im.save(tmp,format="JPEG",quality=rng.randint(45,95));tmp.seek(0)
        with Image.open(tmp) as decoded:im=decoded.convert("RGB")
    if rng.random()<.25:im=im.filter(ImageFilter.GaussianBlur(rng.uniform(.2,1.4)))
    if rng.random()<.3:
        w,h=im.size;factor=rng.uniform(.55,.95)
        im=im.resize((max(1,int(w*factor)),max(1,int(h*factor))),Image.Resampling.BILINEAR).resize((w,h),Image.Resampling.BILINEAR)
    if rng.random()<.2:
        arr=np.asarray(im,dtype=np.float32);noise=np.random.default_rng(rng.randrange(2**32)).normal(0,rng.uniform(1,5),arr.shape)
        im=Image.fromarray(np.clip(arr+noise,0,255).astype(np.uint8))
    return im

def image_tensor(path,rng=None):
    with Image.open(path) as im:
        if im.format not in ("JPEG","PNG") or getattr(im,"n_frames",1)!=1 or not 0<im.width*im.height<=MAX_PIXELS or min(im.size)<128:
            raise ValueError("OUT_OF_DOMAIN_IMAGE")
        im=ImageOps.exif_transpose(im).convert("RGB")
        # Bound augmentation memory and preserve consistent resize across classes.
        im=im.resize((224,224),Image.Resampling.BILINEAR)
        if rng is not None:im=augment_image(im,rng)
        return normalize(im,224)

def command(args,timeout,limit):
    p=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=timeout)
    if not 0<len(p.stdout)<=limit:raise ValueError("Decoder output limit")
    return p.stdout

def video_tensor(path,rng=None):
    import cv2
    cv2.setNumThreads(1)
    classifier=cv2.CascadeClassifier(str(Path(cv2.data.haarcascades)/"haarcascade_frontalface_default.xml"))
    if classifier.empty():raise ValueError("Face detector unavailable")
    opts=["-protocol_whitelist","file,pipe","-f","mov","-enable_drefs","0","-use_absolute_path","0"]
    meta=json.loads(command(["ffprobe","-v","error",*opts,"-show_entries","format=duration:stream=codec_type,width,height","-of","json",str(path)],3,65536))
    duration=float(meta["format"]["duration"])
    streams=[s for s in meta.get("streams",[]) if s.get("codec_type")=="video"]
    if not 1<=duration<=10 or len(streams)!=1 or not 0<streams[0]["width"]*streams[0]["height"]<=MAX_PIXELS:
        raise ValueError("OUT_OF_DOMAIN_VIDEO")
    frames=[];flip=rng is not None and rng.random()<.5
    for t in np.linspace(.08,.88,6)*duration:
        raw=command(["ffmpeg","-nostdin","-v","error","-threads","1",*opts,"-ss",str(t),"-i",str(path),"-map","0:v:0","-frames:v","1","-vf","scale=480:480:force_original_aspect_ratio=decrease","-threads","1","-f","image2pipe","-vcodec","png","pipe:1"],3,1024*1024)
        with Image.open(io.BytesIO(raw)) as im:
            rgb=np.array(im.convert("RGB"))
        gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
        faces=classifier.detectMultiScale(gray,scaleFactor=1.1,minNeighbors=5,minSize=(48,48))
        if len(faces)!=1:raise ValueError("Expected one frontal face in each sampled frame")
        x,y,w,h=map(int,faces[0]);pad=int(max(w,h)*.15)
        crop=Image.fromarray(rgb[max(0,y-pad):min(rgb.shape[0],y+h+pad),max(0,x-pad):min(rgb.shape[1],x+w+pad)])
        if flip:crop=ImageOps.mirror(crop)
        frames.append(normalize(crop,112))
    return np.stack(frames)

def tensor(path,architecture,rng=None):
    if architecture==IMAGE_ARCH:return image_tensor(path,rng)
    if architecture==VIDEO_ARCH:return video_tensor(path,rng)
    raise ValueError("Unknown transfer architecture")
