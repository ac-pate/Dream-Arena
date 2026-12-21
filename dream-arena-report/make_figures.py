"""Builds every figure of the report from the files in results/.

    python make_figures.py                 # all figures, dark (figures/) and light (figures_light/)
    python make_figures.py arch data       # only some figures
    python make_figures.py --theme dark    # only one theme
    python make_figures.py --theme white   # white-background variant (figures_white/), built only on request

Needs matplotlib, numpy, pillow and ffmpeg on PATH. The visual system (palette, fonts, helpers, theme switch)
lives in figures_theme.py; the font is Source Sans 3 (OFL) from figures/fonts/.
"""
import json, math, subprocess, io, collections, sys, functools
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyBboxPatch
from PIL import Image, ImageFilter

import figures_theme as TH
from figures_theme import C, LW, LW_THIN

ROOT = Path(__file__).parent
RES = ROOT.parent / "results"   # Dream Arena\results (sibling of report\)
OUT = {"dark": ROOT / "figures", "light": ROOT / "figures_light", "white": ROOT / "figures_white"}


# ---------------------------------------------------------------- video helpers
@functools.lru_cache(maxsize=256)
def _frame(mp4, t):
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.4f}", "-i", str(mp4), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(out)).convert("RGB")


def frame(mp4, t):
    """One frame of a result video at time t (s) as a PIL image (816x400: dream row above real row)."""
    return _frame(str(mp4), float(t))


def step_frame(mp4, n):
    """Frame of dream step n (videos are 15 fps, frame n shows step n)."""
    return frame(mp4, (n + 0.5) / 15)


ROWS = {"dream": (20, 195), "real": (214, 389)}
COLS = {"top": (0, 320), "left": (320, 562), "right": (562, 804)}
VIEWS = ("top", "left", "right")
VNAME = {"top": "Top", "left": "Left wrist", "right": "Right wrist"}


def crop(im, row, view):
    (y0, y1), (x0, x1) = ROWS[row], COLS[view]
    return im.crop((x0, y0, x1, y1))


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0, c - h), min(1, c + h)


def jsonl(p):
    rows = []
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if line.startswith("{"):
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return rows


def lum_grid(pil, nx, ny):
    """Illustrative latent-grid shading: the frame's luminance pooled to the latent grid size."""
    g = np.asarray(pil.convert("L").resize((nx, ny), Image.BOX), float) / 255
    g = (g - g.min()) / (g.max() - g.min() + 1e-6)
    return 0.15 + 0.8 * g


# ================================================================ Figure 1: system overview
def dim(pil, f):
    """Blend an image towards the page colour (for frames at the back of a stack)."""
    bg = Image.new("RGB", pil.size, C["panel"])
    return Image.blend(pil, bg, f)


def bar_edge():
    """White variant: a very thin dark border on solid colour bars; none on dark cards."""
    return dict(ec=C["cream"], lw=0.3) if TH.THEME == "white" else dict(ec="none")


