"""Підбір і завантаження стокових кліпів Pexels під кожен блок сценарію.

python fetch_clips.py <catalog.parquet> <clips_dir> <timeline1.json> [<timeline2.json> ...]
Записує plan.json поруч із кожним timeline.json.
"""
import json, math, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import pyarrow.parquet as pq

cat_path, clips_dir, *timelines = sys.argv[1:]
SEG = float(os.environ.get("SEG", "6.0"))  # середня довжина одного кадру, сек (для шортсів — менше)
os.makedirs(clips_dir, exist_ok=True)

t = pq.read_table(cat_path, columns=["title", "video", "duration", "view_count", "sfw"]).to_pylist()
rows = []
for r in t:
    if not r["sfw"] or (r["duration"] or 0) < 8:
        continue
    m = re.search(r"/(\d+)$", r["video"] or "")
    if m:
        rows.append((r["title"].lower().replace("· free stock video", ""), int(m.group(1)), r["view_count"] or 0))
rows.sort(key=lambda x: -x[2])

BAD = re.compile(r"\b(protest|protesters|protester|demonstration|demonstrators|rally|march|marching|riot|police|activist|activists|parade|festival|market|bokeh|night city|nightlife|vertical|portrait|tiktok|instagram|logo|text|green screen|chroma|kid|kids|child|children|baby|christmas|halloween|candle|candles|wedding|bride|"
                 r"laptop|phone|smartphone|cellphone|computer|office|tv|television|neon|car|cars|taxi|traffic|vr|virtual|headset|sign|writing|lettering|"
                 r"girl|boy|teen|teenager|student|school|fencing|fencer|knife|medical|hospital|microscope|laboratory|times square|new york|camper|van|selfie|"
                 r"tablet|concert|party|club|dance|dancing|bikini|swimsuit|drone shot of a city|skyscraper|subway|bus|tram|airport|shopping|mall|supermarket|"
                 r"gym|yoga|fitness|workout|cap|toy|cartoon|animation|3d|render|santa|skull|robot)")

def search(q):
    words = q.lower().split()
    pats = [re.compile(r"\b" + re.escape(w)) for w in words]
    return [vid for title, vid, _ in rows if all(p.search(title) for p in pats) and not BAD.search(title)]

VARIANTS = [f"{q}_{f}fps" for q in ("hd_1920_1080", "hd_1280_720") for f in (25, 24, 30, 50, 60, 29.97)]

def ok_landscape(path):
    try:
        out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                       "stream=width,height", "-of", "csv=p=0", path], text=True).strip()
        w, h = map(int, out.split(",")[:2])
        return w >= h * 1.5
    except Exception:
        return False

def download(vid):
    path = f"{clips_dir}/{vid}.mp4"
    if os.path.exists(path):
        return vid if ok_landscape(path) else None
    for v in VARIANTS:
        url = f"https://videos.pexels.com/video-files/{vid}/{vid}-{v}.mp4"
        r = subprocess.run(["curl", "-sfL", "--max-time", "120", "-o", path + ".part", url])
        if r.returncode != 0:
            continue
        os.rename(path + ".part", path)
        if ok_landscape(path):
            return vid
        os.remove(path)
        return None
    return None

BL = '/home/user/-/video-01-shopengauer-groshi/tools/blacklist.txt'
used = set(int(x) for x in open(BL).read().split()) if os.path.exists(BL) else set()
for tl_path in timelines:
    tl = json.load(open(tl_path))
    plan = []
    for b in tl["blocks"]:
        dur = b["end"] - b["start"]
        need = max(1, math.ceil(dur / SEG))
        cands = []
        lists = [search(q) for q in b["queries"]]
        for i in range(max(map(len, lists), default=0)):
            for l in lists:
                if i < len(l) and l[i] not in used and l[i] not in cands:
                    cands.append(l[i])
        got = []
        pool = iter(cands[: need * 4])
        with ThreadPoolExecutor(6) as ex:
            while len(got) < need:
                batch = [x for _, x in zip(range(need - len(got) + 2), pool)]
                if not batch:
                    break
                for r in ex.map(download, batch):
                    if r and len(got) < need:
                        got.append(r); used.add(r)
        if len(got) < need:
            print(f"!! {b['queries']}: тільки {len(got)}/{need}")
        plan.append({**b, "clips": got})
        print(f"{b['queries'][0]:<28} {dur:5.1f}s -> {len(got)} clips")
    json.dump(plan, open(os.path.join(os.path.dirname(tl_path), "plan.json"), "w"), indent=1)
