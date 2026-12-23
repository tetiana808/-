"""Монтаж: кадри під таймлайн, кольорокорекція, субтитри, озвучка + фонова музика.

python render.py <part_dir> <clips_dir> <out.mp4>
part_dir містить voice.wav, timeline.json, plan.json
"""
import json, os, random, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

part, clips, out = sys.argv[1:4]
plan = json.load(open(f"{part}/plan.json"))
tl = json.load(open(f"{part}/timeline.json"))
seg_dir = f"{part}/segs"; os.makedirs(seg_dir, exist_ok=True)
random.seed(7)
FPS = 25
VERT = os.environ.get("VERTICAL") == "1"  # 1080x1920 для Shorts/TikTok
W, H = (1080, 1920) if VERT else (1920, 1080)
SEG_LEN = float(os.environ.get("SEG_LEN", "6.0"))  # середня тривалість кадру; для динамічних відео ≈4

def probe_dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", p], text=True))

# 1) список сегментів
segs, prev = [], []
for b in plan:
    cl = b["clips"] or prev
    prev = cl
    dur = b["end"] - b["start"]
    n = max(len(cl), round(dur / SEG_LEN)) if cl else 0
    for i in range(n):
        segs.append((cl[i % len(cl)], dur / n))

# вирівнюємо сумарну тривалість до кадрів
total = tl["duration"]
frames = [max(1, round(d * FPS)) for _, d in segs]
frames[-1] += round(total * FPS) - sum(frames)

GRADE = ("eq=saturation=0.78:contrast=1.06:brightness=-0.035:gamma=0.97,"
         "colorbalance=rs=0.04:gs=0.01:bs=-0.05:rm=0.03:bm=-0.04:rh=0.02:bh=-0.03,"
         "vignette=angle=PI/4.2")

def seg_path(i):
    # у назві — ID кліпу і кількість кадрів: після заміни кадру сегмент перерендериться
    return f"{seg_dir}/{i:04d}_{segs[i][0]}_{frames[i]}.mp4"

def render_seg(i):
    vid, _ = segs[i]
    nf = frames[i]; d = nf / FPS
    src = f"{clips}/{vid}.mp4"
    o = seg_path(i)
    if os.path.exists(o):
        return
    cd = probe_dur(src)
    ss = random.uniform(0.5, max(0.5, cd - d - 0.5)) if cd > d + 1 else 0
    slow = cd < d + 0.3  # закороткий кліп — уповільнюємо
    pts = f"setpts={min(2.5, (d + 0.5) / max(cd - 0.2, 0.5)):.3f}*PTS," if slow else ""
    sign = 1 if i % 2 else -1
    BW, BH = round(W * 1.0625), round(H * 1.0625)
    x = f"(iw-{W})/2+{sign}*(iw-{W})/2*(t/{d:.3f}-0.5)*1.8"
    vf = (f"{pts}fps={FPS},scale={BW}:{BH}:force_original_aspect_ratio=increase,crop={BW}:{BH},"
          f"crop={W}:{H}:x='{x}':y=(ih-{H})/2,{GRADE},format=yuv420p")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{ss:.2f}", "-i", src, "-frames:v", str(nf), "-vf", vf,
                    "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-r", str(FPS), o + ".tmp.mp4"],
                   check=True)
    os.rename(o + ".tmp.mp4", o)

with ThreadPoolExecutor(4) as ex:
    list(ex.map(render_seg, range(len(segs))))
with open(f"{part}/concat.txt", "w") as f:
    for i in range(len(segs)):
        f.write(f"file '{seg_path(i)}'\n")
print("segments:", len(segs))

# 2) субтитри ASS (шматки до ~7 слів)
def ts(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"
def srt_ts(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"

events = []
for s in tl["subs"]:
    words = s["text"].split()
    n = max(1, -(-len(words) // (3 if VERT else 7)))
    size = -(-len(words) // n)
    chunks = [" ".join(words[i:i + size]) for i in range(0, len(words), size)]
    L = sum(len(c) for c in chunks); t = s["start"]
    for c in chunks:
        d = (s["end"] - s["start"]) * len(c) / L
        events.append((t, t + d, c)); t += d

STYLE = ("Style: Default,DejaVu Serif,84,&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,1,0,0,0,100,100,0,0,1,5,2,2,70,70,620,204"
         if VERT else
         "Style: Default,DejaVu Serif,62,&H00F2F2F2,&H00FFFFFF,&H00101010,&H80000000,1,0,0,0,100,100,0,0,1,3.2,1.5,2,160,160,95,204")
ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{STYLE}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
for a, b, c in events:
    ass += f"Dialogue: 0,{ts(a)},{ts(b)},Default,,0,0,0,,{{\\fad(120,120)}}{c}\n"
open(f"{part}/subs.ass", "w", encoding="utf-8").write(ass)
with open(out.rsplit(".", 1)[0] + ".srt", "w", encoding="utf-8") as f:
    for i, s in enumerate(tl["subs"], 1):
        f.write(f"{i}\n{srt_ts(s['start'])} --> {srt_ts(s['end'])}\n{s['text']}\n\n")

# 3) фонова музика: темний ембієнт-дрон (синтез, без авторських прав)
music = f"{part}/music.wav"
if not os.path.exists(music):
    expr = ("0.22*sin(2*PI*55*t)*(0.6+0.4*sin(2*PI*t/11))"
            "+0.16*sin(2*PI*82.41*t)*(0.6+0.4*sin(2*PI*t/7+1))"
            "+0.12*sin(2*PI*110*t)*(0.5+0.5*sin(2*PI*t/13+2))"
            "+0.07*sin(2*PI*130.81*t)*(0.5+0.5*sin(2*PI*t/17+3))"
            "+0.05*sin(2*PI*164.81*t)*(0.5+0.5*sin(2*PI*t/19+4))")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"aevalsrc='{expr}':s=48000:d={total + 1:.2f}", "-af",
                    "lowpass=f=900,aecho=0.8:0.85:600|1100:0.35|0.25,volume=0.9", "-ac", "2", music], check=True)

# 4) фінальна збірка
DENOISE = os.environ.get("DENOISE", "")
fc = (f"[0:v]tpad=stop_mode=clone:stop_duration=6,{DENOISE}subtitles={part}/subs.ass[vo];"
      "[1:a]aresample=48000,highpass=f=70,equalizer=f=160:t=q:w=1:g=3,equalizer=f=4500:t=q:w=1.5:g=-2,"
      "aecho=0.9:0.6:40|70:0.12|0.08,loudnorm=I=-16:TP=-1.5:LRA=9,pan=stereo|c0=c0|c1=c0[v];"
      "[2:a]volume=0.10,afade=t=in:d=3[m];"
      "[v][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89[a]")
subprocess.run(["ffmpeg", "-v", "error", "-stats", "-y", "-f", "concat", "-safe", "0", "-i", f"{part}/concat.txt",
                "-i", f"{part}/voice.wav", "-i", music, "-filter_complex", fc,
                "-map", "[vo]", "-map", "[a]",
                "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-maxrate", "8M", "-bufsize", "16M", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{total:.3f}", out], check=True)
print("done", out)
