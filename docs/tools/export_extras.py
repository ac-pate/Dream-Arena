"""Export three of the extra figures (extras/figures, not in the report) as animated SVG for the website.

    python tools/export_extras.py                       # all three
    python tools/export_extras.py ex_breaks             # some

    ex_replay_episodes  <- extras E08 "Replay: every episode, not just the mean"       (extras/src/figs_eval.py)
    ex_tokenizer        <- extras E12 "Choosing the tokenizer"                          (extras/src/figs_frames.py)
    ex_breaks           <- extras E04 "When a dream breaks, and when the policy stops"  (extras/src/figs_closedloop.py)

Same approach as tools/export_charts.py: the extras' own figure code is imported unmodified (nothing under extras/ or
dream-arena-report/ is written). Its theme (extras/src/theme.py) looks for the report theme in a folder that is now
called dream-arena-report, so the report's dark palette and Source Sans 3 are applied here instead. T.save is
monkeypatched: the in-image super-title and the outer footnote are dropped (the page has its own heading and
caption), axis labels the extras left out are added, the figure is cropped to its cards, artists are tagged with
ids + data-anim timing (see export_charts.py / js/figures.js), and the result is written to
docs/assets/figs/<name>.svg plus a static fallback docs/assets/img/<name>.png (300 dpi, transparent outside the
cards). Run tools/export_charts.py afterwards if the web-font subset needs new characters.
"""
import io, re, sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
ROOT = SITE.parent
OUTDIR = SITE / "assets" / "figs"
IMGDIR = SITE / "assets" / "img"
sys.path[:0] = [str(ROOT / "extras" / "src"), str(ROOT / "dream-arena-report"), str(Path(__file__).parent)]

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.transforms import Bbox
import figures_theme as RT          # registers Source Sans 3 from dream-arena-report/figures/fonts
import theme as T                   # extras theme (sets rcParams on import; overridden below)
from export_charts import postprocess, ease_inv

SWEEP = 1150
STAGGER = 150
PNG_DPI = 300
BASE = "#B9B2A3"     # neutral tone for baselines (dream error is amber, the project's dream colour)


def adopt_report_theme():
    """What extras/src/theme.py:_try_report_theme does when it finds the report theme, plus a transparent page."""
    C = RT.DARK
    T.BG, T.PANEL, T.PANEL2, T.EDGE, T.GRID = C["bg"], C["panel"], C["panel2"], C["edge2"], C["grid"]
    T.CREAM, T.INK2, T.MUTED = C["cream"], C["cream2"], C["muted"]
    T.TEAL, T.AMBER, T.PINK, T.LAV, T.GREEN = C["teal"], C["amber"], C["pink"], C["lavender"], C["gold"]
    T.FONT = T.FONT_LIGHT = RT.FAMILY
    T.SERIES = [T.TEAL, T.AMBER, T.PINK, T.LAV, T.GREEN]
    F = RT.FAMILY
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": [F, "DejaVu Sans"],
        "mathtext.fontset": "custom", "mathtext.rm": F, "mathtext.it": F + ":italic",
        "mathtext.bf": F + ":bold", "mathtext.sf": F,
        "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 7.5,
        "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
        "figure.facecolor": "none", "axes.facecolor": "none", "savefig.facecolor": "none",
        "axes.edgecolor": T.MUTED, "axes.labelcolor": T.INK2, "xtick.color": T.MUTED, "ytick.color": T.MUTED,
        "xtick.labelcolor": T.INK2, "ytick.labelcolor": T.INK2, "text.color": T.CREAM,
        "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
        "axes.grid": True, "grid.color": T.GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
        "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
        "lines.linewidth": 1.2, "lines.solid_capstyle": "round",
        "savefig.bbox": None, "legend.frameon": False, "axes.unicode_minus": False,
    })


