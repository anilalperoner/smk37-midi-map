# smk37-midi-map

**[Türkçe](README.tr.md)**

What every knob, fader, pad, wheel and button of the **M-VAVE SMK-37 Pro** sends over MIDI on the stock firmware,
**measured on a keyboard**, not guessed: the user manual has no default CC table, and the stock firmware lets M-VAVE's
MIDI Suite change the numbers.

> **Status: waiting for the first measurement.** The capture tool is ready and tested without a keyboard; the map of
> the stock V016 comes next. Until then `maps/` holds no real map.

## Measure your own

```sh
git clone https://github.com/anilalperoner/smk37-midi-map && cd smk37-midi-map
python3 -m venv .venv && .venv/bin/pip install mido python-rtmidi
.venv/bin/python smk37-midi-capture.py --label stock-v016 --firmware "SMK-37 Pro_016"
```

It names one control at a time ("turn knob K1 slowly right, then left"): press Enter, move it, press Enter. 50
controls: 8 knobs, 4 faders, 16 pads, the two wheels, the keys, 18 buttons, the sustain pedal. About ten minutes.
Ctrl+C stops and keeps what is done; the same command goes on from there, `--only K3,P7` redoes some.

Nothing is sent to the keyboard. Close the DAW first (it may hold the MIDI port).

You get `maps/LABEL.json` and `maps/LABEL.md`:

```
| K1 | CC 21 ch1 (0–127) |
| P1 | note 36 ch10 vel 12–127; off 36 ch10 |
```

(an example of the form, not a measurement)

If you have changed the assignments with M-VAVE's MIDI Suite, or measure in another mode (PATCH / PARA / FX, Latch on
or off), give it its own `--label`. A pull request with your map is welcome: say the model, the firmware and the mode.

## Used by

- [fl-studio-smk37](https://github.com/anilalperoner/fl-studio-smk37): the FL Studio controller script takes its
  mapping from these files.

## Tests

`python3 tests/test_capture.py`: the tool with a stand-in MIDI input (made-up messages), a stop halfway and a resume,
the JSON and the table.

## Licence

By Anıl Öner ([aniloner.com](https://aniloner.com)). Code MPL-2.0 ([LICENSE](LICENSE)); the maps CC0. Unofficial; not
affiliated with M-VAVE.
