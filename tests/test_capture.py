#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""smk37-midi-capture without a keyboard: a stand-in MIDI input answers each step with made-up messages (a CC for a
knob, notes for a pad, a bend for the wheel, nothing for a button), the run is stopped halfway and resumed, and the
JSON and the table are checked."""
import importlib.machinery
import importlib.util
import io
import contextlib
import json
import os
import sys
import tempfile
import types

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
os.environ["SMK_LANG"] = "en"
ld = importlib.machinery.SourceFileLoader("cap", os.path.join(ROOT, "smk37-midi-capture.py"))
C = importlib.util.module_from_spec(importlib.util.spec_from_loader("cap", ld))
ld.exec_module(C)
fails = 0


def check(what, ok):
    global fails
    print(f"{what:<66} {'ok' if ok else 'FAIL'}")
    fails += not ok


def made_up(cid):
    """what a control might send (made up: the real map comes from the keyboard)"""
    if cid.startswith("K") and cid[1:].isdigit():
        n = 20 + int(cid[1:])
        return [{"type": "control_change", "channel": 0, "control": n, "value": v} for v in (64, 70, 80, 60, 50)]
    if cid.startswith("F") and cid[1:].isdigit():
        n = 40 + int(cid[1:])
        return [{"type": "control_change", "channel": 0, "control": n, "value": v} for v in (0, 64, 127, 30)]
    if cid.startswith("P") and cid[1:].isdigit():
        n = 35 + int(cid[1:])
        return [{"type": "note_on", "channel": 9, "note": n, "velocity": 30}, {"type": "note_off", "channel": 9,
                "note": n, "velocity": 0}, {"type": "note_on", "channel": 9, "note": n, "velocity": 120},
                {"type": "note_on", "channel": 9, "note": n, "velocity": 0}, {"type": "clock"}]
    if cid == "PITCH":
        return [{"type": "pitchwheel", "channel": 0, "pitch": p} for p in (0, 8191, 0, -8192, 0)]
    if cid == "MOD":
        return [{"type": "control_change", "channel": 0, "control": 1, "value": v} for v in (0, 127, 0)]
    if cid == "KEYS":
        return [{"type": "note_on", "channel": 0, "note": 48, "velocity": 20},
                {"type": "note_on", "channel": 0, "note": 84, "velocity": 127}]
    if cid == "B:PLAY":
        return [{"type": "control_change", "channel": 0, "control": 118, "value": 127}]
    return [{"type": "active_sensing"}]          # buttons that send nothing


class Port:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def run(argv, stop_after=None):
    asked = []
    fake = types.ModuleType("mido")
    fake.get_input_names = lambda: ["Midi Through", "SMK-37 Pro MIDI 1"]
    fake.open_input = lambda name: Port()
    sys.modules["mido"] = fake

    def wait_enter(prompt):
        if stop_after is not None and len(asked) >= stop_after:
            raise KeyboardInterrupt
        return ""

    def record(port):
        cid = C.steps()[[c for c, _ in C.steps()].index(current[0])][0]
        return made_up(cid)
    current = [None]
    real_steps = C.steps

    def wait_enter_tracking(prompt):
        r = wait_enter(prompt)
        # the step being asked: the first not yet answered in this run's list
        current[0] = next(c for c, p in real_steps() if p in prompt)
        asked.append(current[0])
        return r
    C.wait_enter = wait_enter_tracking
    C.record = record
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = C.main(argv)
    return code, out.getvalue(), asked


with tempfile.TemporaryDirectory() as d:
    code, out, asked = run(["--out", d, "--firmware", "SMK-37 Pro_016"], stop_after=10)
    data = json.load(open(os.path.join(d, "stock-v016.json")))
    check("stopped after 10 controls: 10 kept", code == 0 and len(data["controls"]) == 10)
    code, out, asked = run(["--out", d])
    total = len(C.steps())
    data = json.load(open(os.path.join(d, "stock-v016.json")))
    check("resumed: asks only the rest", asked[0] == C.steps()[10][0] and len(asked) == total - 10)
    check(f"all {total} controls in the JSON", len(data["controls"]) == total)
    k1 = data["controls"]["K1"]
    check("K1: one CC row, its number and range", len(k1) == 1 and k1[0]["number"] == 21
          and (k1[0]["min"], k1[0]["max"]) == (50, 80))
    p1 = {r["type"]: r for r in data["controls"]["P1"]}
    check("P1: note on with its velocities, the offs (incl. vel 0)", p1["note_on"]["min"] == 30 and
          p1["note_on"]["max"] == 120 and p1["note_off"]["count"] == 2)
    check("clock and active sensing ignored", all(r["type"] != "clock" for r in data["controls"]["P1"])
          and data["controls"]["B:ARP"] == [])
    check("pitch wheel range", data["controls"]["PITCH"][0]["min"] == -8192)
    md = open(os.path.join(d, "stock-v016.md")).read()
    check("table: K1 line", "| K1 | CC 21 ch1 (50–80) |" in md)
    check("table: a silent button shows —", "| ARP | — |" in md)
    check("table: PLAY's CC", "| PLAY | CC 118 ch1 (127–127) |" in md)
    check("table: the firmware in the header", "SMK-37 Pro_016" in md)
    code, out, asked = run(["--out", d, "--only", "k1,p2"])
    check("--only redoes just those", asked == ["K1", "P2"])

    def no_port():
        sys.modules["mido"].get_input_names = lambda: ["Midi Through"]
    fake = types.ModuleType("mido")
    fake.get_input_names = lambda: ["Midi Through"]
    sys.modules["mido"] = fake
    with contextlib.redirect_stdout(io.StringIO()):
        code = C.main(["--out", d])
    check("no SMK input: exit 3", code == 3)

print("all passed" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
