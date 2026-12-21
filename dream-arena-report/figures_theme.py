"""Shared visual system for every figure of the report.

Look: charcoal page, slightly lighter rounded panels with hairline borders and letter-spaced corner tabs,
warm cream line work and type, one humanist sans (Source Sans 3, OFL, shipped in figures/fonts/) everywhere,
including mathtext and tick labels, and a small muted accent palette used semantically.

    import figures_theme as T
    T.set_theme("dark")          # or "light"
    T.C["cream"], T.C["amber"] ...

All drawing helpers work on a "canvas" axes whose data units are typographic points (1 unit = 1/72 in),
so font sizes, stroke widths and positions share one scale.
"""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, Rectangle, Polygon, Circle
from matplotlib.lines import Line2D

FONT_DIR = Path(__file__).parent / "figures" / "fonts"
FAMILY = "Source Sans 3"
for f in sorted(FONT_DIR.glob("*.ttf")):
    font_manager.fontManager.addfont(str(f))

# ------------------------------------------------------------------ palettes
DARK = dict(
    bg="#121212",        # colour behind dark frames (inside cards only; the page itself is transparent)
    panel="#1B1B1B",     # panel fill
    panel2="#222222",    # inner boxes
    edge="#3B3935",      # hairline panel border
    edge2="#5A5650",     # stronger hairline (frames, icons)
    cream="#EAE3D2",     # primary line work and type
    cream2="#B9B2A3",    # secondary type
    muted="#7D786F",     # descriptors, ticks
    grid="#2B2A28",      # plot hairline grid
    blue="#5AA9E6",      # real robot / validation
    amber="#F0A043",     # dream / generated
    pink="#F2789F",      # held-out
    val="#B5DC5A",       # validation split
    lavender="#A98BF8",  # policy / state / action (X-VLA)
    gold="#D7B46A",      # highlighted group outline
    teal="#3CC3A9",      # marker: fine / success
    red="#EE5A4E",       # (legacy red, no longer used for marks)
    flag="#FFE14D",      # marker: problem / generation artifact (high-visibility yellow)
    seq=["#1E2A2E", "#24474D", "#2E6E70", "#4A9C8F", "#8CC7A9", "#E6E3B8"],  # sequential (latent grids)
    amber_l="#F8D2A0", amber_d="#C8741E",   # lighter / deeper amber for ordered dream series
)
LIGHT = dict(
    bg="#FFFFFF", panel="#F6F4EF", panel2="#EDEAE2", edge="#D6D1C6", edge2="#A8A296",
    cream="#26241F", cream2="#55514A", muted="#8A857B", grid="#E6E2DA",
    blue="#2F7FC1", amber="#D9821C", pink="#D6457A", lavender="#7253E0", gold="#B8902E",
    amber_l="#EDB46A", amber_d="#A65A0E", val="#6A9A1E",
    teal="#169C84", red="#D8402F", flag="#E0B400",
    seq=["#F2F0E6", "#CFE3DA", "#98CBBE", "#5BA79A", "#2F7C74", "#1D4D4C"],
)
# White-background variant: white cards with a hairline border on the white page, same meanings, deeper accents.
WHITE = dict(
    bg="#FFFFFF", panel="#FFFFFF", panel2="#F1F1F1", edge="#4F4F4F", edge2="#3A3A3A",
    cream="#111111", cream2="#303030", muted="#636363", grid="#E2E2E2",
    blue="#1668E3", amber="#F07800", pink="#E5177B", lavender="#7A3FF2", gold="#A87400",
    amber_l="#F9B25E", amber_d="#B14E00", val="#2FA40E",
    teal="#00A38D", red="#E02D1B", flag="#FFC800",
    seq=["#F1F7F5", "#C5E6DE", "#84CDBE", "#3DAA98", "#12806F", "#0A4F47"],
)
PALETTES = {"dark": DARK, "light": LIGHT, "white": WHITE}
# Semantic colour mapping, used by every figure (Figure 1 is the reference):
#   real robot / recorded data -> blue      dream / generated -> amber      policy, state, action -> lavender
#   held out                  -> pink       validation split   -> val (lime)
#   fine / past marker        -> teal       problem / artifact -> flag (yellow)
#   grouping outline          -> gold       text and line work -> cream / cream2 / muted
C = dict(DARK)
THEME = "dark"


