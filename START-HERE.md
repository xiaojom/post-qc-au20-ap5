---
title: Start here - PosT check and adjustment package
summary: One page - what the package holds, what it may change, and the order of work from a new CoPre project to the point cloud.
type: guide
topic: mobile-mapping, trajectory-qc
status: active
source: GUIDELINE.md
tags: [copre, PosT, package]
---

# Start here

**For CHCNAV AU20 with vehicle module AP5, CoPre 2.**

This package checks the trajectory (PosT) that CoPre makes, helps to adjust it, compares both files, and puts the adjusted one in place if you decide so. It holds no PosT: you begin with a new project and your own POS run.

## Before you begin: rights and risks

- **Experimental.** This tool and workflow have not been tested in a wide range of situations and can introduce errors into your data. Ask a qualified specialist, and check the data before and after use.
- **Independent tool, not an official CHCNAV product.** It is not made, approved or supported by the manufacturer. A wrong adjustment can make data worse: check the job before use, and check the result before you deliver it. Use at your own risk.
- **Free to use in your projects, paid work included. Do not sell the package**, alone or inside other software. Terms: `LICENSE.txt`.
- **Only `install --yes` and `restore --yes` change your job folder.** They move the old PosT files to `GPS\Post\original_CoPre` and put the new one in under the same name. Nothing is deleted. Everything else only reads the job.
- `setup.bat` downloads 4 Python packages from pypi.org. No administrator rights. No data is sent.
- **Back up `GPS\Post` and the `.prj` first.** Close CoPre before `install`.
- Passes that agree are **not proof of absolute accuracy**. Only ground control points show that.
- The tool drafts a heading adjustment. It **cannot calculate** a weak position (long GNSS loss); see GUIDELINE 6.3.
- Do not run POS again in CoPre after the replacement: CoPre would select a new PosT without the adjustment.

## Two ways to work

**With an AI agent (recommended).** Use an agent that can read files and run PowerShell on the computer with CoPre and the job. Open the unpacked folder in it and write, in your own language:

```text
Read AGENT-INSTRUCTIONS.md in this folder and lead me through the workflow
step by step. Ask me for everything you need before you start.
```

The agent first asks about your job (folders, coordinate system, geoid, base station, antenna, control points), then runs the checks, explains the results, and asks before it changes anything. The decisions stay with you. An online AI agent sends what it reads, coordinates included, to its provider: check that the rules of your job allow this.

**By yourself.** If you know CoPre and trajectory processing well, answer the questions in GUIDELINE 3.1 for your job and follow the order of work below.

## Order of work

One-page flowchart: `WORKFLOW.pdf`.

1. **CoPre:** new project, import, base coordinates and antenna height, run **POS only**. Close CoPre.
2. **Prepare**, once, in the package folder. Fill in your own names, without the signs `< >`: `<job folder>` is your CoPre project folder (`@@...`), `<work folder>` is a new folder for results on any drive with enough space, not inside the job:

```powershell
.\setup.bat
$py = ".\venv\Scripts\python.exe"; $job = "<job folder>"; $work = "<work folder>"; $out = "$work\before"; $after = "$work\after"
& $py tool\post_qc.py check --project $job
```

   `check` ends with lines `[ASK]`: coordinate system, geoid, base station and antenna as set in CoPre. **Confirm each one for this job** (questions: GUIDELINE 3.1). If one is wrong, correct it in CoPre and run POS again.

3. **Check** the PosT from CoPre (reads only):

```powershell
& $py tool\post_qc.py health  --project $job --out $out
& $py tool\post_qc.py overlap --project $job --out $out
& $py tool\post_qc.py axes    --project $job --out $out
& $py tool\post_qc.py turns   --project $job --out $out
```

   With surveyed points, also run `gcp` (GUIDELINE 5.5). The geoid is read from your CoPre settings; if it is not clear there, the tool asks you. All passed: keep the CoPre PosT and go to 7.

4. **Adjust**, into a new file outside the job (GUIDELINE 6):

```powershell
$old = "$job\GPS\Post\<date_time>.PosT"; $new = "$work\adjusted.PosT"     # <date_time>: the file CoPre made
& $py tool\post_qc.py suggest --project $job --out $out
& $py tool\post_qc.py apply   --project $job --corrections "$out\corrections-draft.csv" --smooth-steps --new $new
```

5. **Check again and compare.** The same checks as in 3, now with the adjusted PosT, then both files side by side:

```powershell
& $py tool\post_qc.py health  --project $job --post $new --out $after
& $py tool\post_qc.py axes    --project $job --post $new --out $after
& $py tool\post_qc.py turns   --project $job --post $new --out $after
& $py tool\post_qc.py overlap --project $job --post $old --compare $new --out $out     # both files, same places
& $py tool\post_qc.py report  --project $job --old $old --new $new --results $out $after --out $work\report
```

   With surveyed points, run `gcp` again too. Read `correction-report.html` in `<work folder>\report`. Go on only if places that were not used for the adjustment fit better and nothing got worse.

6. **Replace**, after backup, CoPre closed. First without `--yes` (shows the plan), then with it:

```powershell
& $py tool\post_qc.py install --project $job --new $new
& $py tool\post_qc.py install --project $job --new $new --yes
```

7. **CoPre:** open the project, do **not** run POS, make three or more strips of 20-60 s (adjusted stretches, a place where an adjustment starts or ends, and a stretch without adjustment; see GUIDELINE 8.3), and look at each one. Then check free space and run the full cloud.

To go back: `& $py tool\post_qc.py restore --project $job --yes`

## What to read

| File | For |
|---|---|
| `GUIDELINE.pdf` (same text: `GUIDELINE.md`) | the full method, for every later job |
| `AGENT-INSTRUCTIONS.md` | the AI agent reads this first; any model (`AGENTS.md` and `CLAUDE.md` only point to it) |
| `tool\README.md` | all commands |
| `LICENSE.txt` | terms of use, risk, no warranty |
| `MANIFEST-SHA256.csv` | check that the files are complete and unchanged |
