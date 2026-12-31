---
title: PosT-QC commands
summary: All commands of post_qc.py with options, outputs, times and how the checks work.
type: code-doc
topic: mobile-mapping, trajectory-qc, copre
status: active
source: post_qc.py
tags: [copre, PosT, au20, ap5, qc]
---

# post_qc.py

`.\venv\Scripts\python.exe tool\post_qc.py <command> --project <job folder> [options]`. Order of work and limits: `GUIDELINE.md`.

| Command | Purpose | Main options | Writes |
|---|---|---|---|
| `check` | is this computer and this job ready; shows the coordinate system, geoid and base station set in CoPre, to confirm | - | nothing |
| `health` | checks of the trajectory file, without a point cloud | `--out`, `--post`, `--airborne` | `health.json`, `timeline.png`, `seconds.csv` |
| `overlap` | passes over the same place compared with each other | `--max-sites 24`, `--compare <second PosT>`, `--runs 5`, `--above 3` (m) | `overlap.csv`, `overlap.json`, `clouds\` |
| `axes` | weak stretches in X, Y, Z with sections, and the road surface cut across and along the travel direction | `--window hh:mm:ss-hh:mm:ss`, `--refs 3`, `--range 90`, `--step 10`, `--runs 5`, `--above 3` | `axes.csv`, `sections\*.png` |
| `turns` | same walls before and after a turn: lever arm, mount | `--max-turns 12`, `--window hh:mm:ss-hh:mm:ss` | `turns.csv`, `turns.json` |
| `gcp` | control and check points | `--points <csv>`, `--radius 20` | `gcp.csv`, `gcp\marks*.png` |
| `suggest` | draft heading adjustment | `--table <file>` | `corrections-draft.csv` |
| `apply` | adjusted copy of a PosT | `--corrections <csv>`, `--smooth-steps`, `--new <file>` | the new file |
| `report` | CoPre PosT against adjusted PosT | `--old`, `--new`, `--results <folders>` | `correction-report.html`, `changes.csv`, `changes.png` |
| `calibrate` | scanner angles from a CoPre LAS | `--las` | `tool\calib\<EP name>.json` |
| `install` / `restore` | put the adjusted PosT in place / undo | `--new`, `--yes` | `GPS\Post` (only with `--yes`) |

`overlap`, `axes`, `turns` and `gcp` also take `--geoid <name, .GGF, .crd or none>` (default: as set in CoPre; asks if that is not clear; in `turns` only needed with `--las`), `--calib <file>` and `--las <files>` (points from CoPre LAS instead of `.ltp`).

## How the tests work

- **Heading against travel:** a car does not slide sideways, so heading minus direction of travel stays constant. Turning rate and roll are fitted out. Works above 3 m/s.
- **Height steps:** CoPre resets the INS once a second. `--smooth-steps` removes the step inside the second with step x tau^2.
- **Overlap and axes:** point-to-plane fit (three shifts and one turn about the car) with faces that both passes see from the same side; ground height from 0.5 m cells. An axis gets a number only with 150 or more faces and an uncertainty under 3 cm.
- **Repeat and movement (overlap; axes for X and Y apart):** five runs with other surface pieces give a middle value and a spread. Then the test runs again with only the surfaces above cars and people. If the two answers differ, the high surfaces are used.
- **Turns:** walls seen before and after a turn within 24 s. One shift fixed to the car (forward, right) is fitted to all pairs of seconds with 25 deg or more between them; its uncertainty comes from 60 repeats with other seconds.
- **SLAM:** the PosT is compared with the GNSS/INS file (`.dts`). Equal means SLAM had no effect.
- **Points:** `LTLaser.dll` of the installed CoPre reads the `.ltp` files. It is not part of this package.

## Scope

CHCNAV AU20 + AP5, CoPre 2. For anything else see `GUIDELINE.md` 9.1. `calibrate` works on jobs with one scanner.
