---
title: Guideline - check, adjust and replace a CoPre trajectory (PosT), AU20 + AP5
summary: Complete procedure for a person or an AI agent - rights and risks, folder structure, every check by dimension (X, Y, Z, roll, pitch, heading, time), strengths and limits, adjustment, replacing the PosT, making the point cloud, undo.
type: guide
topic: mobile-mapping, trajectory-qc, copre
status: active
source: PosT-QC tool
tags: [copre, PosT, trajectory, qc, gnss, ins, gcp, guideline]
---

# Check, adjust and replace a CoPre trajectory (PosT): AU20 + AP5

**Made for:** CHCNAV AU20 with vehicle module AP5, processed in CoPre 2. Limits, times and file sizes in this text are for that system. For other devices read section 9.1 first.

**Goal:** start with a new CoPre project, run POS, check the PosT that CoPre made, adjust it where needed, compare both files, and only then make the full point cloud.

```
new project -> POS in CoPre -> health -> overlap + axes + turns (+ gcp) -> adjustment -> same tests again
            -> report: CoPre PosT against adjusted PosT -> owner decides -> install -> several short strips -> full cloud
```

The package holds no PosT. Every file comes from your own CoPre run.

The flowchart shows the usual CoPre steps (blue) and where the check goes in (orange). It is also in `WORKFLOW.pdf`, one page to print.

![Usual CoPre steps with the PosT check inserted before the point cloud](WORKFLOW.png)

**Words used here**

| Word | Meaning |
|---|---|
| PosT | Trajectory file from CoPre: position, roll, pitch and heading, 200 times a second |
| CoPre PosT | The PosT as CoPre made it, not changed by this tool |
| Adjusted PosT | A copy of the CoPre PosT with position, height or angles adjusted by this tool. "Adjusted" does not mean "proven right": test it. Some file names and options still say `adjustments` |
| Pass | One drive along a place |
| Weak stretch | Minutes in which GNSS was lost or poor, so the position rests on the INS |
| Weak pass | The pass that lies in a weak stretch |
| Comparison pass | Another pass over the same place, with good GNSS. The weak pass is compared with it. It is not proof: only control points show which pass is right |
| PASS, CHECK, FAIL | Size of the **difference** in a test: small, look at it, too large. PASS does not prove absolute accuracy |
| INS | Position from the inertial sensor alone. It drifts with time |
| GCP / CP | Surveyed control point / check point (a CP is never used for an adjustment) |
| Test cloud | A few seconds of points that the tool makes from the raw data with the PosT under test, only for testing |

---

## 1. Read first: rights and risks

**Experimental.** This tool and workflow have not been tested in a wide range of situations and can introduce errors into your data. Ask a qualified specialist, and check the data before and after use.

**Independent tool, not an official CHCNAV product.** It is not made, approved or supported by the manufacturer. A wrong adjustment can make data worse: check the job before use, and check the result before you deliver it. Use at your own risk. You may use it free of charge in your projects, paid work included, but you may not sell the package, alone or inside other software. Full terms: `LICENSE.txt`.

### 1.1 What each command may do

| Command | Reads | Writes | Risk to the job |
|---|---|---|---|
| `check` | job, CoPre folder | nothing | none |
| `health`, `overlap`, `axes`, `turns`, `gcp`, `report` | job, CoPre library and geoid | only in the folder given by `--out` | none, if `--out` is outside the job folder |
| `calibrate` | job, one LAS | one small file in `tool\calib` | none |
| `suggest` | results of `health` | a draft table in `--out` (or `--table`); refuses to overwrite | none |
| `apply` | one PosT | a **new** PosT given by `--new`; refuses to overwrite | none |
| `install` **without** `--yes` | job | nothing, only shows the plan | none |
| **`install --yes`** | job | **moves** the old PosT files to `GPS\Post\original_CoPre`, **writes** the new PosT under the old name | **changes the job folder**; undo with `restore` |
| **`restore --yes`** | job | moves the files back | **changes the job folder** |
| `setup.bat` | - | a Python environment in the package folder; **downloads** 4 packages from pypi.org | needs internet, once |

The tool never deletes a file, never changes the raw data (`SCAN`, `IMG`, `GPS\Rover`, `GPS\Base`), never edits the `.prj`, needs no administrator rights and sends no data anywhere.

### 1.2 What CoPre itself does

CoPre is not controlled by this tool. When you open and run a job, CoPre writes the `.prj` and makes new files in `GPS\Post` and in its result folder. **If POS is run again in CoPre, it makes a new PosT and selects it. The adjustment is then no longer used.**

### 1.3 Risks to accept before starting

| Risk | What protects you |
|---|---|
| A wrong adjustment makes the cloud worse | Sections 5 to 8: prove it on data that was not used for the adjustment |
| Passes agree with each other but all are wrong | Only GCP/CP show this (5.5) |
| Program or power stops during `install` | The copy is verified by SHA-256 before anything is moved; a failed move is put back. A power cut in the middle is not covered: keep a backup |
| Disk full | The full cloud is large (8.3); test short strips first (8.3) |
| Another scanner or CoPre version | Section 9 |

**Before `install --yes`:** make a backup of `GPS\Post` and the `.prj` on another disk, close CoPre, and get a yes from the person who owns the data.

### 1.4 If an AI agent runs this

Give it read access to the job folder and write access to the work folder only. `install --yes`, `restore --yes`, and any download need a yes from a person, each time. Rules for the agent are in `AGENT-INSTRUCTIONS.md`; they do not depend on the AI model.