def fig_arch():
    TH.OUTLINE = True
    W, H = 7.0, 291 / 72
    fig, ax = TH.canvas(W, H)
    rp = RES / "final" / "replay_val" / "eid24.mp4"
    n0 = 75                                   # last context step (5 s into a validation replay)
    ctx = [step_frame(rp, n0 - k) for k in (3, 2, 1, 0)]
    nxt = step_frame(rp, n0 + 1)
    npz = np.load(RES / "final" / "ablate_ctxnoise0.2" / "eid1231.npz")
    pc = npz["policy_chunks"]
    rng = np.random.default_rng(3)

    # ------------------------------------------------ panels
    PX0, PX1, PY0, PY1 = 4, 500, 92, 287
    TH.panel(ax, PX0, PY0, PX1 - PX0, PY1 - PY0, tab="World model  ·  one dream step")
    TH.panel(ax, 4, 4, 146, 82, tab="Offline data")
    TH.panel(ax, 156, 4, 344, 82, tab="Policy in the loop")

    rows = [("top", 210), ("left", 168), ("right", 126)]
    IH = 34.0
    head_y = 243
    HS = 7.8                                      # column title size

    def vw(v):
        return IH * (COLS[v][1] - COLS[v][0]) / 176

    # ------------------------------------------------ A. past frames (stacked planes)
    fx = 12
    TH.name(ax, fx, head_y, "Past 4 steps", "t−3 … t", "3 cameras, 15 Hz", size=HS)
    for v, cy in rows:
        w = vw(v); x = fx + (62 - w) / 2; y = cy - IH / 2 - 3
        for k, f in enumerate(ctx):
            off = (3 - k) * 2.3
            TH.img(ax, dim(crop(f, "dream", v), 0.55 if k < 3 else 0), x + off, y + off, w=w,
                   edge=C["edge2"] if k < 3 else C["cream2"], z=3 + k * 0.1, lw=0.45)
        TH.T(ax, x + 2.6, y + 2.6, TH.track(VNAME[v]), 6.1, "#F3EEE2", "semibold", z=4,
             bbox=dict(boxstyle="round,pad=0.2,rounding_size=0.4", fc="#121212", ec="none", alpha=0.75))

    # ------------------------------------------------ B. encoder (one tall glyph for all views)
    ex, ey0, ey1 = 86, 104, 230
    TH.trapezoid(ax, ex, ey0, 14, ey1 - ey0, narrow="right", ratio=0.66)
    TH.T(ax, ex + 6.6, (ey0 + ey1) / 2, TH.track("Cosmos encoder · frozen"), 6.1, C["cream2"], "semibold",
         ha="center", va="center", rotation=90, z=6)
    for v, cy in rows:
        w = vw(v); xr = fx + (62 - w) / 2 + w
        TH.arrow(ax, [(xr + 1.5, cy - 3), (ex - 0.8, cy - 3)], head=3.2, lw=0.6)

    # ------------------------------------------------ C. latent grids, noised context (gold dashed group)
    gx0, gx1 = 108, 170
    lat = {"top": (40, 22), "left": (22, 16), "right": (22, 16)}
    TH.panel(ax, gx0, 101, gx1 - gx0, 129, fc="none", ec=C["gold"], lw=0.7, ls=(0, (3, 2)), r=4, z=1)
    TH.name(ax, (gx0 + gx1) / 2 + 3, head_y, "Latents", None, "16 channels", ha="center", size=HS)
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
        lat_box[v] = (x0, y0, gw, gh)
        TH.T(ax, x0 + gw / 2, y0 - 2.8, f"{nx}×{ny}", 6.4, C["muted"], ha="center", va="top", z=6)
        TH.arrow(ax, [(ex + 14.5, cy - 3), (x0 - 1.2, cy - 3)], head=3.0, lw=0.55)
    TH.T(ax, (gx0 + gx1) / 2, 101, "noised past", 6.4, C["gold"], ha="center", va="center", z=6,
         bbox=dict(fc=C["panel"], ec="none", pad=1.2))

    # ------------------------------------------------ D. token column
    tx, tw_ = 186, 7.0
    ty0, ty1 = 113, 229
    TH.name(ax, tx + tw_ / 2 + 4, head_y, "Tokens", None, "≈1,985", ha="center", size=HS)
    segs = [("top", 220), ("left", 88), ("right", 88)]
    tot = sum(n for _, n in segs)
    y = ty1; seg_y = {}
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
                TH.line(ax, [(tx, yy), (tx + tw_, yy)], col, *((0.75, ) if TH.THEME == "white" else (0.55, )), z=4,
                        alpha=(0.72 + 0.28 * r_) if TH.THEME == "white" else (0.35 + 0.55 * r_))
        y -= h
        if v != "right":
            TH.line(ax, [(tx - 1.6, y), (tx + tw_ + 1.6, y)], C["cream2"], 0.45, z=5)
    TH.box(ax, tx, 102, tw_, 8, fc=C["panel2"], ec=C["lavender"], lw=0.5, r=1, z=4)
    for j in range(4):
        TH.line(ax, [(tx + 1.2, 103.6 + j * 1.6), (tx + tw_ - 1.2, 103.6 + j * 1.6)], C["lavender"], 0.6, z=5, alpha=1.0)
    ax.add_patch(Rectangle((tx, ty0), tw_, ty1 - ty0, fill=False, ec=C["edge2"], lw=0.45, zorder=5))
    for v, cy in rows:
        a, b = seg_y[v]
        x0, y0, gw, gh = lat_box[v]
        xs_ = x0 + gw + 6.5
        TH.arrow(ax, [(xs_, cy - 3), (176, cy - 3), (176, (a + b) / 2), (tx - 1.0, (a + b) / 2)], head=3.0,
                 lw=0.55)
    lx = tx + tw_ + 3.2
    TH.T(ax, lx, seg_y["top"][1] - 4, "past", 6.4, C["teal"], z=6, va="top")
    a, b = seg_y["top"]
    TH.T(ax, lx, a + (b - a) / 10, "next", 6.4, C["amber"], z=6, va="center")
    TH.T(ax, lx, 106, "state,\naction", 6.4, C["lavender"], z=6, va="center", linespacing=0.95)

    # ------------------------------------------------ E. transformer
    bx, by, bw, bh = 236, 134, 74, 90
    TH.name(ax, bx + bw / 2 + 2, head_y, "Diffusion transformer", None, "174M parameters · 16 layers",
            ha="center", size=HS)
    for k in (3, 2, 1):
        TH.box(ax, bx + k * 2.4, by + k * 2.4, bw, bh, fc=C["panel2"], ec=C["edge2"], lw=0.45, r=3,
               z=2 + 0.1 * (3 - k))
    TH.box(ax, bx, by, bw, bh, fc=C["panel2"], ec=C["cream2"], lw=0.7, r=3, z=3)
    TH.T(ax, bx + bw + 9.5, by + bh - 14, "×16", 6.6, C["cream2"], "semibold", ha="left", va="center", z=6)
    n = 7
    xs = np.linspace(bx + 10, bx + bw - 10, n)
    yb_, yt_ = by + 50, by + 70
    for i in range(n):
        for j in range(n):
            TH.line(ax, [(xs[i], yb_), (xs[j], yt_)], C["cream2"], 0.3, z=4, alpha=0.4)
    for xi in xs:
        for yy in (yb_, yt_):
            ax.add_patch(Circle((xi, yy), 1.7, fc=C["panel2"], ec=C["cream"], lw=0.55, zorder=5))
    TH.T(ax, bx + bw / 2, by + bh - 7, TH.track("Attention"), 6.4, C["cream2"], "semibold", ha="center",
         va="center", z=6)
    TH.T(ax, bx + bw / 2, yb_ - 6.5, "across views and steps", 6.4, C["muted"], ha="center", va="center", z=6)
    TH.line(ax, [(bx + 6, by + 35), (bx + bw - 6, by + 35)], C["edge"], 0.5, z=4)
    TH.net_glyph(ax, bx + bw / 2 + 12, by + 18, s=0.8, layers=(3, 4, 3), z=5)
    TH.T(ax, bx + 9, by + 18, TH.track("MLP"), 6.4, C["cream2"], "semibold", ha="left", va="center", z=6)
    TH.arrow(ax, [(tx + tw_ + 22, 171), (bx - 1, 171)], head=3.6)

    # conditioning t, s, a -> AdaLN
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
    TH.line(ax, [(cxs[0][0], 124), (cxs[2][0], 124)], C["cream2"], 0.55, z=4)
    TH.arrow(ax, [(bx + bw / 2, 124), (bx + bw / 2, by - 0.8)], head=3.0, lw=0.6)
    TH.T(ax, bx + bw / 2 + 3, 129.2, "AdaLN", 6.4, C["cream2"], "semibold", va="center", z=6)

    # ------------------------------------------------ F. flow sampling (Euler)
    sx = 332
    gwn, ghn = 25, 13.75
    TH.name(ax, sx + 23, head_y, "Flow sampling", None, "8 Euler steps", ha="center", size=HS)
    TH.arrow(ax, [(bx + bw + 9, 182), (sx - 1, 182)], head=3.6)
    TH.T(ax, (bx + bw + 9 + sx) / 2, 184.5, "$v$", 6.8, C["cream2"], ha="center", va="bottom", z=6)
    TH.grid(ax, sx, 175, gwn, ghn, 20, 11, vals=rng.random((22, 40)), lw=0.0, z=3, frame_lw=0.4,
            cmap=matplotlib.colors.LinearSegmentedColormap.from_list("n", [C["panel2"], C["amber"]]))
    TH.T(ax, sx + gwn / 2, 172, "noise", 6.4, C["amber"], ha="center", va="top", z=6)
    TH.grid(ax, sx + 42, 175, gwn, ghn, 20, 11, vals=lum_grid(crop(nxt, "dream", "top"), 40, 22), lw=0.0, z=3,
            frame_lw=0.4)
    TH.T(ax, sx + 42 + gwn / 2, 172, "next", 6.4, C["teal"], ha="center", va="top", z=6)
    px = np.linspace(sx + gwn / 2, sx + 42 + gwn / 2, 9)
    py = 203 + 9 * np.sin(np.linspace(0, np.pi, 9))
    TH.line(ax, np.c_[px, py], C["muted"], 0.55, ls=(0, (1.4, 1.4)), z=4)
    for i, (xx, yy) in enumerate(zip(px, py)):
        col = matplotlib.colors.to_hex(np.array(matplotlib.colors.to_rgb(C["amber"])) * (1 - i / 8)
                                       + np.array(matplotlib.colors.to_rgb(C["teal"])) * (i / 8))
        ax.add_patch(Circle((xx, yy), 1.8, fc=col, ec="none", zorder=5))
    TH.arrow(ax, [(px[0], 199.5), (px[0], 190.0)], head=2.8, lw=0.5, color=C["muted"])
    TH.arrow(ax, [(px[-1], 199.5), (px[-1], 190.0)], head=2.8, lw=0.5, color=C["muted"])
    TH.T(ax, px[0] - 2.5, 205, "$t$=1", 6.4, C["muted"], ha="right", va="center", z=6)
    TH.T(ax, px[-1] + 2.5, 205, "$t$=0", 6.4, C["muted"], ha="left", va="center", z=6)
    # state head
    TH.arrow(ax, [(bx + bw + 9, 146), (sx - 1, 146)], head=3.6)
    ds = npz["dream_state"][:, :12]
    stn = (ds[96] - ds.min(0)) / (np.ptp(ds, 0) + 1e-6)
    TH.grid(ax, sx, 141.5, 67, 9, 15, 1, vals=np.r_[stn, [0.1] * 3][None], lw=0.3, z=3, frame_lw=0.4,
            cmap=matplotlib.colors.LinearSegmentedColormap.from_list("l", [C["panel2"], C["lavender"]]))
    TH.T(ax, sx, 137.5, "next joint state", 6.4, C["lavender"], va="top", z=6)

    # ------------------------------------------------ G. decoder + dreamed frames
    dx = 416
    TH.arrow(ax, [(sx + 42 + gwn + 0.8, 182), (dx - 0.8, 182)], head=3.2)
    TH.trapezoid(ax, dx, ey0, 14, ey1 - ey0, narrow="left", ratio=0.66)
    TH.T(ax, dx + 7.4, (ey0 + ey1) / 2, TH.track("Cosmos decoder · frozen"), 6.1, C["cream2"], "semibold",
         ha="center", va="center", rotation=90, z=6)
    ox = 437
    TH.name(ax, ox + 29, head_y, "Dream", "t+1", "generated frames", ha="center", size=HS)
    for v, cy in rows:
        w = vw(v); x = ox + (58 - w) / 2 if v != "top" else ox
        w = w if v != "top" else 58
        TH.arrow(ax, [(dx + 14.5, cy - 3), (x - 1, cy - 3)], head=3.0, lw=0.55)
        TH.img(ax, crop(nxt, "dream", v), x, cy - 3 - (w * 176 / (COLS[v][1] - COLS[v][0])) / 2, w=w,
               edge=C["amber"], lw=0.8, z=4)

    # ------------------------------------------------ loop: predicted latent joins the context
    LY = 261
    lxr = 406
    TH.arrow(ax, [(lxr, 182), (lxr, LY), (gx0 + 8, LY), (gx0 + 8, 229.8)], color=C["amber"], lw=0.8,
             ls=(0, (3, 2)), head=3.8)
    TH.T(ax, (gx0 + lxr) / 2 + 10, LY, "the new step joins the context, and the model steps again: 15 times per dreamed second",
         6.3, C["amber"], ha="center", va="center", z=6, bbox=dict(fc=C["panel"], ec="none", pad=2.4))

    # ------------------------------------------------ bottom row: shared baseline grid
    B_TOP = 58.0      # baseline of the first line in both bottom cards (tab, GAP, then text)
    B_LOW = 12.0      # baseline of the lowest line in both bottom cards (PAD below it)
    # offline data card
    TH.name(ax, 12, B_TOP, "1,276 episodes", "10.5 h",
            "teleoperation (1,242) and X-VLA\nrollouts on the robot (34);\n3 cameras and the joint state, 15 Hz",
            size=8.2, desc_gap=5.0)
    x0, L = 12, 130
    for n_, col in ((1149, C["blue"]), (93, C["val"]), (34, C["pink"])):
        w = max(L * n_ / 1276, 1.8)
        ax.add_patch(Rectangle((x0, 20.5), w, 4.5, fc=col, zorder=4, **bar_edge())); x0 += w + 0.9
    TH.T(ax, 12, B_LOW, "train 1,149", 6.4, C["blue"], z=6)
    TH.T(ax, 98, B_LOW, "val 93", 6.4, C["val"], ha="right", z=6)
    TH.T(ax, 142, B_LOW, "held out 34", 6.4, C["pink"], ha="right", z=6)
    TH.arrow(ax, [(132, 70), (132, PY0 - 0.6)], head=3.4, color=C["muted"], lw=0.8)
    TH.T(ax, 128.5, 72.5, TH.track("Train"), 6.1, C["cream2"], "semibold", ha="right", va="center", z=6)

    # policy card
    vx, vy, vw_, vh = 428, 12, 64, 52
    TH.box(ax, vx, vy, vw_, vh, fc=C["panel2"], ec=C["lavender"], lw=0.8, r=3, z=3)
    TH.net_glyph(ax, vx + 32, vy + 36, s=0.78, layers=(3, 4, 3), color=C["lavender"], z=5)
    TH.T(ax, vx + 32, vy + 17, "X-VLA", 8.2, C["cream"], "bold", ha="center", va="baseline", z=6)
    TH.T(ax, vx + 32, vy + 8, "frozen policy", 6.4, C["cream2"], ha="center", va="baseline", z=6)
    TH.arrow(ax, [(ox + 52, 126 - 3 - 17.6), (ox + 52, vy + vh + 0.8)], head=3.4, color=C["amber"], lw=0.8)
    TH.T(ax, ox + 49.5, 79, "frames", 6.4, C["amber"], ha="right", va="center", z=6)
    TH.arrow(ax, [(sx + 67.5, 146), (sx + 73, 146), (sx + 73, 77), (vx + 14, 77), (vx + 14, vy + vh + 0.8)],
             head=3.2, color=C["lavender"], lw=0.65)
    TH.T(ax, sx + 70, 80.5, "state", 6.4, C["lavender"], ha="right", va="center", z=6)
    # action chunk
    hx, hy, hw, hh = 336, 21, 80, 28.5
    TH.arrow(ax, [(vx - 0.5, hy + hh / 2), (hx + hw + 1.2, hy + hh / 2)], head=3.4, color=C["lavender"])
    a = pc[3][:, :12]
    allc = pc[:, :, :12].reshape(-1, 12)
    an = (a - allc.min(0)) / (np.ptp(allc, 0) + 1e-6)
    TH.grid(ax, hx, hy, hw, hh, 32, 12, vals=an.T, lw=0.12, z=3, frame_lw=0.45,
            cmap=matplotlib.colors.LinearSegmentedColormap.from_list("a", [C["panel2"], C["lavender"], "#F1ECFF"]))
    TH.name(ax, hx, B_TOP, "Action chunk", "32 × 12 joints", size=8.2)
    TH.T(ax, hx, B_LOW, "all 32 played, then a new chunk", 6.4, C["muted"], z=6)
    # two-way selector: closed loop (lavender) or replay (blue) -> action into the world model
    ax_x = cxs[2][0]
    jy, py_ = 30.0, 42.0
    cl, cr = (ax_x - 9, jy), (ax_x + 9, jy)
    TH.line(ax, [(hx - 0.5, jy), cr], C["lavender"], 0.8, z=4)
    TH.T(ax, hx - 2.5, jy - 2.6, "closed loop", 6.4, C["lavender"], ha="right", va="top", z=6)
    TH.line(ax, [(162, jy), cl], C["blue"], 0.8, z=4)
    TH.T(ax, 164, jy - 2.6, "replay: the recorded actions", 6.4, C["blue"], va="top", z=6)
    TH.line(ax, [(ax_x, py_), cr], C["lavender"], 0.9, z=5)
    TH.line(ax, [(ax_x, py_), cl], C["blue"], 0.7, ls=(0, (1.6, 1.4)), z=5)
    for p_, col in ((cl, C["blue"]), (cr, C["lavender"])):
        ax.add_patch(Circle(p_, 1.8, fc=C["panel"], ec=col, lw=0.8, zorder=6))
    ax.add_patch(Circle((ax_x, py_), 2.0, fc=C["cream"], ec="none", zorder=6))
    TH.arrow(ax, [(ax_x, py_ + 2), (ax_x, cy0 - 5.4)], head=3.6, color=C["lavender"], lw=0.85)
    TH.T(ax, ax_x - 3.5, 62, "action", 6.4, C["lavender"], ha="right", va="center", z=6)
    TH.arrow(ax, [(ax_x, 95.5), (tx + tw_ / 2, 95.5), (tx + tw_ / 2, 101.2)], head=2.8, color=C["lavender"], lw=0.55)
    TH.T(ax, 164, B_TOP, "No robot in the loop", 8.2, C["cream"], "bold", z=6)
    TH.T(ax, 164, B_TOP - 5.0, "X-VLA only ever sees generated\nframes and predicted states", 6.4, C["muted"], va="top",
         z=6, linespacing=1.15)

    TH.OUTLINE = False
    TH.save(fig, OUT[TH.THEME], "arch")


