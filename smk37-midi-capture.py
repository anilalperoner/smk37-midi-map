#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
# Copyright (C) 2026 Anıl Öner
"""smk37-midi-capture: measure what each control of an SMK-37 sends, one control at a time.

  python3 smk37-midi-capture.py [--label NAME] [--only K1,F2,...] [--port PART] [--out maps/]

It names a control ("turn K1 right, then left"), you press Enter, move it, press Enter again; it keeps every MIDI
message that came in between and goes on. At the end: maps/LABEL.json (the measurement) and maps/LABEL.md (the
table). Nothing is sent to the keyboard. Needs: pip install mido python-rtmidi.
Messages: Turkish when LANG starts with "tr", English otherwise (SMK_LANG=en|tr)."""
import argparse
import datetime
import json
import os
import sys
import time

TR = (os.environ.get("SMK_LANG") or os.environ.get("LANG") or "en").lower().startswith("tr")


def t(en, tr):
    return tr if TR else en


# the controls, in the order they are asked; ids are stable (the map files and the FL script use them)
def steps():
    s = []
    for k in range(1, 9):
        s.append((f"K{k}", t(f"turn knob K{k} slowly right, then left", f"K{k} knob'unu yavaşça sağa, sonra sola çevir")))
    for f in range(1, 5):
        s.append((f"F{f}", t(f"move fader {f} from the bottom to the top and back",
                             f"{f}. faderi en alttan en üste ve geri götür")))
    for p in range(1, 17):
        row = t("top row", "üst sıra") if p <= 8 else t("bottom row", "alt sıra")
        s.append((f"P{p}", t(f"pad {p} ({row}, {(p - 1) % 8 + 1}. from the left): hit it softly, then hard",
                             f"pad {p} ({row}, soldan {(p - 1) % 8 + 1}.): önce yumuşak, sonra sert vur")))
    s.append(("PITCH", t("pitch wheel: up, let go, down, let go", "pitch tekerleği: yukarı, bırak, aşağı, bırak")))
    s.append(("MOD", t("mod wheel: up to the top and back down", "mod tekerleği: en üste ve geri")))
    s.append(("KEYS", t("keys: the lowest key, then the highest, softly then hard",
                        "tuşlar: en alttaki, sonra en üstteki; önce yumuşak, sonra sert")))
    for b in ("KNOB BANK", "FADER BANK", "<", ">", "OCTAVE-", "OCTAVE+", "ARP", "NOTE REPEAT", "SCALE", "CHORD",
              "GLOBE", "BT", "PATCH", "PARA", "FX", "SEQ", "PLAY", "REC"):
        s.append(("B:" + b, t(f"button {b}: press and let go once (nothing sent is a fine answer)",
                              f"{b} düğmesi: bir kez bas ve bırak (hiçbir şey gelmemesi de bir cevap)")))
    s.append(("SUSTAIN", t("sustain pedal, if one is plugged in: press and let go (else just Enter twice)",
                           "sustain pedalı takılıysa: bas ve bırak (yoksa iki kez Enter)")))
    return s


IGNORED = {"clock", "active_sensing", "start", "stop", "continue", "songpos", "reset"}


def summarize(msgs):
    """messages -> one row per (type, channel, number): count and value range"""
    rows = {}
    for m in msgs:
        if m["type"] in IGNORED:
            continue
        if m["type"] in ("note_on", "note_off"):
            vel = m.get("velocity", 0)
            kind = "note_on" if m["type"] == "note_on" and vel > 0 else "note_off"   # note_on vel 0 is an off
            key, val = (kind, m.get("channel"), m.get("note")), (vel if kind == "note_on" else None)
        elif m["type"] == "control_change":
            key, val = ("control_change", m.get("channel"), m.get("control")), m.get("value")
        elif m["type"] == "pitchwheel":
            key, val = ("pitchwheel", m.get("channel"), None), m.get("pitch")
        elif m["type"] in ("aftertouch", "polytouch"):
            key, val = (m["type"], m.get("channel"), m.get("note")), m.get("value")
        elif m["type"] == "program_change":
            key, val = ("program_change", m.get("channel"), None), m.get("program")
        elif m["type"] == "sysex":
            key, val = ("sysex", None, None), len(m.get("data", []))
        else:
            key, val = (m["type"], m.get("channel"), None), None
        r = rows.setdefault(key, {"type": key[0], "channel": key[1], "number": key[2], "count": 0,
                                  "min": None, "max": None})
        r["count"] += 1
        if val is not None:
            r["min"] = val if r["min"] is None else min(r["min"], val)
            r["max"] = val if r["max"] is None else max(r["max"], val)
    return sorted(rows.values(), key=lambda r: (-r["count"], str(r["type"])))


