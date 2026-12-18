"""Export Figure 1 (arch) of the report as an SVG base layer for the animated website version.

    python tools/export_arch.py          (from docs/, or anywhere)

Re-draws the report's fig_arch (copied from dream-arena-report/make_figures.py, unchanged geometry) with a gid on
every artist that the page animates, replaces the photo / grid rasters by 1-px placeholders (the page fills them
live), and writes
    assets/arch/arch.svg       static base (text as paths, so it needs no web font)
    assets/arch/layout.json    gid lists, boxes in SVG user units (pt, y down, viewBox 0 0 504 291), arrow paths,
                               and the data the page plays (action chunks, joint states)
    assets/arch/arch.png       copy of the report figure (reduced-motion / failure fallback)
    assets/arch/arch-poster.webp  small (<= 150 KB) version of it, shown while the animated figure loads
    assets/arch/strip.mp4      real row (top) + dream row (bottom) of the validation replay eid 24, 804x352, 15 fps
    assets/arch/latents.png    latent-grid shading of every dream step of strip.mp4 (see export_latents)
The report folder is only read.
"""
import json, shutil, subprocess, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
WEB = HERE.parent
DA = WEB.parent
REP = DA / "dream-arena-report"
OUT = WEB / "assets" / "arch"
sys.path.insert(0, str(REP))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
import make_figures as MF
import figures_theme as TH
from figures_theme import C

plt.rcParams["svg.fonttype"] = "path"
plt.rcParams["image.composite_image"] = False     # one <image> per imshow, so each keeps its id
plt.rcParams["svg.hashsalt"] = "dream-arena"      # stable ids between runs
W_PT, H_PT = 504.0, 291.0

# ------------------------------------------------------------------ tagging
_seen = set()
LAY = {"vb": [W_PT, H_PT], "ids": {}, "boxes": {}, "arrows": {}, "pts": {}}


def _all(ax):
    return list(ax._children)          # creation order


def tag(ax, name, kinds=None):
    """gid every artist created since the last tag() call: name if one, name-0, name-1 ... if several.
    Returns the list of gids (in creation order)."""
    new = [a for a in _all(ax) if id(a) not in _seen]
    ids = []
    for i, a in enumerate(new):
        g = name if len(new) == 1 else f"{name}-{i}"
        a.set_gid(g); ids.append(g); _seen.add(id(a))
    LAY["ids"][name] = ids
    return ids



def box(name, x, y, w, h, **extra):
    """Record a box given in figure points (origin bottom-left) as SVG user units (y down)."""
    LAY["boxes"][name] = dict(x=round(x, 4), y=round(H_PT - y - h, 4), w=round(w, 4), h=round(h, 4), **extra)


def apts(pts):
    return [[round(float(px), 3), round(float(H_PT - py), 3)] for px, py in pts]


def arrow(ax, name, pts, **kw):
    TH.arrow(ax, pts, **kw)
    LAY["arrows"][name] = apts(pts)
    return tag(ax, "arr-" + name)



