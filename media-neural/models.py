"""Trainable neural architectures. No pretrained weights are downloaded."""
import torch
from torch import nn
from torchvision.models import resnet18, efficientnet_b0

TASKS = ("image_generated", "synthetic_voice", "face_manipulation", "video_manipulation")
ARCH = {"image_generated":"resnet18-small-stem", "synthetic_voice":"logmel-cnn",
        "face_manipulation":"efficientnet-b0", "video_manipulation":"resnet18-lstm"}
VIDEO_FRAMES = 6

def small_resnet():
    model = resnet18(weights=None)
    model.conv1 = nn.Conv2d(3,64,3,stride=1,padding=1,bias=False)
    model.maxpool = nn.Identity()
    return model

class VoiceCNN(nn.Module):
    def __init__(self):
        super().__init__()
        layers = []
        channels = 1
        for width in (16,32,64):
            layers.extend([nn.Conv2d(channels,width,3,padding=1,bias=False),
                           nn.BatchNorm2d(width),nn.ReLU(),nn.MaxPool2d(2)])
            channels = width
        self.net = nn.Sequential(*layers,nn.AdaptiveAvgPool2d((2,4)),nn.Flatten(),
                                 nn.Dropout(.25),nn.Linear(64*8,1))
    def forward(self,x):
        return self.net(x).squeeze(-1)

class VideoCNNLSTM(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = small_resnet()
        self.encoder.fc = nn.Linear(512,128)
        self.temporal = nn.LSTM(128,64,batch_first=True)
        self.head = nn.Sequential(nn.Dropout(.25),nn.Linear(64,1))
    def forward(self,x):
        b,t,c,h,w=x.shape
        features=self.encoder(x.reshape(b*t,c,h,w)).reshape(b,t,128)
        sequence,_=self.temporal(features)
        return self.head(sequence[:,-1]).squeeze(-1)

class ImageClassifier(nn.Module):
    def __init__(self,model):
        super().__init__()
        self.model=model
    def forward(self,x):
        return self.model(x).squeeze(-1)

def build(task,architecture=None,pretrained=False):
    if task=='image_generated' and architecture=='efficientnet-b0-highpass-v3':
        from transfer_models import ImageTransfer
        return ImageTransfer(pretrained)
    if task=='video_manipulation' and architecture=='resnet18-face-lstm-v2':
        from transfer_models import FaceVideoTransfer
        return FaceVideoTransfer(pretrained)
    if task=="synthetic_voice" and architecture=="lfcc-logmel-residual-v2":
        from voice_v2 import VoiceResidual
        return VoiceResidual()
    if task=="image_generated":
        model=small_resnet()
        model.fc=nn.Sequential(nn.Dropout(.25),nn.Linear(512,1))
        return ImageClassifier(model)
    if task=="face_manipulation":
        model=efficientnet_b0(weights=None)
        model.classifier[1]=nn.Linear(model.classifier[1].in_features,1)
        return ImageClassifier(model)
    if task=="synthetic_voice":return VoiceCNN()
    if task=="video_manipulation":return VideoCNNLSTM()
    raise ValueError("Unknown task")