def set_theme(name="dark"):
    global THEME
    THEME = name
    C.clear(); C.update(PALETTES[name])
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": [FAMILY, "DejaVu Sans"],
        "mathtext.fontset": "custom", "mathtext.rm": FAMILY, "mathtext.it": f"{FAMILY}:italic",
        "mathtext.bf": f"{FAMILY}:bold", "mathtext.sf": FAMILY, "mathtext.default": "regular",
        "font.size": 7.5, "axes.titlesize": 8, "axes.labelsize": 7, "xtick.labelsize": 6.8,
        "ytick.labelsize": 6.8, "legend.fontsize": 7,
        "figure.facecolor": "none", "savefig.facecolor": "none", "axes.facecolor": "none",
        "savefig.transparent": True,
        "axes.edgecolor": C["edge2"], "axes.labelcolor": C["cream2"], "xtick.color": C["muted"],
        "ytick.color": C["muted"], "xtick.labelcolor": C["cream2"], "ytick.labelcolor": C["cream2"],
        "text.color": C["cream"], "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.6, "axes.grid": False, "grid.color": C["grid"], "grid.linewidth": 0.5,
        "axes.axisbelow": True, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "xtick.major.size": 2.2, "ytick.major.size": 2.2, "xtick.major.pad": 2, "ytick.major.pad": 2,
        "lines.solid_capstyle": "round", "lines.dash_capstyle": "round",
        "savefig.dpi": 400, "pdf.fonttype": 42, "ps.fonttype": 42, "legend.frameon": False,
        "axes.unicode_minus": True,
    })


set_theme("dark")

LW = 0.75      # standard stroke (pt)
# ---- card rhythm (points): every card = tab, GAP, [subtitle, GAP], content, PAD
PAD = 8.0       # inner padding left / right / bottom
TAB_IN = 6.0    # tab inset from the card's top and left edges (matches the bottom breathing room)
TAB_BOX = 10.6  # tab box height
TAB = TAB_IN + TAB_BOX   # tab band height from the card top
GAP = 6.5       # gap between tab (or subtitle) and the next element
R_CARD = 5.0    # card corner radius
R_IMG = 2.2     # photo corner radius
GUTTER = 6.0    # white space between cards
LW_THIN = 0.5  # hairline


# ------------------------------------------------------------------ text
def track(s, n=1):
    """Letter-spaced uppercase (tracking via thin / hair spaces)."""
    sp = " " * n
    return sp.join(s.upper()).replace(sp + " " + sp, "  ")


def canvas(w_in, h_in):
    """Figure + full-bleed axes in point units, origin bottom-left."""
    fig = plt.figure(figsize=(w_in, h_in))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w_in * 72); ax.set_ylim(0, h_in * 72); ax.axis("off")
    fig._renderer = fig.canvas.get_renderer()
    return fig, ax


def text_w(ax, t):
    """Width in points of a Text artist placed on a canvas axes."""
    fig = ax.figure
    bb = t.get_window_extent(renderer=fig.canvas.get_renderer())
    return bb.width * 72 / fig.dpi


def T(ax, x, y, s, size=7.5, color=None, weight="regular", ha="left", va="baseline", z=6, **kw):
    return ax.text(x, y, s, fontsize=size, color=color or C["cream"], fontweight=weight, ha=ha, va=va,
                   zorder=z, **kw)


def name(ax, x, y, title, sub=None, desc=None, size=8.5, ha="left", color=None, sub_color=None, z=6,
         desc_size=6.4, desc_gap=None):
    """Bold title, lighter small secondary text after it, muted descriptor line(s) below (Welch style).
    (x, y) is the baseline of the title. ha in {left, center, right} applies to the title+sub group."""
    t = T(ax, 0, 0, title, size, color, "bold", z=z)
    wt = text_w(ax, t)
    ws = 0
    if sub:
        s = T(ax, 0, 0, sub, size * 0.74, sub_color or C["cream2"], "regular", z=z)
        ws = text_w(ax, s) + size * 0.28
    tot = wt + ws
    x0 = x if ha == "left" else (x - tot / 2 if ha == "center" else x - tot)
    t.set_position((x0, y))
    if sub:
        s.set_position((x0 + wt + size * 0.28, y))
    if desc:
        g = desc_gap if desc_gap is not None else size * 0.62
        T(ax, x0 if ha == "left" else (x if ha == "center" else x), y - g, desc, desc_size, C["muted"],
          ha=ha, va="top", z=z, linespacing=1.15)
    return x0, tot


