"""Paints the RQ-4 Global Hawk atlas (rq4.py) in the shared style (style.py, "style 2"), pure numpy.

Light aircraft grey all over (the RQ-4's overall grey, air_grey), bold panel lines: the radome seam round the nose
bulge, fuselage frames, the wing's spar and control-surface hinge lines and its span-wise breaks, the V-tail's
ruddervators, nacelle rings and access panels; decals at vanilla density: the USA shield emblem on the nose sides,
"U.S. AIR FORCE" along the fuselage, a star on the left upper and right lower wing, a tail code and number on the V-tail,
NO STEP boxes at the wing roots, a red intake-danger arrow and stencil on the nacelle, a black walkway line on the
spine, and a heat-tinted nozzle. Team colour comes from the HOUSECOLOR01 mesh (wing tips, V-tail tips, nacelle band).
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust=0.0, streak_len=0.35, fade=0.6, light=0.45, mottle=0.6)   # aircraft: no ground dust, short exhaust / oil streaks
from style import Canvas, _aa, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_BODY, OBJ_FAN, OBJ_HC = 0, 1, 2
G_FUSE, G_WING, G_TAIL, G_NAC, G_FAIRING = 0, 1, 2, 3, 4
RED = (0.72, 0.10, 0.06)


def detail(c: Canvas):
    g = c.geo
    x, y, z = c.x, c.y, c.z
    s = -x                                            # station: metres aft of the nose tip
    ay = np.abs(y)
    body = c.cov & (c.paint == BODY)
    bo = body & (c.obj == OBJ_BODY)
    hc = c.cov & (c.obj == OBJ_HC)
    fus = bo & (c.group == G_FUSE)
    wing = (body & (c.group == G_WING)) & (ay > 0.75)
    tail = body & (c.group == G_TAIL)
    nac = body & (c.group == G_NAC)

    # ---- fuselage: radome seam round the nose bulge, frames, gear doors, access panels
    c.seam(s - 2.75, fus & (z > 0.25), w=0.018)
    c.seam(_nearest(s, [0.55, 4.6, 6.2, 9.0, 11.2, 13.1]), fus, w=0.014)
    side = fus & c.side(0.6)
    c.rect(s, z, 7.6, 0.05, 0.45, 0.22, side & (s > 6.9) & (s < 8.3), w=0.012, k=0.55)        # avionics bay doors
    c.rect(s, z, 10.3, 0.05, 0.40, 0.16, side & (s > 9.7) & (s < 10.9), w=0.012, k=0.55)
    c.bolts(_periodic(s, 0.22), z - 0.55, side & (np.abs(z - 0.55) < 0.03) & (s > 3.0) & (s < 12.0), r=0.022)
    under = bo & (c.nz < -0.6)
    c.rect(s, y, 3.3, 0.0, 0.45, 0.18, under & (np.abs(s - 3.3) < 0.55), w=0.012, k=0.6)   # nose-gear doors
    c.rect(s, ay, 7.0, 0.42, 0.55, 0.15, under & (np.abs(s - 7.0) < 0.65), w=0.012, k=0.6)  # main-gear doors
    # spine walkway lines on top of the wing fairing and a black anti-glare on the radome's top
    top = bo & c.top(0.8)
    c.fill(top & (np.abs(ay - 0.30) < 0.018) & (s > 5.0) & (s < 8.2), "dark", 0.9)

    # ---- wings: front spar line, control-surface hinge line, span-wise breaks of flaps and ailerons
    le0, le_k = g["wing_le"]
    c0, c1, ytip = g["wing_c"]
    t = np.clip(ay / ytip, 0, 1)
    chord = c0 + (c1 - c0) * t ** 0.85
    lead = le0 + le_k * ay
    xc = (s - lead) / np.maximum(chord, 0.1)          # 0 at the leading edge, 1 at the trailing edge
    wa = (body | hc) & (np.isin(c.group, [G_WING])) & (ay > 0.75)
    c.seam(xc - 0.74, wa & (xc > 0.55), w=0.016)
    c.seam(xc - 0.16, wa & (xc < 0.35), w=0.010, k=0.5)
    brk = _nearest(ay, [4.2, 8.4, 12.2, 15.6, 18.0])
    c.seam(brk, wa & (xc > 0.74), w=0.014)
    c.bolts(_periodic(ay, 0.45), (xc - 0.08) * chord, wa & (np.abs(xc - 0.08) * chord < 0.03) & c.top(0.6), r=0.02)
    # ---- V-tail: ruddervator hinge line
    ta = (body | hc) & (c.group == G_TAIL)
    tle = 12.05 + np.hypot(y, z - 0.52) * math.tan(math.radians(32))
    tch = np.maximum(1.95 - np.hypot(y, z - 0.52) / g["tail_len"], 0.5)
    c.seam((s - tle) / tch - 0.66, ta & (s > tle + 0.4), w=0.014)

    # ---- nacelle: rings and access panels, intake lip
    nz_ = g["nac"]
    nl = g["nac_lip"]
    c.seam(_nearest(s, [nl + 0.32, nl + 4.0, nl + 5.6]), nac, w=0.014)
    nsd = nac & (np.abs(z - nz_) < 0.3) & c.side(0.6)
    c.rect(s, z, nl + 2.9, nz_, 0.55, 0.22, nsd & (s > nl + 2.2) & (s < nl + 3.6), w=0.012, k=0.6)
    c.bolts(_periodic(s, 0.20), z - (nz_ + 0.25), nsd & (np.abs(z - (nz_ + 0.25)) < 0.025) & (s > nl + 3.2) & (s < nl + 5.4), r=0.018)

    # ---- decals
    u_side = np.where(y > 0, s, -s)                    # runs to the viewer's right on each side
    nose_side = fus & c.side(0.55) & (s > 3.0) & (s < 4.6)
    style.emblem(c, u_side - np.where(y > 0, 3.8, -3.8), z - 0.30, 0.34, nose_side)
    fs = fus & c.side(0.5) & (s > 5.6) & (s < 11.5)
    text_s = "U.S. AIR FORCE"
    h = 0.26
    style.text(c, u_side, z, text_s, np.where(y > 0, 8.3, -8.3), -0.27, h, fs, align="center")
    # stars: upper left wing, lower right wing (US practice), white star in a dark ring
    ws = wing & (np.abs(ay - 10.0) < 0.9)
    up_l = ws & (y > 0) & (c.nz > 0.5)
    lo_r = ws & (y < 0) & (c.nz < -0.5)
    for m in (up_l, lo_r):
        cx = np.where(m, s - (lead + 0.40 * chord), 0)
        disc = m & (np.hypot(ay - 10.0, cx) < 0.46)
        c.decal(disc, style.BLACK_INK)
        style.small_star(c, ay - 10.0, -cx, 0.38, m, colour=style.WHITE)
    # NO STEP at the wing roots, walkway arrows
    for sgn in (1, -1):
        e = wing & (c.nz > 0.6) & (sgn * y > 1.2) & (sgn * y < 3.2)
        style.no_step(c, ay - 1.35, -(s - (lead + 0.55 * chord)), 0.0, -0.05, 0.11, e)
    # V-tail: tail code and number on the outer faces
    tv = tail & (np.hypot(y, z - 0.52) > 0.4) & (np.hypot(y, z - 0.52) < 1.9) & (c.ny * np.sign(y) > 0.3)
    r_t = np.hypot(y, z - 0.52)
    style.text(c, u_side, r_t, "AF", np.where(y > 0, 13.1, -13.1), 0.95, 0.30, tv, colour=style.BLACK_INK, align="center")
    style.text(c, u_side, r_t, "2041", np.where(y > 0, 13.3, -13.3), 0.60, 0.16, tv, colour=style.BLACK_INK, align="center")
    # nacelle: intake danger arrow and stencil, hazard band at the lip's root
    ns = nac & c.side(0.45) & (s > nl + 0.35) & (s < nl + 1.45)
    style.arrow(c, z - nz_, -(u_side - np.where(y > 0, nl + 0.75, -(nl + 0.75))), 0.55, ns & (np.abs(z - nz_) < 0.2), colour=RED)
    style.text(c, u_side, z, "DANGER", np.where(y > 0, nl + 0.80, -(nl + 0.80)), nz_ + 0.18, 0.08, ns, colour=RED, align="center")
    # spine chevron ahead of the intake
    style.chevron(c, y, -(s - 6.9), 0.30, fus & top & (s > 6.4) & (s < 7.5) & (ay < 0.35), up=True)
    # small stencils on the forward fuselage sides
    fs2 = fus & c.side(0.6) & (s > 1.2) & (s < 2.6)
    style.text(c, u_side, z, "RQ-4", np.where(y > 0, 1.9, -1.9), -0.15, 0.13, fs2, align="center")


def _extra(c, col, s):
    """Heat-tinted nozzle and exhaust cone, a darker metal fan."""
    nl = c.geo["nac_lip"]
    st_ = -c.x
    met = c.cov & (c.paint == METAL) & (c.obj == OBJ_BODY) & (st_ > nl + 5.8)
    heat = np.array((0.36, 0.30, 0.26), np.float32) * (0.45 + 0.8 * np.clip(s, 0, 1.4))[..., None]
    col = np.where(met[..., None], heat, col)
    # the V-tail's outer faces point down: keep them in the side faces' range (they would read black)
    tl = c.cov & (c.group == G_TAIL) & (c.nz < -0.2) & (c.paint == BODY)
    col = np.where(tl[..., None], np.clip(col * 1.7 + 0.04, 0, 1), col)
    fan = c.cov & (c.obj == OBJ_FAN)
    col = np.where(fan[..., None], np.array((0.30, 0.31, 0.33), np.float32) * (0.5 + 0.7 * np.clip(s, 0, 1.4))[..., None], col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new' or 'hc' (the HOUSECOLOR mesh's grey)."""
    c = Canvas(maps, geo)
    detail(c)
    vis = c.cov & (c.paint == BODY) & (c.obj == OBJ_BODY) & (c.nz > -0.3)
    return style.compose(c, variant, layers=[("air_grey", None)], visible=vis, extra=_extra, weather=WEATHER)


if __name__ == "__main__":
    # python rq4_paint.py <bake.npz> <outdir>: paints from saved bakes (for tuning, needs Pillow)
    import json, os, sys
    from PIL import Image
    zf = np.load(sys.argv[1])
    maps = {k: zf[k] for k in zf.files if k != "geo"}
    geo = json.loads(str(zf["geo"]))
    os.makedirs(sys.argv[2], exist_ok=True)
    for var in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new", "hc"]):
        img, cv = paint(maps, geo, var)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}.png"))
        print(var, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