# ------------------------------------------------------------------ the figure (copy of make_figures.fig_arch)
def fig_arch():
    from PIL import Image
    crop, step_frame, lum_grid, dim, COLS = MF.crop, MF.step_frame, MF.lum_grid, MF.dim, MF.COLS
    RES = MF.RES
    TH.OUTLINE = True
    W, H = 7.0, 291 / 72
    fig, ax = TH.canvas(W, H)
    rp = RES / "final" / "replay_val" / "eid24.mp4"
    n0 = 75
    ctx = [step_frame(rp, n0 - k) for k in (3, 2, 1, 0)]
    nxt = step_frame(rp, n0 + 1)
    npz = np.load(RES / "final" / "ablate_ctxnoise0.2" / "eid1231.npz")
    pc = npz["policy_chunks"]
    rng = np.random.default_rng(3)

    PX0, PX1, PY0, PY1 = 4, 500, 92, 287
    TH.panel(ax, PX0, PY0, PX1 - PX0, PY1 - PY0, tab="World model  ·  one dream step"); tag(ax, "card-wm")
    TH.panel(ax, 4, 4, 146, 82, tab="Offline data"); tag(ax, "card-data")
    TH.panel(ax, 156, 4, 344, 82, tab="Policy in the loop"); tag(ax, "card-policy")

    rows = [("top", 210), ("left", 168), ("right", 126)]
    IH = 34.0
    head_y = 243
    HS = 7.8

    def vw(v):
        return IH * (COLS[v][1] - COLS[v][0]) / 176

    # A. past frames
    fx = 12
    TH.name(ax, fx, head_y, "Past 4 steps", "t−3 … t", "3 cameras, 15 Hz", size=HS); tag(ax, "h-past")
    for v, cy in rows:
        w = vw(v); x = fx + (62 - w) / 2; y = cy - IH / 2 - 3
        for k, f in enumerate(ctx):
            off = (3 - k) * 2.3
            hh = TH.img(ax, dim(crop(f, "dream", v), 0.55 if k < 3 else 0), x + off, y + off, w=w,
                        edge=C["edge2"] if k < 3 else C["cream2"], z=3 + k * 0.1, lw=0.45)[1]
            ids = tag(ax, f"past-{v}-{k}")          # [image, edge]
            box(f"past-{v}-{k}", x + off, y + off, w, hh, r=TH.R_IMG, img=ids[0], edge=ids[1])
        TH.T(ax, x + 2.6, y + 2.6, TH.track(MF.VNAME[v]), 6.1, "#F3EEE2", "semibold", z=4,
             bbox=dict(boxstyle="round,pad=0.2,rounding_size=0.4", fc="#121212", ec="none", alpha=0.75))
        tag(ax, f"chip-{v}")

    # B. encoder
    ex, ey0, ey1 = 86, 104, 230
    TH.trapezoid(ax, ex, ey0, 14, ey1 - ey0, narrow="right", ratio=0.66); tag(ax, "enc")
    TH.T(ax, ex + 6.6, (ey0 + ey1) / 2, TH.track("Cosmos encoder · frozen"), 6.1, C["cream2"], "semibold",
         ha="center", va="center", rotation=90, z=6); tag(ax, "enc-label")
    for v, cy in rows:
        w = vw(v); xr = fx + (62 - w) / 2 + w
        arrow(ax, f"cam-{v}", [(xr + 1.5, cy - 3), (ex - 0.8, cy - 3)], head=3.2, lw=0.6)

    # C. latent grids
    gx0, gx1 = 108, 170
    lat = {"top": (40, 22), "left": (22, 16), "right": (22, 16)}
    TH.panel(ax, gx0, 101, gx1 - gx0, 129, fc="none", ec=C["gold"], lw=0.7, ls=(0, (3, 2)), r=4, z=1)
    tag(ax, "noised-box")
    TH.name(ax, (gx0 + gx1) / 2 + 3, head_y, "Latents", None, "16 channels", ha="center", size=HS); tag(ax, "h-lat")
    lat_box = {}
    for v, cy in rows:
        nx, ny = lat[v]
        gh = 21.0; gw = gh * nx / ny
        x0 = (gx0 + gx1) / 2 - gw / 2 - 3
        y0 = cy - gh / 2 + 1.5
        for k in range(4):
            off = (3 - k) * 2.0
            vals = lum_grid(crop(ctx[k], "dream", v), nx, ny)
            if k < 3:
                vals = vals * 0.45
            TH.grid(ax, x0 + off, y0 + off, gw, gh, nx // 2, ny // 2, vals=None if k < 3 else vals,
                    lw=0.2, z=3 + k * 0.1, frame_lw=0.4)
            if k < 3:
                ax.add_patch(Rectangle((x0 + off, y0 + off), gw, gh, fc=C["panel2"], ec=C["edge2"], lw=0.4,
                                       zorder=3 + k * 0.1))
            ids = tag(ax, f"lat-{v}-{k}")
            box(f"lat-{v}-{k}", x0 + off, y0 + off, gw, gh, nx=nx, ny=ny, img=ids[0] if k == 3 else None)
        lat_box[v] = (x0, y0, gw, gh)
        TH.T(ax, x0 + gw / 2, y0 - 2.8, f"{ny}×{nx}", 6.4, C["muted"], ha="center", va="top", z=6)
        tag(ax, f"lat-{v}-label")
        arrow(ax, f"enc-{v}", [(ex + 14.5, cy - 3), (x0 - 1.2, cy - 3)], head=3.0, lw=0.55)
    TH.T(ax, (gx0 + gx1) / 2, 101, "noised past", 6.4, C["gold"], ha="center", va="center", z=6,
         bbox=dict(fc=C["panel"], ec="none", pad=1.2)); tag(ax, "noised-label")

    # D. token column
    tx, tw_ = 186, 7.0
    ty0, ty1 = 113, 229
    TH.name(ax, tx + tw_ / 2 + 4, head_y, "Tokens", None, "≈1,985", ha="center", size=HS); tag(ax, "h-tok")
    segs = [("top", 220), ("left", 88), ("right", 88)]
    tot = sum(n for _, n in segs)
    y = ty1; seg_y = {}
    toks = []
    for v, n in segs:
        h = (ty1 - ty0) * n / tot
        seg_y[v] = (y - h, y)
        for k in range(5):
            ya, yb = y - h * k / 5, y - h * (k + 1) / 5
            col = C["amber"] if k == 4 else C["teal"]
            nl = max(3, int((ya - yb) / 1.3))
            for j in range(nl):
                yy = ya - (j + 0.5) * (ya - yb) / nl
                r_ = rng.random()
                TH.line(ax, [(tx, yy), (tx + tw_, yy)], col, 0.55, z=4, alpha=(0.35 + 0.55 * r_))
                g = tag(ax, f"tok-{v}-{k}-{j}")[0]
                toks.append(dict(id=g, seg=v, band=k, next=k == 4, y=round(H_PT - yy, 3), a=round(0.35 + 0.55 * r_, 3)))
        y -= h
        if v != "right":
            TH.line(ax, [(tx - 1.6, y), (tx + tw_ + 1.6, y)], C["cream2"], 0.45, z=5); tag(ax, f"tok-sep-{v}")
    LAY["tokens"] = toks
    TH.box(ax, tx, 102, tw_, 8, fc=C["panel2"], ec=C["lavender"], lw=0.5, r=1, z=4)
    for j in range(4):
        TH.line(ax, [(tx + 1.2, 103.6 + j * 1.6), (tx + tw_ - 1.2, 103.6 + j * 1.6)], C["lavender"], 0.6, z=5, alpha=1.0)
    tag(ax, "tok-sa")
    box("tok-sa", tx, 102, tw_, 8)
    ax.add_patch(Rectangle((tx, ty0), tw_, ty1 - ty0, fill=False, ec=C["edge2"], lw=0.45, zorder=5)); tag(ax, "tok-frame")
    box("tok", tx, ty0, tw_, ty1 - ty0)
    for v, cy in rows:
        a, b = seg_y[v]
        x0, y0, gw, gh = lat_box[v]
        xs_ = x0 + gw + 6.5
        arrow(ax, f"lat-{v}", [(xs_, cy - 3), (176, cy - 3), (176, (a + b) / 2), (tx - 1.0, (a + b) / 2)], head=3.0,
              lw=0.55)
    lx = tx + tw_ + 3.2
    TH.T(ax, lx, seg_y["top"][1] - 4, "past", 6.4, C["teal"], z=6, va="top"); tag(ax, "tok-past-label")
    a, b = seg_y["top"]
    TH.T(ax, lx, a + (b - a) / 10, "next", 6.4, C["amber"], z=6, va="center"); tag(ax, "tok-next-label")
    TH.T(ax, lx, 106, "state,\naction", 6.4, C["lavender"], z=6, va="center", linespacing=0.95); tag(ax, "tok-sa-label")

    # E. transformer
    bx, by, bw, bh = 236, 134, 74, 90
    TH.name(ax, bx + bw / 2 + 2, head_y, "Diffusion transformer", None, "174M parameters · 16 layers",
            ha="center", size=HS); tag(ax, "h-dit")
    for k in (3, 2, 1):
        TH.box(ax, bx + k * 2.4, by + k * 2.4, bw, bh, fc=C["panel2"], ec=C["edge2"], lw=0.45, r=3,
               z=2 + 0.1 * (3 - k))
        tag(ax, f"dit-layer-{k}")
    TH.box(ax, bx, by, bw, bh, fc=C["panel2"], ec=C["cream2"], lw=0.7, r=3, z=3); tag(ax, "dit-front")
    box("dit", bx, by, bw, bh)
    TH.T(ax, bx + bw + 9.5, by + bh - 14, "×16", 6.6, C["cream2"], "semibold", ha="left", va="center", z=6)
    tag(ax, "dit-x16")
    n = 7
    xs = np.linspace(bx + 10, bx + bw - 10, n)
    yb_, yt_ = by + 50, by + 70
    for i in range(n):
        for j in range(n):
            TH.line(ax, [(xs[i], yb_), (xs[j], yt_)], C["cream2"], 0.3, z=4, alpha=0.4)
    tag(ax, "att")
    for xi in xs:
        for yy in (yb_, yt_):
            ax.add_patch(Circle((xi, yy), 1.7, fc=C["panel2"], ec=C["cream"], lw=0.55, zorder=5))
    tag(ax, "node")
    LAY["pts"]["nodes"] = apts([(xi, yy) for xi in xs for yy in (yb_, yt_)])
    TH.T(ax, bx + bw / 2, by + bh - 7, TH.track("Attention"), 6.4, C["cream2"], "semibold", ha="center",
         va="center", z=6); tag(ax, "att-label")
    TH.T(ax, bx + bw / 2, yb_ - 6.5, "across views and steps", 6.4, C["muted"], ha="center", va="center", z=6)
    tag(ax, "att-sub")
    TH.line(ax, [(bx + 6, by + 35), (bx + bw - 6, by + 35)], C["edge"], 0.5, z=4); tag(ax, "dit-sep")
    TH.net_glyph(ax, bx + bw / 2 + 12, by + 18, s=0.8, layers=(3, 4, 3), z=5); tag(ax, "mlp")
    TH.T(ax, bx + 9, by + 18, TH.track("MLP"), 6.4, C["cream2"], "semibold", ha="left", va="center", z=6)
    tag(ax, "mlp-label")
    arrow(ax, "tok", [(tx + tw_ + 22, 171), (bx - 1, 171)], head=3.6)

    cy0 = 114
    cxs = [(bx + 10, "t", "flow time"), (bx + 37, "s", "noise"), (bx + 64, "a", "action")]
    for cx, sym, lab in cxs:
        ax.add_patch(Circle((cx, cy0), 4.8, fc=C["panel2"], ec=C["lavender"] if sym == "a" else C["cream2"],
                            lw=0.6, zorder=5))
        TH.T(ax, cx, cy0 + 0.2, f"${sym}$", 7.0, C["cream"], ha="center", va="center", z=6)
        TH.line(ax, [(cx, cy0 + 4.8), (cx, 124)], C["cream2"], 0.55, z=4)
        if sym == "a":
            TH.T(ax, cx + 6.8, cy0, lab, 6.4, C["muted"], ha="left", va="center", z=6)
        else:
            TH.T(ax, cx, cy0 - 6.4, lab, 6.4, C["muted"], ha="center", va="top", z=6)
        tag(ax, f"cond-{sym}")                     # [circle, symbol, stem, label]
        LAY["pts"][f"cond-{sym}"] = apts([(cx, cy0)])[0]
    TH.line(ax, [(cxs[0][0], 124), (cxs[2][0], 124)], C["cream2"], 0.55, z=4); tag(ax, "cond-bus")
    arrow(ax, "adaln", [(bx + bw / 2, 124), (bx + bw / 2, by - 0.8)], head=3.0, lw=0.6)
    TH.T(ax, bx + bw / 2 + 3, 129.2, "AdaLN", 6.4, C["cream2"], "semibold", va="center", z=6); tag(ax, "adaln-label")

    # F. flow sampling
    sx = 332
    gwn, ghn = 25, 13.75
    TH.name(ax, sx + 23, head_y, "Flow sampling", None, "8 Euler steps", ha="center", size=HS); tag(ax, "h-flow")
    arrow(ax, "v", [(bx + bw + 9, 182), (sx - 1, 182)], head=3.6)
    TH.T(ax, (bx + bw + 9 + sx) / 2, 184.5, "$v$", 6.8, C["cream2"], ha="center", va="bottom", z=6); tag(ax, "v-label")
    TH.grid(ax, sx, 175, gwn, ghn, 20, 11, vals=rng.random((22, 40)), lw=0.0, z=3, frame_lw=0.4,
            cmap=matplotlib.colors.LinearSegmentedColormap.from_list("n", [C["panel2"], C["amber"]]))
    ids = tag(ax, "noise"); box("noise", sx, 175, gwn, ghn, nx=40, ny=22, img=ids[0])
    TH.T(ax, sx + gwn / 2, 172, "noise", 6.4, C["amber"], ha="center", va="top", z=6); tag(ax, "noise-label")
    TH.grid(ax, sx + 42, 175, gwn, ghn, 20, 11, vals=lum_grid(crop(nxt, "dream", "top"), 40, 22), lw=0.0, z=3,
            frame_lw=0.4)
    ids = tag(ax, "next"); box("next", sx + 42, 175, gwn, ghn, nx=40, ny=22, img=ids[0])
    TH.T(ax, sx + 42 + gwn / 2, 172, "next", 6.4, C["teal"], ha="center", va="top", z=6); tag(ax, "next-label")
    px = np.linspace(sx + gwn / 2, sx + 42 + gwn / 2, 9)
    py = 203 + 9 * np.sin(np.linspace(0, np.pi, 9))
    TH.line(ax, np.c_[px, py], C["muted"], 0.55, ls=(0, (1.4, 1.4)), z=4); tag(ax, "arc")
    for i, (xx, yy) in enumerate(zip(px, py)):
        col = matplotlib.colors.to_hex(np.array(matplotlib.colors.to_rgb(C["amber"])) * (1 - i / 8)
                                       + np.array(matplotlib.colors.to_rgb(C["teal"])) * (i / 8))
        ax.add_patch(Circle((xx, yy), 1.8, fc=col, ec="none", zorder=5)); tag(ax, f"dot-{i}")
    LAY["pts"]["dots"] = apts(np.c_[px, py])
    arrow(ax, "t1", [(px[0], 199.5), (px[0], 190.0)], head=2.8, lw=0.5, color=C["muted"])
    arrow(ax, "t0", [(px[-1], 199.5), (px[-1], 190.0)], head=2.8, lw=0.5, color=C["muted"])
    TH.T(ax, px[0] - 2.5, 205, "$t$=1", 6.4, C["muted"], ha="right", va="center", z=6); tag(ax, "t1-label")
    TH.T(ax, px[-1] + 2.5, 205, "$t$=0", 6.4, C["muted"], ha="left", va="center", z=6); tag(ax, "t0-label")
    arrow(ax, "state-head", [(bx + bw + 9, 146), (sx - 1, 146)], head=3.6)
    ds = npz["dream_state"][:, :12]
    stn = (ds[96] - ds.min(0)) / (np.ptp(ds, 0) + 1e-6)
    TH.grid(ax, sx, 141.5, 67, 9, 15, 1, vals=np.r_[stn, [0.1] * 3][None], lw=0.3, z=3, frame_lw=0.4,
            cmap=matplotlib.colors.LinearSegmentedColormap.from_list("l", [C["panel2"], C["lavender"]]))
    ids = tag(ax, "state"); box("state", sx, 141.5, 67, 9, nx=15, ny=1, img=ids[0])
    TH.T(ax, sx, 137.5, "next joint state", 6.4, C["lavender"], va="top", z=6); tag(ax, "state-label")

    # G. decoder + dreamed frames
    dx = 416
    arrow(ax, "next", [(sx + 42 + gwn + 0.8, 182), (dx - 0.8, 182)], head=3.2)
    TH.trapezoid(ax, dx, ey0, 14, ey1 - ey0, narrow="left", ratio=0.66); tag(ax, "dec")
    TH.T(ax, dx + 7.4, (ey0 + ey1) / 2, TH.track("Cosmos decoder · frozen"), 6.1, C["cream2"], "semibold",
         ha="center", va="center", rotation=90, z=6); tag(ax, "dec-label")
    ox = 437
    TH.name(ax, ox + 29, head_y, "Dream", "t+1", "generated frames", ha="center", size=HS); tag(ax, "h-dream")
    for v, cy in rows:
        w = vw(v); x = ox + (58 - w) / 2 if v != "top" else ox
        w = w if v != "top" else 58
        arrow(ax, f"dec-{v}", [(dx + 14.5, cy - 3), (x - 1, cy - 3)], head=3.0, lw=0.55)
        hh = w * 176 / (COLS[v][1] - COLS[v][0])
        TH.img(ax, crop(nxt, "dream", v), x, cy - 3 - hh / 2, w=w, edge=C["amber"], lw=0.8, z=4)
        ids = tag(ax, f"dream-{v}")
        box(f"dream-{v}", x, cy - 3 - hh / 2, w, hh, r=TH.R_IMG, img=ids[0], edge=ids[1])

    # loop
    LY = 261
    lxr = 406
    arrow(ax, "loop", [(lxr, 182), (lxr, LY), (gx0 + 8, LY), (gx0 + 8, 229.8)], color=C["amber"], lw=0.8,
          ls=(0, (3, 2)), head=3.8)
    TH.T(ax, (gx0 + lxr) / 2 + 10, LY, "the new step joins the context, and the model steps again: 15 times per dreamed second",
         6.3, C["amber"], ha="center", va="center", z=6, bbox=dict(fc=C["panel"], ec="none", pad=2.4))
    tag(ax, "loop-label")

    # bottom
    B_TOP = 58.0
    B_LOW = 12.0
    TH.name(ax, 12, B_TOP, "1,276 episodes", "10.5 h",
            "teleoperation (1,242) and X-VLA\nrollouts on the robot (34);\n3 cameras and the joint state, 15 Hz",
            size=8.2, desc_gap=5.0); tag(ax, "data-text")
    x0, L = 12, 130
    for n_, col, nm in ((1149, C["blue"], "train"), (93, C["val"], "val"), (34, C["pink"], "held")):
        w = max(L * n_ / 1276, 1.8)
        ax.add_patch(Rectangle((x0, 20.5), w, 4.5, fc=col, zorder=4, **MF.bar_edge())); tag(ax, f"split-{nm}")
        box(f"split-{nm}", x0, 20.5, w, 4.5); x0 += w + 0.9
    TH.T(ax, 12, B_LOW, "train 1,149", 6.4, C["blue"], z=6)
    TH.T(ax, 98, B_LOW, "val 93", 6.4, C["val"], ha="right", z=6)
    TH.T(ax, 142, B_LOW, "held out 34", 6.4, C["pink"], ha="right", z=6); tag(ax, "split-labels")
    arrow(ax, "train", [(132, 70), (132, PY0 - 0.6)], head=3.4, color=C["muted"], lw=0.8)
    TH.T(ax, 128.5, 72.5, TH.track("Train"), 6.1, C["cream2"], "semibold", ha="right", va="center", z=6)
    tag(ax, "train-label")

    vx, vy, vw_, vh = 428, 12, 64, 52
    TH.box(ax, vx, vy, vw_, vh, fc=C["panel2"], ec=C["lavender"], lw=0.8, r=3, z=3); tag(ax, "xvla-box")
    box("xvla", vx, vy, vw_, vh)
    TH.net_glyph(ax, vx + 32, vy + 36, s=0.78, layers=(3, 4, 3), color=C["lavender"], z=5); tag(ax, "xvla-net")
    TH.T(ax, vx + 32, vy + 17, "X-VLA", 8.2, C["cream"], "bold", ha="center", va="baseline", z=6)
    TH.T(ax, vx + 32, vy + 8, "frozen policy", 6.4, C["cream2"], ha="center", va="baseline", z=6); tag(ax, "xvla-text")
    arrow(ax, "frames", [(ox + 52, 126 - 3 - 17.6), (ox + 52, vy + vh + 0.8)], head=3.4, color=C["amber"], lw=0.8)
    TH.T(ax, ox + 49.5, 79, "frames", 6.4, C["amber"], ha="right", va="center", z=6); tag(ax, "frames-label")
    arrow(ax, "state", [(sx + 67.5, 146), (sx + 73, 146), (sx + 73, 77), (vx + 14, 77), (vx + 14, vy + vh + 0.8)],
          head=3.2, color=C["lavender"], lw=0.65)
    TH.T(ax, sx + 70, 80.5, "state", 6.4, C["lavender"], ha="right", va="center", z=6); tag(ax, "state2-label")
    hx, hy, hw, hh = 336, 21, 80, 28.5
    arrow(ax, "chunk", [(vx - 0.5, hy + hh / 2), (hx + hw + 1.2, hy + hh / 2)], head=3.4, color=C["lavender"])
    a = pc[3][:, :12]
    allc = pc[:, :, :12].reshape(-1, 12)
    an = (a - allc.min(0)) / (np.ptp(allc, 0) + 1e-6)
    TH.grid(ax, hx, hy, hw, hh, 32, 12, vals=an.T, lw=0.12, z=3, frame_lw=0.45,
            cmap=matplotlib.colors.LinearSegmentedColormap.from_list("a", [C["panel2"], C["lavender"], "#F1ECFF"]))
    ids = tag(ax, "chunk"); box("chunk", hx, hy, hw, hh, nx=32, ny=12, img=ids[0])
    TH.name(ax, hx, B_TOP, "Action chunk", "32 × 12 joints", size=8.2); tag(ax, "chunk-title")
    TH.T(ax, hx, B_LOW, "all 32 played, then a new chunk", 6.4, C["muted"], z=6); tag(ax, "chunk-sub")
    ax_x = cxs[2][0]
    jy, py_ = 30.0, 42.0
    cl, cr = (ax_x - 9, jy), (ax_x + 9, jy)
    TH.line(ax, [(hx - 0.5, jy), cr], C["lavender"], 0.8, z=4); tag(ax, "sw-cl-line")
    LAY["arrows"]["sw-cl-line"] = apts([(hx - 0.5, jy), cr])
    TH.T(ax, hx - 2.5, jy - 2.6, "closed loop", 6.4, C["lavender"], ha="right", va="top", z=6); tag(ax, "sw-cl-label")
    TH.line(ax, [(162, jy), cl], C["blue"], 0.8, z=4); tag(ax, "sw-rp-line")
    LAY["arrows"]["sw-rp-line"] = apts([(162, jy), cl])
    TH.T(ax, 164, jy - 2.6, "replay: the recorded actions", 6.4, C["blue"], va="top", z=6); tag(ax, "sw-rp-label")
    TH.line(ax, [(ax_x, py_), cr], C["lavender"], 0.9, z=5); tag(ax, "sw-arm-cl")
    TH.line(ax, [(ax_x, py_), cl], C["blue"], 0.7, ls=(0, (1.6, 1.4)), z=5); tag(ax, "sw-arm-rp")
    for p_, col, nm in ((cl, C["blue"], "rp"), (cr, C["lavender"], "cl")):
        ax.add_patch(Circle(p_, 1.8, fc=C["panel"], ec=col, lw=0.8, zorder=6)); tag(ax, f"sw-node-{nm}")
    ax.add_patch(Circle((ax_x, py_), 2.0, fc=C["cream"], ec="none", zorder=6)); tag(ax, "sw-pivot")
    LAY["pts"]["sw"] = apts([(ax_x, py_), cl, cr])
    arrow(ax, "action", [(ax_x, py_ + 2), (ax_x, cy0 - 5.4)], head=3.6, color=C["lavender"], lw=0.85)
    TH.T(ax, ax_x - 3.5, 62, "action", 6.4, C["lavender"], ha="right", va="center", z=6); tag(ax, "action-label")
    arrow(ax, "action-tok", [(ax_x, 95.5), (tx + tw_ / 2, 95.5), (tx + tw_ / 2, 101.2)], head=2.8,
          color=C["lavender"], lw=0.55)
    TH.T(ax, 164, B_TOP, "No robot in the loop", 8.2, C["cream"], "bold", z=6)
    TH.T(ax, 164, B_TOP - 5.0, "X-VLA only ever sees generated\nframes and predicted states", 6.4, C["muted"], va="top",
         z=6, linespacing=1.15); tag(ax, "policy-text")

    TH.OUTLINE = False
    # data the page plays (normalised exactly like the figure)
    allc = pc[:, :, :12]
    chn = (allc - allc.reshape(-1, 12).min(0)) / (np.ptp(allc.reshape(-1, 12), 0) + 1e-6)
    LAY["chunks"] = np.rint(chn[:10] * 100).astype(int).tolist()          # 10 chunks x 32 actions x 12 joints, 0-100
    stn_all = (ds - ds.min(0)) / (np.ptp(ds, 0) + 1e-6)
    LAY["states"] = np.rint(stn_all[:300] * 100).astype(int).tolist()     # 300 steps x 12 joints, 0-100
    LAY["src"] = dict(chunks="results/final/ablate_ctxnoise0.2/eid1231.npz policy_chunks[:10, :, :12] (normalised over all 29 chunks)",
                      states="same npz, dream_state[:300, :12]", chunk_shown_in_report=3,
                      video="results/final/replay_val/eid24.mp4 (validation replay, recorded actions)")
    LAY["colors"] = dict(seq=C["seq"], panel2=C["panel2"], amber=C["amber"], teal=C["teal"],
                         lavender=C["lavender"], lav_hi="#F1ECFF", cream=C["cream"], panel=C["panel"])

    # live rasters -> tiny placeholders (the page fills them in)
    live = [b["img"] for b in LAY["boxes"].values() if b.get("img")]
    for a in ax.images:
        if a.get_gid() in live:
            arr = a.get_array()
            a.set_data(np.full((2, 2, 3), 0x22, np.uint8) if arr.ndim == 3 else np.zeros((2, 2)))
    fig.savefig(OUT / "arch.svg", transparent=True)
    plt.close(fig)


