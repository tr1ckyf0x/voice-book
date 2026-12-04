#!/bin/bash
# book.sh SLUG [CHAPTER...]: voice a prepared book from books/SLUG and pack the M4B. Finished work is kept, so run it again after a failure.
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
B=books/$1; shift; O=$B/out; PACK=$PWD/voices/$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['voice'])" "$B/book.json")
ASR=${ASR_ENV:-$HOME/asr}; export HF_HOME=$PWD/engine/hf; PY=$PWD/engine/venv/bin/python; mkdir -p "$O"
say() { echo "[$(date '+%d.%m %H:%M:%S')] $*" | tee -a "$B/status.txt"; }
checker() { (source "$ASR/env.sh"; HF_HUB_OFFLINE=1 exec "$ASR/venv/bin/python" engine/check.py "$@"); }
exec 9> gpu.lock; flock -n 9 || { say "waiting for another book"; flock 9; }   # one book at a time on the GPU
dirs() { if [ $# -gt 0 ]; then printf "$O/%s\n" "$@"; else ls -d "$O"/[0-9][0-9][0-9]; fi; }

say "START voicing ${*:-all chapters}"; rm -f "$O/.stop"
checker --watch "$O" "$O/.stop" > "$O/check.log" 2>&1 9>&- & W=$!
for try in 1 2 3; do $PY engine/speak_book.py "$PACK" "$B/phrases" "$O" first "$@" >> "$O/speak.log" 2>&1 && ok=1 && break; say "synthesis stopped (try $try), see out/speak.log"; sleep 15; done
touch "$O/.stop"; wait $W; [ "$ok" ] || { say "FAILED: synthesis"; exit 1; }
say "checking and repeating bad phrases"
checker $(dirs "$@") >> "$O/check.log" 2>&1 && $PY engine/speak_book.py "$PACK" "$B/phrases" "$O" retry "$@" >> "$O/speak.log" 2>&1 && checker $(dirs "$@") >> "$O/check.log" 2>&1 || { say "FAILED: check or retry, see out/*.log"; exit 1; }
say "assembling chapters"
dirs "$@" | xargs -P 3 -I{} sh -c "$PY engine/assemble.py '$PACK' {} {}.part.wav > {}.report.txt 2> {}.error.txt && mv {}.part.wav {}.wav" || { say "FAILED: assembly, see out/*.error.txt"; exit 1; }
R=$($PY engine/pack_m4b.py "$B" "$@" 2>&1) || { say "FAILED: $R"; exit 1; }
C=$(sed -n 's/^VOICE_BACKUP=//p' ~/.config/voice-book/config 2> /dev/null)   # a second copy: this host is often switched off
if [ -n "$C" ]; then
  C=$C/books/$(basename "$B"); ssh -n -o BatchMode=yes -o ConnectTimeout=10 "${C%%:*}" "mkdir -p '${C#*:}'" && rsync -t "$B"/result/*.m4b "$C/" < /dev/null && say "copied to $C" || say "no copy on ${C%%:*}, the book is only here"
fi
say "DONE $R"