---

## 2. Folder structure

### 2.1 A CoPre job before the adjustment

```
@@<date-time>\                      job folder, named by CoPre
|- @@<date-time>.prj                CoPre project; names the PosT it uses
|- GPS\
|  |- Base\                         base station raw data          (do not touch)
|  |- Rover\                        vehicle GNSS and IMU raw data   (do not touch)
|  |- Ctrl\  Rtk\  Sync\            control, RTK/SLAM, time sync     (do not touch)
|  '- Post\
|     |- <date_time>.PosT           TRAJECTORY used for the cloud
|     |- <date_time>.ts             small companion file
|     |- <date_time>_PosReport.pdf  CoPre report
|     |- <date_time>_chk.las        CoPre check cloud
|     |- *.shp .shx .dbf .prj  CHCNavPos.PAQ  IPS_RTK_TCI_HC.*
|     '- R_RTK\  R_RTK_TCI\         results of the POS engine       (read by "health")
|- IMG\Camera1..n\                  pictures                         (do not touch)
|- SCAN\<scanner>\                  *.ltp raw points, *.EP, *.SP     (do not touch)
'- TRACE\
```

### 2.2 After `install --yes`

```
GPS\Post\
|- <date_time>.PosT                 ADJUSTED trajectory, SAME NAME as before
|- <date_time>.ts
|- *.shp ...  R_RTK_TCI\ ...        unchanged
'- original_CoPre\                  NEW folder: the originals, moved, not changed
   |- <date_time>.PosT  .ts  _PosReport.pdf  _chk.las    (all PosT sets that were in Post)
   |- install-log.json              date, sizes, SHA-256 of old and new files
   '- README.txt                    what was done, how to go back
```

The name and the modified time stay the same, so the CoPre project finds the adjusted file without any change to the `.prj`.

### 2.3 This package

```
START-HERE.md             one page overview
GUIDELINE.md / .pdf       this document
AGENT-INSTRUCTIONS.md     rules and order of work for an AI agent
setup.bat                 prepares Python (once)
tool\                     post_qc.py, posqc\, README.md, requirements.txt
MANIFEST-SHA256.csv       size and SHA-256 of every file
```

---

## 3. Preparation

1. Needed: Windows 10/11 64-bit, Python 3.10 or later, CoPre 2 (its library reads the raw points, its settings and geoid files give the heights), 16 GB memory or more, about 5 GB free for work files.
2. Unpack the package to a folder outside the job, on any drive. Run `setup.bat` once.
3. Open PowerShell in the package folder, fill in your own names and run the lines below.

Everything in `< >` is a place to fill in. Put in the names of your own data, without the signs `< >`:

| Fill in | Meaning |
|---|---|
| `<job folder>` | full path of your CoPre project folder. CoPre names it `@@` and the date and time of the job |
| `<work folder>` | full path of a new folder of your own for results. Any drive with enough free space (C:, D: or another), but **not inside the job folder** |
| `<date_time>.PosT` | the PosT that CoPre made; its name is the date and time of the POS run |
| `<hh:mm:ss-hh:mm:ss>` | start and end of a stretch in your own data, UTC |

```powershell
$py  = ".\venv\Scripts\python.exe"
$job = "<job folder>"
$work = "<work folder>"
$out = "$work\before"; $after = "$work\after"
& $py tool\post_qc.py check --project $job
```

`READY` means that the computer and the files are complete. It does not mean that the settings are right.

### 3.1 Settle these questions first

Every user has other settings. Answer the questions for **this job**, then compare with the lines `[ASK]` that `check` prints: they show what is set in CoPre. If one differs, correct it in CoPre and run POS again before you test anything.

| Question | Why it matters |
|---|---|
| Which coordinate system: datum and epoch or realization, projection, zone? | the base station, the control points and the delivery must use the same one |
| Which heights are delivered: ellipsoid heights, or heights above a geoid? Which geoid? | the wrong geoid moves every height |
| Where do the base station coordinates come from: known mark, network (which one), static processing, PPP, or one autonomous position? | an autonomous position can be wrong by metres, and the whole job moves with it |
| Is the base height an ellipsoid height or a height above the geoid? | mixing them moves the job by the geoid height, often tens of metres |
| Which antenna, which height, measured to which point (mark, bumper, phase centre)? | goes one to one into all heights |
| Control points: same system, same geoid, same base or network? | if not, `gcp` shows a step that is not in the PosT |

The tool works in WGS 84 / UTM, in the zone of the PosT. With another system in CoPre, convert the control points to that UTM zone before `gcp`. `--las` and `calibrate` need a LAS in it.

### 3.2 Nothing from another computer

The program folder of CoPre comes from Windows, the geoid from the CoPre settings, the UTM zone and the times from the PosT, the scanner angles from the `.EP` file of the job. If CoPre is not found: `$env:COPRE_DIR = "<CoPre folder>\Release"`. If its geoid files are in another folder: `$env:GEOID_DIR = "<geoid folder>"`.

---

## 4. The steps