# ================================================================ shared layout helpers
M = 1.0          # outer margin of the canvas (keeps antialiased card edges inside the image)


def place_stacked(ax, im, row, x, y, cw, g=1.6, r=1.8):
    """Top view above the two wrist views, lower-left at (x, y), width cw (points). Returns view boxes, height."""
    th = cw * 176 / 320
    ww = (cw - g) / 2; wh = ww * 176 / 242
    boxes = {"top": (x, y + wh + g, cw, th), "lw": (x, y, ww, wh), "rw": (x + ww + g, y, ww, wh)}
    for v, (bx, by, bw, bh) in boxes.items():
        TH.img(ax, crop(im, row, {"top": "top", "lw": "left", "rw": "right"}[v]), bx, by, w=bw, edge=C["cream2"],
               lw=0.45, r=r)
    return boxes, th + g + wh


def stacked_h(cw, g=1.6):
    return cw * 176 / 320 + g + (cw - g) / 2 * 176 / 242


def place_triple(ax, im, row, x, y, h, g=1.6, r=1.6):
    boxes = {}
    for v, key_ in (("top", "top"), ("lw", "left"), ("rw", "right")):
        w = h * (COLS[key_][1] - COLS[key_][0]) / 176
        TH.img(ax, crop(im, row, key_), x, y, w=w, edge=C["cream2"], lw=0.45, r=r)
        boxes[v] = (x, y, w, h); x += w + g
    return boxes, x - g


def draw_marks(ax, boxes, marks):
    """marks: (view, 'ring', col, cx, cy, r) | (view, 'ellipse', col, cx, cy, rx, ry) | (view, 'box', col).
    cx, cy are fractions of the view (cy from the top); r and rx are fractions of the view width, ry of its height.
    Rings are clipped to their view."""
    from matplotlib.patches import Ellipse
    for m in marks:
        v, kind, col = m[0], m[1], m[2]
        x, y, w, h = boxes[v]
        clip = Rectangle((x, y), w, h, transform=ax.transData)
        if kind == "box":
            thin = len(m) > 3 and m[3]          # labelled boxes (Fig. compare): thin frame, tiny light tag
            TH.outline(ax, x + 1.0, y + 1.0, w - 2.0, h - 2.0, "#000000", lw=1.8 if thin else 2.8, r=1.4, z=7)
            ax.patches[-1].set_alpha(0.45)
            TH.outline(ax, x + 1.0, y + 1.0, w - 2.0, h - 2.0, col, lw=0.9 if thin else 1.6, r=1.4, z=7.5)
            if thin:
                TH.T(ax, x + 2.2, y + 2.1, m[3], 3.9, col, "regular", va="bottom", z=8,
                     bbox=dict(boxstyle="round,pad=0.12,rounding_size=0.3", fc="#121212", ec="none", alpha=0.6))
            continue
        cx, cy = x + m[3] * w, y + h - m[4] * h
        if kind == "ring":
            rx = ry = m[5] * w
        else:
            rx, ry = m[5] * w, m[6] * h
        for lw_, c_, a_ in ((2.4, "#000000", 0.5), (1.25, col, 1.0)):
            e = Ellipse((cx, cy), 2 * rx, 2 * ry, fill=False, ec=c_, lw=lw_, alpha=a_, zorder=7)
            ax.add_patch(e); e.set_clip_path(clip)


