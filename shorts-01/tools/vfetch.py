"""Вертикальні кадри (9:16) з Pexels для Shorts/TikTok.

python vfetch.py <catalog.parquet> <clips_dir> <timeline1.json> [...]
Як fetch_clips_strict.py, але бере тільки кліпи, які на Pexels є у вертикальному форматі
(hd_1080_1920 / uhd_1440_2560 / hd_720_1280). Пише plan.json поруч із timeline.json.
SEG (env) — середня довжина кадру, сек (за замовчуванням 2.2); EXTRA — скільки кандидатів брати понад потребу.
"""
import json, math, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import pyarrow.parquet as pq

cat_path, clips_dir, *timelines = sys.argv[1:]
SEG = float(os.environ.get("SEG", "2.2"))
EXTRA = int(os.environ.get("EXTRA", "2"))
os.makedirs(clips_dir, exist_ok=True)

rows = []
for r in pq.read_table(cat_path, columns=["title", "video", "duration", "view_count", "sfw"]).to_pylist():
    if not r["sfw"] or (r["duration"] or 0) < 6:
        continue
    m = re.search(r"/(\d+)$", r["video"] or "")
    if m:
        rows.append((r["title"].lower().replace("· free stock video", ""), int(m.group(1)), r["view_count"] or 0))
rows.sort(key=lambda x: -x[2])

BAD = re.compile(r"\b(protest|rally|riot|police|parade|festival|bokeh|nightlife|logo|text|green screen|chroma|kid|kids|child|children|baby|"
                 r"christmas|halloween|candle|candles|wedding|bride|laptop|phone|smartphone|cellphone|computer|office|tv|neon|car|cars|taxi|"
                 r"traffic|vr|headset|sign|lettering|selfie|tablet|concert|party|club|dance|dancing|bikini|swimsuit|lingerie|santa|skull|robot|"
                 r"toy|cartoon|animation|3d|render|mask|covid|cigarette|smoking|alcohol|beer|wine)")

def search(q):
    pats = [re.compile(r"\b" + re.escape(w)) for w in q.lower().split()]
    return [vid for title, vid, _ in rows if all(p.search(title) for p in pats) and not BAD.search(title)]

SIZES = ("hd_1080_1920", "uhd_1440_2560", "hd_720_1280")
FPS = ("25", "24", "30", "50", "60", "29.97", "23.98")
BL = "/home/user/-/video-01-shopengauer-groshi/tools/blacklist.txt"
used = set(int(x) for x in open(BL).read().split()) if os.path.exists(BL) else set()

def dims(path):
    try:
        out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                       "stream=width,height", "-of", "csv=p=0", path], text=True).strip()
        return tuple(map(int, out.split(",")[:2]))
    except Exception:
        return (0, 0)

def download(vid):
    path = f"{clips_dir}/v{vid}.mp4"
    if os.path.exists(path):
        w, h = dims(path)
        return vid if h > w else None
    for s in SIZES:
        for f in FPS:
            url = f"https://videos.pexels.com/video-files/{vid}/{vid}-{s}_{f}fps.mp4"
            if subprocess.run(["curl", "-sfIL", "--max-time", "20", url], capture_output=True).returncode != 0:
                continue
            if subprocess.run(["curl", "-sfL", "--max-time", "180", "-o", path + ".part", url]).returncode != 0:
                continue
            os.rename(path + ".part", path)
            w, h = dims(path)
            if h > w:
                return vid
            os.remove(path)
            return None
    return None

for tl_path in timelines:
    tl = json.load(open(tl_path))
    plan = []
    for b in tl["blocks"]:
        dur = b["end"] - b["start"]
        need = max(1, math.ceil(dur / SEG)) + EXTRA
        lists = [search(q) for q in b["queries"]]
        cands = []
        for i in range(max(map(len, lists), default=0)):
            for l in lists:
                if i < len(l) and l[i] not in used and l[i] not in cands:
                    cands.append(l[i])
        got, pool = [], iter(cands[:120])
        with ThreadPoolExecutor(8) as ex:
            while len(got) < need:
                batch = [x for _, x in zip(range(8), pool)]
                if not batch:
                    break
                for r in ex.map(download, batch):
                    if r and len(got) < need:
                        got.append(r); used.add(r)
        print(f"{b['queries'][0]:<26} {dur:5.1f}s -> {len(got)}/{need}", flush=True)
        plan.append({**b, "clips": got})
    json.dump(plan, open(os.path.join(os.path.dirname(tl_path), "plan_v.json"), "w"), indent=1)
