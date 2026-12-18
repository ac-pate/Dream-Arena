# Dream Arena (COMP 765)

A learned world model of the Mimic bimanual robot playing tic-tac-toe: an X-VLA policy is run in closed loop
inside the "dream" (the world model's imagined camera views) instead of on the real robot.

## Find things fast

| I want... | Go to |
|---|---|
| **A video to show someone** | [`videos/showcase/`](videos/showcase/) (15 clips, numbered best first, failures marked `FAILURE`) |
| What every video is, and where all ~270 of them live | [`videos/INDEX.md`](videos/INDEX.md) |
| **The project website** | https://ac-pate.github.io/Dream-Arena/ (source in [`docs/`](docs/)) |
| The report (PDF) | [`dream-arena-report/main.pdf`](dream-arena-report/main.pdf) |
| The report source | [`dream-arena-report/main.tex`](dream-arena-report/main.tex), bibliography `dream-arena-report/refs_report.bib` |
| Every number in the report, with its source file | [`results/RESULTS.md`](results/RESULTS.md) |
| Raw evaluation outputs (videos, metrics json, judgements) | [`results/`](results/) |
| The code | [`code/`](code/) (copy from the Odin box, see below) |
| Research notes / reading notes | [`notes/`](notes/) |
| Earlier review document, dataset audit | [`notes/review/`](notes/review/) |
| Handoff docs (Odin setup, Speed cluster setup) | [`notes/handoffs/`](notes/handoffs/) |
| Old / superseded files | [`archive/`](archive/) |

## Folders

```
Dream Arena/
  README.md          this file
  dream-arena-report/  LaTeX report: main.tex, refs_report.bib (used), refs.bib (older, unused), make_figures.py,
                     figures/ (PNG, built by make_figures.py), main.pdf and LaTeX build files
  videos/            showcase/ (copies of the best clips) + INDEX.md (map of every video folder)
  results/           RESULTS.md (all numbers + sources)
                     final/        final world model (v1_main, step 144k): closed_loop_30, replay, ablations, view swap
                     step_68000/   earlier checkpoint: nine_square, 120 s pilot, replay
                     train/        training-curve metrics (jsonl), episode list
                     odin_v0/      rollout videos of the first model (v0) trained on Odin
  code/              Odin project copy: src/ (model, data, train), configs/, ops/ (watchdog, monitors), docs/,
                     logs/, reports/ (status, incidents, tokenizer comparison PNGs), runs/ (v0 metrics, configs,
                     TensorBoard scalars, src snapshot; no checkpoints), dl/mimic-lerobot (robot/dataset code clone,
                     includes final_capstone_stats.txt)
  notes/             reading notes (Ctrl-World, GameNGen, diffusion forcing, ...), pipeline design, citations, review/ (dream_arena_review.tex/pdf, dataset_audit/), handoffs/
  docs/              the project website (GitHub Pages): index.html, css/, js/, assets/, tools/
  archive/           layout_old.tex, dream_arena_report_v2.pdf (older report), *.bak_* backups
```

Building the report: `cd dream-arena-report` then `latexmk -pdf main.tex`. Regenerating figures: `cd dream-arena-report` then
`python make_figures.py` (reads `../results/`; needs matplotlib, numpy, pillow, and ffmpeg on PATH).

## What is not in this repository

- `results/`, `videos/`, `code/` and `extras/` are kept locally and are not pushed (size). The website in `docs/` has
  web-sized copies of the clips it shows.
- Model checkpoints, the dataset and the latent cache stay on the training machines. The first model (`v0`) was
  trained on a single RTX 5070; the final model (`v1_main`) on the university cluster.
- **Dataset / robot code**: https://github.com/The-Mimic-Robotics/mimic-lerobot (clone in `code/dl/mimic-lerobot`).
- Style samples for figures: `../inspriation samples/` (next to this folder).