def tchip(ax, x, y, s, ha="left"):
    TH.T(ax, x, y, s, 6.3, "#F3EEE2", "semibold", ha=ha, va="top", z=8,
         bbox=dict(boxstyle="round,pad=0.22,rounding_size=0.5", fc="#121212", ec="none", alpha=0.78))


def rowbox(ax, x, y, w, h, col, lw=0.8):
    """One rounded outline around a whole row of frames (real = blue, dream = amber)."""
    TH.outline(ax, x, y, w, h, col, lw=lw, r=3.2, z=6)


def rowlabel(ax, x, yc, s, col):
    TH.T(ax, x, yc, TH.track(s), 6.2, col, "semibold", ha="center", va="center", rotation=90, z=6)


def series(summ, key_, tmax=20):
    xs, ys = [], []
    for k in sorted(summ, key=int):
        d = summ[k]
        if d["seconds"] <= tmax and key_ in d and d[key_] is not None:
            xs.append(d["seconds"]); ys.append(d[key_]["mean"] if isinstance(d[key_], dict) else d[key_])
    return xs, ys


def ax_title(ax, x, y, s, size=7.4):
    TH.T(ax, x, y, s, size, C["cream"], "bold", z=6)


# ================================================================ Figure 2: dataset
def fig_data():
    eps = json.load(open(RES / "train" / "episodes.json"))
    im = step_frame(RES / "final" / "replay_val" / "eid24.mp4", 75)
    th = 98.0                                          # content height shared by the three cards
    CH = TH.TAB + TH.GAP + th + TH.PAD
    W = 7.0
    fig, ax = TH.canvas(W, (CH + 2 * M) / 72)
    y0 = M; ct = y0 + CH - TH.TAB - TH.GAP          # content top
    # ---------------- A: cameras
    tw = th * 320 / 176; wh = (th - 5) / 2; ww = wh * 242 / 176
    aw = TH.PAD + tw + 5 + ww + TH.PAD
    TH.card(ax, M, y0, aw, CH, tab="a · Three cameras, 15 Hz")
    x = M + TH.PAD; yb = ct - th
    top = crop(im, "real", "top"); lw = crop(im, "real", "left"); rw = crop(im, "real", "right")
    TH.img(ax, top, x, yb, w=tw, edge=C["cream2"], lw=0.55)
    TH.img(ax, lw, x + tw + 5, yb + wh + 5, w=ww, edge=C["cream2"], lw=0.55)
    TH.img(ax, rw, x + tw + 5, yb, w=ww, edge=C["cream2"], lw=0.55)
    lab = dict(boxstyle="round,pad=0.25,rounding_size=0.4", fc="#121212", ec="none", alpha=0.78)
    for (xx, yy, t1) in ((x, yb, "Top"), (x + tw + 5, yb + wh + 5, "Left wrist"), (x + tw + 5, yb, "Right wrist")):
        TH.T(ax, xx + 3.2, yy + 3.4, TH.track(t1), 6.1, "#F3EEE2", "semibold", z=6, bbox=lab)
    TH.T(ax, x + tw - 3, yb + th - 3.5, "320 × 176 px", 6.2, "#F3EEE2", ha="right", va="top", z=6, bbox=lab)
    TH.T(ax, x + tw + 5 + ww - 3, yb + th - 3.5, "176 × 128 px", 6.2, "#F3EEE2", ha="right", va="top", z=6, bbox=lab)

    # ---------------- C geometry first (fixed width), B takes the rest
    cwid = 78
    cx0 = W * 72 - M - cwid
    bx0 = M + aw + TH.GUTTER; bw = cx0 - TH.GUTTER - bx0
    # ---------------- B: episodes by source and split
    TH.card(ax, bx0, y0, bw, CH, tab="b · Episodes by source")
    cnt = collections.Counter(((e["colour"], e["split"]) for e in eps))
    rows = [("Teleoperation", "red X", [(cnt["red", "train"], "blue"), (cnt["red", "val"], "val")]),
            ("Teleoperation", "blue O", [(cnt["blue", "train"], "blue"), (cnt["blue", "val"], "val")]),
            ("X-VLA on the robot", "red X", [(cnt["red", "eval_rollout"], "pink")])]
    mx = max(sum(n for n, _ in r[2]) for r in rows)
    L = bw - 2 * TH.PAD - 26
    key_base = y0 + TH.PAD + 1.6
    pitch = (ct - 6 - (key_base + 24)) / 2           # three rows spread evenly between content top and the key
    for i, (title, sub, parts) in enumerate(rows):
        yy = ct - 6 - i * pitch
        tot = sum(n for n, _ in parts)
        TH.name(ax, bx0 + TH.PAD, yy, title, sub, size=7.4)
        xx = bx0 + TH.PAD
        for k, (n, col) in enumerate(parts):
            w = max(L * n / mx, 1.6)
            ax.add_patch(Rectangle((xx, yy - 12.5), w, 5.6, fc=C[col], zorder=4, **bar_edge()))
            xx += w + (0.9 if k < len(parts) - 1 else 0)
        TH.T(ax, xx + 3, yy - 9.7, f"{tot:,}", 7.0, C["cream"], "semibold", va="center", z=6)
    xk = bx0 + TH.PAD
    for word, col in (("train", "blue"), ("validation", "val"), ("held out", "pink")):
        ax.add_patch(Rectangle((xk, key_base - 0.2), 5, 5, fc=C[col], zorder=4, **bar_edge())); xk += 8
        t = TH.T(ax, xk, key_base, word, 6.4, C["cream2"], z=6)
        xk += TH.text_w(ax, t) + 9

    # ---------------- C: target square (blue = recorded data)
    TH.card(ax, cx0, y0, cwid, CH, tab="c · Target square")
    order = [["TL", "TM", "TR"], ["ML", "MM", "MR"], ["BL", "BM", "BR"]]
    sq = collections.Counter(e["square"] for e in eps)
    cs = 19.5
    block = 3 * cs                                  # board only, centred in the card
    gtop = ct - (th - block) / 2
    gx = cx0 + (cwid - 3 * cs) / 2; gy = gtop - 3 * cs
    vals = [sq[s_] for r in order for s_ in r]; lo, hi = min(vals), max(vals)
    for i, r in enumerate(order):
        for j, s_ in enumerate(r):
            xx = gx + j * cs; yy = gy + (2 - i) * cs
            f = (sq[s_] - lo) / (hi - lo)
            ax.add_patch(Rectangle((xx + 1.2, yy + 1.2), cs - 2.4, cs - 2.4, fc=C["blue"], alpha=0.14 + 0.36 * f,
                                   ec="none", zorder=3))
            TH.T(ax, xx + cs / 2, yy + cs / 2, str(sq[s_]), 6.8, C["cream"], "semibold", ha="center", va="center", z=6)
    for k in (1, 2):
        TH.line(ax, [(gx + k * cs, gy), (gx + k * cs, gy + 3 * cs)], C["cream2"], 1.0, z=5)
        TH.line(ax, [(gx, gy + k * cs), (gx + 3 * cs, gy + k * cs)], C["cream2"], 1.0, z=5)
    TH.save(fig, OUT[TH.THEME], "data")