class Tagger:
    """Like export_charts.Tagger, but in the coordinates of the cropped SVG (x offset by the crop box)."""
    def __init__(self, fig, name, crop):
        self.fig, self.name = fig, name
        self.W = fig.get_size_inches()[0] * 72
        self.dx = crop.x0 * 72
        self.attrs = {}

    def tag(self, artist, gid, **data):
        gid = f"{self.name}-{gid}"
        artist.set_gid(gid)
        self.attrs[gid] = {f"data-{k}": (",".join(str(int(round(x))) for x in v) if isinstance(v, (list, tuple))
                                         else (f"{v:.2f}" if isinstance(v, float) else str(v)))
                           for k, v in data.items()}

    def area(self, ax):
        bb = ax.get_position()
        return bb.x0 * self.W - self.dx, bb.width * self.W

    @staticmethod
    def frac(ax, x):
        """Axes-fraction of data x (works for log axes)."""
        return float(ax.transAxes.inverted().transform(ax.transData.transform((x, ax.get_ylim()[0])))[0])

    def sweep_t(self, ax, x, t0):
        return t0 + SWEEP * ease_inv(self.frac(ax, x))

    def sweep(self, ax, artist, gid, t0):
        x, w = self.area(ax)
        self.tag(artist, gid, anim="sweep", t=t0, dur=SWEEP, x=x, w=w)


# ------------------------------------------------------------------ per-figure fixes + tagging
def fix_breaks(fig):
    """E04 leaves the y-axes unlabelled. Both are survival curves over the same dreams: at each dream time t,
    the share of dreams in which (a) the view has not yet become unusable, (b) the last purposeful arm motion
    is still ahead (i.e. the arms have not parked for good)."""
    a, b = fig.axes
    T.axlabel(a, None, "% of dreams, view usable", size=5.6)
    T.axlabel(b, None, "% of dreams, arms moving", size=5.6)
    for ax in (a, b):
        ax.yaxis.labelpad = 2


def tag_breaks(tg, fig):
    a, b = fig.axes
    a.set_gid(f"{tg.name}-plot-a"); b.set_gid(f"{tg.name}-plot-b")
    t0a, t0b = 150, 150 + STAGGER
    # a: per view a solid line (150 dreams) and a dashed one (context noise 0); labels at the right end
    for i, nm in enumerate(("top", "left", "right")):
        tg.sweep(a, a.lines[2 * i], f"line-a-{nm}", t0a)
        tg.sweep(a, a.lines[2 * i + 1], f"line-a-{nm}-ctx0", t0a + 60)
        tg.tag(a.texts[i], f"label-a-{nm}", anim="fade", t=t0a + SWEEP - 250 + 40 * i, dur=300)
    tg.tag(a.texts[3], "label-a-ctx0", anim="fade", t=tg.sweep_t(a, 17, t0a) - 60, dur=300)
    tg.tag(a.texts[4], "note-a", anim="fade", t=0, dur=300)
    # b: three step curves; the 34 s pilot marker appears as the sweep reaches it; labels at their x
    for i, nm in enumerate(("main", "replan", "ctx0")):
        tg.sweep(b, b.lines[i], f"line-b-{nm}", t0b)
    lx = (35, 8.5, 11.5)
    for i, nm in enumerate(("main", "replan", "ctx0")):
        tg.tag(b.texts[i], f"label-b-{nm}", anim="fade", t=tg.sweep_t(b, lx[i], t0b), dur=300)
    tv = tg.sweep_t(b, 34, t0b) - 60
    tg.tag(b.lines[3], "vline-b-pilot", anim="fade", t=tv, dur=260)
    tg.tag(b.texts[3], "label-b-pilot", anim="fade", t=tv, dur=300)


def fix_replay(fig):
    """E08 draws one Line2D per episode (~400 in all): merge each panel's into one LineCollection (identical look),
    so each panel's bundle is one element that sweeps with one clip."""
    for ax in fig.axes:
        thin = [ln for ln in ax.lines if abs(ln.get_linewidth() - 0.35) < 1e-6]
        if not thin:
            continue
        segs = [np.column_stack(ln.get_data()) for ln in thin]
        lc = LineCollection(segs, colors=thin[0].get_color(), linewidths=0.35, alpha=thin[0].get_alpha(),
                            capstyle="round", joinstyle="round", zorder=1.5)
        for ln in thin:
            ln.remove()
        ax.add_collection(lc, autolim=False)


