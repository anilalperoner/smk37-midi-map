# smk37-midi-map

**[English](README.md)**

**M-VAVE SMK-37 Pro**'nun her knob'unun, faderinin, padinin, tekerleğinin ve düğmesinin stok firmware'de MIDI
üzerinden ne gönderdiği, tahminle değil **klavyede ölçülerek**: kullanım kılavuzunda varsayılan CC tablosu yok ve
stok firmware numaraların M-VAVE'in MIDI Suite'iyle değiştirilmesine izin veriyor.

> **Durum: ilk ölçüm bekleniyor.** Kayıt aracı hazır ve klavyesiz test edildi; sırada stok V016'nın haritası var.
> O gelene kadar `maps/` içinde gerçek bir harita yok.

## Kendin ölç

```sh
git clone https://github.com/anilalperoner/smk37-midi-map && cd smk37-midi-map
python3 -m venv .venv && .venv/bin/pip install mido python-rtmidi
.venv/bin/python smk37-midi-capture.py --label stock-v016 --firmware "SMK-37 Pro_016"
```

Her seferinde bir kontrolü söyler ("K1 knob'unu yavaşça sağa, sonra sola çevir"): Enter'a bas, oynat, Enter'a bas.
50 kontrol: 8 knob, 4 fader, 16 pad, iki tekerlek, tuşlar, 18 düğme, sustain pedalı. Yaklaşık on dakika.
Ctrl+C durdurur ve yapılanı saklar; aynı komut kaldığı yerden devam eder, `--only K3,P7` bazılarını yeniden yapar.

Klavyeye hiçbir şey gönderilmez. Önce DAW'ı kapat (MIDI portunu tutuyor olabilir).

Sonuç `maps/ETİKET.json` ve `maps/ETİKET.md`:

```
| K1 | CC 21 ch1 (0–127) |
| P1 | note 36 ch10 vel 12–127; off 36 ch10 |
```

(biçimin bir örneği, ölçüm değil)

Atamaları M-VAVE'in MIDI Suite'iyle değiştirdiysen ya da başka bir modda ölçüyorsan (PATCH / PARA / FX, Latch açık ya
da kapalı), ona kendi `--label`'ını ver. Haritanla bir pull request çok makbule geçer: modeli, firmware'i ve modu yaz.

## Kullananlar

- [fl-studio-smk37](https://github.com/anilalperoner/fl-studio-smk37): FL Studio kontrolcü script'i eşlemesini bu
  dosyalardan alır.

## Testler

`python3 tests/test_capture.py`: aracı sahte bir MIDI girişiyle (uydurma mesajlar), yarıda kesip devam ettirerek,
JSON'u ve tabloyu kontrol ederek çalıştırır.

## Lisans

Anıl Öner ([aniloner.com](https://aniloner.com)). Kod MPL-2.0 ([LICENSE](LICENSE)); haritalar CC0. Resmi değildir,
M-VAVE ile bağı yoktur.