def export_video():
    src = DA / "videos" / "showcase" / "05_replay_dream_vs_real_val_eid24.mp4"
    # real row y 214-389 on top, dream row y 18-193 below; columns x 0-803
    vf = "[0:v]crop=804:176:0:214[r];[0:v]crop=804:176:0:18[d];[r][d]vstack=inputs=2,format=yuv420p[o]"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-filter_complex", vf, "-map", "[o]", "-an",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "25", "-g", "30", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(OUT / "strip.mp4")], check=True)


def export_latents(step_frames=12):
    """Latent-grid shading of every dream step of strip.mp4, precomputed so the page never reads pixels back from
    the video (a GPU readback stalls the main thread for 5-90 ms). Same pooling as the report's lum_grid
    (luminance, box-pooled to the latent grid size, min-max normalised; the page maps g to 0.15 + 0.8 g).
    Step n uses frame 12 n for the three real views (what the tiles show at the step boundary) and frame
    12 (n + 1) for the dream top view (the frame the flow sample lands as).
    Writes assets/arch/latents.png: 8-bit grey, 124 px wide, 22 rows per step:
    [ top 40x22 | left 22x16 | right 22x16 | dream top 40x22 ]; values are g * 255."""
    from PIL import Image
    W, H = 804, 352
    proc = subprocess.run(["ffmpeg", "-v", "error", "-i", str(OUT / "strip.mp4"), "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-"], check=True, capture_output=True)
    frames = np.frombuffer(proc.stdout, np.uint8).reshape(-1, H, W, 3)
    nf = len(frames)
    steps = nf // step_frames
    src = {"top": (0, 320), "left": (320, 242), "right": (562, 242)}
    regions = [("top", 0, 40, 22, 0), ("left", 0, 22, 16, 0), ("right", 0, 22, 16, 0), ("top", 176, 40, 22, 1)]
    out = np.zeros((steps * 22, sum(r[2] for r in regions)), np.uint8)
    for n in range(steps):
        x = 0
        for view, sy, nx, ny, nxt in regions:
            f = frames[(n + nxt) * step_frames % nf]
            sx, sw = src[view]
            im = Image.fromarray(f[sy:sy + 176, sx:sx + sw]).convert("L").resize((nx, ny), Image.BOX)
            g = np.asarray(im, float) / 255
            g = (g - g.min()) / (g.max() - g.min() + 1e-6)
            out[n * 22:n * 22 + ny, x:x + nx] = np.round(g * 255).astype(np.uint8)
            x += nx
    Image.fromarray(out, "L").save(OUT / "latents.png", optimize=True)


def export_poster(width=1400, budget=150 * 1024):
    """Small WebP of the report figure, shown while the animated version loads (arch.png, ~1 MB, is only
    fetched for the static / reduced-motion fallback)."""
    from PIL import Image
    im = Image.open(OUT / "arch.png").convert("RGB")
    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    for q in (82, 76, 70, 62, 55):
        im.save(OUT / "arch-poster.webp", "WEBP", quality=q, method=6)
        if (OUT / "arch-poster.webp").stat().st_size <= budget:
            break


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fig_arch()
    (OUT / "layout.json").write_text(json.dumps(LAY, separators=(",", ":")), encoding="utf-8")
    shutil.copy(REP / "figures" / "arch.png", OUT / "arch.png")
    export_poster()
    if "--no-video" not in sys.argv:
        export_video()
    export_latents()
    for p in sorted(OUT.iterdir()):
        print(f"{p.name:14s} {p.stat().st_size / 1024:8.1f} KB")