# ------------------------------------------------------------------ shapes
def panel(ax, x, y, w, h, tab=None, tab_side="left", fc=None, ec=None, lw=LW_THIN, r=5, ls="-", z=0,
          tab_size=6.2):
    if THEME == "white" and fc is None and ec is None:
        lw = 0.9          # white variant: the card outline is darker and a little heavier so it carries weight
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc if fc is not None else C["panel"], ec=ec or C["edge"], lw=lw, ls=ls,
                                zorder=z))
    if tab:
        tabx = x + TAB_IN + 4 if tab_side == "left" else x + w - TAB_IN - 4
        t = T(ax, tabx, y + h - TAB_IN - TAB_BOX / 2 - 0.3, track(tab), tab_size, C["cream2"], "semibold",
              ha="left" if tab_side == "left" else "right", va="center", z=z + 2)
        tw = text_w(ax, t)
        bx = tabx - 4 if tab_side == "left" else tabx - tw - 4
        ax.add_patch(FancyBboxPatch((bx, y + h - TAB), tw + 8, TAB_BOX,
                                    boxstyle="round,pad=0,rounding_size=2.2", fc=C["panel2"], ec=C["edge"],
                                    lw=LW_THIN, zorder=z + 1))


def card(ax, x, y, w, h, tab=None, sub=None, sub_items=None, z=0):
    """A dark rounded card standing on the (white / transparent) page. Returns the top y of the content area,
    following the shared rhythm: tab, GAP, [subtitle line, GAP], content. sub is a muted text line;
    sub_items is a list of (label, colour, kind) drawn as an inline key on the subtitle line."""
    panel(ax, x, y, w, h, tab=tab, r=R_CARD, z=z)
    top = y + h - (TAB if tab else PAD) - GAP
    if sub or sub_items:
        base = top - 4.6
        xx = x + PAD
        if sub:
            t = T(ax, xx, base, sub, 6.4, C["muted"], z=z + 3); xx += text_w(ax, t) + 10
        for lab, col, kind in (sub_items or []):
            if kind == "line":
                line(ax, [(xx, base + 2.2), (xx + 11, base + 2.2)], col, 1.4, z=z + 3); xx += 14
            elif kind == "dot":
                line(ax, [(xx, base + 2.2), (xx + 11, base + 2.2)], col, 1.0, ls=(0, (1.2, 1.6)), z=z + 3); xx += 14
            elif kind == "sq":
                ax.add_patch(Rectangle((xx, base - 0.2), 5.0, 5.0, fc=col, ec="none", zorder=z + 3)); xx += 8
            elif kind == "diamond":
                cx_, cy_, r_ = xx + 3.0, base + 2.3, 3.0
                ax.add_patch(Polygon([(cx_, cy_ + r_), (cx_ + r_, cy_), (cx_, cy_ - r_), (cx_ - r_, cy_)],
                                     closed=True, fc=col, ec="none", zorder=z + 3)); xx += 9
            elif kind == "ring":
                ring(ax, xx + 3.2, base + 2.2, 3.1, col, lw=1.1, halo=False); xx += 9.5
            elif kind == "box":
                outline(ax, xx, base - 0.8, 6.6, 6.0, col, lw=1.1, r=1.2); xx += 10
            t = T(ax, xx, base, lab, 6.4, C["cream2"], z=z + 3); xx += text_w(ax, t) + 11
        top = base - 1.8 - GAP
    return top


def plot_axes(fig, x0, y0, x1, y1):
    """Axes whose data rectangle spans (x0, y0)-(x1, y1) in figure points."""
    Wp, Hp = fig.get_size_inches() * 72
    ax = fig.add_axes([x0 / Wp, y0 / Hp, (x1 - x0) / Wp, (y1 - y0) / Hp], zorder=5)
    style_ax(ax)
    return ax


def box(ax, x, y, w, h, fc=None, ec=None, lw=LW, r=3, ls="-", z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc if fc is not None else C["panel2"], ec=ec or C["edge2"], lw=lw, ls=ls,
                                zorder=z))


OUTLINE = False     # white variant, Figure 1: coloured connectors get a very thin dark outline so they pop on white


def _outlined(color, kw):
    if not (OUTLINE and THEME == "white") or color is None or "alpha" in kw:
        return False
    return color not in (C["cream"], C["cream2"], C["muted"], C["edge"], C["edge2"], C["grid"])


def line(ax, pts, color=None, lw=LW, ls="-", z=4, **kw):
    pts = np.asarray(pts, float)
    ln = Line2D(pts[:, 0], pts[:, 1], color=color or C["cream2"], lw=lw, ls=ls, zorder=z,
                solid_joinstyle="miter", solid_capstyle="butt", **kw)
    if _outlined(color, kw):
        from matplotlib import patheffects as pe
        ln.set_path_effects([pe.Stroke(linewidth=lw + 0.45, foreground=C["cream"]), pe.Normal()])
    ax.add_line(ln)


