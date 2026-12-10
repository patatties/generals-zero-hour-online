"""Paints the H-6K atlas (h6k.py) in the Zero Hour style (style.py, "style 2"; pure numpy).

PLAAF light blue-grey all over (scheme "h6k_grey": the y20's plaaf_grey ramp with the aircraft luminance targets of
style's air_grey, so the bomb-bay door, the y20's ramp file, matches), the radome and the anti-glare panel ahead of
the flight deck dark grey ("h6k_dark", the same hues at ~0.5-0.6x the targets). Detail: fuselage frames and
longitudinal panel lines, the flight-deck glazing with frames, the crew hatch, the bomb bay (black where the ramp
covers it, an outline and hinge line round it), intake lips and cowling rings, wing slats, flaps and ailerons, the
gear pods' doors, rudder and elevators, rivet rows. Decals (generic, our own; no real insignia, serials or
characters): a red star with a yellow rim flanked by red bars with yellow edges on the rear fuselage sides and on
both wings (top and bottom), a red nose number "207", a red fin band with a white fictional serial "G-4091" (letter prefix: cannot be a real one) and yellow
edge lines, red intake bands with hazard chevrons, a red/yellow ejection triangle under the canopy, a rescue arrow,
NO STEP and walkway lines, vents on the nacelles, exhaust soot behind the nozzles. The cruise missiles: light grey
with a dark-grey radome nose, a yellow band and a red tail band.

    python h6k_paint.py <bake.npz> <outdir> [variants]      (paints from saved bakes, for tuning; needs Pillow)
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust=0.0, streak_len=0.35, fade=0.6, light=0.45, mottle=0.6)   # aircraft: no ground dust, short exhaust / oil streaks
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_FUSE, OBJ_WINGS, OBJ_HC, OBJ_BAY, OBJ_STORES = 0, 1, 2, 3, 4
G_FUSE, G_WING_C, G_WING_L, G_WING_R, G_FIN, G_STAB, G_POD_L, G_POD_R, G_CANOPY = 0, 1, 2, 3, 4, 5, 6, 7, 8
G_NAC = (11, 12)
GLASS_RGB = (0.08, 0.13, 0.17)

_GREY = [(0.06, 0.07, 0.09), (0.18, 0.20, 0.24), (0.35, 0.38, 0.43), (0.53, 0.57, 0.62), (0.70, 0.74, 0.79),
         (0.86, 0.89, 0.92), (0.94, 0.96, 0.98)]
_AIR = style.SCHEMES["air_grey"]
style.scheme("h6k_grey", _GREY, _AIR.top_q, _AIR.side_q)
style.scheme("h6k_dark", _GREY, _AIR.top_q * 0.5, _AIR.side_q * 0.6)


def star_and_bars(c, u, v, R, where):
    """Our generic marking: a red star with a yellow rim, short red bars with yellow edges either side."""
    bar = (np.abs(np.abs(u) - 1.95 * R) < 0.78 * R) & (np.abs(v) < 0.30 * R) & where
    edge = (np.abs(np.abs(u) - 1.95 * R) < 0.78 * R + 0.10 * R) & (np.abs(v) < 0.30 * R + 0.10 * R) & where
    c.decal(edge, style.YELLOW)
    c.decal(bar, style.RED)
    c.decal(where & (np.hypot(u, v) < 1.12 * R), style.YELLOW)
    c.decal(where & (np.hypot(u, v) < 1.0 * R), style.RED)
    c.decal(where & style.star_mask(u, v, 0.82 * R), style.YELLOW)
    c.decal(where & style.star_mask(u, v, 0.66 * R), style.RED)


def door_z(g, s):
    d = g["door_z"]
    return np.interp(s, [p[0] for p in d], [p[1] for p in d])


def detail(c: Canvas):
    g = c.geo
    x, y, z = c.x, c.y, c.z
    s = -x
    ay, sy = np.abs(y), np.sign(y)
    le0, lek, te0, tek, wz0, anh = g["wing"]
    le, te = le0 + lek * ay, te0 + tek * ay
    chord = te - le
    body = c.cov & (c.paint == BODY)
    fobj = body & (c.obj == OBJ_FUSE)
    fuse = fobj & (c.group == G_FUSE)
    canopy = fobj & (c.group == G_CANOPY)
    wobj = body & (c.obj == OBJ_WINGS)
    wing = wobj & np.isin(c.group, [G_WING_C, G_WING_L, G_WING_R])
    fin = wobj & (c.group == G_FIN)
    stab = wobj & (c.group == G_STAB)
    nac = wobj & np.isin(c.group, list(G_NAC))
    pod = wobj & np.isin(c.group, [G_POD_L, G_POD_R])
    bayo = body & (c.obj == OBJ_BAY)
    sto = c.cov & (c.obj == OBJ_STORES)
    hcw = c.cov & (c.obj == OBJ_HC)
    top = c.top(0.6)
    side = c.side(0.55)
    fside = fuse & side & (ay > 0.6)
    u_side = -np.sign(c.ny) * x                 # reads left to right on both sides
    hinge, bend, bw = g["hinge"], g["bay_end"], g["bay_w"]
    nac_y, nac_z, nac_r, s_in, s_noz = g["nac"]

    # ---- fuselage: frames, longitudinal lines, rivet rows
    c.seam(_nearest(s, [2.55, 8.2, 10.6, 13.0, 15.6, 18.0, 23.5, 26.5, 29.5, 32.4]), fuse & (s > 2.4) & (s < 34.0), w=0.03)
    for zl in (1.45, 2.95):
        c.seam(z - zl, fside & (s > 8.3) & (s < 30.0), w=0.025)
        c.bolts(_periodic(s, 0.45), z - zl - 0.12, fside & (np.abs(z - zl - 0.12) < 0.05) & (s > 8.6) & (s < 29.0), r=0.035)
    c.seam(y, fuse & top & (s > 8.3) & (s < 22.0), w=0.02)
    # radome joint (the H-6K's solid nose) with a bolt ring
    c.seam(s - 2.5, fuse & (np.abs(s - 2.5) < 0.1), w=0.03)
    c.bolts(_periodic(np.arctan2(z - 2.05, y) * 1.2, 0.3), s - 2.62, fuse & (np.abs(s - 2.62) < 0.05), r=0.035)
    # crew hatch under the flight deck, a rescue arrow beside the canopy, an ejection triangle
    c.rect(s, y, 6.6, 0.0, 0.55, 0.42, fuse & (c.nz < -0.5) & (s > 5.8) & (s < 7.4), w=0.03)
    style.arrow(c, -(s - 7.7), z - 3.05, 0.7, fside & (y > 0) & (np.abs(s - 7.7) < 0.45) & (np.abs(z - 3.05) < 0.4),
                colour=style.RED)
    for sg in (1, -1):
        u = sg * (s - 5.0)
        v = z - 2.95
        tri = fside & (sy == sg) & (v > -0.18) & (v < 0.2) & (np.abs(u) < (0.2 - v) * 0.6)
        tri_in = tri & (v > -0.11) & (np.abs(u) < (0.12 - v) * 0.6 - 0.02)
        c.decal(tri, style.RED)
        c.decal(tri_in, style.YELLOW)
    # flight-deck glazing: framed windows on the canopy hump
    # windscreen (the forward-facing panels) and a row of side windows; the roof stays painted
    ws = canopy & (c.nx > 0.30) & (s > 2.9) & (s < 4.3) & (z > 3.35)
    c.decal(ws & ~((np.abs(y) < 0.06) | (np.abs(np.abs(y) - 0.5) < 0.05)), GLASS_RGB)
    sw = canopy & (np.abs(c.ny) > 0.45) & (c.nx <= 0.30) & (s > 3.6) & (s < 6.3) & (z > 3.48) & (z < 3.80)
    c.decal(sw & ~(np.abs(_periodic(s, 0.68, 3.6)) < 0.06), GLASS_RGB)
    c.seam(s - 6.6, canopy & (np.abs(s - 6.6) < 0.1), w=0.03)
    # spine fairing seam
    c.seam(s - 11.0, fuse & top & (np.abs(s - 11.0) < 0.1) & (ay < 0.4), w=0.025)

    # ---- the bomb bay: black where the ramp covers it (seen when it opens), an outline and the hinge line around
    under = bayo & (c.nz < -0.35)
    inside = under & (s > hinge + 0.02) & (s < bend - 0.05) & (ay < bw - 0.02)
    c.decal(inside, (0.035, 0.035, 0.04))
    c.seam(s - (hinge - 0.1), bayo & (np.abs(s - hinge + 0.1) < 0.1), w=0.03)
    c.seam(_nearest(s, [hinge - 2.4, hinge - 1.2]), bayo & (s < hinge - 0.2), w=0.025)
    style.vent(c, s - (hinge - 1.6), y, 0.30, 0.45, bayo & (c.nz < -0.5) & (np.abs(s - hinge + 1.6) < 0.4) & (ay < 0.55),
               n=4)

    # ---- wings: slats, flaps, ailerons, panel breaks, rivets, fences are plain
    wt = wing & (np.abs(c.nz) > 0.5) & (ay > 3.2)
    c.seam(s - (te - 0.26 * chord), wt, w=0.03)
    c.seam(s - (le + 0.10 * chord), wt & (ay > 7.0), w=0.025)
    c.seam(_nearest(ay, [5.4, 7.6, 10.5, 13.8]), wt & (s > te - 0.26 * chord), w=0.025)
    c.bolts(_periodic(ay, 0.5), s - (le + 0.35 * chord), wt & top & (np.abs(s - (le + 0.35 * chord)) < 0.05), r=0.035)
    # walkway lines and NO STEP over the inner wing
    c.decal(wing & top & (ay > 3.3) & (ay < 6.0) & (np.abs(np.abs(s - (le + 0.5 * chord)) - 1.1) < 0.05), style.BLACK_INK)
    s_ns = te0 + tek * 8.0 - 0.36 * (te0 - le0 + (tek - lek) * 8.0)
    for sg in (1, -1):
        m = wing & top & (sy == sg) & (np.abs(ay - 8.0) < 1.4) & (np.abs(s - s_ns) < 0.5)
        style.no_step(c, -y, x, -sg * 8.0 - 0.75, -s_ns - 0.11, 0.22, m)
    # star and bars on both wings, top and bottom (bars along the span)
    for sg in (1, -1):
        yc = sg * 11.6
        sc = le0 + lek * 11.6 + 0.5 * (te0 - le0 + (tek - lek) * 11.6)
        star_and_bars(c, y - yc, x + sc, 0.85, wing & (np.abs(c.nz) > 0.5) & (sy == sg) & (np.abs(ay - 11.6) < 2.6)
                      & (np.abs(s - sc) < 1.1))

    # ---- nacelles: intake lip ring, red intake band with chevrons, cowling rings, vents, dark inside, soot aft
    for sg in (1, -1):
        ey = sg * nac_y
        r = np.hypot(y - ey, z - nac_z)
        n_ = nac & (np.abs(y - ey) < 1.2)
        c.seam(_nearest(s, [s_in + 1.3, s_in + 1.8, s_in + 5.5, s_noz - 2.8]), n_ & (r > 0.8), w=0.03)
        band = n_ & (r > 0.8) & (np.abs(s - s_in - 0.95) < 0.22)
        c.decal(band, style.RED)
        chev = band & (np.abs(_periodic(np.arctan2(z - nac_z, y - ey) * 0.95 + (s - s_in) * 1.0, 0.35)) < 0.07)
        c.decal(chev, style.YELLOW)
        c.fill(n_ & (r < 0.80) & (s > s_in + 0.05), "dark", 0.92)
        c.fill(n_ & (s < s_in + 0.08), "lite", 0.5)
        style.vent(c, s - (s_in + 3.4), z - (nac_z - 0.1), 0.35, 0.3,
                   n_ & side & (sy * (y - ey) > 0.4) & (np.abs(s - s_in - 3.4) < 0.45), n=4)
        soot = (fuse | nac | bayo) & (np.abs(y - ey) < 0.9) & (s > s_noz - 0.6) & (s < s_noz + 4.0)
        c.fill(soot & (c.nz < 0.5), "dark", 0.45)
    # gear pods: door seams
    c.seam(_nearest(s, [g["pod"][2] + 2.4, g["pod"][3] - 3.4]), pod, w=0.03)
    c.seam(y - np.sign(y) * g["pod"][0], pod & (c.nz < -0.6) & (s > g["pod"][2] + 2.4) & (s < g["pod"][3] - 3.4), w=0.025)

    # ---- tail: rudder, elevators, red fin band with the serial, yellow edges
    fs, fc, fz0, ftop, ftc, fk = g["fin"]
    fle = fs + (z - fz0) * fk
    fch = fc + (ftc - fc) * (z - fz0) / (ftop - fz0)
    c.seam(s - (fle + 0.70 * fch), fin & (z > 3.8) & (z < g["hc_fin_z"]), w=0.03)
    c.seam(_nearest(z, [5.2]), fin & (s > fle + 0.70 * fch), w=0.025)
    sz, sle0, sc0, slek, stip, sct = g["stab"]
    sle = sle0 + slek * ay
    sch = sc0 + (sct - sc0) * ay / stip
    c.seam(s - (sle + 0.68 * sch), stab & (np.abs(c.nz) > 0.5) & (ay > 0.7), w=0.03)
    fface = fin & (np.abs(c.ny) > 0.7)
    band = fface & (z > 4.85) & (z < 6.35)
    style.stripe(c, band, style.RED)
    style.stripe(c, fface & ((np.abs(z - 4.8) < 0.07) | (np.abs(z - 6.4) < 0.07)), style.YELLOW)
    zc = 5.6
    fx = np.where(c.ny > 0, 1.0, -1.0) * (fs + (zc - fz0) * fk + 0.40 * (fc + (ftc - fc) * (zc - fz0) / (ftop - fz0)))
    style.text(c, u_side, z, "G-4091", fx, 5.18, 0.85, band, colour=style.WHITE, align="center")

    # ---- fuselage decals: star and bars on the rear sides, the nose number, stencils
    star_and_bars(c, u_side - np.sign(c.ny) * 26.8, z - 2.5, 0.62, fside & (s > 24.5) & (s < 29.2) & (np.abs(z - 2.5) < 0.9))
    style.text(c, u_side, z, "207", np.where(c.ny > 0, 4.6, -4.6), 1.55, 0.62, fside & (np.abs(s - 4.6) < 1.3),
               colour=style.RED, align="center")
    style.text(c, u_side, z, "H-6K", np.where(c.ny > 0, 31.0, -31.0), 2.55, 0.26, fside & (np.abs(s - 31.0) < 0.9),
               colour=style.BLACK_INK, align="center")

    # ---- missiles: radome nose dark, a yellow band behind it, a red band at the tail
    for ay_p in g["pylons"]:
        lep, tep = le0 + lek * ay_p, te0 + tek * ay_p
        s0 = lep + 0.45 * (tep - lep) - g["msl"][0] * 0.55
        m_ = sto & (np.abs(ay - ay_p) < 0.8)
        c.fill(m_ & (s < s0 + 0.75), "dark", 0.85)
        c.decal(m_ & (np.abs(s - s0 - 1.05) < 0.12) & (z < 1.6), style.YELLOW)
        c.decal(m_ & (np.abs(s - s0 - g["msl"][0] + 0.95) < 0.1) & (z < 1.6) & (np.abs(ay - ay_p) < 0.4), style.RED)

    # ---- team-colour pieces: a dark edge where they meet the paint
    c.seam(ay - g["hc_tip_y"], hcw & (np.abs(ay - g["hc_tip_y"]) < 0.12) & (z < 2.5), w=0.03)
    c.seam(z - g["hc_fin_z"], hcw & (np.abs(z - g["hc_fin_z"]) < 0.12) & (ay < 0.6), w=0.03)
    c.seam(ay - g["hc_stab_y"], hcw & (np.abs(ay - g["hc_stab_y"]) < 0.12) & (z > 2.5) & (s > 25), w=0.03)
    c.seam(_nearest(s, [8.5, 9.9]), hcw & (s > 8.3) & (s < 10.1), w=0.03)


def dark_weight(c):
    """The radome and the anti-glare panel ahead of the flight deck: the dark grey."""
    s = -c.x
    rad = (s < 2.5)
    glare = (s >= 2.5) & (s < 3.1) & (c.z > 2.9) & (np.abs(c.y) < 0.7)
    m = c.cov & (c.obj == OBJ_FUSE) & np.isin(c.group, [G_FUSE, G_CANOPY]) & (rad | glare)
    return m.astype(np.float32)


def extras(c, col, s):
    """The nozzles heat-tinted metal."""
    nz = c.cov & (c.obj == OBJ_WINGS) & (c.paint == METAL)
    return np.where(nz[..., None], col * np.array((1.0, 0.92, 0.82), np.float32), col)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged'."""
    c = Canvas(maps, geo)
    detail(c)
    wd = dark_weight(c)
    grime = style.GRIME
    style.GRIME = 0.08
    try:
        return style.compose(c, variant, layers=[("h6k_grey", 1.0 - wd), ("h6k_dark", wd)], extra=extras, weather=WEATHER)
    finally:
        style.GRIME = grime


if __name__ == "__main__":
    import json, os, sys
    from PIL import Image
    zf = np.load(sys.argv[1])
    maps = {k: zf[k] for k in zf.files if k != "geo"}
    geo = json.loads(str(zf["geo"]))
    os.makedirs(sys.argv[2], exist_ok=True)
    for var in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new", "damaged", "hulk", "hc"]):
        img, cv = paint(maps, geo, var)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}.png"))
        print(var, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
