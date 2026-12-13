"""Синтез озвучки (Piper) по реченнях + таймлайн для кадрів і субтитрів.

python build_audio.py <script.txt> <voice.onnx> <out_dir>
"""
import json, re, sys, wave
import numpy as np
from piper_tts import PiperVoice, SynthesisConfig  # noqa

script, voice_path, out = sys.argv[1:4]
voice = PiperVoice.load(voice_path)
cfg = SynthesisConfig(length_scale=1.15, noise_scale=0.6, noise_w_scale=0.8)
SR = voice.config.sample_rate

GAP_SENT, GAP_PARA, GAP_PAUSE, LEAD = 0.45, 1.0, 2.2, 1.2

def tts(text):
    chunks = [np.frombuffer(c.audio_int16_bytes, dtype=np.int16) for c in voice.synthesize(text, cfg)]
    return np.concatenate(chunks)

def sil(sec):
    return np.zeros(int(sec * SR), dtype=np.int16)

blocks, cur = [], None
for raw in open(script, encoding="utf-8"):
    line = raw.strip()
    if line.startswith("@"):
        cur = {"queries": line[1:].split("|"), "items": []}
        blocks.append(cur)
    elif line == "[ПАУЗА]":
        cur["items"].append(("pause", None))
    elif not line:
        if cur and cur["items"] and cur["items"][-1][0] == "text":
            cur["items"].append(("para", None))
    else:
        # розбиваємо рядок на речення
        for s in re.split(r"(?<=[.!?…])\s+", line):
            if s:
                cur["items"].append(("text", s))

audio = [sil(LEAD)]
t = LEAD
subs, timeline = [], []
for b in blocks:
    start = t
    for kind, s in b["items"]:
        if kind == "text":
            a = tts(s)
            d = len(a) / SR
            subs.append({"start": t, "end": t + d, "text": s})
            audio += [a, sil(GAP_SENT)]
            t += d + GAP_SENT
        elif kind == "para":
            audio.append(sil(GAP_PARA - GAP_SENT)); t += GAP_PARA - GAP_SENT
        elif kind == "pause":
            audio.append(sil(GAP_PAUSE)); t += GAP_PAUSE
    timeline.append({"queries": b["queries"], "start": start, "end": t})
audio.append(sil(1.5)); t += 1.5
timeline[-1]["end"] = t

pcm = np.concatenate(audio)
with wave.open(f"{out}/voice.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
json.dump({"duration": t, "blocks": timeline, "subs": subs}, open(f"{out}/timeline.json", "w"), ensure_ascii=False, indent=1)
print(f"duration {t/60:.2f} min, {len(subs)} sentences, {len(timeline)} blocks")
