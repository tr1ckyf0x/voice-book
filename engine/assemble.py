"""Pick the best take of every phrase (fewest recognition errors, then closest to the reference voice) and join a chapter.
assemble.py PACK CHAPTER_DIR OUT.wav ; prints the phrases that still look wrong with their times"""
import json, sys
from collections import defaultdict
import numpy as np, onnxruntime as ort, soundfile as sf, torch, torchaudio
from huggingface_hub import hf_hub_download
from voicer import SR, references

pack, d, out = sys.argv[1:4]; opt = ort.SessionOptions(); opt.intra_op_num_threads = 4
net = ort.InferenceSession(hf_hub_download("Wespeaker/wespeaker-voxceleb-resnet34-LM", "voxceleb_resnet34_LM.onnx"), opt, providers=["CPUExecutionProvider"])


def voiceprint(path):
    x, sr = sf.read(path, dtype="float32")
    if len(x) < sr * 0.5: return None
    y = torchaudio.functional.resample(torch.from_numpy(x), sr, 16000)
    f = torchaudio.compliance.kaldi.fbank(y[None] * 32768, num_mel_bins=80, sample_frequency=16000, window_type="hamming")
    e = net.run(None, {net.get_inputs()[0].name: (f - f.mean(0)).numpy()[None]})[0][0]
    return e / np.linalg.norm(e)


ref = {name: voiceprint(r["wavs"][0]) for name, r in references(pack).items()}; by = defaultdict(list)
for r in json.load(open(f"{d}/log.json", encoding="utf-8")): by[r["i"]].append(r)
parts, t, bad = [], 0.0, []
for i in sorted(by):
    takes = by[i]
    if len(takes) > 1:
        for r in takes: e = voiceprint(r["path"]); r["sim"] = 0.4 if e is None else float(e @ ref[r["voice"]])
    best = min(takes, key=lambda r: max(0, r.get("cer", 0.05) - 0.03) * 3 - r.get("sim", 0))
    x, _ = sf.read(best["path"], dtype="float32"); x = x * min(0.1 / (np.sqrt((x ** 2).mean()) + 1e-9), 0.95 / (np.abs(x).max() + 1e-9))
    n = min(240, len(x) // 4); x[:n] *= np.linspace(0, 1, n); x[-n:] *= np.linspace(1, 0, n)
    if best.get("cer", 0) > 0.15 and not any(c.isdigit() for c in best["heard"]):  # digits: Whisper writes 25 for "двадцать пять"
        bad.append(f"{int(t // 60)}:{int(t % 60):02d} {best['cer']:.2f} {best['voice']} | {best['text'][:100]} | {best['heard'][:100]}")
    parts += [x, np.zeros(int(best["gap"] * SR), np.float32)]; t += len(x) / SR + best["gap"]
sf.write(out, np.concatenate(parts), SR); print(f"{len(by)} phrases, {t / 60:.1f} min, suspicious {len(bad)}"); print("\n".join(bad))
