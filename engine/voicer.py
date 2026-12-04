"""F5-TTS wrapper that speaks with a voice pack (a folder with voice.json). One pack = one narrator."""
import json, os, re
import numpy as np, soundfile as sf, torch
from f5_tts.infer.utils_infer import load_model, load_vocoder
from f5_tts.model import DiT
from booktext import Stress, tidy

SR, HOP = 24000, 256


def trim(x):
    e = np.sqrt(np.convolve(x ** 2, np.ones(240) / 240, "same")); on = np.where(e > max(0.004, e.max() * 0.02))[0]
    return x[max(0, on[0] - 480):on[-1] + 1200] if len(on) else x


def save(path, data):
    json.dump(data, open(path + ".part", "w", encoding="utf-8"), ensure_ascii=False, indent=0); os.replace(path + ".part", path)


def references(pack):
    """{voice: {"wavs": [absolute paths], "texts": [...], "role": "n"|"s"}}"""
    refs = json.load(open(f"{pack}/data/voices.json", encoding="utf-8"))
    for r in refs.values(): r["wavs"] = [os.path.join(pack, w) for w in r["wavs"]]
    return refs


class Voicer:
    def __init__(self, pack):
        info = json.load(open(f"{pack}/voice.json", encoding="utf-8"))
        self.model = load_model(DiT, dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4), f"{pack}/{info['model']}",
                                vocab_file=f"{pack}/data/vocab.txt", use_ema=True, device="cuda")
        self.vocoder, self.stress, self.refs = load_vocoder(device="cuda"), Stress(), {}
        self.tempo = json.load(open(f"{pack}/data/tempo.json"))
        for name, v in references(pack).items():
            parts = []
            for w in v["wavs"]:
                x, sr = sf.read(w, dtype="float32"); assert sr == SR, f"{w}: {sr} Hz, expected {SR}"
                parts += [x, np.zeros(int(0.12 * SR), np.float32)]
            x = np.concatenate(parts); up = max(1, 0.1 / np.sqrt((x ** 2).mean()))
            self.refs[name] = dict(audio=torch.from_numpy(x * up).float()[None].cuda(), gain=1 / up, role=v["role"],
                                   text=" ".join(self.stress(tidy(t)) for t in v["texts"]) + " ")

    def seconds(self, text, role):
        t, plain = self.tempo[role], text.replace("+", "")
        return t["char"] * len(plain) + t["comma"] * len(re.findall(r"[,;:—]", plain)) + t["stop"] * len(re.findall(r"[.!?…]+(?=\s)", plain)) + t["base"]

    def speak(self, voice, text, seed):
        r, text = self.refs[voice], self.stress(tidy(text)); start = r["audio"].shape[-1] // HOP
        with torch.inference_mode():
            mel, _ = self.model.sample(cond=r["audio"], text=[r["text"] + text], duration=start + int(self.seconds(text, r["role"]) * SR / HOP),
                                       steps=32, cfg_strength=2.0, sway_sampling_coef=-1.0, seed=seed)
            wav = self.vocoder.decode(mel[:, start:].float().permute(0, 2, 1)).squeeze().cpu().numpy() * r["gain"]
        return trim(wav), text
