# Training on the owner's own GPU

**Main idea:** the owner's machine trains networks; this session builds
what they train on and judges what comes back. Both halves use exactly
the rows, folds and early-stopping splits that cycle 6's boosting (the
ranking of record) used. So any difference in the comparison comes from
the model, not from the data.

Written 2026-11-22.

## The loop

| Step | Where | Command | Output |
| --- | --- | --- | --- |
| 1. Export | here | `python scripts/local_gpu.py export` | `data/processed/local-gpu/bundle.npz` (11 MB) and `bundle.json` |
| 2. Hand over | here → owner | the bundle is sent to the owner as a file. It is not committed: it holds the licensed training table (see `.gitignore`) | — |
| 3. Train | owner's machine | `python scripts/local_gpu_train.py bundle.npz --out results/<tag> --device cuda` | `oof.npz`, `candidates_*.npz`, `run.json` |
| 4. Return | owner → repository | commit `results/<tag>/` as `data/benchmarks/local-gpu/<tag>/` on a branch and push it. It holds predictions only, about 1 MB | — |
| 5. Judge | here | `python scripts/local_gpu.py compare <tag>` | `docs/local-gpu/<tag>.json` |

`scripts/local_gpu_train.py` needs only numpy and PyTorch. It imports
nothing from this repository, so it can be copied to any machine on its
own.

## What the bundle holds, and what it leaves out

**Rows**
- Every table row except the locked ones: 14,010 rows (9,765 development
  rows plus 4,245 train-only rows).
- Plus the 851 NIMS rows that cycle 4 added.
- The 1,950 locked rows are not in the file at all. The export stops if
  one reaches it, and the trainer refuses a bundle that contains one.

**Features:** the same 155 formula features the boosting uses.

**Folds:** for each of the 5 development folds, the row numbers that
cycle 6 fitted on, stopped early on, and scored on.
- NIMS rows are added to a fold only by cycle 4's rule: never a row of
  the held-out fold, and never a row tied to a group in that fold's
  early-stopping rows.

**Candidate lists:** predicted with every fold's networks, then averaged.
- The 26,911 made metals.
- Shortlist 3's 571 filtered compounds.

**Checksum**
- `bundle.json` records a checksum of the arrays.
- The trainer records the same checksum in `run.json`.
- `compare` refuses results trained on a different bundle.

## How results are judged

`compare` scores three sets of predictions on the same development rows:
- the network;
- cycle 6;
- a 50/50 blend of the two.

The intervals come from resampling whole groups, as in every learning
cycle.

**The rule, fixed before any GPU result:** a network replaces or joins
the ranking of record only if two things hold:
- its paired non-cuprate AUC interval against cycle 6 lies above zero;
- the owner accepts it.

Otherwise it is a second opinion, as the network already is (`docs/scratchnet.md`, "The ranking of record").

The locked rows are not used here. They are scored once, only if a
network passes the rule above.

## Owner's machine: setup

1. Install Python 3.10 to 3.13.
2. Install the CUDA build of PyTorch from pytorch.org. The hackathon
   repository's `gpu/README.md` has the steps for the laptop.
3. Install numpy.

Then, from the folder that holds the bundle:

```bash
python local_gpu_train.py bundle.npz --out results/mlp-default --device cuda
```

**Other things to try:**
- Wider networks: `--hidden 512,256,128`.
- More networks per fold: `--seeds 20`.
- A weaker Tc head: `--aux-weight 0.1`.

Name each run, for example `results/mlp-wide-s20`. Each run writes its
settings to `run.json`, so every result carries its own recipe.

## What a GPU is for, and what it is not for

- [Certain, measured here] **The default network does not need a GPU.**
  - It is a 2-layer network on 12,000 rows.
  - A full run took about 3 minutes on this session's 4 CPU cores: 5
    folds, 5 networks each, about 40 seconds per fold.
  - A GPU can only shorten that run to seconds.
- [Likely] **The GPU pays off on work that is about 100 times bigger:**
  - sweeps of hundreds of settings;
  - banks of 20 or more networks;
  - networks over crystal structures, such as the hackathon repository's
    CGCNN.