| Step | Command or person | Time on a 4 h job | Go on when |
|---|---|---|---|
| 0 | Field: start-up and repeat passes (4.1) | - | - |
| 1 | New CoPre project: import, enter base coordinates and antenna height, run POS (4.2). **Do not start the full Data Solve** | - | base coordinates and antenna height confirmed |
| 2 | `health` | 10-40 s | the list of minutes to look at is ready |
| 3 | `overlap` | about 4 min for 24 places | no FAIL |
| 4 | `axes` on weak stretches | about 4 min per 5 min of loss | X, Y and Z each measured or marked unknown |
| 4a | `turns` | about 2 min for 12 turns | no FAIL |
| 5 | `gcp` if points exist | seconds per point | within the job specification |
| 6 | Adjustment (6): `suggest`, `apply`, or a new solution | 1-2 min | repeat 2 to 5 with the new file |
| 7 | `report`: CoPre PosT against adjusted file | 1-2 min | read by the owner |
| 8 | `install`, then three or more short strips in CoPre, then the full cloud | - | every strip agrees with the test |

The flowchart counts the CoPre work apart, so its numbers differ: step 1 here is 1-3 there, 2 to 5 are 5, 6 is 6-7, 7 is 8, 8 is 9-11. If everything passes in steps 2 to 5, keep the CoPre PosT and go to the short strips in step 8.

```powershell
& $py tool\post_qc.py health  --project $job --out $out
& $py tool\post_qc.py overlap --project $job --out $out --max-sites 24
& $py tool\post_qc.py axes    --project $job --out $out                                 # weak minutes found by health
& $py tool\post_qc.py axes    --project $job --out $out --window "<hh:mm:ss-hh:mm:ss>"   # or your own minutes, UTC
& $py tool\post_qc.py turns   --project $job --out $out
& $py tool\post_qc.py gcp     --project $job --out $out --points $work\points.csv
```

All times are **UTC**. CoPre shows local time (UTC plus your time zone). `--post <file>` tests a PosT other than the one the project names.

**Geoid:** the package has no geoid of its own choice. It reads the one set in your CoPre (the coordinate setting of the job, and the CoPre default) and prints its name. If none is set, or the two differ, `gcp`, `calibrate` and every command with `--las` ask you; an AI agent must ask you too. To name it yourself: `--geoid <name>` (a `.GGF` file of the CoPre geoid folder, or a full path), `--geoid <file.crd>` (a coordinate setting saved by CoPre), or `--geoid none` for ellipsoid heights. Use the geoid of the control points. Comparing passes from the raw data does not depend on it.

### 4.1 In the field (prevents most errors)

1. Stand still 1-3 min in open sky until GNSS is fixed.
2. Drive with turns to both sides, at least one full circle each way.
3. Start scanning and drive off **soon** after the turns. Heading can slide by some tenths of a degree while the car is parked for minutes after good turns.
4. After a long stop or a power break, repeat step 2. After a loss of GNSS, stop 3-5 min in open sky first, then repeat step 2 (4.3).
5. Drive some places twice, early and late in the job, in both directions. Make at least two turns **beside buildings or walls** while scanning (5.6). Where GNSS is blocked, pass twice from a good area or place GCP and CP (4.3).
6. At the end: stop the scanner, a few turns, then stand still 1-3 min in open sky. Switch the system off **while still parked**: the stop must be the last thing in the file.

### 4.2 POS in CoPre (step 1)

1. Make a **new project** and import the job as usual. Work on a copy of the raw data if there is one.
2. Enter the base coordinates and the antenna height, and have a second person confirm them. No test in this guideline can see a mistake here, except GCP.
3. Run POS. Wait until CoPre has written `<date_time>.PosT` in `GPS\Post`.
4. If CoPre offers "Modify POS", choose Cancel for now. First test the file as it is.
5. Save the project and **close CoPre**. The `.prj` now names the new PosT, and the tool finds it by that name.
6. Write down the settings used (base, antenna height, satellites, SLAM on or off). Two runs with different settings are two different trajectories; test each into its own `--out` folder.

7. Look at the distance between the road and the base station. More than **10 km**: do 4.2.1 before you go on.

#### 4.2.1 Road more than 10 km from the base station

The error of a GNSS solution grows with the distance to the base, first in height. CoPre can still show "fixed" and a perfect forward/reverse plot. `health` shows these minutes under `distance to base station`.

**Main rule: the main base stays the only reference.** A second base helps with the far part, but its coordinates are **calculated from the main base**. It needs no known mark.

| Choice | What to ask for | Coordinates |
|---|---|---|
| A. Real second base near the far end (best) | raw data (RINEX, 1 s) for the whole drive, 15 min more before and after, antenna type and height | static baseline main base -> second base |
| B. Station of a CORS network near the far end | the same, from the network operator | the same: calculate it from the main base, do not type the network's value |
| C. Virtual base (VRS RINEX) | a point in the middle of the far part, all satellite systems, 1 s, drive time | the same. The value in the file belongs to the network's own system |

1. Before the drive: put the main base near the **middle** of the road, if possible. Plan bases so that no part is more than 10 km from one.
2. Calculate the baseline from the main base to the second base in a static GNSS program, with the main base fixed. Fixed solution required. For VRS: use at least the whole drive time.
3. Compare the result with the value in the CORS or VRS file. A difference is normal: it is the step between the two systems. Write it down, and use **your calculated value**.
4. Run POS with both bases if your CoPre version accepts it. If not, run POS twice, once for each base, and keep both PosT files.
5. Compare the two PosT files where both bases are near enough (5-10 km from both). They must agree within 2 cm plan and 3 cm height. If not, the second base coordinates are wrong: stop.
6. Test the far part of both with `overlap` and with CP. Take the file that fits the CP. **Two passes that agree prove nothing here**: both carry the same error.