# ================================================================ Figure: replay curves
def fig_replay():
    val = json.load(open(RES / "final" / "replay_val" / "metrics.json"))["summary"]
    held = json.load(open(RES / "final" / "replay" / "metrics.json"))["summary"]
    panels = [("Top camera", "lpips_top", "LPIPS"), ("Left wrist", "lpips_left_wrist", None),
              ("Right wrist", "lpips_right_wrist", None), ("Joint state", "state_err_norm", "Normalised error")]
    W = 7.0; CH = 136
    fig, ax = TH.canvas(W, (CH + 2 * M) / 72)
    ct = TH.card(ax, M, M, W * 72 - 2 * M, CH, tab="Dream against the real recording, replay test",
                 sub_items=[("validation, 66 episodes", C["val"], "line"),
                            ("held-out X-VLA recordings, 34", C["pink"], "line"),
                            ("repeat the last real frame", C["cream2"], "dot")])
    x_l = M + TH.PAD; x_r = W * 72 - M - TH.PAD
    tbase = ct - 6.0                                    # axes titles
    atop = tbase - TH.GAP - 1.5
    abot = M + TH.PAD + 19
    lw_ = 26; gap = 18
    aw = (x_r - x_l - 4 * lw_ - 3 * gap) / 4
    for i, (title, k, yl) in enumerate(panels):
        x0 = x_l + lw_ + i * (aw + lw_ + gap)
        a = TH.plot_axes(fig, x0, abot, x0 + aw, atop)
        for summ, col in ((val, C["val"]), (held, C["pink"])):
            xx, yy = series(summ, k); a.plot(xx, yy, color=col, lw=1.4, zorder=3)
            xx, yy = series(summ, "copy_last/" + k); a.plot(xx, yy, color=col, lw=0.9, ls=(0, (1.2, 1.6)), zorder=2)
        a.set_xlim(0, 20); a.set_xticks([0, 5, 10, 15, 20]); a.set_ylim(bottom=0)
        a.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(3))
        TH.axlabel(a, x="Seconds", y=yl)
        if k == "state_err_norm":
            a.text(20, 0.07, "model, both sets", color=C["cream2"], fontsize=6.4, ha="right", va="bottom")
        ax_title(ax, x0, tbase, title)
    TH.save(fig, OUT[TH.THEME], "replay")


# ================================================================ Figure: stage rates + view swap
BAR_STYLE = "A"


def _pt_aspect(a):
    """data-units-per-point in y divided by data-units-per-point in x, for round corners in data space."""
    bb = a.get_position(); fw, fh = a.figure.get_size_inches()
    x0, x1 = a.get_xlim(); y0, y1 = a.get_ylim()
    return ((y1 - y0) / (bb.height * fh * 72)) / ((x1 - x0) / (bb.width * fw * 72))


def fancy_bars(a, pos, vals, width, col, horiz=False):
    """Solid bars in the full colour, with a thin border in a tint of the same colour and small round corners."""
    asp = _pt_aspect(a)
    rgb = np.array(matplotlib.colors.to_rgb(col)); ink = np.array(matplotlib.colors.to_rgb(C["cream"]))
    edge = tuple(rgb * 0.5 + ink * 0.5)     # lighter than the bar on dark cards, darker on white
    for p, v in zip(pos, vals):
        xy, w_, h_ = ((0, p - width / 2), max(v, 1e-6), width) if horiz else ((p - width / 2, 0), width, max(v, 1e-6))
        ma = asp      # rounding is applied in (x, y / ma) space, i.e. equal points in both directions
        r = 1.2 * (a.get_xlim()[1] - a.get_xlim()[0]) / (a.get_position().width * a.figure.get_size_inches()[0] * 72)
        r = min(r, w_ / 2, h_ / 2 / ma)
        a.add_patch(FancyBboxPatch(xy, w_, h_, boxstyle=f"round,pad=0,rounding_size={r}", mutation_aspect=ma,
                                   fc=col, ec=edge, lw=0.5, zorder=2))


def fig_stages_viewswap():
    W = 3.45; Wp = W * 72
    CA, CB = 112, 112
    fig, ax = TH.canvas(W, (CA + CB + TH.GUTTER + 2 * M) / 72)
    yb = M; ya = M + CB + TH.GUTTER
    # ---- a
    ct = TH.card(ax, M, ya, Wp - 2 * M, CA, tab="a · Stage success of X-VLA",
                 sub_items=[("real robot, 15 trials", C["blue"], "sq"), ("dream, 30 trials", C["amber"], "sq")])
    a = TH.plot_axes(fig, M + TH.PAD + 24, ya + TH.PAD + 11, Wp - M - TH.PAD, ct - 3)
    stages = ["Pick", "Handover", "Place", "Full task"]
    # Reference dreams after the author's re-judgement by watching the videos (2026-12-17), which overrides the
    # earlier counts (13/30, 7/13, 2/7, 2/30): see results/final/closed_loop_30/author_rejudge.md
    dream = [(13, 30), (8, 13), (4, 8), (4, 30)]
    real = [(11, 15), (10, 11), (5, 10), (5, 15)]
    x = np.arange(4); w = 0.34
    a.set_xlim(-0.6, 3.6); a.set_ylim(0, 128)
    for off, data, col in ((-w / 2 - 0.02, real, C["blue"]), (w / 2 + 0.02, dream, C["amber"])):
        p = np.array([k / n for k, n in data]); ci = np.array([wilson(k, n) for k, n in data])
        fancy_bars(a, x + off, p * 100, w, col)
        a.vlines(x + off, ci[:, 0] * 100, ci[:, 1] * 100, color=C["cream"], lw=0.6, zorder=4)
        for c_ in (ci[:, 0], ci[:, 1]):
            a.hlines(c_ * 100, x + off - 0.045, x + off + 0.045, color=C["cream"], lw=0.6, zorder=4)
        for xi, (k, n), hi in zip(x + off, data, ci[:, 1]):
            a.text(xi, hi * 100 + 4, f"{k}/{n}", ha="center", va="bottom", fontsize=6.2, color=C["cream2"])
    a.set_xticks(x, stages); a.set_yticks([0, 50, 100]); a.tick_params(axis="x", length=0)
    TH.axlabel(a, y="Success %")
    # ---- b
    vs = json.load(open(RES / "final" / "view_swap" / "metrics.json"))["summary"]

    def err(k_):
        d = vs["err"][k_]["all"]
        return d["mean"] if isinstance(d, dict) else d
    base = err("real")
    ct = TH.card(ax, M, yb, Wp - 2 * M, CB, tab="b · One input replaced by its dream",
                 sub=f"added action error of X-VLA; all real inputs: {base:.2f}")
    rows = [("Joint state", "state"), ("Top camera", "top"), ("Right wrist", "right"),
            ("Left wrist", "left"), ("Both wrists", "wrists"), ("All inputs", "all")]
    vals = [err(k_) - base for _, k_ in rows]
    b = TH.plot_axes(fig, M + TH.PAD + 44, yb + TH.PAD + 11, Wp - M - TH.PAD - 4, ct - 2)
    TH.style_ax(b, grid_y=False, grid_x=True)
    y = np.arange(len(rows))[::-1]
    b.set_xlim(0, 2.6); b.set_ylim(-0.6, len(rows) - 0.5)
    fancy_bars(b, y, vals, 0.6, C["amber"], horiz=True)
    for yi, v in zip(y, vals):
        b.text(v + 0.05, yi, f"+{v:.2f}", va="center", fontsize=6.3, color=C["cream2"])
    hold = vs["hold_err"]["all"]; hold = hold["mean"] if isinstance(hold, dict) else hold
    b.axvline(hold - base, color=C["cream2"], lw=0.7, ls=(0, (2.5, 2)), zorder=1)
    b.text(hold - base + 0.06, y[0], "no policy\n(hold still)", fontsize=6.2, color=C["cream2"], ha="left",
           va="center", linespacing=1.05)
    b.set_yticks(y, [r for r, _ in rows])
    b.tick_params(axis="y", length=0); b.spines["left"].set_visible(False)
    TH.save(fig, OUT[TH.THEME], "stages_viewswap")