- [Certain, from this repository's history] **Compute was not what held
  the network back.**
  - The network trailed boosting by 0.035 AUC (95% interval 0.020 to
    0.050) when it was built (`docs/scratchnet.md`).
  - The hackathon's own overnight run found the same thing on its data:
    single networks were no better than trees, and only an average of
    networks matched them.
  - [Likely] The limit is the labels: about 10,000 development rows, some
    still wrong.

## Baseline to beat: the default network on this session's CPU, 2026-11-22

Run: `cpu-baseline`, the default settings (two layers of 256 and 128, 5
networks per fold, about 3.5 minutes on 4 CPU cores). Comparison:
`docs/local-gpu/cpu-baseline.json`. All 9,765 development rows were
scored. A positive AUC difference favours the first model.

| Rows | Network AUC | Cycle 6 AUC | Blend AUC | Network minus cycle 6 (95% interval) | Blend minus cycle 6 |
| --- | --- | --- | --- | --- | --- |
| All | 0.764 | 0.790 | 0.789 | −0.026 (−0.038 to −0.014) | −0.001 (−0.006 to +0.005) |
| Not cuprates | 0.768 | 0.788 | 0.789 | −0.019 (−0.031 to −0.009) | +0.001 (−0.004 to +0.006) |

**What it shows**
- [Certain] The network loses to cycle 6 on these rows. Averaging the
  two adds nothing that can be measured.
- The network's Tc error, on the log scale, is also worse: +0.06
  (+0.04 to +0.08).
- So under the rule above, it stays a second opinion.

**Compared with the first network**
- [Likely] The gap is about half the first network's, which was −0.035
  in `docs/scratchnet.md`.
- The likely reasons are the bank of 5 and the NIMS rows.
- That comparison is not paired: it used an earlier table.

**What a GPU run must show:** a non-cuprate AUC interval against cycle 6
that lies above zero, about +0.02 better than this run.
- [Speculative] Chance that wider networks or more seeds alone do it:
  15%.
- Better odds lie with inputs boosting cannot use, such as crystal
  structures. That is a different bundle, not yet built.

## Next: crystal-structure networks overnight, 2026-11-22

The owner asked for a structure bundle and an 8-hour run. That run is set
up in `docs/overnight-gpu.md`:
- `scripts/structure_gpu.py`;
- `scripts/structure_gpu_train.py`;
- `scripts/overnight_gpu.py`.

It includes the two 20-network tabular banks that this section's
baseline left as the next step.

## Next: one test of a tabular foundation model, 2026-11-23

A literature search for better training methods found one family with
independent evidence at this data size: tabular foundation models. The
review, the planned test and its commands are in
`docs/training-methods-review.md`.
- The runner is `scripts/foundation_gpu_train.py`.
- Its output is judged by `python scripts/local_gpu.py compare`, like
  every run in this document.

## Sharing the laptop GPU with the NCSU-Hackathon pipeline, 2026-11-25

The owner wants to run this project's training and the NCSU-Hackathon
pipeline on the laptop at the same time. Before that, the other project's
agent answers the read-only questions in `docs/shared-gpu-questions.md`.
The deciding answer is how busy the GPU is when each pipeline runs alone.

## Watching a local GPU run live, 2026-12-13

The owner asked for a page on `localhost` that shows training while it runs on the laptop GPU.
`scripts/live_dashboard.py` is that page. It is separate from the Hazel progress page
(`scripts/hpc/progress_page.py`), which describes `ph.x` jobs.

**Commands (Windows PowerShell, from the repository folder).** Use two windows.

1. Window one: start the training as before, naming a new folder, for example
   `python scripts\overnight_gpu.py --out runs\tonight --hours 8 --device cuda`.
2. Window two: `python scripts\live_dashboard.py runs\tonight`, then open <http://localhost:8765> in a
   browser. It may be started before the folder exists (it says "waiting"). `--open` opens the browser;
   `--port 8766` picks another port. Ctrl+C stops the page and does not touch the training.

It works for `overnight_gpu.py`, `local_gpu_train.py`, `structure_gpu_train.py` and `eph_gpu.py`; point
it at the folder given to `--out`.

**What it shows:** the validation loss after every epoch of the network being trained (with the last few
networks faintly behind it and the lowest value so far dashed), one dot for each finished network, the job
list of an overnight run, and the GPU's load, memory, temperature and power from `nvidia-smi` when that
program exists. The wheel at the top turns green while new numbers arrive, turns amber when it has had
none for a while (and says whether the GPU is still busy), and stops when the run is finished or idle. "Finished" means
a file the trainer writes once, last, has appeared: `run.json` (`local_gpu_train.py`, `structure_gpu_train.py`),
`result.json` (`eph_gpu.py train`) or, for the overnight driver, a `summary.json` that holds an exit code (the driver
rewrites it after every job without one). A run that was killed writes none of these, so it ends as "idle".

**How it gets the numbers.** The trainers call five functions in `scripts/live_metrics.py` (`start`,
`plan`, `begin`, `epoch`, `end`), which append one line per epoch to `live.jsonl` in the `--out` folder. The lines hold
a network's name, the epoch, the best epoch and the epoch limit, the validation loss and the lowest so far, the
name of that loss and the times, and nothing else: no predictions, no compounds, no weights. The calls swallow
every error. `local_gpu_train.py` and `structure_gpu_train.py`
still run when `live_metrics.py` is missing (the first is meant to be copied alone to another machine);
`eph_gpu.py` imports it directly and needs the repository's `scripts` folder in any case. `RTSC_LIVE=0`
switches them off. For runs made before this change, the page falls back to the lines the
logs already hold (`driver.log`, `train.log`, `log.txt`), so it shows one point per finished network and no
per-epoch curve. A plain `local_gpu_train.py` run writes no log (its progress goes to the terminal), so for
one made before this change, or with `RTSC_LIVE=0`, the page can only say that it is finished (`run.json`).

**On the owner's phone (optional).** If the owner's `trainwatch` package is installed in the Python that trains, the
same calls also go to it, and `overnight_gpu.py` reports the night as a whole. `plan` (how many networks, or how much
time is left) goes only there. TrainWatch writes to `.trainwatch` in the user's home folder, never to `--out` or
`share/`. It stores the last two folder names of `--out`, the networks' names, the losses and the times. Unlike
`live.jsonl`, it also stores a small sample of the network: the weights and the average activity of at most 12 neurons
in each of at most 5 layers, latest picture only. So never name `--out`, or the folder that holds it, after a
candidate, and never copy `.trainwatch` into the repository or a `share/` folder.

A separate program, `python -m trainwatch`, shows those files. It answers on this computer and, when Tailscale runs, on
the owner's private Tailscale address; with `--wifi` it answers on every network the computer is on. It refuses a
request without its key. Its page loads its fonts from Google.
- `TRAINWATCH=0` switches it off everywhere. `RTSC_LIVE=0` switches it off in the trainers, not in `overnight_gpu.py`.
- A night that failed or was stopped also reads "Finished" there. Read the last line of `driver.log` instead:
  `finished with code 0` means that no job failed. Jobs skipped for lack of time still give 0;
  `share/REPORT.txt` lists them.
- Tested on a CPU with made-up data on 2026-12-22 and 2026-12-23: predictions, the pretrained encoder and the saved
  networks were identical to the last bit with it on, off and not installed, for each trainer and for a smoke night.
  Not tried: a real GPU, Windows or the phone.

**What `live_dashboard.py` does not do.**
- It reads the folder and writes nothing. It listens on `127.0.0.1` only, serves two fixed addresses
  (`/` and `/api/state`) and no files, refuses a request whose Host header is not `localhost` or
  `127.0.0.1`, and loads nothing from the internet. It shows no log text and no paths, because a log can
  hold the folder names of the laptop.
- Run it on the machine that trains: it compares the files' times with its own clock. And give each run a
  new folder: the trainers do not delete an earlier run's `run.json`, so in a reused folder the page says
  "finished" until the new run's first line arrives, which comes after it has loaded its data. With
  `RTSC_LIVE=0` no such line is ever written, so a plain `local_gpu_train.py` run, which writes no log
  either, says "finished" until its new `run.json` replaces the old one.
- `live.jsonl` stays out of the results that get committed. The overnight driver does not copy it into
  `share/` (it copies `.json`, `.npz` and `train.log` only; `tests/test_live_dashboard.py` checks it), and
  `.gitignore` lists `live.jsonl`, so copying a `local_gpu_train.py` folder into
  `data/benchmarks/local-gpu/` and adding it leaves the file behind (`git add -f` keeps one on purpose).

**What has been tested, and what has not.** On a Linux container with no GPU: the page in Chromium (dark
and light), a synthetic CPU training of three folds with the hook on, and the same with `RTSC_LIVE=0`, whose
predictions are identical to the last bit (`oof.npz`), and replays of the two committed runs
(`data/benchmarks/local-gpu/overnight-20261122`, `eph-20261128`). Not yet tried: a real GPU, `nvidia-smi`
output from the laptop, Windows, or a run of hours. The first run on the laptop is the test of those.
