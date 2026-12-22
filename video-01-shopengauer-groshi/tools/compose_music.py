"""Власна фонова музика (без авторських прав): MIDI-композиція за розділами відео,
далі рендер через FluidSynth (General MIDI soundfont).

python compose_music.py <out.mid> <sections.json>
sections.json: [{"start": сек, "end": сек, "style": "calm|melody|dark|climax|hope"}]
Темп 60 BPM: 1 доля = 1 секунда, такт = 4 сек.
"""
import json, random, sys
import mido

out, sec_path = sys.argv[1:3]
sections = json.load(open(sec_path))
random.seed(11)
TPB = 480                      # ticks per beat; 60 bpm → 480 ticks = 1 сек
mid = mido.MidiFile(ticks_per_beat=TPB)

NOTE = {"C": 0, "C#": 1, "Db": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "Ab": 8, "A": 9, "Bb": 10, "B": 11}
def chord(name, octave=3):
    minor = name.endswith("m"); root = NOTE[name.rstrip("m")] + 12 * (octave + 1)
    return [root, root + (3 if minor else 4), root + 7]

PROG = {
    "calm":   ["Am", "F", "C", "G"],
    "melody": ["Am", "Dm", "F", "E"],
    "dark":   ["Dm", "Bb", "F", "A"],
    "climax": ["Am", "F", "Dm", "E"],
    "hope":   ["C", "G", "Am", "F"],
    "drive":  ["Am", "F", "C", "G"],   # динамічний пульс: швидке арпеджіо, стакато струнних, остинато баса
}
# канали/інструменти (GM, 0-based): піаніно, струнні, віолончель, хор, литаври
INSTR = {"piano": (0, 0), "strings": (1, 49), "cello": (2, 42), "choir": (3, 52), "timp": (4, 47), "bass": (5, 43)}
events = {k: [] for k in INSTR}  # (abs_tick, msg)

def note(track, t, n, dur, vel):
    ch = INSTR[track][0]
    t = max(0, int(t * TPB + random.randint(-12, 12))); d = int(dur * TPB)
    vel = max(1, min(127, int(vel + random.randint(-6, 6))))
    events[track].append((t, mido.Message("note_on", channel=ch, note=n, velocity=vel)))
    events[track].append((t + d, mido.Message("note_off", channel=ch, note=n, velocity=0)))

ARP = [0, 2, 4, 1, 4, 2, 1, 2]  # індекси в [root, fifth, octave, third_up, ...]
def arp_notes(c):
    r, th, fi = c
    return [r - 12, fi - 12, r, th + 12, r + 12, fi, th + 12, fi]

for s in sections:
    st, en, style = s["start"], s["end"], s["style"]
    prog = PROG[style]
    t = st; bar = 0
    while t < en - 0.5:
        blen = min(4.0, en - t)
        c = chord(prog[bar % 4], 3)
        intensity = (t - st) / max(1, en - st)  # 0..1 всередині розділу
        # струнний фон
        sv = {"calm": 38, "melody": 42, "dark": 40, "climax": 50 + 40 * intensity, "hope": 46, "drive": 46}[style]
        if style == "drive":
            x = 0.0
            while x < blen - 0.01:   # стакато вісімками
                for n in c:
                    note("strings", t + x, n + 12, 0.3, sv + (8 if x % 1 == 0 else 0))
                note("cello", t + x, c[0] - 12, 0.4, 58 if x % 1 == 0 else 48)
                x += 0.5
            if bar % 1 == 0:
                note("timp", t, c[0] - 12, 0.8, 55)
                note("timp", t + 2.0, c[0] - 12, 0.8, 45)
        else:
            for n in c:
                note("strings", t, n + 12, blen, sv)
        # піаніно: арпеджіо вісімками (у dark — рідше)
        pv = {"calm": 52, "melody": 56, "dark": 44, "climax": 58 + 20 * intensity, "hope": 58, "drive": 52}[style]
        step = 1.0 if style == "dark" else (0.25 if style == "drive" else 0.5)
        seq = arp_notes(c)
        k = 0; x = 0.0
        while x < blen - 0.01:
            note("piano", t + x, seq[k % 8], step * 1.8, pv - (8 if k % 2 else 0))
            k += 1; x += step
        # мелодія зверху (melody / hope / climax): довгі ноти з акорду
        if style in ("melody", "hope", "climax", "drive") and bar % 2 == 0:
            top = c[random.choice([0, 1, 2])] + 24
            note("piano", t + 2.0, top, 1.9, pv + 6)
        # віолончель / бас
        if style in ("dark", "climax", "hope"):
            note("cello", t, c[0] - 12, blen, 50 if style != "climax" else 60 + 30 * intensity)
        if style in ("climax",):
            note("bass", t, c[0] - 24, blen, 55 + 30 * intensity)
        # хор у темному розділі та кульмінації
        if style in ("dark", "climax"):
            note("choir", t, c[1] + 12, blen, 30 if style == "dark" else 40 + 35 * intensity)
        # литаври на початку такту в кульмінації
        if style == "climax" and bar % 2 == 0:
            note("timp", t, c[0] - 12, 1.5, 60 + 40 * intensity)
        t += blen; bar += 1

for name, (ch, prog) in INSTR.items():
    tr = mido.MidiTrack(); mid.tracks.append(tr)
    if ch == 0:
        tr.append(mido.MetaMessage("set_tempo", tempo=1_000_000, time=0))
    tr.append(mido.Message("program_change", channel=ch, program=prog, time=0))
    tr.append(mido.Message("control_change", channel=ch, control=91, value=90, time=0))  # реверб
    tr.append(mido.Message("control_change", channel=ch, control=7, value={"piano": 100, "strings": 80, "cello": 85,
                                                                          "choir": 60, "timp": 90, "bass": 75}[name], time=0))
    last = 0
    for at, msg in sorted(events[name], key=lambda e: (e[0], e[1].type == "note_on")):
        tr.append(msg.copy(time=at - last)); last = at
mid.save(out)
print("saved", out, "length", round(mid.length, 1), "s")
