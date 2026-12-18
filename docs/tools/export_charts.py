"""Export the four animatable report figures (data, training, replay, stages_viewswap) as SVG for the website.

    python tools/export_charts.py                 # all four
    python tools/export_charts.py training data   # some

Reuses the report's own figure code (dream-arena-report/make_figures.py + figures_theme.py, dark theme) without
modifying it: TH.save is monkeypatched so that, after a figure function has drawn, its artists are tagged with
ids and animation data attributes and the figure is written as SVG to docs/assets/figs/<name>.svg.

Animation choreography is computed here and stored on the SVG elements; js/figures.js only interprets it:
    data-anim  sweep | fade | grow-x | grow-y | pop | fade-seq
    data-t     start time (ms) (fade-seq: comma-separated start per child element)
    data-dur   duration (ms)
    data-x, data-w   sweep: clip-reveal region along x (svg user units)
Also copies Source Sans 3 to docs/assets/fonts as WOFF.

"data" is a site version (fig_data_site): the report's Figure 3 without its camera card (the page's hero video
shows the three views), cards relettered a/b; it also writes the static fallback docs/assets/img/data.png (400 dpi).
"""
import re, sys, shutil
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
REPORT = SITE.parent / "dream-arena-report"
OUTDIR = SITE / "assets" / "figs"
FONTDIR = SITE / "assets" / "fonts"
sys.path.insert(0, str(REPORT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import figures_theme as TH
import make_figures as MF

NAMES = ["data", "training", "replay", "stages_viewswap"]
# text stays live text (Source Sans 3 web font) unless a figure is listed here
PATH_TEXT = set()

SWEEP = 1150          # line sweep duration (ms)
STAGGER = 150         # between panels
BAR_DUR = 560
BAR_STAGGER = 60


def ease_inv(f):
    """Time fraction at which the cubic ease-out sweep reaches x fraction f."""
    f = min(max(f, 0.0), 1.0)
    return 1 - (1 - f) ** (1 / 3)


class Tagger:
    def __init__(self, fig, name):
        self.fig, self.name = fig, name
        self.W, self.H = fig.get_size_inches() * 72
        self.attrs = {}

    def tag(self, artist, gid, **data):
        gid = f"{self.name}-{gid}"
        artist.set_gid(gid)
        self.attrs[gid] = {f"data-{k}": (",".join(str(int(round(x))) for x in v) if isinstance(v, (list, tuple))
                                         else (f"{v:.2f}" if isinstance(v, float) else str(v)))
                           for k, v in data.items()}

    def area(self, ax):
        bb = ax.get_position()
        return bb.x0 * self.W, bb.width * self.W

    def sweep_t(self, ax, x_data, t0):
        """Time (ms) at which an ax sweep starting at t0 reaches data x."""
        x0, x1 = ax.get_xlim()
        return t0 + SWEEP * ease_inv((x_data - x0) / (x1 - x0))


# ------------------------------------------------------------------ per-figure tagging
def tag_training(tg, fig):
    _, a, b = fig.axes
    for k, ax in enumerate((a, b)):
        ax.set_gid(f"{tg.name}-plot-{'ab'[k]}")
    t0a, t0b = 150, 150 + STAGGER
    x, w = tg.area(a)
    for ln, nm in zip(a.lines, ("raw", "smooth", "valgap", "val")):
        tg.tag(ln, f"line-a-{nm}", anim="sweep", t=t0a, dur=SWEEP, x=x, w=w)
    x, w = tg.area(b)
    keys = ("h8", "h32", "h64")
    for i, key in enumerate(keys):
        ln, base, lead = b.lines[3 * i: 3 * i + 3]
        tg.tag(ln, f"line-b-{key}", anim="sweep", t=t0b, dur=SWEEP, x=x, w=w)
        tg.tag(base, f"base-b-{key}", anim="fade", t=i * 60, dur=300)
        tg.tag(lead, f"lead-b-{key}", anim="fade", t=t0b + SWEEP - 250, dur=300)
        tg.tag(b.texts[i], f"label-b-{key}", anim="fade", t=t0b + SWEEP - 250 + 40 * i, dur=300)
    tv = tg.sweep_t(b, 144, t0b) - 60
    tg.tag(b.lines[9], "vline-b-used", anim="fade", t=tv, dur=260)
    tg.tag(b.texts[3], "label-b-used", anim="fade", t=tv, dur=300)


def tag_replay(tg, fig):
    plots = fig.axes[1:]
    for i, ax in enumerate(plots):
        ax.set_gid(f"{tg.name}-plot-{i}")
        t0 = 120 + i * 110
        x, w = tg.area(ax)
        for ln, nm in zip(ax.lines, ("val", "val-copy", "held", "held-copy")):
            if nm.endswith("copy"):
                tg.tag(ln, f"base-{i}-{nm}", anim="fade", t=i * 60, dur=320)
            else:
                tg.tag(ln, f"line-{i}-{nm}", anim="sweep", t=t0, dur=SWEEP, x=x, w=w)
        for j, txt in enumerate(ax.texts):
            tg.tag(txt, f"label-{i}-{j}", anim="fade", t=t0 + SWEEP - 250, dur=300)


def tag_stages(tg, fig):
    _, a, b = fig.axes
    a.set_gid(f"{tg.name}-plot-a"); b.set_gid(f"{tg.name}-plot-b")
    # a: 8 bars (real 0..3, dream 0..3); stagger in reading order (stage, then real/dream)
    order = lambda s, j: 2 * j + s
    bar_end = {}
    for s in range(2):
        for j in range(4):
            i = order(s, j)
            t = 80 + i * BAR_STAGGER
            tg.tag(a.patches[s * 4 + j], f"bar-a-{'rd'[s]}{j}", anim="grow-y", t=t, dur=BAR_DUR)
            bar_end[i] = t + BAR_DUR * 0.8
    for s in range(2):
        cols = a.collections[3 * s: 3 * s + 3]
        ts = [bar_end[order(s, j)] for j in range(4)]
        for c, nm in zip(cols, ("v", "lo", "hi")):
            tg.tag(c, f"ci-a-{'rd'[s]}-{nm}", anim="fade-seq", t=ts, dur=240)
        for j in range(4):
            tg.tag(a.texts[4 * s + j], f"label-a-{'rd'[s]}{j}", anim="fade", t=ts[j] + 60, dur=260)
    # b: dashed reference first, then 6 horizontal bars top to bottom
    tb = 80 + 5 * BAR_STAGGER
    tg.tag(b.lines[0], "base-b-hold", anim="fade", t=0, dur=300)
    tg.tag(b.texts[6], "label-b-hold", anim="fade", t=0, dur=300)
    for i in range(6):
        t = tb + i * BAR_STAGGER
        tg.tag(b.patches[i], f"bar-b-{i}", anim="grow-x", t=t, dur=BAR_DUR)
        tg.tag(b.texts[i], f"label-b-{i}", anim="fade", t=t + BAR_DUR * 0.8, dur=260)


def tag_data(tg, fig, marks):
    ax = fig.axes[0]
    (pa0, pa1), (pb0, pb1), (pc0, pc1) = marks  # (counts after card k, counts before card k+1 / at save)
    # ---- a: camera images, their frames and labels fade in
    for k, im in enumerate(ax.images[pa0["images"]: pa1["images"]]):
        tg.tag(im, f"cam-img-{k}", anim="fade", t=0, dur=500)
    for k, p in enumerate(ax.patches[pa0["patches"]: pa1["patches"]]):
        tg.tag(p, f"cam-frame-{k}", anim="fade", t=0, dur=500)
    for k, t_ in enumerate(ax.texts[pa0["texts"]: pa1["texts"]]):
        tg.tag(t_, f"cam-label-{k}", anim="fade", t=250, dur=400)
    # ---- b: bars (height 5.6) swept per row; total labels after; key squares static
    bars = [p for p in ax.patches[pb0["patches"]: pb1["patches"]] if abs(p.get_height() - 5.6) < 1e-6]
    rows = {}
    for p in bars:
        rows.setdefault(round(p.get_y(), 2), []).append(p)
    texts_b = ax.texts[pb0["texts"]: pb1["texts"]]
    totals = [t_ for t_ in texts_b if t_.get_fontsize() == 7.0]
    for r, (y, ps) in enumerate(sorted(rows.items(), reverse=True)):
        x0 = min(p.get_x() for p in ps); x1 = max(p.get_x() + p.get_width() for p in ps)
        t = 150 + r * 140; dur = 300 + 500 * (x1 - x0) / 300
        for k, p in enumerate(ps):
            tg.tag(p, f"bar-b-{r}-{k}", anim="sweep", t=t, dur=dur, x=x0, w=x1 - x0 + 0.5)
        tg.tag(totals[r], f"label-b-{r}", anim="fade", t=t + dur * 0.75, dur=280)
    # ---- c: board cells pop in with their counts
    cells = ax.patches[pc0["patches"]: pc1["patches"]]
    vals = [t_ for t_ in ax.texts[pc0["texts"]: pc1["texts"]] if t_.get_fontsize() == 6.8]
    for k, (p, v) in enumerate(zip(cells, vals)):
        i, j = divmod(k, 3)
        t = 350 + (i + j) * 70
        tg.tag(p, f"cell-{i}{j}", anim="pop", t=t, dur=380)
        tg.tag(v, f"cellval-{i}{j}", anim="fade", t=t + 120, dur=300)


def tag_data_site(tg, fig, marks):
    """Site version of Figure 3 (no camera card): b = bars, c = board."""
    ax = fig.axes[0]
    (pb0, pb1), (pc0, pc1) = marks
    bars = [p for p in ax.patches[pb0["patches"]: pb1["patches"]] if abs(p.get_height() - 5.6) < 1e-6]
    rows = {}
    for p in bars:
        rows.setdefault(round(p.get_y(), 2), []).append(p)
    totals = [t_ for t_ in ax.texts[pb0["texts"]: pb1["texts"]] if t_.get_fontsize() == 7.0]
    for r, (y, ps) in enumerate(sorted(rows.items(), reverse=True)):
        x0 = min(p.get_x() for p in ps); x1 = max(p.get_x() + p.get_width() for p in ps)
        t = 120 + r * 140; dur = 300 + 500 * (x1 - x0) / 300
        for k, p in enumerate(ps):
            tg.tag(p, f"bar-b-{r}-{k}", anim="sweep", t=t, dur=dur, x=x0, w=x1 - x0 + 0.5)
        tg.tag(totals[r], f"label-b-{r}", anim="fade", t=t + dur * 0.75, dur=280)
    cells = [p for p in ax.patches[pc0["patches"]: pc1["patches"]] if isinstance(p, Rectangle)][:9]
    vals = [t_ for t_ in ax.texts[pc0["texts"]: pc1["texts"]] if t_.get_fontsize() == 6.8]
    for k, (p, v) in enumerate(zip(cells, vals)):
        i, j = divmod(k, 3)
        t = 300 + (i + j) * 70
        tg.tag(p, f"cell-{i}{j}", anim="pop", t=t, dur=380)
        tg.tag(v, f"cellval-{i}{j}", anim="fade", t=t + 120, dur=300)


def fig_data_site():
    """Figure 3 for the site: the report's cards b (episodes by source and split) and c (episodes per target
    square), drawn with the report's own helpers but without card a (the three camera views; the page's hero
    video already shows them). The two cards share the full width; the board card puts its note beside the board."""
    import collections, json
    C = MF.C
    eps = json.load(open(MF.RES / "train" / "episodes.json"))
    M = MF.M
    W = 7.0
    th = 80.0                                          # content height shared by both cards
    CH = TH.TAB + TH.GAP + th + TH.PAD
    fig, ax = TH.canvas(W, (CH + 2 * M) / 72)
    y0 = M; ct = y0 + CH - TH.TAB - TH.GAP
    Wp = W * 72
    bw = round((Wp - 2 * M - TH.GUTTER) * 0.585, 1)
    bx0 = M
    cx0 = bx0 + bw + TH.GUTTER; cwid = Wp - M - cx0
    # ---------------- b: episodes by source and split
    TH.card(ax, bx0, y0, bw, CH, tab="a · Episodes by source and split")
    cnt = collections.Counter(((e["colour"], e["split"]) for e in eps))
    rows = [("Teleoperation", "red X", [(cnt["red", "train"], "blue"), (cnt["red", "val"], "val")]),
            ("Teleoperation", "blue O", [(cnt["blue", "train"], "blue"), (cnt["blue", "val"], "val")]),
            ("X-VLA on the robot", "red X", [(cnt["red", "eval_rollout"], "pink")])]
    mx = max(sum(n for n, _ in r[2]) for r in rows)
    L = bw - 2 * TH.PAD - 30
    pitch = (ct - 6 - (y0 + TH.PAD + 13.5)) / 2       # rows fill the content height (key sits on the tab line)
    for i, (title, sub, parts) in enumerate(rows):
        yy = ct - 6 - i * pitch
        tot = sum(n for n, _ in parts)
        TH.name(ax, bx0 + TH.PAD, yy, title, sub, size=7.4)
        xx = bx0 + TH.PAD
        for k, (n, col) in enumerate(parts):
            w = max(L * n / mx, 1.6)
            ax.add_patch(Rectangle((xx, yy - 12.5), w, 5.6, fc=C[col], zorder=4, **MF.bar_edge()))
            xx += w + (0.9 if k < len(parts) - 1 else 0)
        TH.T(ax, xx + 3, yy - 9.7, f"{tot:,}", 7.0, C["cream"], "semibold", va="center", z=6)
    # key, right-aligned on the tab line
    key = (("train", "blue"), ("validation", "val"), ("held out", "pink"))
    kt = [TH.T(ax, 0, 0, word, 6.4, C["cream2"], z=6) for word, _ in key]
    kw = sum(8 + TH.text_w(ax, t_) for t_ in kt) + 9 * (len(key) - 1)
    xk = bx0 + bw - TH.PAD - kw
    key_base = y0 + CH - TH.TAB_IN - TH.TAB_BOX / 2 - 2.3
    for (word, col), t_ in zip(key, kt):
        ax.add_patch(Rectangle((xk, key_base - 0.2), 5, 5, fc=C[col], zorder=4, **MF.bar_edge())); xk += 8
        t_.set_position((xk, key_base))
        xk += TH.text_w(ax, t_) + 9
    # ---------------- c: target square (blue = recorded data); board left, note to its right
    TH.card(ax, cx0, y0, cwid, CH, tab="b · Episodes per target square")
    order = [["TL", "TM", "TR"], ["ML", "MM", "MR"], ["BL", "BM", "BR"]]
    sq = collections.Counter(e["square"] for e in eps)
    cs = 22.0
    board = 3 * cs
    gy = y0 + TH.PAD + (ct - (y0 + TH.PAD) - board) / 2
    vals = [sq[s_] for r in order for s_ in r]; lo, hi = min(vals), max(vals)
    # measure the note so board + note sit centred as one group
    n1 = TH.T(ax, 0, 0, f"{sq[None]} episodes", 7.4, C["cream"], "bold", z=6)
    n2 = TH.T(ax, 0, 0, "with no single", 6.4, C["muted"], z=6)
    n3 = TH.T(ax, 0, 0, "target square", 6.4, C["muted"], z=6)
    nw = max(TH.text_w(ax, t_) for t_ in (n1, n2, n3))
    gap = 16
    gx = cx0 + (cwid - (board + gap + nw)) / 2
    for i, r in enumerate(order):
        for j, s_ in enumerate(r):
            xx = gx + j * cs; yy = gy + (2 - i) * cs
            f = (sq[s_] - lo) / (hi - lo)
            ax.add_patch(Rectangle((xx + 1.2, yy + 1.2), cs - 2.4, cs - 2.4, fc=C["blue"], alpha=0.14 + 0.36 * f,
                                   ec="none", zorder=3))
            TH.T(ax, xx + cs / 2, yy + cs / 2, str(sq[s_]), 6.8, C["cream"], "semibold", ha="center", va="center", z=6)
    for k in (1, 2):
        TH.line(ax, [(gx + k * cs, gy), (gx + k * cs, gy + board)], C["cream2"], 1.0, z=5)
        TH.line(ax, [(gx, gy + k * cs), (gx + board, gy + k * cs)], C["cream2"], 1.0, z=5)
    nx = gx + board + gap; ym = gy + board / 2
    n1.set_position((nx, ym + 5.0)); n1.set_va("baseline")
    n2.set_position((nx, ym - 4.2)); n2.set_va("baseline")
    n3.set_position((nx, ym - 12.0)); n3.set_va("baseline")
    TH.save(fig, None, "data")


# ------------------------------------------------------------------ SVG post-processing
def postprocess(svg, name, attrs):
    # drop the XML prolog / doctype / metadata so the file can be inlined
    svg = re.sub(r"<\?xml[^>]*>\s*", "", svg)
    svg = re.sub(r"<!DOCTYPE[^>]*>\s*", "", svg, flags=re.S)
    svg = re.sub(r"<metadata>.*?</metadata>\s*", "", svg, flags=re.S)
    # the global '*{...}' style would leak into the whole page once inlined: move it to inherited attributes
    m = re.search(r"<style type=\"text/css\">\s*\*\s*\{([^}]*)\}\s*</style>", svg)
    rootattr = ""
    if m:
        for decl in m.group(1).split(";"):
            if ":" in decl:
                k, v = (s.strip() for s in decl.split(":", 1)); rootattr += f' {k}="{v}"'
        svg = svg.replace(m.group(0), "")
    svg = re.sub(r"<defs>\s*</defs>\s*", "", svg)
    # runs of spaces matter (tracked labels use double spaces between words): preserve them, and drop the
    # indentation whitespace matplotlib puts between mathtext <tspan>s
    svg = re.sub(r"(<text[^>]*>)(.*?)(</text>)",
                 lambda mm: mm.group(1) + re.sub(r">\s+<", "><", mm.group(2).strip()) + mm.group(3)
                 if "<tspan" in mm.group(2) else mm.group(0), svg, flags=re.S)
    rootattr += ' xml:space="preserve"'
    # namespace every id that is not ours (matplotlib ids repeat across figures)
    ids = set(re.findall(r'\bid="([^"]+)"', svg))
    mine = set(attrs) | {i for i in ids if i.startswith(name + "-")}
    for i in sorted(ids - mine, key=len, reverse=True):
        new = f"{name}-m-{i}"
        svg = svg.replace(f'id="{i}"', f'id="{new}"').replace(f"url(#{i})", f"url(#{new})") \
                 .replace(f'href="#{i}"', f'href="#{new}"')
    # strip ids nobody references (keeps the inline DOM light)
    refs = set(re.findall(r"url\(#([^)]+)\)", svg)) | set(re.findall(r'href="#([^"]+)"', svg))
    svg = re.sub(r'\s+id="(' + re.escape(name) + r'-m-[^"]+)"',
                 lambda mm: mm.group(0) if mm.group(1) in refs else "", svg)
    # animation attributes on our groups
    for gid, d in attrs.items():
        extra = "".join(f' {k}="{v}"' for k, v in d.items())
        n = svg.count(f'id="{gid}"')
        if n != 1:
            raise RuntimeError(f"{name}: id {gid} found {n} times")
        svg = svg.replace(f'id="{gid}"', f'id="{gid}"{extra}')
    svg = re.sub(r"<svg ", f'<svg class="fig-svg" data-name="{name}"{rootattr} ', svg, count=1)
    return svg.strip() + "\n"


# ------------------------------------------------------------------ driver
STATE = {}


def counts(ax):
    return dict(patches=len(ax.patches), texts=len(ax.texts), images=len(ax.images), lines=len(ax.lines))


_card = TH.card


def card_spy(ax, *a, **k):
    STATE.setdefault("before", []).append(counts(ax))
    r = _card(ax, *a, **k)
    STATE.setdefault("after", []).append(counts(ax))
    return r


def save_svg(fig, outdir, name_, pdf=True, dpi=400):
    tg = Tagger(fig, name_)
    if name_ == "training":
        tag_training(tg, fig)
    elif name_ == "replay":
        tag_replay(tg, fig)
    elif name_ == "stages_viewswap":
        tag_stages(tg, fig)
    elif name_ == "data":
        af, bf = STATE["after"], STATE["before"]
        end = counts(fig.axes[0])
        # site version (fig_data_site): cards b and c only; the static fallback / zoom PNG is written alongside
        tag_data_site(tg, fig, [(af[0], bf[1]), (af[1], end)])
        fig.savefig(SITE / "assets" / "img" / "data.png", dpi=400, transparent=True)
    plt.rcParams["svg.fonttype"] = "path" if name_ in PATH_TEXT else "none"
    plt.rcParams["svg.hashsalt"] = name_
    plt.rcParams["svg.image_inline"] = True
    import io
    buf = io.StringIO()
    fig.savefig(buf, format="svg", transparent=True, dpi=200, metadata={"Date": None, "Creator": None})
    plt.close(fig)
    OUTDIR.mkdir(parents=True, exist_ok=True)
    out = OUTDIR / f"{name_}.svg"
    out.write_text(postprocess(buf.getvalue(), name_, tg.attrs), encoding="utf-8")
    print(f"wrote {out.relative_to(SITE)}  ({out.stat().st_size / 1024:.0f} KB, {len(tg.attrs)} tagged)")


def export_fonts():
    """Source Sans 3 Regular / Semibold / Bold (the weights the figures use), subset to Latin-1, General
    Punctuation and every character that occurs in the exported SVGs, as WOFF (TTF copy if fontTools is missing)."""
    FONTDIR.mkdir(parents=True, exist_ok=True)
    src = REPORT / "figures" / "fonts"
    chars = set(chr(c) for c in range(0x20, 0x100)) | set(chr(c) for c in range(0x2000, 0x2070))
    chars |= set("×−·–—…’‘“”")
    for f in OUTDIR.glob("*.svg"):
        for t in re.findall(r"<text[^>]*>(.*?)</text>", f.read_text(encoding="utf-8"), flags=re.S):
            chars |= set(re.sub(r"<[^>]+>", "", t))
    for w in ("Regular", "Semibold", "Bold"):
        f = src / f"SourceSans3-{w}.ttf"
        try:
            from fontTools import subset
        except ImportError:
            shutil.copy2(f, FONTDIR / f.name); continue
        opt = subset.Options(); opt.flavor = "woff"; opt.layout_features = ["*"]
        font = subset.load_font(str(f), opt)
        sub = subset.Subsetter(opt); sub.populate(unicodes=[ord(c) for c in chars]); sub.subset(font)
        subset.save_font(font, str(FONTDIR / f"SourceSans3-{w}.woff"), opt)


if __name__ == "__main__":
    names = sys.argv[1:] or NAMES
    TH.set_theme("dark")
    TH.save = save_svg
    TH.card = card_spy
    for n in names:
        STATE.clear()
        (fig_data_site if n == "data" else MF.FIGS[n])()
    export_fonts()
    # css/figures.css reserves each chart's height from these (aspect-ratio per data-fig); update it if they change
    print("viewBox sizes (keep css/figures.css aspect-ratio rules in sync):")
    for f in sorted(OUTDIR.glob("*.svg")):
        m = re.search(r'viewBox="([^"]+)"', f.read_text(encoding="utf-8")[:4000])
        if m:
            _, _, w, h = m.group(1).split()
            print(f'  [data-fig="{f.stem}"] .fig-stage {{ aspect-ratio: {w} / {h}; }}')