# ================================================================ Figure: training curve
def fig_training():
    m = jsonl(RES / "train" / "v1_main_metrics.jsonl")
    tr = [r for r in m if r["kind"] == "train"]; ro = [r for r in m if r["kind"] == "rollout"]
    va = [r for r in m if r["kind"] == "val"]
    W = 7.0; Wp = W * 72; CH = 140
    fig, ax = TH.canvas(W, (CH + 2 * M) / 72)
    cw = (Wp - 2 * M - TH.GUTTER) / 2
    # ---- a
    ct = TH.card(ax, M, M, cw, CH, tab="a · Training objective",
                 sub_items=[("training loss (raw and smoothed)", C["blue"], "line"), ("validation loss", C["val"], "line")])
    a = TH.plot_axes(fig, M + TH.PAD + 24, M + TH.PAD + 19, M + cw - TH.PAD - 4, ct - 3)
    s = np.array([r["step"] for r in tr]) / 1000; l = np.array([r["loss"] for r in tr])
    k = 20; sm = np.convolve(l, np.ones(k) / k, mode="valid")
    a.plot(s, l, color=C["blue"], lw=0.4, alpha=0.22, zorder=2)
    a.plot(s[k - 1:], sm, color=C["blue"], lw=1.5, zorder=3)
    vv = ([r["step"] / 1000 for r in va], [r["val_loss"] for r in va])
    a.plot(*vv, color=C["panel"], lw=2.6, zorder=4, solid_capstyle="round")   # thin gap where the lines overlap
    a.plot(*vv, color=C["val"], lw=1.2, zorder=5, solid_capstyle="round")
    a.set_yscale("log"); a.set_xlim(0, 152)
    TH.axlabel(a, x="Training step (thousands)", y="Loss")
    # ---- b
    bx = M + cw + TH.GUTTER
    ct = TH.card(ax, bx, M, cw, CH, tab="b · Open-loop rollout error",
                 sub="16 validation episodes; dotted: repeat the last frame")
    b = TH.plot_axes(fig, bx + TH.PAD + 24, M + TH.PAD + 19, bx + cw - TH.PAD - 62, ct - 3)
    x = [r["step"] / 1000 for r in ro]
    for key_, col, lab in (("lpips_h8", C["amber_l"], "8 steps, 0.5 s"), ("lpips_h32", C["amber"], "32 steps, 2.1 s"),
                           ("lpips_h64", C["amber_d"], "64 steps, 4.3 s")):
        yv = [r[key_] for r in ro]
        b.plot(x, yv, color=col, lw=1.3)
        b.axhline(ro[-1]["copy_last/" + key_], color=col, lw=0.8, ls=(0, (1.2, 1.6)))
        ly = {"lpips_h8": 0.008, "lpips_h32": 0.064, "lpips_h64": 0.135}[key_]
        b.plot([x[-1] + 1.5, x[-1] + 6, x[-1] + 9], [yv[-1], ly, ly], color=col, lw=0.5, clip_on=False)
        b.text(x[-1] + 10.5, ly, lab, color=col, fontsize=6.4, va="center", ha="left", clip_on=False)
    b.axvline(144, color=C["cream2"], lw=0.6)
    b.text(141, 0.465, "used: 144k", ha="right", va="center", fontsize=6.4, color=C["cream2"])
    b.set_ylim(0, 0.5); b.set_xlim(0, 152)
    TH.axlabel(b, x="Training step (thousands)", y="LPIPS, 3-view mean")
    TH.save(fig, OUT[TH.THEME], "training")


# ================================================================ Figure: real robot vs dream, same start
COMPARE_MARKS_REAL = {2: [("lw", "ring", "teal", 0.50, 0.42, 0.19)],
                      3: [("top", "ring", "teal", 0.495, 0.33, 0.075)],
                      4: [("rw", "ring", "teal", 0.55, 0.76, 0.17)]}
COMPARE_MARKS_DREAM = {2: [("lw", "ring", "teal", 0.49, 0.46, 0.20), ("rw", "box", "flag", "artifact")],
                       3: [("top", "ring", "teal", 0.515, 0.32, 0.07)],
                       4: [("rw", "box", "flag", "artifact")], 5: [("rw", "box", "flag", "artifact")]}


def fig_compare():
    mp4 = RES / "final" / "closed_loop_30" / "eid1257.mp4"
    stages = ["Start", "Reach", "Pick", "Handover", "Place", "End"]
    t_real = [0, 10, 14, 18, 30, 40]
    t_dream = [0, 3, 6, 10, 22, 30]
    W = 7.0; Wp = W * 72; g = 4.0; bp = 3.0
    x_l = M + TH.PAD; x_r = Wp - M - TH.PAD
    bx0 = x_l + 12                                    # row boxes start after the row-label column
    cw = (x_r - bx0 - 2 * bp - 5 * g) / 6
    ch = stacked_h(cw); bh = ch + 2 * bp
    CH = TH.TAB + TH.GAP + 12.9 + 11 + bh + 5 + bh + TH.PAD
    fig, ax = TH.canvas(W, (CH + 2 * M) / 72)
    ct = TH.card(ax, M, M, Wp - 2 * M, CH, tab="Same start: X-VLA on the real robot and inside the dream",
                 sub_items=[("piece being handled", C["teal"], "ring"),
                            ("generation artifact (wrist view breaks up)", C["flag"], "box")])
    hb = ct - 6.0
    y_real = hb - 5 - bh; y_dream = y_real - 5 - bh
    for row, ts, marks, col, yb in (("real", t_real, COMPARE_MARKS_REAL, C["blue"], y_real),
                                    ("dream", t_dream, COMPARE_MARKS_DREAM, C["amber"], y_dream)):
        rowbox(ax, bx0, yb, x_r - bx0, bh, col)
        for j, t in enumerate(ts):
            x = bx0 + bp + j * (cw + g)
            boxes, _ = place_stacked(ax, frame(mp4, t), row, x, yb + bp, cw)
            draw_marks(ax, boxes, [(m[0], m[1], C[m[2]], *m[3:]) for m in marks.get(j, [])])
            tchip(ax, x + 2.5, yb + bp + ch - 2.5, f"{t} s")
            if row == "real":
                TH.T(ax, x + 0.5, hb, str(j + 1), 7.4, C["muted"], "bold", z=6)
                TH.T(ax, x + 7.5, hb, stages[j], 7.4, C["cream"], "bold", z=6)
    rowlabel(ax, x_l + 4, y_real + bh / 2, "Real robot", C["blue"])
    rowlabel(ax, x_l + 4, y_dream + bh / 2, "Dream", C["amber"])
    TH.save(fig, OUT[TH.THEME], "compare", pdf=False, dpi=330)


# ================================================================ Figure: failure modes
FAIL_ITEMS = [("a", "Collapse without context noise", "ablate_ctxnoise0", "eid1247", 8,
               [("top", "box", "flag"), ("lw", "box", "flag"), ("rw", "box", "flag")]),
              ("b", "Wrist view breaks", "closed_loop_30", "eid1272", 30, [("rw", "box", "flag")]),
              ("c", "Views disagree", "closed_loop_30", "eid1231", 25,
               [("top", "ring", "teal", 0.275, 0.345, 0.05), ("lw", "ellipse", "flag", 0.38, 0.25, 0.45, 0.30)]),
              ("d", "Piece shrinks and fades", "closed_loop_30", "eid1264", 22,
               [("top", "ring", "flag", 0.33, 0.47, 0.055), ("lw", "ring", "flag", 0.565, 0.215, 0.12)])]


def fig_failures():
    W = 7.0; Wp = W * 72; g = 6.0; bp = 3.0
    x_l = M + TH.PAD; x_r = Wp - M - TH.PAD
    bw = (x_r - x_l - 3 * g) / 4; cw = bw - 2 * bp
    ch = stacked_h(cw); bh = ch + 2 * bp
    CH = TH.TAB + TH.GAP + 12.9 + 11 + bh + TH.PAD
    fig, ax = TH.canvas(W, (CH + 2 * M) / 72)
    ct = TH.card(ax, M, M, Wp - 2 * M, CH, tab="Typical failures in closed-loop dreams",
                 sub_items=[("every frame generated", C["amber"], "line"), ("problem", C["flag"], "box"),
                            ("piece held, overhead view", C["teal"], "ring")])
    hb = ct - 6.0; yb = hb - 5 - bh
    for i, (letter, title, d, eid, t, marks) in enumerate(FAIL_ITEMS):
        x = x_l + i * (bw + g)
        rowbox(ax, x, yb, bw, bh, C["amber"])
        boxes, _ = place_stacked(ax, frame(RES / "final" / d / f"{eid}.mp4", t), "dream", x + bp, yb + bp, cw)
        draw_marks(ax, boxes, [(m[0], m[1], C[m[2]], *m[3:]) for m in marks])
        tchip(ax, x + bp + cw - 2.5, yb + bp + ch - 2.5, f"{t} s", ha="right")
        TH.T(ax, x + 0.5, hb, letter, 7.4, C["muted"], "bold", z=6)
        TH.T(ax, x + 7.5, hb, title, 7.4, C["cream"], "bold", z=6)
    TH.save(fig, OUT[TH.THEME], "failures", pdf=False, dpi=330)