def e08_site():
    """Site layout of extras E08 (figs_eval.e08, whose data loader is reused unchanged). Laid out in points so
    every gap is explicit: two identical row cards; in each, the row title, then per column a title line (view name,
    unit right-aligned) and a muted 'beats baseline' line above the axes (not inside them), then the axes with their
    x label. Nothing overlaps the curves, and both rows read the same."""
    from figs_eval import VIEWS, per_episode
    from matplotlib.patches import FancyBboxPatch
    from matplotlib.transforms import Affine2D
    from matplotlib.ticker import MaxNLocator
    from theme import track
    sets = [("validation episodes", T.RES / "final/replay_val/metrics.json"),
            ("held-out X-VLA recordings", T.RES / "final/replay/metrics.json")]
    Wp = 504.0
    # vertical rhythm of one row card, top to bottom (points)
    PADT, ROWT = 9.0, 7.0          # card top padding, row-title cap height band
    G1 = 11.0                      # row title -> column titles
    COLT = 6.5                     # column title band
    G2 = 3.6                       # column title -> stat line
    STAT = 5.6
    G3 = 8.0                       # stat line -> top of axes
    AXH = 60.0                     # axes height
    BOT = 27.0                     # below the axes: tick labels, x label, bottom padding
    CARD = PADT + ROWT + G1 + COLT + G2 + STAT + G3 + AXH + BOT
    RGAP = 9.0                     # between the two cards
    M = 1.0
    Hp = 2 * CARD + RGAP + 2 * M
    fig = plt.figure(figsize=(Wp / 72, Hp / 72))
    pt = Affine2D().scale(1 / 72) + fig.dpi_scale_trans          # points -> display
    X0, GAPX, AXW = 26.0, 27.0, 0.0
    AXW = (Wp - M - 11.0 - X0 - 3 * GAPX) / 4
    for r, (nm, path) in enumerate(sets):
        ytop = Hp - M - r * (CARD + RGAP)
        fig.patches.append(FancyBboxPatch((M, ytop - CARD), Wp - 2 * M, CARD, boxstyle="round,pad=0,rounding_size=5",
                                          transform=pt, fc=T.PANEL, ec=T.EDGE, lw=0.6, zorder=-10))
        fig.text(M + 9.0, ytop - PADT, track(nm), transform=pt, fontsize=7.0, color=T.INK2, ha="left", va="top",
                 fontweight="semibold")
        yct = ytop - PADT - ROWT - G1                          # top of the column-title band
        yst = yct - COLT - G2                                  # top of the stat line
        ya1 = yst - STAT - G3                                  # top of the axes
        for c, (key, vname, unit) in enumerate(VIEWS):
            t, X, B = per_episode(path, key)
            x0 = X0 + c * (AXW + GAPX)
            ax = fig.add_axes([x0 / Wp, (ya1 - AXH) / Hp, AXW / Wp, AXH / Hp])
            T.style_ax(ax)
            segs = [np.column_stack([t, x]) for x in X]
            ax.add_collection(LineCollection(segs, colors=T.AMBER, linewidths=0.35, alpha=0.16, capstyle="round",
                                             joinstyle="round", zorder=1.5), autolim=False)
            mx, mb = np.nanmedian(X, 0), np.nanmedian(B, 0)
            ax.fill_between(t, np.nanpercentile(B, 25, 0), np.nanpercentile(B, 75, 0), color=BASE, alpha=0.10,
                            lw=0)
            ax.plot(t, mb, color=BASE, lw=1.0, ls=(0, (3, 1.5)))
            ax.plot(t, mx, color=T.AMBER, lw=1.5)
            n = np.sum(~np.isnan(X[:, 4]))
            k5 = int(np.nansum(X[:, 4] < B[:, 4]))
            ok20 = ~np.isnan(X[:, -1])
            k20 = int(np.sum(X[ok20, -1] < B[ok20, -1]))
            # stat line above the axes (ax.texts[0], faded in by tag_replay)
            ax.text(0, (yst - (ya1 - AXH)) / AXH, f"beats baseline   5 s: {k5}/{n}   20 s: {k20}/{int(ok20.sum())}",
                    transform=ax.transAxes, fontsize=STAT, color=T.MUTED, ha="left", va="top", clip_on=False)
            yb = yct - 0.72 * 6.4                                # shared baseline of title and unit
            fig.text(x0, yb, track(vname), transform=pt, fontsize=6.4, color=T.CREAM, ha="left", va="baseline",
                     fontweight="semibold")
            fig.text(x0 + AXW, yb, unit, transform=pt, fontsize=6.0, color=T.INK2, ha="right", va="baseline")
            ax.set_xlim(0, 20)
            ax.set_xticks([0, 5, 10, 15, 20])
            top = np.nanpercentile(np.r_[X.ravel(), B.ravel()], 99)
            ax.set_ylim(0, top * 1.05)
            ax.yaxis.set_major_locator(MaxNLocator(4))
            ax.tick_params(labelsize=5.8, pad=2)
            T.axlabel(ax, "seconds dreamed", None, size=5.6)
            ax.xaxis.labelpad = 3.5
    # one legend for the whole figure (both rows share the encoding), right-aligned on the first row-title line
    fig._legend_items = replay_legend(fig, pt, xr=X0 + 3 * (AXW + GAPX) + AXW, ymid=Hp - M - PADT - 0.5 * ROWT)
    return T.save(fig, "E08_replay_per_episode")


