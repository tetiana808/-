"""Розділи музики (sections.json) і таймкоди розділів для повного відео з двох частин.

python sections_chapters.py <p1_dir> <p2_dir> <out_sections.json>
Повне відео = частина 1, обрізана на (тривалість − 1.0 с), + частина 2.
"""
import json, sys

p1, p2, out = sys.argv[1:4]
t1 = json.load(open(f"{p1}/timeline.json")); t2 = json.load(open(f"{p2}/timeline.json"))
off = t1["duration"] - 1.0
total = off + t2["duration"]

ORD = ["первая", "вторая", "третья", "четвёртая", "пятая", "шестая", "седьмая", "восьмая",
       "девятая", "десятая", "одиннадцатая", "двенадцатая", "тринадцатая"]
marks = {}
for shift, t in ((0, t1), (off, t2)):
    for s in t["subs"]:
        for k, w in enumerate(ORD):
            if s["text"].startswith(f"Привычка {w}") and k + 1 not in marks:
                marks[k + 1] = s["start"] + shift
assert len(marks) == 13, marks

TITLES = ["Шестьдесят поединков — и ни одного слова",
          "Тренируйся там, где тебя никто не видит", "Самая дорогая ложь", "Поединок с веслом",
          "Засада у старой сосны", "Глаз, который видит больше", "Ничего лишнего",
          "Сорокопут на сухой ветке", "Учись всему", "Тот, кого я мог ненавидеть",
          "Камень под Симабарой", "Пещера Рэйгандо", "Ни о чём не жалей", "Последнее правило"]
STYLE = ["calm", "melody", "melody", "dark", "dark", "calm", "calm", "melody", "melody",
         "dark", "dark", "climax", "hope", "hope"]
starts = [0.0] + [marks[k] - 1.5 for k in range(1, 14)]
starts[1:] = [max(0.0, s) for s in starts[1:]]

secs = []
for i, (st, sty) in enumerate(zip(starts, STYLE)):
    en = starts[i + 1] if i + 1 < len(starts) else total + 4
    if secs and secs[-1]["style"] == sty:
        secs[-1]["end"] = en
    else:
        secs.append({"start": round(st, 2), "end": round(en, 2), "style": sty})
json.dump(secs, open(out, "w"), indent=1)

def tc(x):
    x = int(x); return f"{x // 3600}:{x % 3600 // 60:02d}:{x % 60:02d}" if x >= 3600 else f"{x // 60:02d}:{x % 60:02d}"
print(f"total {tc(total)}  offset part2 {off:.2f}")
for i, (st, ti) in enumerate(zip(starts, TITLES)):
    print(f"{tc(st)} {ti}" if i == 0 else f"{tc(st)} Привычка {i}. {ti}")
for s in secs: print(s)