# ================================================================ Figure: replay frames
def place_side(ax, im, row, x, y, th, g=1.6, r=1.8):
    """Large top view with the two wrist views stacked to its right, lower-left at (x, y), height th (points).
    Returns view boxes and the right edge."""
    tw = th * 320 / 176
    wh = (th - g) / 2; ww = wh * 242 / 176
    boxes = {"top": (x, y, tw, th), "lw": (x + tw + g, y + wh + g, ww, wh), "rw": (x + tw + g, y, ww, wh)}
    for v, (bx, by, bw, bh) in boxes.items():
        TH.img(ax, crop(im, row, {"top": "top", "lw": "left", "rw": "right"}[v]), bx, by, w=bw, edge=C["cream2"],
               lw=0.45, r=r)
    return boxes, x + tw + g + ww


def side_w(th, g=1.6):
    return th * 320 / 176 + g + (th - g) / 2 * 242 / 176


# Validation replay eid 1231 (red X), columns are task stages picked by looking at the real video.
# step -> (stage, real marks, dream marks); marks use draw_marks fractions of each view.
REPLAY_STAGES = [(15, "Start", [], []),
                 (111, "Pick", [("lw", "ring", "teal", 0.39, 0.42, 0.21)],
                  [("lw", "ring", "flag", 0.42, 0.40, 0.21)]),
                 (163, "Handover", [("lw", "ring", "teal", 0.32, 0.43, 0.15)],
                  [("lw", "ring", "flag", 0.32, 0.43, 0.15)]),
                 (276, "Place", [("rw", "ring", "teal", 0.62, 0.22, 0.20)],
                  [("rw", "ring", "flag", 0.62, 0.22, 0.20)])]


def fig_replay_frames():
    mp4 = RES / "final" / "replay_val" / "eid1231.mp4"
    W = 7.0; Wp = W * 72; gg = 5.0; bp = 3.0
    x_l = M + TH.PAD; x_r = Wp - M - TH.PAD
    bx0 = x_l + 12
    n = len(REPLAY_STAGES)
    cw = (x_r - bx0 - 2 * bp - (n - 1) * gg) / n
    th = 40.0
    while side_w(th + 0.05) <= cw:
        th += 0.05
    gg = (x_r - bx0 - 2 * bp - n * side_w(th)) / (n - 1)
    bh = th + 2 * bp
    CH = TH.TAB + TH.GAP + 12.9 + 11 + bh + 5 + bh + TH.PAD
    fig, ax = TH.canvas(W, (CH + 2 * M) / 72)
    ct = TH.card(ax, M, M, Wp - 2 * M, CH, tab="Validation replay with the recorded actions, by task stage",
                 sub_items=[("piece in the real video", C["teal"], "ring"),
                            ("same spot in the dream: piece smeared or missing", C["flag"], "ring")])
    hb = ct - 6.0
    y_real = hb - 5 - bh; y_dream = y_real - 5 - bh
    rowbox(ax, bx0, y_real, x_r - bx0, bh, C["blue"]); rowbox(ax, bx0, y_dream, x_r - bx0, bh, C["amber"])
    x = bx0 + bp
    for j, (step, stage, mr, md) in enumerate(REPLAY_STAGES):
        im = step_frame(mp4, step)
        b1, xe = place_side(ax, im, "real", x, y_real + bp, th)
        b2, _ = place_side(ax, im, "dream", x, y_dream + bp, th)
        draw_marks(ax, b1, [(m[0], m[1], C[m[2]], *m[3:]) for m in mr])
        draw_marks(ax, b2, [(m[0], m[1], C[m[2]], *m[3:]) for m in md])
        TH.T(ax, x + 0.5, hb, str(j + 1), 7.4, C["muted"], "bold", z=6)
        TH.name(ax, x + 7.5, hb, stage, f"{step / 15:.1f} s", size=7.4)
        x = xe + gg
    rowlabel(ax, x_l + 4, y_real + bh / 2, "Real", C["blue"])
    rowlabel(ax, x_l + 4, y_dream + bh / 2, "Dream", C["amber"])
    TH.save(fig, OUT[TH.THEME], "replay_frames", pdf=False, dpi=330)


# ================================================================ Figure: held-out top-view shift
def fig_topshift():
    im = frame(RES / "final" / "replay" / "eid1242.mp4", 1)
    W = 3.45; Wp = W * 72; g = 5
    w = (Wp - 2 * M - 2 * TH.PAD - g) / 2; h = w * 176 / 320
    CH = TH.TAB + TH.GAP + h + TH.PAD
    fig, ax = TH.canvas(W, (CH + 2 * M) / 72)
    ct = TH.card(ax, M, M, Wp - 2 * M, CH, tab="Held-out rollout, overhead view, 1 s")
    lab = dict(boxstyle="round,pad=0.25,rounding_size=0.4", fc="#121212", ec="none", alpha=0.78)
    for i, (row, col, name_) in enumerate((("real", C["blue"], "Real"), ("dream", C["amber"], "Dream"))):
        x = M + TH.PAD + i * (w + g)
        TH.img(ax, crop(im, row, "top"), x, ct - h, w=w, edge=col, lw=0.8)
        TH.T(ax, x + 3.2, ct - h + 3.4, TH.track(name_), 6.1, col, "semibold", z=6, bbox=lab)
    x = M + TH.PAD + w + g
    TH.outline(ax, x + 0.02 * w, ct - h + h * (1 - 0.21), 0.96 * w, h * 0.19, C["flag"], lw=1.5, r=2)
    TH.save(fig, OUT[TH.THEME], "topshift", pdf=False, dpi=330)


# ================================================================ Appendix figure: tokenizer bake-off
TOK = ROOT.parent / "code" / "reports" / "tokenizer"   # bake-off made before the model was built (top view 160x320)
TOK_NAMES = {"Cosmos-0.1-Tokenizer-CI8x8": "Cosmos CI8x8", "vae-kl-f8-d16": "KL-f8, 16 ch",
             "Wan2.1-T2V-1.3B-Diffusers": "Wan 2.1 VAE", "dc-ae-f32c32-sana-1.1-diffusers": "DC-AE f32",
             "taef1": "TAEF1", "Cosmos-0.1-Tokenizer-CI16x16": "Cosmos CI16x16", "sd-vae-ft-mse": "SD VAE",
             "sdxl-vae-fp16-fix": "SDXL VAE", "taesd": "TAESD", "taesdxl": "TAESDXL"}
# label y (dB) for each tokenizer, placed beside its last (largest) point; spread so no two labels touch
TOK_LABEL_Y = {"Cosmos-0.1-Tokenizer-CI8x8": 35.0, "vae-kl-f8-d16": 33.8, "Wan2.1-T2V-1.3B-Diffusers": 32.6,
               "dc-ae-f32c32-sana-1.1-diffusers": 31.4, "taef1": 30.2, "Cosmos-0.1-Tokenizer-CI16x16": 29.0,
               "sd-vae-ft-mse": 28.69, "sdxl-vae-fp16-fix": 28.45, "taesd": 23.76, "taesdxl": 21.95}
# one palette colour per tokenizer family (marker shape still gives the channel count); gold is the chosen one
TOK_COL = {"Cosmos-0.1-Tokenizer-CI8x8": "gold", "Cosmos-0.1-Tokenizer-CI16x16": "amber", "vae-kl-f8-d16": "blue",
           "Wan2.1-T2V-1.3B-Diffusers": "pink", "dc-ae-f32c32-sana-1.1-diffusers": "val", "taef1": "teal",
           "taesd": "teal", "taesdxl": "teal", "sd-vae-ft-mse": "lavender", "sdxl-vae-fp16-fix": "lavender"}


