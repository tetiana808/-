"""Озвучка голосом Qwen3-TTS (Apache-2.0, можна монетизувати) по реченнях + таймлайн.

Голос задається зразком (ref.wav + його текст), який один раз створено через
VoiceDesign («пожилой мужчина, низкий бархатный голос, медленно, с паузами»).
Далі модель Base клонує цей тембр для кожного речення — голос однаковий у всьому відео.

python build_audio_qwen.py <script.txt> <ref.wav> <ref.txt> <out_dir> [batch]
Потрібно: pip install qwen-tts soundfile; HF_HUB_DISABLE_XET=1 (через проксі).
"""
import json, os, re, sys, wave
import numpy as np
import torch
from qwen_tts import Qwen3TTSModel

script, ref_wav, ref_txt, out = sys.argv[1:5]
BATCH = int(sys.argv[5]) if len(sys.argv) > 5 else 6
torch.set_num_threads(os.cpu_count() or 4)

GAP_SENT, GAP_PARA, GAP_PAUSE, LEAD, TAIL = 0.45, 1.0, 2.2, 1.2, 1.5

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
        for s in re.split(r"(?<=[.!?…])\s+", line):
            if s:
                cur["items"].append(("text", s))

sents = [s for b in blocks for k, s in b["items"] if k == "text"]
cache_dir = f"{out}/qwen_cache"
os.makedirs(cache_dir, exist_ok=True)

model = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cpu", dtype=torch.float32)
prompt = model.create_voice_clone_prompt(ref_audio=ref_wav, ref_text=open(ref_txt, encoding="utf-8").read().strip())
SR = 24000


def ok(a, sr, text):
    d = len(a) / sr
    # ~0.06–0.16 с на символ при повільному темпі; поза межами — перегенерувати
    return 0.035 * len(text) < d < 0.2 * len(text) + 1.5


def synth(batch_texts, attempt=0):
    global SR
    wavs, SR = model.generate_voice_clone(text=batch_texts, language=["Russian"] * len(batch_texts),
                                          voice_clone_prompt=prompt * len(batch_texts) if isinstance(prompt, list) else prompt)
    return wavs


todo = [i for i, s in enumerate(sents) if not os.path.exists(f"{cache_dir}/{i:04d}.npy")]
for k in range(0, len(todo), BATCH):
    idx = todo[k:k + BATCH]
    wavs = synth([sents[i] for i in idx])
    for i, w in zip(idx, wavs):
        tries = 0
        while not ok(w, SR, sents[i]) and tries < 3:
            tries += 1
            w = synth([sents[i]])[0]
        np.save(f"{cache_dir}/{i:04d}.npy", np.asarray(w, dtype=np.float32))
    print(f"{min(k + BATCH, len(todo))}/{len(todo)}", flush=True)


def trim(a, thr=0.01):
    nz = np.where(np.abs(a) > thr)[0]
    if not len(nz):
        return a
    pad = int(0.05 * SR)
    return a[max(0, nz[0] - pad): nz[-1] + pad]


def sil(sec):
    return np.zeros(int(sec * SR), dtype=np.float32)


audio, t, subs, timeline, n = [sil(LEAD)], LEAD, [], [], 0
for b in blocks:
    start = t
    for kind, s in b["items"]:
        if kind == "text":
            a = trim(np.load(f"{cache_dir}/{n:04d}.npy")); n += 1
            d = len(a) / SR
            subs.append({"start": t, "end": t + d, "text": s})
            audio += [a, sil(GAP_SENT)]
            t += d + GAP_SENT
        elif kind == "para":
            audio.append(sil(GAP_PARA - GAP_SENT)); t += GAP_PARA - GAP_SENT
        elif kind == "pause":
            audio.append(sil(GAP_PAUSE)); t += GAP_PAUSE
    timeline.append({"queries": b["queries"], "start": start, "end": t})
audio.append(sil(TAIL)); t += TAIL
timeline[-1]["end"] = t

pcm = np.concatenate(audio)
pcm = (np.clip(pcm / max(1e-6, np.abs(pcm).max()) * 0.9, -1, 1) * 32767).astype(np.int16)
with wave.open(f"{out}/voice.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
json.dump({"duration": t, "blocks": timeline, "subs": subs}, open(f"{out}/timeline.json", "w"), ensure_ascii=False, indent=1)
print(f"duration {t/60:.2f} min, {len(subs)} sentences, {len(timeline)} blocks")
