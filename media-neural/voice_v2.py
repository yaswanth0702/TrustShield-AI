"""Dual log-Mel/LFCC voice features and residual attention CNN."""
import numpy as np
import torch
from torch import nn
from data import MEL

HZ=np.linspace(0,8000,257)
POINTS=np.linspace(0,8000,66)
LINEAR=np.stack([np.maximum(0,np.minimum((HZ-a)/(b-a),(c-HZ)/(c-b))) for a,b,c in zip(POINTS,POINTS[1:],POINTS[2:])]).astype(np.float32)
DCT=(np.cos(np.pi/64*np.arange(64)[:,None]*(np.arange(64)+.5)[None,:])*np.sqrt(2/64)).astype(np.float32)
DCT[0]/=np.sqrt(2)

def features(raw,augment=False):
    x=np.frombuffer(raw,dtype="<i2").astype(np.float32)[:80000]/32768
    if len(x)<16000 or np.sqrt(np.mean(x*x))<.003:raise ValueError("INSUFFICIENT_AUDIO")
    if augment:
        # Same policy for both classes. No validation/test augmentation.
        if np.random.rand()<.5:
            snr=np.random.uniform(15,35)
            x=x+np.random.normal(0,np.sqrt(np.mean(x*x))*10**(-snr/20),len(x)).astype(np.float32)
        if np.random.rand()<.3:
            # Simulate bandwidth reduction via down/up sampling.
            idx=np.arange(len(x));small=idx[::2]
            x=np.interp(idx,small,x[::2]).astype(np.float32)
        if np.random.rand()<.3:
            # Quantization, not a real codec simulation.
            levels=np.random.choice([128,256,512])
            x=np.round(x*levels)/levels
        x=np.clip(x,-1,1)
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

class Residual(nn.Module):
    def __init__(self,n):
        super().__init__()
        self.net=nn.Sequential(nn.Conv2d(n,n,3,padding=1,bias=False),nn.BatchNorm2d(n),nn.ReLU(),
                               nn.Conv2d(n,n,3,padding=1,bias=False),nn.BatchNorm2d(n))
    def forward(self,x):return torch.relu(x+self.net(x))

class VoiceResidual(nn.Module):
    def __init__(self):
        super().__init__()
        layers=[];c=2
        for n in (16,32,64):
            layers.extend([nn.Conv2d(c,n,3,stride=2,padding=1,bias=False),nn.BatchNorm2d(n),nn.ReLU(),Residual(n)])
            c=n
        self.encoder=nn.Sequential(*layers)
        self.attention=nn.Sequential(nn.Linear(64,32),nn.ReLU(),nn.Linear(32,1))
        self.head=nn.Sequential(nn.Linear(128,64),nn.ReLU(),nn.Dropout(.3),nn.Linear(64,1))
    def forward(self,x):
        x=self.encoder(x).mean(dim=2).transpose(1,2)
        w=torch.softmax(self.attention(x),dim=1)
        mean=(w*x).sum(dim=1)
        std=torch.sqrt((w*(x-mean[:,None,:]).square()).sum(dim=1)+1e-5)
        return self.head(torch.cat([mean,std],dim=1)).squeeze(-1)