- **CP in the far part:** one every 3-5 km at least. Do not measure them with RTK from the same far base, or they carry the same error. Use the second base, or a static session.
- A VRS is calculated, not observed. It is good only near its point (about 5 km), and only as good as the network there. If a real receiver can stand there, use that.
- This tool does not join two PosT files. The numbers here (10 km, 5 km, 3-5 km, 2 and 3 cm) are our working rules, not CoPre limits. Do a short part first and check it before you process the whole road.

### 4.3 GNSS loss, control points and check points

**Plan before the drive.** Mark the places where GNSS will be blocked (tunnels, buildings, bridges, trees) and decide for each one: second pass, points, or not delivered.

**During a loss**

1. Keep it short: aim for **60 s or 1 km, whichever comes first**. The INS drifts with time, so a longer loss can be wrong by decimetres or metres although the CoPre report looks complete.
2. Drive through without a long stop. A loss that contains minutes of parking also collects heading drift.
3. After it, stop **3-5 min** in open sky, then make a few turns, before you scan the next part.
4. If the loss was longer than 60 s, write down the time and place, and measure points there or drive it again.

**After POS:** `health` lists the stretches under `position weak while scanning` (start and end, UTC). It does not grade their length. Work out each length yourself:

| Length of the weak stretch | What is needed before delivery |
|---|---|
| up to 60 s | `axes` PASS in X, Y and Z, or points |
| over 60 s | GCP **and** CP inside the stretch, or a comparison pass that `axes` can measure in X, Y and Z |
| over 60 s, nothing measured | deliver only marked as not verified, or survey it again |

**Two kinds of points. Never mix them**

| | GCP (control) | CP (check) |
|---|---|---|
| Use | to calculate an adjustment | only to test the final result |
| May it change the PosT? | yes | **never** |
| Who picks it | processor | chosen and written down **before** processing |
| If the CP is bad | - | find the cause. If you use this CP to adjust, it becomes a GCP and you need a new CP |

**Where to put them** (largest distance along the road, on both sides of it)

| Points | Hard surface, high accuracy | Earthwork, low accuracy |
|---|---|---|
| Control targets, normal GNSS | 450 m | 900 m |
| Control targets where GNSS is poor | **150 m** | **150 m** |
| Height points between the targets | 150 m | 450 m |
| Check points | 150 m | 450 m |
| Accuracy of the points themselves | 9 mm plan, 6 mm height | 30 mm |

Our own minimum for one loss over 60 s: a GCP near its start, its middle and its end, and at least one CP between them. Put a control target at the start and end of every recording.

- **Mark for plan:** painted cross or reflective target, on a flat hard surface close to the driving line. **For height only:** any flat hard spot.
- Measure all points in the same coordinate and height system as the job, with a method that does not depend on the mobile mapping data. RTK does not work where GNSS is blocked: use a total station and levelling from points in the open.
- Survey the CP separately from the GCP (own set-up, same base points). A mistake in one shared set-up would hide in both.
- Use **at least two** ways of checking, for example CP and overlapping passes. Passes that fit each other can both be wrong by the same amount.

The 60 s, the 3-5 min and the distances follow a public road survey specification (Caltrans Surveys Manual, chapter 15, June 2018, feet rounded to metres). Your contract comes first where it asks for something else.

---

## 5. What to check, dimension by dimension

A trajectory has seven dimensions, and the mounting on the car is one more. **Each has its own test. A good result in one says nothing about the others.**

| Dimension | What an error looks like in the cloud | How to test | Best object | Blind spot |
|---|---|---|---|---|
| **Position fixed to the car** (lever arm, mount) | everything lies ahead, behind or beside; doubled in opposite passes | `turns` | walls beside a turn | straight driving in one direction |
| **X (east)** | walls and poles doubled east-west | `axes`, `overlap`, GCP mark | wall or pole face looking **east or west** | walls that look north do not show it |
| **Y (north)** | doubled north-south | same | face looking **north or south** | walls that look east do not show it |
| **Z (height)** | two road surfaces, steps | `axes`, `overlap`, `gcp` | flat road or slab, seen by both passes | base height or antenna height error is the same in all passes |
| **Roll** | road tilts across the car; error grows sideways | road section **across** (5.3): the gap grows from left to right, `tilt_across_deg` | wide flat pavement | a road with one pass |
| **Pitch** | road ahead and behind too high or low; poles lean | road section **along** (5.3): the gap grows from behind to ahead, `tilt_along_deg`; same pole from far and near | flat road, vertical pole | short distance |
| **Heading** | objects shift sideways, **more with distance**: 0.1 deg = 3.5 cm at 20 m | `health` (heading against travel), `overlap` | objects far from the car | opposite passes with the same error look almost equal |
| **Time** | error grows with speed; saw-tooth at whole seconds | `health` (gaps, steps) | poles at high speed | parked car |

**X and Y are map axes.** Errors come along and across the direction of travel, so `axes.csv` also gives `along_track_cm` and `across_track_cm`. An along-track error is the hardest to see: a long wall beside the road looks perfect even if the car is metres off along it. Look for faces that stand **across** the road: poles, signs, house corners, kerb ends.

### 5.1 `health` - the trajectory alone

Output: `timeline.png` (look at it first), `health.json`, `seconds.csv`.