def replay_legend(fig, pt, xr, ymid):
    """Direct swatch + label entries, laid out right to left so the last one ends at xr (points)."""
    from matplotlib.lines import Line2D
    from matplotlib.patches import Rectangle
    FS, SW, G_SW, G_ENT = 6.0, 12.0, 3.5, 13.0
    entries = [
        ("eps", "dream error, each episode"),
        ("med", "dream error, median"),
        ("base", "repeat-last-frame baseline, median and middle 50%"),
    ]
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    items, x = [], xr
    for key, label in reversed(entries):
        t = fig.text(x, ymid, label, transform=pt, fontsize=FS, color=T.INK2, ha="right", va="center_baseline")
        w = t.get_window_extent(r).width * 72 / fig.dpi
        xs1 = x - w - G_SW
        xs0 = xs1 - SW
        arts = []
        if key == "eps":
            for dy in (-1.6, 0.0, 1.6):
                arts.append(Line2D([xs0, xs1], [ymid + dy + 0.3, ymid + dy - 0.3], transform=pt, color=T.AMBER,
                                   lw=0.5, alpha=0.45, solid_capstyle="round"))
        elif key == "med":
            arts.append(Line2D([xs0, xs1], [ymid, ymid], transform=pt, color=T.AMBER, lw=1.5, solid_capstyle="round"))
        else:
            arts.append(Rectangle((xs0, ymid - 2.6), SW, 5.2, transform=pt, fc=BASE, alpha=0.16, lw=0))
            arts.append(Line2D([xs0, xs1], [ymid, ymid], transform=pt, color=BASE, lw=1.0, ls=(0, (3, 1.5))))
        for a in arts:
            fig.add_artist(a)
        items.append((key, arts, t))
        x = xs0 - G_ENT
    return items


def tag_replay(tg, fig):
    for k, ax in enumerate(fig.axes):
        r, c = divmod(k, 4)
        ax.set_gid(f"{tg.name}-plot-{r}{c}")
        t0 = 120 + c * 110 + r * 170
        tb = c * 60 + r * 120
        band = [col for col in ax.collections if not isinstance(col, LineCollection)][0]
        eps = [col for col in ax.collections if isinstance(col, LineCollection)][0]
        base, med = ax.lines           # dashed amber baseline median, teal model median
        tg.tag(band, f"band-{r}{c}", anim="fade", t=tb, dur=320)
        tg.tag(base, f"base-{r}{c}", anim="fade", t=tb, dur=320)
        tg.sweep(ax, eps, f"eps-{r}{c}", t0)
        tg.sweep(ax, med, f"line-{r}{c}", t0 + 40)
        tg.tag(ax.texts[0], f"label-{r}{c}", anim="fade", t=t0 + SWEEP - 250, dur=300)
    # legend fades in at the start
    for key, arts, txt in getattr(fig, "_legend_items", []):
        for j, a in enumerate(arts):
            tg.tag(a, f"legend-{key}-swatch{j}", anim="fade", t=0, dur=320)
        tg.tag(txt, f"legend-{key}-label", anim="fade", t=0, dur=320)


def fix_tokenizer(fig):
    pass        # both axes of the scatter are labelled; panel b is images