def arrow(ax, pts, color=None, lw=LW, ls="-", head=4.0, z=4, both=False):
    """Orthogonal polyline with a small filled triangular head at the end (points units)."""
    pts = np.asarray(pts, float)
    col = color or C["cream2"]
    hk = dict(ec=C["cream"], lw=0.22) if _outlined(color, {}) else dict(ec="none")

    def _head(p, q):
        d = q - p; L = np.hypot(*d); u = d / L; n = np.array([-u[1], u[0]])
        hw = head * 0.38
        tip = q; base = q - u * head
        ax.add_patch(Polygon([tip, base + n * hw, base - n * hw], closed=True, fc=col, zorder=z + 0.05, **hk))
        return base

    body = pts.copy()
    body[-1] = _head(pts[-2], pts[-1]) + (pts[-1] - pts[-2]) / np.hypot(*(pts[-1] - pts[-2])) * 0.3
    if both:
        body[0] = _head(pts[1], pts[0])
    line(ax, body, color if color is not None else col, lw, ls, z)


def img(ax, pil, x, y, w=None, h=None, edge=None, lw=LW_THIN, z=3, r=None):
    """Place an image with lower-left (x, y); give w or h (points). Corners are rounded (r, default R_IMG);
    edge=False draws no outline."""
    ar = pil.height / pil.width
    if w is None:
        w = h / ar
    if h is None:
        h = w * ar
    r = R_IMG if r is None else r
    im = ax.imshow(np.asarray(pil), extent=(x, x + w, y, y + h), zorder=z, aspect="auto", interpolation="lanczos")
    clip = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", transform=ax.transData)
    im.set_clip_path(clip)
    if edge is not False:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fill=False,
                                    ec=edge or C["edge2"], lw=lw, zorder=z + 0.5))
    return w, h


def grid(ax, x, y, w, h, nx, ny, vals=None, cmap=None, edge=None, lw=0.25, z=3, alpha=1.0, frame_lw=LW_THIN):
    """A latent / token grid: cells coloured by vals (ny, nx in [0,1]) with hairline cell borders."""
    if vals is not None:
        cm = cmap or matplotlib.colors.LinearSegmentedColormap.from_list("seq", C["seq"])
        ax.imshow(vals, extent=(x, x + w, y, y + h), cmap=cm, vmin=0, vmax=1, zorder=z, aspect="auto",
                  interpolation="nearest", alpha=alpha)
    col = edge or C["bg"]
    xs = np.linspace(x, x + w, nx + 1); ys = np.linspace(y, y + h, ny + 1)
    segs = [[(xi, y), (xi, y + h)] for xi in xs[1:-1]] + [[(x, yi), (x + w, yi)] for yi in ys[1:-1]]
    from matplotlib.collections import LineCollection
    ax.add_collection(LineCollection(segs, colors=col, linewidths=lw, zorder=z + 0.2))
    ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=C["edge2"], lw=frame_lw, zorder=z + 0.4))


def net_glyph(ax, cx, cy, s=1.0, layers=(3, 4, 3), color=None, lw=0.45, r=1.55, z=5, fill=None):
    """Small node-graph network icon (circles + thin edges), centred at (cx, cy); s scales spacing."""
    col = color or C["cream"]
    n = len(layers); dx = 7.0 * s; dy = 4.6 * s
    pos = []
    for i, k in enumerate(layers):
        xs = cx + (i - (n - 1) / 2) * dx
        pos.append([(xs, cy + (j - (k - 1) / 2) * dy) for j in range(k)])
    for a, b in zip(pos[:-1], pos[1:]):
        for p in a:
            for q in b:
                line(ax, [p, q], col, lw * 0.7, z=z, alpha=0.55)
    for layer in pos:
        for p in layer:
            ax.add_patch(Circle(p, r * s, fc=fill or C["panel2"], ec=col, lw=lw * 1.4, zorder=z + 0.1))


def planes(ax, x, y, w, h, n=4, off=(2.4, 2.4), color=None, lw=LW_THIN, fc=None, z=3):
    """Stack of offset planes (back to front), lower-left of the front plane at (x, y)."""
    col = color or C["cream2"]
    for k in range(n - 1, -1, -1):
        ax.add_patch(Rectangle((x + k * off[0], y + k * off[1]), w, h, fc=fc or C["panel2"], ec=col, lw=lw,
                               zorder=z + (n - k) * 0.01))


def trapezoid(ax, x, y, w, h, narrow="right", ratio=0.55, color=None, fc=None, lw=LW, z=3):
    """Encoder / decoder glyph: a trapezoid narrowing to one side (x, y lower-left of bounding box)."""
    col = color or C["cream2"]
    d = h * (1 - ratio) / 2
    if narrow == "right":
        pts = [(x, y), (x + w, y + d), (x + w, y + h - d), (x, y + h)]
    else:
        pts = [(x, y + d), (x + w, y), (x + w, y + h), (x, y + h - d)]
    ax.add_patch(Polygon(pts, closed=True, fc=fc or C["panel2"], ec=col, lw=lw, zorder=z,
                         joinstyle="miter"))