| Check | Limit | Meaning |
|---|---|---|
| File format | no gaps, no bad numbers | otherwise the file is damaged |
| Height steps, 95% | under 2 cm; normal is about 0.2 cm | over 2 cm: run POS again. 0.5-2 cm: `apply --smooth-steps` |
| Forward/reverse position | 5 cm plan, 8 cm height | larger: weak stretch, test it. Over 20 cm while scanning: INS only |
| Forward/reverse heading | 0.10 deg | same |
| Heading while parked | 0.10 deg | a parked car cannot turn; heading drifts |
| Heading against travel | CHECK 0.06, FAIL 0.12 deg | a car does not slide sideways; heading is wrong |
| Start-up | 60 s stop, 360 deg of turns | missing: expect a heading error at the start |
| Distance to base station | 10 km while scanning | farther: second base or CP (4.2.1). `gcp` or a second base must decide, not `overlap` |
| End of job | 360 deg of turns, then a stop of 60 s that lasts to the end of the file, GNSS fixed 90% of it | the reverse solution starts here. Missing: test the last minutes with `overlap` or GCP |

- **Strength:** fast, needs no points, works on every CoPre PosT, finds the minutes to look at.
- **Limit:** forward and reverse use the same data and **can agree and both be wrong**. A constant heading offset over the whole job is not visible. Slow changes up to about 0.08 deg can come from the test itself. Drones and boats: add `--airborne`.

### 5.2 `overlap` - passes against each other, whole job

Output: `overlap.csv`. Minutes that `health` marked are taken first.

| Grade | Plan | Height | Heading |
|---|---|---|---|
| PASS | up to 3 cm | up to 3 cm | up to 0.06 deg |
| CHECK | 3-5 cm | 3-5 cm | 0.06-0.10 deg |
| FAIL | over 5 cm | over 5 cm | over 0.10 deg |
| **NOT MEASURED** | - | - | **unknown. It does not count as PASS** |

Each place is measured 5 times with other surface pieces (`--runs`); the table holds the middle value.

| Column | Meaning | What to do |
|---|---|---|
| `plan_repeat_cm`, `heading_repeat_deg` | largest distance of one run from the middle value | a change smaller than this is not an improvement |
| `steady` = NO | a run is over 2 cm or 0.03 deg away; the grade is CHECK at best | look at the place, or use `axes` |
| `movement` = no | all surfaces and only those 3 m or more above ground (`--above`) give the same answer | nothing |
| `movement` = SUSPECTED | they differ by more than 1.5 cm or 0.03 deg and more than the repeat values. The number in the table is from the **high** surfaces; the grade is CHECK at best | look at the clouds for vehicles or people |
| `movement` = filtered | only the high surfaces could be measured | use the number |
| `movement` = not tested | too few high surfaces (open road, fields) | movement is **not** excluded; use poles or GCP |

Vehicles higher than the limit (trucks, buses, aircraft) are not removed: use `--above 5` where they are common. The height value has no movement test. With `--compare`, check that the places lie in the adjusted stretch: elsewhere both files give the same points and the tool prints `(same points)`: such a place proves nothing about the adjustment.

- **Strength:** uses only faces that both passes see from the same side, so the thickness of a wall does not count. Covers the whole job in minutes.
- **Limit:** needs a second pass within 25 m. An error common to both passes is invisible. It does not say which pass is wrong. Suspect the one in a weak stretch, or the one that also disagrees with a third pass or a GCP.

### 5.3 `axes` - weak stretches cut in X, Y and Z

For every 10 s of a weak stretch the tool looks for comparison passes within 90 m, measures X, Y and Z separately, and draws the sections.

Output: `axes.csv` and `sections\placeNN_<weak pass>_vs_<comparison pass>.png` (times in UTC).

| Grade per axis | Difference |
|---|---|
| PASS | up to 3 cm |
| CHECK | 3-5 cm |
| FAIL | over 5 cm |
| NOT MEASURED | no common face in this axis, or no comparison pass near |

X and Y are measured 5 times (`--runs`) and tested for movement (`--above`, 3 m) as in 5.2, but **each axis apart**:

- `X_repeat_cm`, `Y_repeat_cm`: largest distance of one run from the middle value. `steady_X` or `steady_Y` = False (over 2 cm): CHECK at best.
- `movement_X`, `movement_Y` = SUSPECTED: X, Y and heading are from the high surfaces, CHECK at best. An axis without enough high surfaces becomes NOT MEASURED, because the all-surface number cannot be trusted.
- `not tested`: movement is not excluded for this axis. Look at the picture for vehicles before you believe the number.
- Z has no repeat and no movement test.

How to read a picture:

1. **Plan** (slice 1-3 m above ground): do walls and poles lie on each other? The coloured lines show where the cuts are.
2. **X section:** a face looking east or west, cut 0.3 m thick. The distance between the colours, left to right, is the X error.
3. **Y section:** same for north or south.
4. **Road surface ACROSS the travel direction:** the road cut at a right angle to the driving line, 1 m thick, left and right as seen from the car of the weak pass. The same gap from edge to edge is a height error. A gap that grows to one side is a roll difference. Kerbs and road edges that are doubled sideways show a plan error across the road.
5. **Road surface ALONG the travel direction:** the same along the driving line; the mean road slope is taken out so that small gaps can be seen. A gap that grows from behind to ahead is a pitch difference. A step in the road that is doubled lengthwise shows an error along the track.
   **In both road sections the height is drawn larger: read the grid.** The purple and teal lines on the plan show where they are cut; the tool takes the place with the widest common road surface.
6. Check the number of faces and the uncertainty at the left. Fewer than 150 faces are not used for a number.
7. Compare the same weak time against **two or three** comparison passes. If the results disagree, the comparison passes differ among themselves; do not blame the weak pass.

