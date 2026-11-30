#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv-media
.venv-media/bin/python -m pip install --upgrade pip
.venv-media/bin/python -m pip install -r media-neural/requirements.txt
.venv-media/bin/python -c 'import torch,torchvision; print("PyTorch",torch.__version__,"torchvision",torchvision.__version__,"MPS available:",torch.backends.mps.is_available())'