def ring(ax, cx, cy, r, color, lw=1.3, z=7, halo=True):
    """Annotation circle: coloured ring with a thin dark halo so it reads on any frame."""
    if halo:
        ax.add_patch(Circle((cx, cy), r, fill=False, ec="#000000", lw=lw + 1.1, alpha=0.55, zorder=z))
    ax.add_patch(Circle((cx, cy), r, fill=False, ec=color, lw=lw, zorder=z + 0.1))


def outline(ax, x, y, w, h, color, lw=1.2, z=7, r=0):
    if r:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fill=False,
                                    ec=color, lw=lw, zorder=z))
    else:
        ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=color, lw=lw, zorder=z))


def chip(ax, x, y, s, color, size=6.2, ha="left", va="center", z=8, fill=True, weight="semibold", pad=1.6):
    """Small rounded label chip (time stamps, view names)."""
    fc = C["bg"] if fill else "none"
    return ax.text(x, y, s, fontsize=size, color=color, fontweight=weight, ha=ha, va=va, zorder=z,
                   bbox=dict(boxstyle=f"round,pad={pad / 10 + 0.12},rounding_size=0.55", fc=fc, ec=color,
                             lw=LW_THIN, alpha=0.92))


# ------------------------------------------------------------------ plots
def style_ax(ax, grid_y=True, grid_x=False):
    ax.set_facecolor("none")
    for s in ("left", "bottom"):
        ax.spines[s].set_color(C["edge2"]); ax.spines[s].set_linewidth(0.6)
    ax.tick_params(colors=C["muted"], labelcolor=C["cream2"], width=0.6, length=2.2)
    if grid_y:
        ax.yaxis.grid(True, color=C["grid"], lw=0.5)
    if grid_x:
        ax.xaxis.grid(True, color=C["grid"], lw=0.5)
    ax.set_axisbelow(True)


def axlabel(ax, x=None, y=None, size=6.0):
    """Letter-spaced uppercase axis labels, Welch style."""
    if x:
        ax.set_xlabel(track(x), fontsize=size, color=C["cream2"], fontweight="semibold", labelpad=3)
    if y:
        ax.set_ylabel(track(y), fontsize=size, color=C["cream2"], fontweight="semibold", labelpad=3)


def ptitle(ax, letter, s, x=0.0, y=1.06, size=7.6, sub=None):
    """Panel title: letter + bold title (+ muted sub) above an axes, in axes coordinates."""
    t = ax.text(x, y, f"{letter}", transform=ax.transAxes, fontsize=size, color=C["muted"], fontweight="bold",
                ha="left", va="bottom")
    fig = ax.figure
    w = t.get_window_extent(fig.canvas.get_renderer()).width
    bb = ax.get_window_extent(fig.canvas.get_renderer())
    t2 = ax.text(x + (w + 3.5 * fig.dpi / 72) / bb.width, y, s, transform=ax.transAxes, fontsize=size,
                 color=C["cream"], fontweight="bold", ha="left", va="bottom")
    if sub:
        w2 = t2.get_window_extent(fig.canvas.get_renderer()).width
        ax.text(x + (w + w2 + 7 * fig.dpi / 72) / bb.width, y, sub, transform=ax.transAxes, fontsize=size * 0.82,
                color=C["muted"], ha="left", va="bottom")


def save(fig, outdir, name_, pdf=True, dpi=400):
    outdir = Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    fig.savefig(outdir / f"{name_}.png", dpi=dpi, transparent=True)
    if pdf:
        fig.savefig(outdir / f"{name_}.pdf", transparent=True)
    plt.close(fig)
    if THEME == "white":
        # Flatten onto white and trim the empty outer margin around the cards.
        from PIL import Image, ImageChops
        im = Image.open(outdir / f"{name_}.png").convert("RGBA")
        flat = Image.new("RGB", im.size, "white"); flat.paste(im, mask=im.split()[3])
        bb = ImageChops.difference(flat, Image.new("RGB", im.size, "white")).getbbox()
        pad = int(dpi * 2 / 72)
        bb = (max(bb[0] - pad, 0), max(bb[1] - pad, 0), min(bb[2] + pad, im.width), min(bb[3] + pad, im.height))
        flat.crop(bb).save(outdir / f"{name_}.png", dpi=(dpi, dpi))