Road columns in `axes.csv` (weak pass minus comparison pass, from all common road cells, not only from the cut):

| Column | Meaning |
|---|---|
| `road_left_cm`, `road_right_cm` | height difference on the left and right third of the common road |
| `road_back_cm`, `road_ahead_cm` | same behind and ahead |
| `tilt_across_deg` | + = the weak pass is higher on the right. Needs a common road at least 5 m wide |
| `tilt_along_deg` | + = the weak pass is higher ahead. Needs at least 10 m along the road |
| `road_width_m`, `road_length_m` | size of the common road surface |

- 0.05 deg is 0.9 cm over 10 m. Treat less than that as noise, and believe a tilt only if two comparison passes show the same.
- A tilt that shows only against passes driven the **other** way, and not against passes in the same direction, points to the scanner mounting (calibration), not to the PosT.
- The tilts have no grade. They tell you **where to look**; prove a roll or pitch adjustment with points or another pass.

- **Strength:** gives a separate answer for each axis at the place where it matters.
- **Limit:** passes far apart see little in common, so many places stay NOT MEASURED. A heading error leaks into X and Y when the common objects are far on one side; look at the heading column too. Errors over about 60 cm can lock on a wrong object. The search starts at five positions and rejects X and Y if two fit equally well, but look at the picture before you believe a number over 10 cm.

### 5.4 Where the car passed only once

No comparison is possible. What is left, from strong to weak:

1. GCP/CP in that stretch.
2. A second survey: total station, or a pass on another day with good GNSS.
3. A second, independent GNSS/INS solution. It must meet the first good fix after the gap without a jump.
4. Laser matching along the drive (SLAM). It shows drift, not absolute position.
5. Straight walls and kerbs must stay straight, poles vertical. This shows bends and tilt, not a shift.

If nothing is available, deliver the stretch **marked as not verified**, with the time and the area.

### 5.5 `gcp` - control and check points

`points.csv` needs the header `name,E,N,H`, in the same UTM zone and height system as the job. Check the line `geoid:` that the command prints.

- **Strength:** the only test of absolute accuracy.
- **Limit:** height is measured by the tool; plan must be read from the small pictures (`gcp\marks*.png`, red cross = control point). Points must lie on a flat, hard surface.
- Keep GCP and CP in **two files** and run them apart, each into its own folder, so that a CP cannot slip into the adjustment:

```powershell
& $py tool\post_qc.py gcp --project $job --out $work\gcp-before --points $work\gcp.csv                 # used for the adjustment
& $py tool\post_qc.py gcp --project $job --out $work\cp-before  --points $work\cp.csv                  # only tested
& $py tool\post_qc.py gcp --project $job --post $new --out $work\cp-after --points $work\cp.csv        # result to report
```

- Report the **CP** result of the final file: number of points, mean, largest difference and RMSE. The GCP result only shows that the adjustment was applied.
- A point is tested at every pass within 20 m (`--radius`). Look at each pass, not only at the mean: one close pass can hide another that is off.

| Pattern | Cause | Action |
|---|---|---|
| Same offset everywhere | base coordinates, antenna height, geoid | fix the setting in CoPre and run POS again. Do not edit the PosT |
| Offset only in some minutes | weak stretch | section 6 |
| Changes with distance from the car | heading, roll or scanner calibration | section 6 or `calibrate` |

### 5.6 `turns` - position error fixed to the car

Finds a wrong antenna lever arm or a wrong mounting position. Such an error moves with the car: in a turn it points another way, so the same wall seems to move. The forward/reverse plot of CoPre cannot show it, because both directions use the same lever arm.

```powershell
& $py tool\post_qc.py turns --project $job --out $out
```

The tool takes up to 12 turns (`--max-turns`) of 50 deg or more while scanning and measures the same walls before and after each turn, less than 24 s apart. `--window "<hh:mm:ss-hh:mm:ss>"` sets the turn by hand (UTC). If most turns are NOT MEASURED, run it again with `--max-turns 40`.

Output: one verdict, and `turns.csv` with one line for each turn.

| Grade | Size of the error |
|---|---|
| PASS | up to 3 cm |
| CHECK | 3-5 cm, only one turn measured, or single turns do not fit: look at the trajectory there |
| FAIL | over 5 cm, middle value of two or more turns |
| **NOT MEASURED** | no walls near the turns. **It does not count as PASS** |

| Column | Meaning |
|---|---|
| `forward_cm`, `right_cm` | points lie this far ahead of (+) or behind (-), right (+) or left (-) of the true place, seen from the car |
| `unsure_cm` | uncertainty; over 2 cm the turn is not used |
| `left_cm` | what stays after the error is taken out; over 1.5 cm the turn is not used |
| `heading_only_deg`, `heading_only_left_cm` | the other explanation: a heading error alone. If this leaves as little as `left_cm`, look at the heading first |

| Result | Action |
|---|---|
| FAIL, all turns alike | check the lever arm in the POS settings and how the antenna and the unit are fitted on this car. Fix it in CoPre and run POS again. **Do not adjust it in the PosT** |
| FAIL, turns not alike | the trajectory is bad in those turns: `health` and `overlap` first |
| NOT MEASURED | use GCP marks seen from both directions, or `overlap` at a place driven in **opposite** directions: the error shows there twice |

- **Strength:** needs no second pass and no points.
- **Limit:** needs buildings, walls or fences near a turn. It does not see height, base or datum errors, and not the cause: antenna or mount.

### 5.7 Which test proves what

