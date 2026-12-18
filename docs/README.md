# Dream Arena project page

Static site for the COMP 765 project "Dream Arena: Evaluating a Robot Policy Inside a Small World Model Trained From
Scratch". No build step: plain HTML, CSS and JS with relative paths, published as a GitHub Pages project page at
https://ac-pate.github.io/Dream-Arena/ from the repository https://github.com/ac-pate/Dream-Arena .

## Layout

```
index.html              the page
css/site.css            layout, type, colour tokens (:root), video chips, tables, lightbox
css/figures.css         animated charts (data, training, replay, stages, and the three extras)
css/arch.css            animated Figure 1
js/site.js              play videos only while in view, lazy posters, nav highlight, checkpoint selector,
                        lightbox and "View full size", BibTeX copy
js/figures.js, js/arch.js   figure animations; they fill <div class="fig-stage"> inside <figure data-fig="...">
assets/img/             static figures (WebP for photos and frame grids; PNG for the animated figures' static
                        versions, which are also the "View full size" targets and the no-JS fallbacks)
assets/video/           web clips (H.264, no audio) and their .jpg posters
assets/figs/, assets/arch/  data and sprites used by the animated figures
assets/Dream_Arena_Report.pdf   copy of dream-arena-report/main.pdf
tools/                  export scripts for the animated figures; tools/*.html are local test pages (git-ignored)
.nojekyll               tells GitHub Pages to serve files as-is
```

## Preview locally

```
cd docs
python -m http.server 8770
```
Then open http://localhost:8770/ . (Opening index.html straight from disk mostly works too, but a server is closer
to GitHub Pages.)

## Publish on GitHub Pages

1. The repository https://github.com/ac-pate/Dream-Arena holds the whole project; this site is its `docs/` folder on
   the `main` branch.
2. `.gitignore` keeps the test pages `tools/*.html` out of the repository. The export scripts in `tools/` import the
   figure code from `../dream-arena-report` and rebuild the animated figures' assets.
3. Repository Settings -> Pages -> Build and deployment -> Source: "Deploy from a branch", branch `main`,
   folder `/docs`. Save.
4. Wait a minute and open https://ac-pate.github.io/Dream-Arena/ .

Notes:
- GitHub Pages is case-sensitive. Every path in the page matches its file name exactly; keep it that way when renaming.
- The site is about 60 MB and every file is under 20 MB, so no Git LFS is needed.
- The canonical link, `og:url`, `og:image` and the BibTeX `url` already point at https://ac-pate.github.io/Dream-Arena/ .
  If the repository is renamed, update those four places in index.html.

## Adding the code link later

The model code is not public yet, so the links line under the title has no "Code" link. When it is, add this to
the `<p class="links">` line in index.html, after "Report (PDF)":

```html
<span aria-hidden="true">·</span>
<a href="https://github.com/ac-pate/REPO" target="_blank" rel="noopener">Code</a>
```
and add the same URL to the Links list in the Cite section.

## Where the media came from

- Closed-loop, replay and failure clips: `results/final/closed_loop_30/`, `results/final/replay_val/`,
  `results/final/replay/`, `videos/showcase/` (re-encoded, dream row over real row, burned-in captions cropped off).
  The "real" rows are the recordings after the Cosmos tokenizer's encode and decode, as in the report.
- Learning to dream: `extras/data/v1_trainer_rollouts/` (first episode of each), v0: `results/odin_v0/videos/step_172000_rollout.mp4`.
- Nine squares: `results/step_68000/nine_square/`; long dream: `videos/showcase/08_...`; six settings:
  `results/final/{closed_loop_30,ablate_*}/eid1205.mp4`; VLA-JEPA test: `results/odin_minimal/runs/vlajepa_pretrained_dream/`.
- Real robot vs dream (`real-vs-dream-1263.mp4`): `results/final/closed_loop_30/eid1263.mp4`, a held-out start, so
  its reference row is X-VLA's own run on the real robot. Real row (left) and dream row (right), each as the overhead
  view above the two wrist views scaled to 160x116, trimmed to the 44 s where the real recording lasts.
- Real-robot side view (`real-xvla-lowlight.mp4`): the Mimic capstone site, https://the-mimic-robotics.github.io/
  (audio removed).
- Extra figures: `ex_replay_episodes`, `ex_breaks`, `ex_tokenizer` are animated like the report figures
  (`assets/figs/`, PNG fallbacks in `assets/img/`); the view-swap-over-time extra is a static WebP from
  `extras/figures/E09`.