def describe(rows):
    """one short line for a table cell"""
    if not rows:
        return "—"
    out = []
    for r in rows:
        ch = "" if r["channel"] is None else f" ch{r['channel'] + 1}"
        if r["type"] == "control_change":
            out.append(f"CC {r['number']}{ch} ({r['min']}–{r['max']})")
        elif r["type"] in ("note_on", "note_off"):
            v = f" vel {r['min']}–{r['max']}" if r["type"] == "note_on" else ""
            out.append(f"{'note' if r['type'] == 'note_on' else 'off'} {r['number']}{ch}{v}")
        elif r["type"] == "pitchwheel":
            out.append(f"pitch bend{ch} ({r['min']}–{r['max']})")
        elif r["type"] == "sysex":
            out.append(f"SysEx ×{r['count']}")
        else:
            out.append(f"{r['type']}{' ' + str(r['number']) if r['number'] is not None else ''}{ch}")
    return "; ".join(out)


def table(data):
    lines = [f"# {data['label']}", "",
             f"{data.get('device', '?')} · firmware {data.get('firmware') or '?'} · {data.get('date', '')}", "",
             "| Control | Sends |", "|---|---|"]
    for cid, _ in steps():
        if cid in data["controls"]:
            lines.append(f"| {cid.replace('B:', '')} | {describe(data['controls'][cid])} |")
    return "\n".join(lines) + "\n"


def msg_dict(m):
    d = m.dict()
    if "data" in d:
        d["data"] = list(d["data"])
    d.pop("time", None)
    return d


def wait_enter(prompt):
    try:
        return input(prompt)
    except EOFError:
        sys.exit(1)


def record(port):
    """everything that comes in until Enter"""
    import select
    got = []
    for _ in port.iter_pending():      # drop what came before
        pass
    while True:
        for m in port.iter_pending():
            got.append(msg_dict(m))
        r, _, _ = select.select([sys.stdin], [], [], 0.01)
        if r:
            sys.stdin.readline()
            for m in port.iter_pending():
                got.append(msg_dict(m))
            return got


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--label", default="stock-v016", help="the map's name (the firmware and mode), e.g. stock-v016")
    ap.add_argument("--only", help="only these controls, e.g. K1,F1,P1,PITCH")
    ap.add_argument("--port", help="part of the MIDI input's name (default: the first with SMK in it)")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "maps"))
    ap.add_argument("--firmware", default="", help="what --info says, e.g. 'SMK-37 Pro_016'")
    a = ap.parse_args(argv)
    try:
        import mido
    except ImportError:
        print("pip install mido python-rtmidi")
        return 1
    names = mido.get_input_names()
    want = (a.port or "SMK").lower()
    hits = [n for n in names if want in n.lower()]
    if not hits:
        print(t("no MIDI input matching", "eşleşen MIDI girişi yok:"), repr(want), "—", names)
        return 3
    print(t("input:", "giriş:"), hits[0])
    only = set(x.strip().upper() for x in a.only.split(",")) if a.only else None
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, a.label + ".json")
    data = {"label": a.label, "device": hits[0], "firmware": a.firmware,
            "date": datetime.date.today().isoformat(), "controls": {}, "raw": {}}
    if os.path.exists(path):             # go on where it stopped (--only redoes some)
        old = json.load(open(path))
        data.update({k: v for k, v in old.items() if k in ("controls", "raw")})
        data["firmware"] = a.firmware or old.get("firmware", "")
    todo = [(c, p) for c, p in steps() if (only is None and c not in data["controls"]) or (only and c.upper() in only)]
    print(t(f"{len(todo)} controls. For each: Enter, move it, Enter. Ctrl+C stops (what is done is kept).",
            f"{len(todo)} kontrol. Her biri için: Enter, oynat, Enter. Ctrl+C durdurur (yapılan kaydedilir)."))
    with mido.open_input(hits[0]) as port:
        try:
            for i, (cid, prompt) in enumerate(todo, 1):
                wait_enter(f"\n[{i}/{len(todo)}] {prompt}\n  Enter → ")
                print(t("  recording ... Enter when done", "  kaydediliyor ... bitince Enter"))
                msgs = record(port)
                rows = summarize(msgs)
                data["controls"][cid] = rows
                data["raw"][cid] = msgs[:400]
                print("  →", describe(rows))
                json.dump(data, open(path, "w"), indent=1)
                time.sleep(0.05)
        except KeyboardInterrupt:
            print(t("\nstopped; kept what was done", "\ndurdu; yapılanlar kaydedildi"))
    json.dump(data, open(path, "w"), indent=1)
    open(os.path.join(a.out, a.label + ".md"), "w").write(table(data))
    print(t("\nsaved:", "\nkaydedildi:"), path, "and", os.path.join(a.out, a.label + ".md"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
