"""Frozen NumPy preprocessing for LFCC/log-Mel v2 inference."""
import numpy as np
def mel_filter():
    # 64 triangular filters on a standard Mel frequency scale.
    hz=np.linspace(0,8000,257)
    mel=lambda x:2595*np.log10(1+x/700)
    points=700*(10**(np.linspace(mel(20),mel(8000),66)/2595)-1)
    return np.stack([np.maximum(0,np.minimum((hz-a)/(b-a),(c-hz)/(c-b))) for a,b,c in zip(points,points[1:],points[2:])]).astype(np.float32)

MEL=mel_filter()
HZ=np.linspace(0,8000,257)
POINTS=np.linspace(0,8000,66)
LINEAR=np.stack([np.maximum(0,np.minimum((HZ-a)/(b-a),(c-HZ)/(c-b))) for a,b,c in zip(POINTS,POINTS[1:],POINTS[2:])]).astype(np.float32)
DCT=(np.cos(np.pi/64*np.arange(64)[:,None]*(np.arange(64)+.5)[None,:])*np.sqrt(2/64)).astype(np.float32)
DCT[0]/=np.sqrt(2)

def features(raw):
    x=np.frombuffer(raw,dtype="<i2").astype(np.float32)[:80000]/32768
    if len(x)<16000 or np.sqrt(np.mean(x*x))<.003:raise ValueError("INSUFFICIENT_AUDIO")
    x=np.pad(x,(0,80000-len(x)))
    frames=np.lib.stride_tricks.sliding_window_view(x,400)[::160]
    power=(np.abs(np.fft.rfft(frames*np.hanning(400),n=512,axis=1))**2).astype(np.float32)
    mel=np.log(np.maximum(MEL@power.T,1e-6))
    lfcc=DCT@np.log(np.maximum(LINEAR@power.T,1e-6))
    # Normalize per coefficient across time; preserve a bounded tensor.
    def norm(a):
        a=(a-a.mean(axis=1,keepdims=True))/np.maximum(a.std(axis=1,keepdims=True),1e-4)
        return np.pad(np.clip(a,-6,6),((0,0),(0,512-a.shape[1])))
    return np.ascontiguousarray(np.stack([norm(mel),norm(lfcc)]).astype(np.float32))

def apply(prob,c):
    p=np.clip(np.asarray(prob,dtype=float),1e-6,1-1e-6)
    a,b=c["slope"],c["intercept"]
    if not .05<=a<=10 or not -10<=b<=10:raise ValueError("Invalid calibration")
    return 1/(1+np.exp(-np.clip(a*np.log(p/(1-p))+b,-40,40)))