def _gate_spans(g, axis):
    """Content spans of the gate image separated by white gutters (axis 0: rows, 1: columns)."""
    a = np.asarray(g.convert("L")) > 250
    white = a.all(axis=1) if axis == 0 else a.all(axis=0)
    spans, s0 = [], None
    for i, w in enumerate(list(white) + [True]):
        if not w and s0 is None:
            s0 = i
        elif w and s0 is not None:
            spans.append((s0, i)); s0 = None
    return [s for s in spans if s[1] - s[0] > 40]


def fig_tokenizer():
    res = json.load(open(TOK / "results.json"))
    pts = collections.defaultdict(list)                  # tokenizer -> [(latent numbers, board PSNR, channels, px)]
    for k, r in res.items():
        tok, view, px = k.split("|")
        if view == "top" and r.get("board_psnr") is not None:
            pts[tok].append((r["cells"] * r["C"] / 1000, r["board_psnr"], r["C"], px))
    W = 7.0; Wp = W * 72; CH = 140
    fig, ax = TH.canvas(W, (CH + 2 * M) / 72)
    wa = 255; wb = Wp - 2 * M - TH.GUTTER - wa
    # ---- a: board PSNR against latent size
    ct = TH.card(ax, M, M, wa, CH, tab="a · Board PSNR of the overhead view",
                 sub_items=[("4 ch", C["cream2"], "ring"), ("16 ch", C["cream2"], "sq"), ("32 ch", C["cream2"], "diamond"),
                            ("chosen", C["gold"], "ring")])
    a = TH.plot_axes(fig, M + TH.PAD + 22, M + TH.PAD + 19, M + wa - TH.PAD - 62, ct - 3)
    TH.style_ax(a, grid_y=True, grid_x=False)
    a.set_xscale("log"); a.set_xlim(2.8, 21); a.set_ylim(21, 35)
    for tok, p in pts.items():
        p.sort()
        xs = [q[0] for q in p]; ys = [q[1] for q in p]; ch = p[0][2]
        chosen = tok == "Cosmos-0.1-Tokenizer-CI8x8"
        col = C[TOK_COL[tok]]
        a.plot(xs, ys, color=col, lw=1.2 if chosen else 0.75, alpha=1 if chosen else 0.85, zorder=3 if chosen else 2)
        if ch == 4:
            a.scatter(xs, ys, s=11, facecolor=C["panel"], edgecolor=col, lw=0.8, zorder=4)
        else:
            a.scatter(xs, ys, s=9 if ch == 16 else 10, marker="s" if ch == 16 else "D", color=col,
                      edgecolor="none", zorder=4)
        ly = TOK_LABEL_Y[tok]; lab = TOK_NAMES[tok] + (", 32 ch" if ch == 32 else "")
        if xs[-1] > 12:                                  # right-hand cluster: labels in a column beyond the axes
            a.plot([xs[-1] * 1.03, 21.6, 22.6], [ys[-1], ys[-1], ly], color=col, lw=0.45, alpha=0.8, clip_on=False)
            a.text(23.2, ly, lab, color=col, fontsize=6.3, va="center",
                   fontweight="semibold" if chosen else "regular", clip_on=False)
        elif tok == "sdxl-vae-fp16-fix":                 # above its point, clear of the SD VAE line
            a.text(xs[-1], ly, lab, color=col, fontsize=6.3, va="center", ha="center")
        else:
            a.text(xs[-1] * 1.07, ly, lab, color=col, fontsize=6.3, va="center")
    cos = [q for q in pts["Cosmos-0.1-Tokenizer-CI8x8"] if q[3] == "160x320"][0]
    a.scatter([cos[0]], [cos[1]], s=58, facecolor="none", edgecolor=C["gold"], lw=1.0, zorder=5)
    a.text(cos[0] * 0.97, cos[1] + 0.75, "tested: 40 × 20 latent", color=C["gold"], fontsize=6.2, ha="right",
           va="bottom")
    a.set_xticks([4, 8, 16]); a.set_xticklabels(["4k", "8k", "16k"])
    a.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    a.set_yticks([22, 26, 30, 34])
    TH.axlabel(a, x="Latent numbers per frame", y="Board PSNR, decibels")
    # ---- b: the same board through two tokenizers
    bx = M + wa + TH.GUTTER
    ct = TH.card(ax, bx, M, wb, CH, tab="b · Board crop, decoded")
    g = Image.open(TOK / "gate_top_board_160x320.png").convert("RGB")
    cols = _gate_spans(g, 1); rows = _gate_spans(g, 0)
    pick = [(0, "Original", None), (2, "Cosmos CI8x8", "16 ch"), (5, "SD VAE", "4 ch")]
    rws = [(9, "Held out", C["pink"]), (3, "Teleop", C["blue"])]   # eval_xvla BR ep0 f659; teleop red X ep10 f1300
    x_l = bx + TH.PAD + 12; gc = 5.0; gr = 5.0
    cw = (bx + wb - TH.PAD - x_l - 2 * gc) / 3
    r0 = rows[rws[0][0]]; c0 = cols[0]
    chh = cw * (r0[1] - r0[0] - 16) / (c0[1] - c0[0])
    hb = ct - 6.0
    for k, (ci, nm, sub) in enumerate(pick):
        x = x_l + k * (cw + gc)
        TH.name(ax, x + 0.5, hb, nm, sub, size=7.2, color={1: C["gold"], 2: C["lavender"]}.get(k))
        for i, (ri, rl, rc) in enumerate(rws):
            (a0, b0), (y0, y1) = cols[ci], rows[ri]
            yb = hb - 5 - chh - i * (chh + gr)
            TH.img(ax, g.crop((a0, y0 + 16, b0, y1)), x, yb, w=cw, edge=C["gold"] if k == 1 else C["cream2"],
                   lw=1.0 if k == 1 else 0.45, r=1.8)
            if k == 0:
                rowlabel(ax, bx + TH.PAD + 4, yb + chh / 2, rl, rc)
    TH.save(fig, OUT[TH.THEME], "tokenizer")


# ================================================================ Appendix figure: VLA-JEPA plugged into the dream
def fig_vlajepa():
    """Post-report plumbing check (Odin, 2026-12-17): pretrained VLA-JEPA with an untrained action head driving a
    96-step closed-loop dream from eid 1266. Only shows that a second policy can be connected; no result."""
    mp4 = RES / "odin_minimal" / "runs" / "vlajepa_pretrained_dream" / "eid1266.mp4"
    steps = [0, 18, 36, 54, 72, 90]
    W = 7.0; Wp = W * 72; g = 4.0; bp = 3.0
    x_l = M + TH.PAD; x_r = Wp - M - TH.PAD
    cw = (x_r - x_l - 2 * bp - 5 * g) / 6
    ch = stacked_h(cw); bh = ch + 2 * bp
    CH = TH.TAB + TH.GAP + 12.9 + 11 + bh + TH.PAD
    fig, ax = TH.canvas(W, (CH + 2 * M) / 72)
    ct = TH.card(ax, M, M, Wp - 2 * M, CH, tab="VLA-JEPA, untrained action head, in the dream",
                 sub_items=[("every frame generated", C["amber"], "line")])
    hb = ct - 6.0; yb = hb - 5 - bh
    rowbox(ax, x_l, yb, x_r - x_l, bh, C["amber"])
    for j, n in enumerate(steps):
        x = x_l + bp + j * (cw + g)
        place_stacked(ax, step_frame(mp4, n), "dream", x, yb + bp, cw)
        TH.T(ax, x + 0.5, hb, f"{n / 15:.1f} s", 7.4, C["cream"], "bold", z=6)
    TH.save(fig, OUT[TH.THEME], "vlajepa", pdf=False, dpi=330)


FIGS = {"arch": fig_arch, "data": fig_data, "replay": fig_replay, "stages_viewswap": fig_stages_viewswap,
        "compare": fig_compare, "failures": fig_failures, "training": fig_training, "replay_frames": fig_replay_frames,
        "topshift": fig_topshift, "tokenizer": fig_tokenizer, "vlajepa": fig_vlajepa}

if __name__ == "__main__":
    args = sys.argv[1:]
    themes = ["dark", "light"]
    if "--theme" in args:
        i = args.index("--theme"); themes = [args[i + 1]]; del args[i:i + 2]
    names = args or list(FIGS)
    for th in themes:
        TH.set_theme(th)
        for n in names:
            FIGS[n](); print(th, n)