| Test | Relative (passes fit each other) | Absolute (right place) | Works with one pass | Needs a point cloud |
|---|---|---|---|---|
| health | hint | no | yes | no |
| overlap | **yes** | no | no | test cloud |
| axes | **yes**, per axis | no | no | test cloud |
| turns | hint | no, only errors fixed to the car | yes | test cloud |
| gcp | - | **yes** | yes | test cloud |
| CoPre report (forward/reverse) | hint | no | yes | no |

---

## 6. Adjustment

Choose the first that fits.

| Cause | Adjustment |
|---|---|
| Wrong base, antenna height, lever arm or setting | fix it in CoPre, run POS again, start at step 2 |
| Height steps at whole seconds only | `apply --smooth-steps` |
| Heading error, position good | `suggest` makes a draft table; check it, then `apply` |
| Weak position | new GNSS/INS solution of the minutes, tied to comparison passes or GCP; then an adjustment table |
| Scanner calibration does not fit | calibrate in CoPre; do not adjust the PosT |

### 6.1 Order of the commands

```powershell
$old = "$job\GPS\Post\<date_time>.PosT"          # the file CoPre made
$new = "$work\adjusted.PosT"                     # adjusted copy, outside the job; any name

& $py tool\post_qc.py suggest --project $job --out $out                 # draft for heading -> corrections-draft.csv
# a person reads the draft and adds rows for known position errors
& $py tool\post_qc.py apply   --project $job --corrections "$out\corrections-draft.csv" --smooth-steps --new $new

# same tests on the new file, in a new folder
& $py tool\post_qc.py health  --project $job --post $new --out $after
& $py tool\post_qc.py axes    --project $job --post $new --out $after
& $py tool\post_qc.py turns   --project $job --post $new --out $after
& $py tool\post_qc.py gcp     --project $job --post $new --out $after --points $work\points.csv   # if points exist
# CoPre PosT and adjusted PosT at the same places
& $py tool\post_qc.py overlap --project $job --post $old --compare $new --out $out
# before/after report
& $py tool\post_qc.py report  --project $job --old $old --new $new --results $out $after --out $work\report
```

`suggest` uses only heading against direction of travel. It is a draft, not a final answer, and it never changes position.

### 6.2 Adjustment table

The table (`corrections.csv`) holds adjusted minus CoPre values, metres and degrees, linear between the rows. The numbers here are made up and only show the form; use the times and values of your own data:

```
utc,dE,dN,dU,dRoll,dPitch,dHeading
10:00:00,0,0,0,0,0,0
10:01:00,0,0,0,0,0,0.10
10:05:00,0,0,0,0,0,0.10
10:06:00,0,0,0,0,0,0
```

**Rules**

1. Work on a copy. Start and end each adjustment at zero, over some seconds, in a stretch with good GNSS.
2. Keep some test places out of the adjustment.
3. Accept the adjusted PosT only if those places fit better and nothing gets worse.
4. If two solutions disagree and nothing can decide, keep the CoPre values and mark the minutes as not verified.
5. The separation columns of an adjusted PosT still describe the solution of the CoPre PosT. They cannot show an improvement.

### 6.3 Weak position: what is possible

The tool **does not calculate** the adjustment of a weak position. It tells you where it is and how large the difference is in X, Y and Z. Ways to adjust it, simplest first:

1. **Run POS again in CoPre** with other settings (satellite systems, elevation mask, SLAM optimisation on), one change at a time, and test each result. Keep the run with the best `axes` and `overlap`, not the one with the best report.
2. **Shift by tie values:** if `axes` gives X, Y and Z against two or more comparison passes that agree within 2 cm, enter these values with the opposite sign in the table at that time, and zero at the last second with good GNSS before and the first one after. Only for differences under about 30 cm and under a minute between ties. Prove it at a place that was not used.
3. **GCP** in the stretch, same way: the difference with the opposite sign at the time the car passes the point, at three or more GCP for a loss over 60 s (4.3). Then test the CP. `gcp` measures height; read plan from the pictures.
4. **Own GNSS/INS solution** by a specialist: single-epoch RTK, filter and smoother with standstill and vehicle-motion constraints. This package does not contain such a calculation.

If none works: keep the CoPre values and mark the minutes as not verified.

---

## 7. Stop rules

Do **not** make the full point cloud when one of these is true:

| Finding | Do this |
|---|---|
| `file format` FAIL, or height steps over 2 cm | run POS again |
| Any `overlap` FAIL that is not explained | adjust, or take the minutes out of the delivery |
| `turns` FAIL | check lever arm and mounting, run POS again |
| `axes` FAIL in a stretch that will be delivered | adjust, or get GCP |
| A weak stretch is NOT MEASURED in X, Y or Z | owner decides: GCP, second pass, or deliver it marked as not verified |
| A weak stretch over 60 s has neither GCP and CP nor a comparison pass measured in X, Y and Z | same: points, second pass, or marked as not verified |
| CP of the final file is outside the job specification, or no CP exists although the contract asks for absolute accuracy | find the cause; do not adjust with the CP |
| Road more than 10 km from the base, and neither a second base nor CP there | get one of them, or mark the part as not verified |
| Base coordinates or antenna height not confirmed | confirm them. No test here can see this except GCP |
| `report` shows other columns changed (expected 0) | do not use that PosT |
| A short strip differs from the test by more than 2 cm | CoPre does not use the adjusted PosT; check its name |

---

## 8. Report, replace the PosT, make the cloud

