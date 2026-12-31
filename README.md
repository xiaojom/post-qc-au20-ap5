# PosT-QC for AU20 + AP5

An independent second check of the trajectory (PosT) that CoPre 2 computes for **CHCNAV AU20 with vehicle module AP5**.

![CHCNAV AU20 scanner on the AP5 vehicle module, with a trajectory before and after adjustment](images/banner.png)

> [!WARNING]
> **Experimental.** This tool and workflow have not been tested in a wide range of situations and can introduce errors into your data. Ask a qualified specialist, and check the data before and after use.
>
> **Not an official CHCNAV tool.** This is independent work. It is not made, approved or supported by the manufacturer.
> You use it at your own risk.

**Quick start:** unpack the package, open the folder in an AI agent and let it read [AGENT-INSTRUCTIONS.md](AGENT-INSTRUCTIONS.md). It asks about your job first and then leads you step by step. Experienced users can also work by themselves: see [Start](#start).

## Purpose

Processing software can report a good result while parts of the trajectory are still off by centimetres or more. Often this shows only after the full point cloud is finished, and then the job must be processed again or repaired with strip adjustment.

This tool adds a second check between trajectory processing and point cloud generation:

- **Better data:** stretches with weak GNSS are found, compared with other passes, and adjusted where the data allows it.
- **Less waiting:** problems are found in minutes from small samples, before hours of full processing.
- **Less strip adjustment:** passes are brought together in the trajectory itself, so there is less to repair in the point cloud later.

It does not replace CoPre or surveyed control points. The original files are kept; nothing in the job is deleted.

## Before and after

Small cut-outs from real scans. The car passed each place twice:

- **Green: pass 1.**
- **Purple: pass 2,** the same place at another time.

The colours only tell the two passes apart. **Before** and **After** tell which PosT was used: the CoPre PosT, or the PosT adjusted by this tool. In these examples the adjustment moved pass 2.

When the two passes fit, the colours lie on each other. The red line shows how far apart they were. These examples were picked because they show the effect clearly; not every place gets this close.

**Building corner**

![Building corner seen from above: two separate wall lines before, one line after](images/example-1-building-corner.png)

**Building wall far from the car**

![Far building wall seen from above: two wall lines before, one after](images/example-2-wall-far.png)

**Lamp post**

![Lamp post seen from the side: doubled before, single after](images/example-3-lamp-post.png)

**Road surface**

![Road surface seen from the side: two lines about 5 cm apart before, under 1 cm after](images/example-4-ground.png)

**Pole far from the car**

![Far pole seen from the side: two poles before, one after](images/example-5-pole-far.png)

## QC: CoPre PosT against adjusted PosT

Examples from one real job. Dates, times and places are left out on purpose.

**Close-up of a stretch with weak GNSS**

![Forward/reverse separation, height of the car and heading in a stretch with weak GNSS, CoPre PosT against adjusted PosT](images/graph-qc-closeup.png)

- **Forward/reverse separation** comes from CoPre. A large value warns that the solution is weak there. The adjusted PosT has no forward and reverse solution of its own, so only the CoPre PosT is shown.
- **Height of the car:** the two files differ by up to about 10 cm in the weak part. The adjustment fades out where GNSS is good again, so there is no step.
- **Heading against direction of travel:** in another stretch the heading of the CoPre PosT is up to 0.2 degrees away from the direction of travel. The adjusted heading stays within the limit.

**Where the car passed twice**

![Horizontal, height and heading difference between two passes at 10 places, before and after adjustment](images/graph-qc-passes.png)

The same objects are measured in two passes. After the adjustment no place is graded "fail", and places that already fitted stay almost the same. A person still has to look at the places graded "check".

These pictures and charts show how well passes fit **each other**. Absolute accuracy still needs surveyed control and check points, and results differ from job to job.

## Start

1. Download: **Code > Download ZIP**, unpack it outside the job folder.
2. Read "Before you begin" in [START-HERE.md](START-HERE.md): rights and risks.
3. Choose one of the two ways.

**With an AI agent (recommended).** Use an agent that can read files and run PowerShell on the computer with CoPre and the job. Open the unpacked folder in it and write, in your own language:

```text
Read AGENT-INSTRUCTIONS.md in this folder and lead me through the workflow
step by step. Ask me for everything you need before you start.
```

The agent first asks about your job (folders, coordinate system, geoid, base station, antenna, control points), then runs the checks, explains the results, and asks before it changes anything. The decisions stay with you. An online AI agent sends what it reads, coordinates included, to its provider: check that the rules of your job allow this.

**By yourself.** If you know CoPre and trajectory processing well, answer the questions in [GUIDELINE](GUIDELINE.md) 3.1 for your job and run the commands below.

Run `setup.bat` once (needs Python 3.10 or later, 64-bit, and internet). Fill in your own names, without the signs `< >`: your CoPre project folder (`@@...`), and a new folder for results on any drive with enough space, not inside the job.

```powershell
$py = ".\venv\Scripts\python.exe"; $job = "<job folder>"; $out = "<work folder>\before"
& $py tool\post_qc.py check   --project $job
& $py tool\post_qc.py health  --project $job --out $out
& $py tool\post_qc.py overlap --project $job --out $out
& $py tool\post_qc.py axes    --project $job --out $out
& $py tool\post_qc.py turns   --project $job --out $out
```

CoPre 2 must be installed: the tool uses its library to read the raw points. The library is not part of this repository.

## Tools

| Command | What it does |
|---|---|
| `check` | is this computer and job ready; shows the coordinate system, geoid and base station set in CoPre, to confirm |
| `health` | checks of the trajectory file, without a point cloud |
| `overlap` | passes over the same place compared with each other |
| `axes` | stretches with weak GNSS in X, Y and Z, with sections; road surface across and along the travel direction |
| `turns` | antenna lever arm or mounting error, seen in turns |
| `gcp` | control and check points |
| `suggest`, `apply` | draft an adjustment, and write the adjusted PosT as a new file |
| `report` | CoPre PosT against adjusted PosT |
| `install`, `restore` | put the adjusted PosT in place, or undo it |
| `calibrate` | scanner angles from a CoPre LAS |

## Documents

| File | For |
|---|---|
| [GUIDELINE.md](GUIDELINE.md) ([PDF](GUIDELINE.pdf)) | full method, limits, stop rules |
| [AGENT-INSTRUCTIONS.md](AGENT-INSTRUCTIONS.md) | the AI agent reads this first and leads you |
| [tool/README.md](tool/README.md) | all commands and options |
| [WORKFLOW.pdf](WORKFLOW.pdf) | the flowchart, one page to print |
| [LICENSE.txt](LICENSE.txt) | terms of use, risk, no warranty |

## Questions and problems

Please open an **issue**. Do not attach job files, coordinates or customer data: everything here is public.

## License

Free to use, with one limit. Full terms: [LICENSE.txt](LICENSE.txt).

| You may | You may not |
|---|---|
| use it in any project, paid survey work included | sell, rent or license the code or the package |
| keep, deliver and sell your results | put it into other software, a device or a service that is sold |
| change it and share it free of charge, with the license | present it as an official tool of the manufacturer |

There is no warranty. CHCNAV, AU20, AP5 and CoPre are names of their owners and are used only to say what the tool works with. The product picture at the top belongs to CHCNAV, identifies the equipment only, and is not covered by this license.

## Workflow

Small parts are tested before the full point cloud is made. The tool makes small test clouds from the raw data at many places, with the CoPre PosT and again with the adjusted PosT. After the adjusted PosT is in place, CoPre makes several short strips to confirm the same result.

![CoPre steps with the PosT check](WORKFLOW.png)
