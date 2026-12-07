# cncMarc — Vevor CNC on MKS DLC32 MAX + FluidNC

Status as of 2026-12-06: **all 4 axes move in the right direction, X/Y/Z home to limit switches (`$H`), hard and
soft limits are on, and the spindle is calibrated in real RPM.** The board starts in Alarm until homed. Still to do:
probe Z test, and the SD card (it times out).

## Hardware

| Item | Value |
|---|---|
| Machine | Vevor desktop CNC router (exact model unknown), usable travel 290 × 392 mm, Z 52 mm (measured with a safety margin already taken off; = soft limits) |
| Controller | MKS DLC32 MAX **v1.2** (ESP32-S3, no PSRAM) |
| USB | CH340 serial chip → **COM4**, 115200 baud |
| Stepper drivers | A4988 on all axes (since 2026-11-24), standalone step/dir, **1/8 microstepping** (DIP M0+M1 ON, M2 OFF). Current: I = Vref / 0.8 |
| Lead screws | T8, **2 mm lead** (measured: 1 turn = 2 mm) on X, Y and Z |
| Spindle | DC spindle driven by PWM |
| 4th axis | Rotary / lathe-style chuck on the **A** driver socket (A4988 fitted), belt drive **4:1** (calibrated) |
| Limit/homing switches | 3-wire switches with LED on X (IO39), Y (IO40), Z (on the **A-** header, IO48); hard limits on, homing with `$H` (Z first, then X+Y; 0 = at the switch, work area is negative) |

## Firmware

