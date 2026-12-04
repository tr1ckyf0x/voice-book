#!/bin/bash
# Copy the engine (without its environment) and all voice packs to the backup host and compare checksums. backup.sh [HOST:DIR]
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
T=${1:-$(sed -n 's/^VOICE_BACKUP=//p' ~/.config/voice-book/config 2> /dev/null)}; [ -n "$T" ] || { echo "no target: pass HOST:DIR or set VOICE_BACKUP"; exit 1; }
X="--exclude=/engine/venv --exclude=/engine/python --exclude=/engine/uvenv --exclude=/engine/uvcache --exclude=__pycache__"
rsync -aR $X engine voices "$T/" < /dev/null || { echo "BACKUP FAILED"; exit 1; }
echo "backup in $T, files that differ by checksum: $(rsync -aRnci $X engine voices "$T/" < /dev/null | grep -c '^[<>]f')"
