"""Voice the phrase lists of a book. speak_book.py PACK PHRASES_DIR OUT_DIR first|retry [CHAPTER...]
first: one take of every phrase, finished chapters are skipped.
retry: more takes of phrases that were recognised badly, long ones in pieces."""
import glob, json, os, sys
from collections import defaultdict
import numpy as np, soundfile as sf
from booktext import pieces, tidy
from voicer import SR, Voicer, save

pack, phrases, out, mode, *only = sys.argv[1:]; v = Voicer(pack)


def take(d, i, item, k):
    path = f"{d}/{i:04d}_{k}.wav"; text = item["text"]
    if k >= 10:  # joined from pieces: the cure for long phrases that end in gibberish
        audio = []
        for n, p in enumerate(pieces(text, 120)):
            audio += [v.speak(item["voice"], p, 1000 * k + 50 * i + n)[0], np.zeros(int((0.35 if p[-1] in ".!?…" else 0.12) * SR), np.float32)]
        wav = np.concatenate(audio[:-1])
    else: wav, _ = v.speak(item["voice"], text, 1000 * k + i)
    sf.write(path, wav, SR); return dict(i=i, take=k, path=path, voice=item["voice"], text=tidy(text), gap=item["gap"])


for f in sorted(glob.glob(f"{phrases}/*.json")):
    cid = os.path.basename(f)[:-5]; d = f"{out}/{cid}"; log_path = f"{d}/log.json"
    if only and cid not in only: continue
    items = json.load(open(f, encoding="utf-8")); os.makedirs(d, exist_ok=True)
    if mode == "first":
        if os.path.exists(log_path): continue
        save(log_path, [take(d, i, x, 0) for i, x in enumerate(items)]); print(cid, len(items), "phrases", flush=True)
    else:
        log = json.load(open(log_path, encoding="utf-8")); by = defaultdict(list)
        for r in log: by[r["i"]].append(r)
        bad = [i for i, rs in by.items() if len(rs) == 1 and rs[0]["cer"] > 0.08]
        new = [take(d, i, items[i], k) for i in bad for k in ((1, 2, 10) if len(items[i]["text"]) > 130 else (1, 2))]
        if new: save(log_path, log + new)
        print(cid, "voiced again:", len(bad), flush=True)
print("SPEECH DONE", flush=True)