- FluidNC **v4.1.1**, `esp32s3-wifi` build (was already flashed via the FluidNC Web Installer)
- WiFi station mode on SSID `7380Network24`, IP **192.168.69.73**, hostname `GuillemeCnc` (http://GuillemeCnc.local)
- Web UI: http://192.168.69.73 — Telnet on port 23
- Config file on the board: `/littlefs/config.yaml` (this repo's [config.yaml](config.yaml) is the master copy)

## Pin map (DLC32 MAX)

There is **no official FluidNC config or schematic** for the DLC32 MAX. Pins come from the grblHAL board map
`mks_dlc32_max_1_0_map.h` by luc-github (written for v1.0; works on this v1.2 so far).

| Function | GPIO | Used in config |
|---|---|---|
| X step / dir | 16 / 15 | yes |
| Y step / dir | 7 / 6 | yes |
| Z step / dir | 5 / 4 | yes |
| A (4th) step / dir | 20 / 19 | yes (rotary) — needs `$USBCDC/Enable=Off`, see below |
| A- header (IO48) → **Z limit switch** (the Z- header lost its 5V on 2026-12-06) | 48 | yes |
| Stepper enable (shared, high = disabled) | 8 | yes |
| X / Y limit | 39 / 40 | yes (`:low:pu`, switch reads active when open otherwise) |
| Z limit (Z- header) | 41 | no: its 5V pin is dead, the Z switch is on A- instead |
| Laser TTL header (PWM) | 2 | no (spindle module is on the enable pin instead) |
| Spindle enable pin → **spindle PWM** (external DC-MOTO module) | 35 | yes |
| Air pump header → flood coolant | 1 | yes |
| Beeper | 42 | no |
| Probe | 37 | yes (`:low:pu`) |
| Door | 38 | no |
| Cycle start / flame | 36 | no |
| UART1 RX / TX | 18 / 17 | no |
| SD card (wired SDIO) CLK/CMD/D0/D1/D2/D3/detect | 13/14/12/11/47/21/10 | yes, in SPI mode: SCK 13, MOSI 14, MISO 12, CS 21 (no detect) |

## Current settings (config.yaml)

| Setting | X | Y | Z |
|---|---|---|---|
| steps_per_mm | 800 | 800 | 800 |
| max rate (mm/min) | 1000 | 1000 | 500 |
| acceleration (mm/s²) | 100 | 100 | 50 |
| max travel (mm) | 290 | 392 | 52 |

- A (rotary): units are **degrees** — **17.778 steps/°** (200 × 8 × 4 ÷ 360, checked with a 10-turn test),
  milling limits 10800 °/min (30 rpm chuck), 400 °/s², +A = clockwise (`gpio.19:low`)
- **A lathe mode** (continuous spin, limits raised on the live board only, back to milling on stop or reboot):
  `python scripts/lathe.py start` (full speed, 350 rpm on 24 V — 400 rpm stalled),
  `python scripts/lathe.py start 60` (60 rpm), add `ccw` to reverse, `python scripts/lathe.py stop` to stop.
  Works over WiFi telnet, so it does not need COM4. Reset / E-stop on the board stops it instantly.
- **Preset speed buttons:** web UI macros `lathe 50` … `lathe 350` ([macros/lathe_050.nc](macros/lathe_050.nc) … `lathe_350.nc`, button list
  in [macros/macrocfg.json](macros/macrocfg.json)) spin A at that chuck rpm (tested: `lathe 50` = 300°/s). To change speed:
  stop first (stop link below or the jog-rose stop square), then press another preset. No button can change speed while A
  spins: the board refuses macros while moving, and feed override does not affect jogs (tested 2026-11-23).
- **Lathe mode from the web UI:** [macros/lathe_start.nc](macros/lathe_start.nc) and [macros/lathe_stop.nc](macros/lathe_stop.nc)
  are uploaded to the board's flash; web UI macros `lathe_start` / `lathe_stop` point to them (target ESP).
  The web UI reads a macro file and sends each line over its websocket, so realtime characters work:
  `lathe_stop` starts with `!` (feed hold = jog cancel, smooth stop) and then restores milling limits.
  `lathe_start` raises the limits, starts a 1,000,000° jog (~8 min at 350 rpm, then it stops by itself; a 3,000,000° jog
  crept at ~2°/s and ignored stop — float precision loss on huge moves), and restores milling limits right away (a running jog
  keeps its speed), so A is never left at lathe limits. Do NOT run these with `$LocalFS/Run` — the
  board's file runner treats `!` as G-code and errors. Re-upload the files if the board's flash is erased.
  **To stop the spin from the web UI, click the stop square in the center of the jog rose** (it appears
  while jogging and sends jog-cancel). The `lathe_stop` macro button can NOT work while A is spinning:
  the web UI downloads the macro file on click, and FluidNC refuses all file downloads while moving
  ("Cannot load WebUI while GCode Program is Running"); the failure is silent. Normal web commands are refused too
  ("Try again when not moving"). **Stop link that always works:** http://192.168.69.73/feedhold_reload (feed hold =
  smooth stop, then reloads the web UI; tested 2026-11-23). Save it as a browser bookmark or phone home-screen shortcut.
- **A axis requires the board setting `$USBCDC/Enable=Off`** (send once, then `$Bye`). GPIO 19/20 are the
  ESP32-S3's native USB pins; with native USB on, the A motor never moves. Redo after reflashing FluidNC.
  Details in the comments of [config.yaml](config.yaml) and FluidNC issue #1782.
- steps/mm = 200 steps/rev × 8 microsteps ÷ 2 mm lead = **800**
- Z: a 20 mm jog moved only ~10 mm at **both** 800 and 1600 → not a steps/mm issue (board kept resetting); back to 800 pending a clean test
- Limit switches X/Y/Z at the positive end (X right, Y back, Z top), hard limits on, homing `$H` works (Z cycle 1, X+Y cycle 2, 1 mm pull-off, MPos 0 at the switch). Soft limits on (X −290…0, Y −392…0, Z −52…0, measured with margin included; a jog past them is clipped at the limit), `must_home: true` (board starts in Alarm until `$H`)
- Spindle: external DC-MOTO driver module, PWM **1 kHz on GPIO 35** (the enable pin, where the module is wired), S = real RPM (calibrated 2026-12-06 with a tachometer, no load: about 2000 rpm minimum, 10800 rpm maximum, reached at 75 % PWM; `S10800` = 100 % PWM), 2 s spin-up / spin-down. Spindle supply is ~48 V (separate from the 24 V stepper PSU). With PWM on GPIO 2 it ignored S and only went full on/off.
- Stepping engine `TIMED`, 4 µs pulse

## Next steps (to do)

1. **Jog test each axis** (close the web UI first if using serial):
   `$J=G91 G21 X10 F300` → must move exactly 10 mm. Repeat for Y and Z.
   - Wrong distance: `new steps_per_mm = 800 × 10 ÷ measured_mm`
   - Wrong direction: add `:low` to that axis' `direction_pin`, e.g. `direction_pin: gpio.15:low`
   - A axis: `$J=G91 A90 F720` → must turn exactly 90°.
     Then `$J=G91 A360 F720` for a full turn. Wrong angle: `new steps_per_mm = current × commanded ÷ measured_degrees`
2. Spindle works and is calibrated in real RPM with a tachometer (PWM on GPIO 35, 1 kHz, 2000–10800 rpm).
3. **Probe Z test — do this once the Z axis is set up** (Z steps/mm still unverified, see above).
   The probe itself works (2026-11-23): touch plate on the Probe header, plate → IO37 (S), clip → GND, never 5V;
   status shows `Pn:P` on touch. Web UI button `probe Z` = [macros/probe_z.nc](macros/probe_z.nc): probes down
   (max 30 mm, F100, then F25), sets Z0 = stock top using the **19.1 mm** plate, lifts 5 mm.
   Test: spindle off, plate on stock under the bit, bit 10–20 mm above, clip on bit, hand on Reset, press `probe Z`.
   Then measure the bit-to-plate gap: **must be 5 mm** (≈2.5 mm → Z moves half distance, fix steps_per_mm).
4. If the motors run smoothly, max rates can be raised gradually (stall/skip → lower them).
5. Limit switches are wired and tested (X IO39, Y IO40, Z on A- IO48). Hard limits and homing work (2026-12-06). Soft limits and `must_home: true` on since 2026-12-06. Lathe macros need `$H` (or `$X`) first after power-up. Over HTTP `/command`, `$H` runs but prints no reply; use telnet (port 23) to see `[MSG:Homed:...]`.

## How to change the config

**Option A — web UI:** open http://192.168.69.73, edit `config.yaml` in the file manager, then send `$Bye` to restart.

**Option B — from this folder (PowerShell):**
```powershell
pip install pyserial
.\scripts\upload_config.ps1
```
This uploads `config.yaml` over WiFi, **copies it to the SD card backup** (`/cncMarc_backup/board_flash/`), and restarts the board over COM4, printing the boot log.

> **Rule:** every config (or macro) upload to the board must also be copied to the SD card backup. See [CLAUDE.md](CLAUDE.md) for the mapping. The card holds a full recovery kit: `/cncMarc_backup/README_RESTORE.txt`. G-code jobs go in `/jobs/` on the card.
Look for `[MSG:ERR:` lines — none means the config loaded.

**Serial console:** `python scripts/serial_console.py "?" "$$"` (opening the port resets the board).

> Only one program can hold COM4 at a time — close the FluidNC Web Installer / LightBurn / other senders first.

## Useful FluidNC commands

| Command | What it does |
|---|---|
| `?` | Status report |
| `$$` | Grbl-style settings |
| `$SS` | Show the startup log again |
| `$Bye` | Restart |
| `$CD` | Dump the running config |
| `$X` | Clear alarm |
| `$J=G91 G21 X10 F300` | Jog X +10 mm |

## Sources

- grblHAL DLC32 MAX pin map: https://github.com/grblHAL/ESP32/blob/master/main/boards/mks_dlc32_max_1_0_map.h
- Makerbase issue on DLC32 MAX docs/FluidNC: https://github.com/makerbase-mks/MKS-DLC32/issues/559
- Makerbase issue on DLC32 MAX + ESP32-S3: https://github.com/makerbase-mks/MKS-DLC32/issues/553
- FluidNC: https://github.com/bdring/FluidNC — wiki: http://wiki.fluidnc.com
