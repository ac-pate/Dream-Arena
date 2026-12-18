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
                        lightbox and "View full size"
css/intro.css, js/intro.js  first-load reveal: the whole page resolves from noise (see below)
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
- The canonical link, `og:url` and `og:image` already point at https://ac-pate.github.io/Dream-Arena/ .
  If the repository is renamed, update those three places in index.html.

## Adding the code link later

The model code is not public yet, so the buttons under the title have no "Code" button. When it is, add this to
the `<p class="btns">` row in index.html, after "Report (PDF)":

```html
<a class="btn" href="https://github.com/ac-pate/REPO" target="_blank" rel="noopener">Code</a>
```
and add the same URL to the links list in the Acknowledgements section. The last button, "Another project: CADENCE", links to
https://ac-pate.github.io/CADENCE-corner-selection/.

## First-load reveal

On first load the whole page resolves from noise, the way a diffusion sample forms. A small inline script in the
`<head>` of index.html sets `html.di-on` before the first paint, and a rule in `css/intro.css` shows a noise cover for
that class, so the sharp page never flashes first. `js/intro.js` (the first deferred script) then swaps the cover for
one low-resolution canvas scaled to the viewport and runs 12 steps of 150 ms (about 1.8 s): the noise fades on a
cosine schedule, its grain gets finer and its colour settles towards the page colour #1B1B1B, while the real page
underneath (`.nav` and `main`) comes through with a stepped `filter: blur()` of 16, 10, 6, 3, 1.5 and 0 px. At the end
the canvas, the classes and the filter are removed, so the page is exactly the static one. It never blocks scrolling,
the head script drops the cover after 3 s if intro.js does not run, and it is skipped for reduced motion, a hidden
tab, a back/forward cache restore and a URL with a #section. Without JS the class is never set.

## Where the media came from

- Closed-loop and failure clips: `results/final/closed_loop_30/`, `videos/showcase/` (re-encoded, dream row over real
  row, burned-in captions cropped off). The "real" rows are the recordings after the Cosmos tokenizer's encode and
  decode, as in the report.
- Playback speed: the hero (`hero-dream-912`, from `closed_loop_30/eid912.mp4`), the four "Where it breaks" clips,
  nine squares and six settings are shown at 2x (`setpts=0.5*PTS`, 15 fps source
  written at 30 fps so no frame is dropped) and marked "2×" on the page. `real-vs-dream-1263`, the learning-to-dream
  clips, v0, VLA-JEPA and the capstone video play at real speed. All clips are H.264 yuv420p, CRF 25, `+faststart`, no audio;
  stacked clips are `crop=804:176:0:18` (dream) over `crop=804:176:0:214` (real) with a 4 px gap.
- Learning to dream: `extras/data/v1_trainer_rollouts/` (first episode of each), v0: `results/odin_v0/videos/step_172000_rollout.mp4`.
- Nine squares: `results/step_68000/nine_square/`; six settings:
  `results/final/{closed_loop_30,ablate_*}/eid1205.mp4`; VLA-JEPA test: `results/odin_minimal/runs/vlajepa_pretrained_dream/`.
- Real robot vs dream (`real-vs-dream-1263.mp4`): `results/final/closed_loop_30/eid1263.mp4`, a held-out start, so
  its reference row is X-VLA's own run on the real robot. Real row (left) and dream row (right), each as the overhead
  view above the two wrist views scaled to 160x116, trimmed to the 44 s where the real recording lasts.
- Real-robot side view (`real-xvla-lowlight.mp4`): the Mimic capstone site, https://the-mimic-robotics.github.io/
  (audio removed).
- Extra figures: `ex_replay_episodes`, `ex_breaks`, `ex_tokenizer` are animated like the report figures
  (`assets/figs/`, PNG fallbacks in `assets/img/`); the view-swap-over-time extra is a static WebP from
  `extras/figures/E09`.
