#!/bin/bash
# Create engine/venv from requirements.lock. Needs python3, an NVIDIA GPU with a CUDA 13 driver and about 8 GB of downloads.
set -e
cd "$(dirname "$(readlink -f "$0")")"; export UV_PYTHON_INSTALL_DIR=$PWD/python UV_CACHE_DIR=${UV_CACHE_DIR:-$PWD/uvcache}
[ -x uvenv/bin/uv ] || { python3 -m venv uvenv; uvenv/bin/pip -q install uv; }
[ -x venv/bin/python ] || uvenv/bin/uv venv --python 3.11 venv
uvenv/bin/uv pip install -q --python venv/bin/python -r requirements.lock
venv/bin/python -c "import torch; assert torch.cuda.is_available(); print('engine ready on', torch.cuda.get_device_name(0))"
