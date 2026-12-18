"""Site version of the robot figure (report Figure 2, dream-arena-report/figures/mimic_robot.png, read only):
two panels of identical size and corner radius, so the photo and the CAD render sit symmetrically.

    python tools/export_mimic.py        -> docs/assets/img/mimic_robot.webp

The report composite is a real photo (left, 854 x 1100 px opaque) and a CAD render with numbered callouts on a flat
background (right, 1030 x 1100 px). The photo keeps its pixels; the CAD panel is rebuilt at the photo's size: its
content (robot + callouts) is cut out by its bounding box, scaled down uniformly (no stretching) to fit with an even
margin, and centred on the same flat background colour, so no seam can show. Both panels then get the same
supersampled rounded-corner mask.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

SITE = Path(__file__).resolve().parents[1]
SRC = SITE.parent / "dream-arena-report" / "figures" / "mimic_robot.png"
OUT = SITE / "assets" / "img" / "mimic_robot.webp"

PHOTO = (0, 0, 854, 1100)          # opaque photo panel in the composite (x0, y0, x1, y1), found by alpha analysis
CAD = (892, 0, 1922, 1100)         # CAD panel
BG = (242, 243, 246)               # CAD background (flat)
RADIUS = 32                        # corner radius of both panels (px); the composite's is ~30
GAP = 36                           # between the panels (the composite's is ~35)
MARGIN = 46                        # minimum margin around the CAD content inside its panel


def rounded_mask(w, h, r, ss=4):
    m = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius=r * ss, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def main():
    im = Image.open(SRC).convert("RGBA")
    photo = im.crop(PHOTO).convert("RGB")
    W, H = photo.size
    cad = np.asarray(im.crop(CAD).convert("RGBA")).astype(int)
    # content = anything clearly off the flat background (ignore the rounded corners' transparent pixels)
    off = (np.abs(cad[..., :3] - np.array(BG)).max(-1) > 14) & (cad[..., 3] == 255)
    c = 48
    off[:c, :c] = off[:c, -c:] = off[-c:, :c] = off[-c:, -c:] = False
    ys, xs = np.where(off)
    pad = 6                                            # keep anti-aliased fringes
    box = (max(xs.min() - pad, 0), max(ys.min() - pad, 0), min(xs.max() + 1 + pad, cad.shape[1]),
           min(ys.max() + 1 + pad, cad.shape[0]))
    content = im.crop((CAD[0] + box[0], CAD[1] + box[1], CAD[0] + box[2], CAD[1] + box[3])).convert("RGB")
    cw, ch = content.size
    s = min((W - 2 * MARGIN) / cw, (H - 2 * MARGIN) / ch)
    content = content.resize((round(cw * s), round(ch * s)), Image.LANCZOS)
    panel = Image.new("RGB", (W, H), BG)
    panel.paste(content, ((W - content.width) // 2, (H - content.height) // 2))
    print(f"photo {W}x{H}; CAD content {cw}x{ch} scaled {s:.3f} -> {content.size}")

    mask = rounded_mask(W, H, RADIUS)
    out = Image.new("RGBA", (2 * W + GAP, H), (0, 0, 0, 0))
    out.paste(photo, (0, 0), mask)
    out.paste(panel, (W + GAP, 0), mask)
    out.save(OUT, "WEBP", quality=90, method=6)
    print(f"wrote {OUT.relative_to(SITE)} {out.size[0]}x{out.size[1]} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