### 8.1 Report: what changed

```powershell
& $py tool\post_qc.py report --project $job --old $old --new $new --results $after --out $work\report
```

`$old` is the file that CoPre made in step 1. Do this **before** `install`; afterwards the original is in `GPS\Post\original_CoPre`.

`correction-report.html` shows: both files with SHA-256; the change of E, N, height, roll, pitch and heading over time; a table of changed stretches; the checks before and after; the overlap, axes and GCP results; limits. `changes.csv` has the same table for a spreadsheet.

### 8.2 Replace the PosT, keep the original

1. Back up `GPS\Post` and the `.prj`. Close CoPre.
2. Show the plan. Nothing is changed:

```powershell
& $py tool\post_qc.py install --project $job --new $new
```

3. Read the list. If it is right, run the same command with `--yes`.
4. The adjusted file now has the name the project uses. The originals are in `GPS\Post\original_CoPre`.
5. To go back: `& $py tool\post_qc.py restore --project $job` shows the plan; add `--yes` to do it.

By hand, if the tool cannot be used: close CoPre; make `GPS\Post\original_CoPre`; **move** the old `.PosT` and `.ts` there; copy the adjusted `.PosT` and `.ts` to `GPS\Post` and give them **exactly the old names**.

### 8.3 Several short strips first, then the full cloud

Small parts are tested twice before the full cloud is made:

| Test | Made by | When | What it shows |
|---|---|---|---|
| Test clouds, a few seconds each, at many places (`overlap`, `axes`, `turns`, `gcp`) | the tool, from the raw data | before and after the adjustment, at the same places | does the adjusted PosT fit better |
| Short strips, 20-60 s each | CoPre Data Solve | after `install` | does CoPre use the adjusted PosT and give the same result |

Both must agree before you accept the quality. Choose at least these places for the CoPre strips:

- the middle of every adjusted stretch;
- a place where an adjustment starts or ends: there must be no step;
- a stretch that was not adjusted: it must not have changed.

At each place, also run the other pass over it. One strip alone cannot show if two passes fit. If nothing was adjusted, take three places spread over the job.

Steps:

1. Open the job in CoPre. **Do not run POS.** Check that the PosT name is the one from 8.2.
2. Run Data Solve for **three or more strips of 20-60 s**. Select the strips: without a selection CoPre runs the whole job.
3. Look at poles, walls and the road surface where the two passes meet, at **every** strip. All the same as in the `axes` or `overlap` test: go on. One not the same: stop, see section 7.
4. Measure the size of one 60 s strip and multiply. As a guide for AU20 + AP5 at 100% density: 60 s gives about 3 GB of work data and 2 GB LAS, so 4 hours need about **730 GB + 460 GB**. Check free space first.
5. Run the full job. Strip adjustment afterwards should only find small values; large ones mean the trajectory is still wrong.

---

## 9. Other models and other data

### 9.1 Devices

| Device or data | Use |
|---|---|
| CHCNAV AU20 + AP5 in CoPre 2, `.ltp` | all commands. This is what the package is made for |
| Any other device, module or number of scanners | outside the scope of this package. The limits and times here do not apply; ask the supplier of the package first |
| Drone or boat | outside the scope; `health --airborne` only leaves out the direction-of-travel check |
| Jobs that cross midnight UTC (00:00 UTC, not local midnight) | outside the scope: split the job in CoPre |

Without a measured calibration the tool reads the scanner angles from the `.EP` file and says so. That is enough to find problems. For the final decision make a measured calibration from a short LAS that CoPre exported **with the same PosT**, without point refinement:

```powershell
& $py tool\post_qc.py calibrate --project $job --las $work\short.las
```

`--las` needs an unpacked LAS (not LAZ) with GPS time. It belongs to one PosT, so make a new one after each adjustment.

### 9.2 AI models

Any AI agent that can run PowerShell and read text files can follow this. All results are also in CSV or JSON, so the agent does not need to see pictures. If it cannot see pictures, a person must look at the sections before a number over 10 cm is believed.

---

## 10. Strengths and limits of the whole method

| Strengths | Limits |
|---|---|
| Finds errors in minutes, before hours of cloud processing; drafts the heading adjustment | No proof of absolute position without GCP/CP |
| Each axis has its own answer | Roads driven once stay unverified |
| Raw data stay untouched, every change can be undone | A weak position needs a separate calculation |
| Unknown is written as NOT MEASURED, never as PASS | Open areas (airfield, field) have few faces: height yes, plan often not |
| Same commands on every job; results in CSV and JSON | AU20 + AP5 only (9.1) |

## 11. Problems

| Message | Meaning |
|---|---|
| `LTLaser.dll ... not found` | set `COPRE_DIR`, or use `--las` |
| `Geoid file not found` | another `--geoid` name, or `--geoid none` |
| `No geoid is set in CoPre`, `CoPre has different geoids set` | name the geoid of the job with `--geoid` (section 4) |
| `geoid file ... cannot be read` | only common `.GGF` files are read; use the same geoid as `.GGF`, or ellipsoid heights everywhere with `--geoid none` |
| `No scanner calibration` | run `calibrate`, or use `--las` |
| `Run the health stage ... first` | use the same `--out` folder for `health`, `overlap` and `axes` |
| `CoPre is running` | close it |
| `original_CoPre exists already` | an adjustment is installed; `restore` first |
| `does not cover the time or place` | the PosT is from another job |
| Out of memory | close CoPre; `overlap` and `axes` use up to 9 GB |
