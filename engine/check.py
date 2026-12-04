"""Character error rate of synthesised takes via Whisper; adds cer to log.json, already scored takes are skipped.
check.py DIR... | check.py --watch PARENT STOP_FILE (scores chapters as they appear until STOP_FILE exists)"""
import sys, os, glob, json, re, subprocess, time
import numpy as np
from faster_whisper import WhisperModel
m = WhisperModel("large-v3", device="cuda", compute_type="float16")
n = lambda t: re.sub(r"[^а-яa-z0-9]", "", t.lower().replace("ё", "е"))
CREDITS = re.compile(r"\s*(?:Субтитры\s+(?:создавал|сделал|делал|подогнал)|Редактор субтитров|Продолжение следует|Спасибо за просмотр).*$", re.S)  # Whisper invents them in the silence at the end
def dist(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1): q.append(min(p[j] + 1, q[-1] + 1, p[j - 1] + (x != y)))
        p = q
    return p[-1]
def score(d):
    if not os.path.exists(f"{d}/log.json"): return
    log = json.load(open(f"{d}/log.json", encoding="utf-8")); todo = [r for r in log if "cer" not in r]
    for r in todo:
        raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", r["path"], "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], stdout=subprocess.PIPE).stdout
        seg, _ = m.transcribe(np.frombuffer(raw, dtype=np.float32), language="ru", beam_size=5, condition_on_previous_text=False)
        r["heard"] = " ".join(s.text.strip() for s in seg); r["heard"] = CREDITS.sub("", r["heard"]) or r["heard"]; r["cer"] = round(dist(n(r["text"]), n(r["heard"])) / max(1, len(n(r["text"]))), 3)
    if todo: json.dump(log, open(f"{d}/log.json.part", "w", encoding="utf-8"), ensure_ascii=False, indent=0); os.replace(f"{d}/log.json.part", f"{d}/log.json")
    c = [r["cer"] for r in log]; print(f"{d}: mean CER {np.mean(c):.3f}, median {np.median(c):.3f}, over 10%: {np.mean(np.array(c) > .1):.0%}", flush=True)

if sys.argv[1] == "--watch":
    parent, stop = sys.argv[2:4]; seen = set()
    while True:
        last = os.path.exists(stop)
        for f in sorted(glob.glob(f"{parent}/*/log.json")):
            d = os.path.dirname(f)
            if d not in seen: score(d); seen.add(d)
        if last: break
        time.sleep(5)
else:
    for d in sys.argv[1:]: score(d.rstrip("/"))