def tag_tokenizer(tg, fig):
    ax, crops = fig.axes[0], fig.axes[1:]
    ax.set_gid(f"{tg.name}-plot-a")
    t0 = 120
    *dots, ring = ax.collections
    when = []
    for k, d in enumerate(dots):
        x = d.get_offsets()[0][0]
        t = t0 + 0.8 * SWEEP * ease_inv(tg.frac(ax, x))
        when.append((x, t))
        tg.tag(d, f"dot-{k}", anim="pop", t=t, dur=360)
    for k, txt in enumerate(ax.texts):
        x = txt.get_position()[0]
        # the label belongs to the leftmost point of its tokenizer: fade it in when the nearest point has popped
        t = min(when, key=lambda w: abs(np.log(w[0]) - np.log(x)))[1]
        tg.tag(txt, f"label-a-{k}", anim="fade", t=t + 160, dur=300)
    tg.tag(ring, "ring", anim="pop", t=max(t for _, t in when) + 180, dur=420)
    # b: two rows x three columns of crops fade in column by column; column headers with them
    for k, cax in enumerate(crops):
        ri, ci = divmod(k, 3)
        t = 250 + ci * 160 + ri * 90
        tg.tag(cax, f"crop-{ri}{ci}", anim="fade", t=t, dur=480)
    heads = [t_ for t_ in fig.texts if 0.78 < t_.get_position()[1] < 0.82]
    for k, h in enumerate(heads):
        x = h.get_position()[0]
        ci = int(np.floor((x - 0.505 + 1e-3) / 0.165))      # header at x0, unit note right-aligned at x0 + W
        tg.tag(h, f"head-{k}", anim="fade", t=250 + max(ci, 0) * 160, dur=400)


FIGS = {
    # extras save-name: (site name, module, function, fix, tagger)
    "E08_replay_per_episode": ("ex_replay_episodes", "figs_eval", e08_site, fix_replay, tag_replay),
    "E12_tokenizer_choice": ("ex_tokenizer", "figs_frames", "e12", fix_tokenizer, tag_tokenizer),
    "E04_view_survival_and_parking": ("ex_breaks", "figs_closedloop", "e04", fix_breaks, tag_breaks),
}
SIZES = {}


def crop_box(fig, pad_pt=1.5):
    """Bounding box (inches) of everything left on the figure, i.e. the cards, plus a hairline of padding."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    boxes = [a.get_window_extent(r) for a in fig.patches]
    boxes += [a.get_tightbbox(r) for a in fig.axes] + [t.get_window_extent(r) for t in fig.texts]
    bb = Bbox.union([b for b in boxes if b.width > 0]).transformed(fig.dpi_scale_trans.inverted())
    p = pad_pt / 72
    return Bbox.from_extents(bb.x0 - p, bb.y0 - p, bb.x1 + p, bb.y1 + p)


def save_site(fig, name, pdf=True):
    site, _, _, fix, tagger = FIGS[name]
    # drop the outer footnote (fig.text along the bottom edge, outside the cards)
    for t_ in list(fig.texts):
        if t_.get_position()[1] < 0.06:
            t_.remove()
    fix(fig)
    crop = crop_box(fig)
    IMGDIR.mkdir(parents=True, exist_ok=True)
    png = IMGDIR / f"{site}.png"
    fig.savefig(png, dpi=PNG_DPI, bbox_inches=crop, transparent=True)
    tg = Tagger(fig, site, crop)
    tagger(tg, fig)
    plt.rcParams["svg.fonttype"] = "none"
    plt.rcParams["svg.hashsalt"] = site
    plt.rcParams["svg.image_inline"] = True
    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches=crop, transparent=True, dpi=200,
                metadata={"Date": None, "Creator": None})
    plt.close(fig)
    OUTDIR.mkdir(parents=True, exist_ok=True)
    out = OUTDIR / f"{site}.svg"
    svg = postprocess(buf.getvalue(), site, tg.attrs)
    out.write_text(svg, encoding="utf-8")
    m = re.search(r'viewBox="([^"]+)"', svg)
    SIZES[site] = m.group(1).split()[2:]
    print(f"wrote {out.relative_to(SITE)} ({out.stat().st_size / 1024:.0f} KB, {len(tg.attrs)} tagged), "
          f"{png.relative_to(SITE)}")


if __name__ == "__main__":
    want = set(sys.argv[1:])
    adopt_report_theme()
    T.title = lambda *a, **k: None          # no in-image super-title
    T.save = save_site
    import importlib
    for name, (site, mod, fn, _, _) in FIGS.items():
        if want and site not in want:
            continue
        (fn if callable(fn) else getattr(importlib.import_module(mod), fn))()
    print("viewBox sizes (keep css/figures.css aspect-ratio rules in sync):")
    for site, (w, h) in SIZES.items():
        print(f'  [data-fig="{site}"] .fig-stage {{ aspect-ratio: {w} / {h}; }}')
