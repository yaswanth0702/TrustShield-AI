"""Transfer models; downloading pretrained weights is explicit and training-only."""
import torch
from torch import nn
from torchvision.models import efficientnet_b0,EfficientNet_B0_Weights,resnet18,ResNet18_Weights

class ImageTransfer(nn.Module):
    def __init__(self,pretrained=False):
        super().__init__()
        self.encoder=efficientnet_b0(weights=EfficientNet_B0_Weights.DEFAULT if pretrained else None)
        self.encoder.classifier=nn.Identity()
        self.residual=nn.Sequential(nn.Conv2d(3,16,5,stride=4,padding=2),nn.ReLU(),
            nn.Conv2d(16,32,3,stride=2,padding=1),nn.ReLU(),nn.AdaptiveAvgPool2d(1),nn.Flatten())
        self.head=nn.Sequential(nn.Dropout(.3),nn.Linear(1280+32,1))
    def forward(self,x):
        highpass=x-nn.functional.avg_pool2d(x,3,1,1,count_include_pad=False)
        return self.head(torch.cat((self.encoder(x),self.residual(highpass)),dim=1)).squeeze(-1)

class FaceVideoTransfer(nn.Module):
    def __init__(self,pretrained=False):
        super().__init__()
        self.encoder=resnet18(weights=ResNet18_Weights.DEFAULT if pretrained else None)
        self.encoder.fc=nn.Linear(512,128)
        self.temporal=nn.LSTM(128,64,batch_first=True)
        self.head=nn.Sequential(nn.Dropout(.3),nn.Linear(64,1))
    def forward(self,x):
        b,t,c,h,w=x.shape
        x=self.encoder(x.reshape(b*t,c,h,w)).reshape(b,t,128)
        x,_=self.temporal(x)
        return self.head(x.mean(dim=1)).squeeze(-1)
