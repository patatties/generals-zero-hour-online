"""Paints the Y-20A Kunpeng atlas (y20.py) in the Zero Hour style (style.py, "style 2"; pure numpy).

PLAAF light blue-grey all over (scheme "plaaf_grey": a slightly bluer air_grey with the Aurora's luminance targets),
the radome and the anti-glare panel in front of the windscreen dark grey ("plaaf_dark", the same hues at ~0.5-0.6x the targets).
Detail: fuselage frames and longitudinal panel lines, the crew door, both paratroop doors, the aft cargo door, the
ramp (plain underside: only its outline; ribs and a hazard edge on the inside), the gear sponsons' doors, the flight
deck glazing, wing slats, flaps and ailerons, cowling rings, fan blades with a white spinner mark (the fans turn),
the rudder and elevators, rivet rows. Decals (generic, our own; no real insignia, serials or characters): a red star
with a yellow rim flanked by red bars with yellow edges on the rear fuselage sides and on both wings (top and
bottom), a red nose number "781", a red fin band with a white fictional serial "G-5180" (letter prefix: cannot be a real one), red intake bands, a rescue
arrow at the crew door, NO STEP / walkway lines on the wings, vents on the sponsons, exhaust soot on the flaps.

    python y20_paint.py <bake.npz> <outdir> [variants]      (paints from saved bakes, for tuning; needs Pillow)
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust=0.0, streak_len=0.35, fade=0.6, light=0.45, mottle=0.6)   # aircraft: no ground dust, short exhaust / oil streaks
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_FUSE, OBJ_WINGS, OBJ_HC, OBJ_RAMP = 0, 1, 2, 3
OBJ_FANS = (4, 5, 6, 7)
G_FUSE, G_WING_C, G_WING_L, G_WING_R, G_FIN, G_STAB, G_SPONSON, G_FAIRING, G_BAY = 0, 1, 2, 3, 4, 5, 6, 7, 8
G_NAC = (11, 12, 13, 14)
GLASS_RGB = (0.08, 0.13, 0.17)

_GREY = [(0.06, 0.07, 0.09), (0.18, 0.20, 0.24), (0.35, 0.38, 0.43), (0.53, 0.57, 0.62), (0.70, 0.74, 0.79),
         (0.86, 0.89, 0.92), (0.94, 0.96, 0.98)]
_AIR = style.SCHEMES["air_grey"]
style.scheme("plaaf_grey", _GREY, _AIR.top_q, _AIR.side_q)
style.scheme("plaaf_dark", _GREY, _AIR.top_q * 0.5, _AIR.side_q * 0.6)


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
    spon = fobj & (c.group == G_SPONSON)
    wobj = body & (c.obj == OBJ_WINGS)
    wing = wobj & np.isin(c.group, [G_WING_C, G_WING_L, G_WING_R])
    fin = wobj & (c.group == G_FIN)
    stab = wobj & (c.group == G_STAB)
    nac = wobj & np.isin(c.group, list(G_NAC))
    rmp = body & (c.obj == OBJ_RAMP)
    hcw = c.cov & (c.obj == OBJ_HC)
    top = c.top(0.6)
    side = c.side(0.55)
    fside = fuse & side & (ay > 1.8)
    u_side = -np.sign(c.ny) * x                 # reads left to right on both sides
    hinge, rend = g["hinge"], g["ramp_end"]

    # ---- fuselage: frames, longitudinal lines, rivet rows
    c.seam(_nearest(s, [1.9, 5.2, 9.0, 13.0, 17.0, 21.0, 25.0, 28.8, 33.0, 36.0, 39.5, 43.0]), fuse & (s < 45.8), w=0.03)
    for zl in (1.6, 4.4):
        c.seam(z - zl, fside & (s > 5.0) & (s < 36.0), w=0.025)
        c.bolts(_periodic(s, 0.45), z - zl - 0.14, fside & (np.abs(z - zl - 0.14) < 0.05) & (s > 5.5) & (s < 35.0), r=0.035)
    c.seam(y, fuse & top & (s > 4.5) & (s < 7.5), w=0.02)
    # doors: crew entrance (left, forward) with a rescue arrow, paratroop doors (both sides, aft), the aft cargo door
    c.rect(s, z, 5.5, 1.25, 0.5, 1.0, fside & (y > 0) & (s < 7.0), w=0.03)
    style.arrow(c, -(s - 6.6), z - 1.6, 0.8, fside & (y > 0) & (np.abs(s - 6.6) < 0.5) & (np.abs(z - 1.6) < 0.5),
                colour=style.RED)
    c.rect(s, z, 28.3, 1.6, 0.5, 1.15, fside & (s > 27.3) & (s < 29.3), w=0.03)
    aft = fuse & (c.nz < -0.25) & (s > rend - 0.2) & (s < 42.5)
    c.rect(s, y, (rend + 42.0) / 2, 0.0, (42.0 - rend) / 2, 1.55, aft, w=0.03)
    # sponsons: gear doors, a vent at the back
    c.rect(s, z, 23.0, 1.15, 3.6, 0.85, spon & side, w=0.03)
    c.seam(_nearest(s, [20.6, 23.0, 25.4]), spon & side & (np.abs(z - 1.15) < 0.85), w=0.025)
    style.vent(c, s - 27.9, z - 1.4, 0.35, 0.4, spon & side & (np.abs(s - 27.9) < 0.5), n=4)
    # flight-deck glazing: windscreen and side windows, with frames; eyebrow windows
    fr = fuse & (c.nx > 0.30) & (s > 2.0) & (s < 3.3) & (z > 4.15) & (z < 4.95) & (ay < 1.75)
    c.decal(fr & ~(np.abs(_periodic(y, 0.85, 0.0)) < 0.07), GLASS_RGB)
    sw = fuse & side & (s > 3.35) & (s < 4.9) & (z > 4.25) & (z < 4.9) & ~(np.abs(_periodic(s, 0.52, 3.35)) < 0.06)
    c.decal(sw, GLASS_RGB)
    # radome joint
    c.bolts(_periodic(np.arctan2(z - 2.5, y) * 2.0, 0.3), s - 1.9, fuse & (np.abs(s - 1.9) < 0.05), r=0.035)

    # ---- the ramp: plain underside (only its outline); ribs and a hazard edge on the inside
    c.seam(s - hinge - 0.08, rmp, w=0.03)
    c.seam(ay - g["ramp_w"] * 0.98, rmp & (c.nz < -0.3), w=0.025)
    inside = rmp & (c.nz > 0.3)
    c.seam(_periodic(s, 0.75, hinge), inside & (s > hinge + 0.3) & (s < rend - 0.3), w=0.02, k=0.5)
    style.hazard(c, s - (rend - 0.3), y, 0.28, 1.6, inside, width=0.3)

    # ---- wings: slats, flaps, ailerons, panel breaks, rivets
    wt = wing & (np.abs(c.nz) > 0.5) & (ay > 3.0)
    c.seam(s - (te - 0.27 * chord), wt, w=0.03)
    c.seam(s - (le + 0.12 * chord), wt, w=0.025)
    c.seam(_nearest(ay, [5.0, 10.0, 15.6, 18.5]), wt & (s > te - 0.27 * chord), w=0.025)
    c.bolts(_periodic(ay, 0.5), s - (le + 0.35 * chord), wt & top & (np.abs(s - (le + 0.35 * chord)) < 0.05), r=0.035)
    # walkway lines and NO STEP over the inner wing
    c.decal(wing & top & (ay > 3.0) & (ay < 6.2) & (np.abs(np.abs(s - (le + 0.5 * chord)) - 1.2) < 0.05), style.BLACK_INK)
    s_ns = te0 + tek * 9.0 - 0.38 * (te0 - le0 + (tek - lek) * 9.0)
    for sg in (1, -1):
        m = wing & top & (sy == sg) & (np.abs(ay - 9.0) < 1.4) & (np.abs(s - s_ns) < 0.5)
        style.no_step(c, -y, x, -sg * 9.0 - 0.75, -s_ns - 0.11, 0.22, m)
    # star and bars on both wings, top and bottom (bars along the span)
    for sg in (1, -1):
        yc = sg * 15.0
        sc = le0 + lek * 15.0 + 0.5 * (te0 - le0 + (tek - lek) * 15.0)
        star_and_bars(c, y - yc, x + sc, 1.0, wing & (np.abs(c.nz) > 0.5) & (sy == sg) & (np.abs(ay - 15.0) < 3.0)
                      & (np.abs(s - sc) < 1.3))

    # ---- nacelles: cowling rings, intake lip, red intake band, soot behind the nozzles on the flaps
    for ey in g["engines"]:
        a_ = abs(ey)
        si = g["intake"][str(a_)]
        zc = g["nac_z"][str(a_)]
        r = np.hypot(y - ey, z - zc)
        n_ = nac & (np.abs(y - ey) < 1.2)
        c.seam(_nearest(s, [si + 0.9, si + 3.6, si + 4.5]), n_ & (r > 0.9), w=0.03)
        c.decal(n_ & (r > 0.85) & (np.abs(s - si - 1.4) < 0.13), style.RED)
        c.fill(n_ & (r < 0.83) & (s > si + 0.06), "dark", 0.92)
        c.fill(n_ & (s < si + 0.08), "lite", 0.5)
        sw = np.abs(y - ey) < 0.8 + 0.10 * np.clip(s - si - 7.0, 0, None)
        soot = (wing | nac) & sw & (s > si + 5.6) & (s < te + 0.1) & (np.abs(y - ey) < 1.8)
        c.fill(soot & (c.nz < 0.3), "dark", 0.55)
        c.fill(soot & (c.nz >= 0.3) & (s > te - 0.3 * chord), "dark", 0.35)

    # ---- tail: rudder, elevators, red fin band with the serial
    fs, fc, fz0, ftop, ftc = g["fin"]
    fle = fs + (z - fz0) * 0.85
    fch = fc + (ftc - fc) * (z - fz0) / (ftop - fz0)
    c.seam(s - (fle + 0.68 * fch), fin & (z > 6.2) & (z < g["hc_fin_z"]), w=0.03)
    c.seam(_nearest(z, [7.6]), fin & (s > fle + 0.68 * fch), w=0.025)
    sz, sle0, sc0, slek, stip, sct = g["stab"]
    sle = sle0 + slek * ay
    sch = sc0 + (sct - sc0) * ay / stip
    c.seam(s - (sle + 0.68 * sch), stab & (np.abs(c.nz) > 0.5) & (ay > 0.7), w=0.03)
    fface = fin & (np.abs(c.ny) > 0.7)
    band = fface & (z > 8.35) & (z < 10.3)
    style.stripe(c, band, style.RED)
    style.stripe(c, fface & ((np.abs(z - 8.3) < 0.07) | (np.abs(z - 10.35) < 0.07)), style.YELLOW)
    fx = np.where(c.ny > 0, 1.0, -1.0) * (fle + 0.42 * fch)
    style.text(c, u_side, z, "G-5180", fx, 8.9, 0.85, band, colour=style.WHITE, align="center")

    # ---- fuselage decals: star and bars on the rear sides, the nose number, a small stencil
    star_and_bars(c, u_side - np.sign(c.ny) * 37.6, z - 3.75, 0.8, fside & (s > 34.5) & (s < 40.7) & (np.abs(z - 3.75) < 1.2))
    style.text(c, u_side, z, "781", np.where(c.ny > 0, 9.0, -9.0), 2.75, 0.8, fside & (np.abs(s - 9.0) < 1.6),
               colour=style.RED, align="center")
    style.text(c, u_side, z, "Y-20", np.where(c.ny > 0, 31.7, -31.7), 4.75, 0.32, fside & (np.abs(s - 31.7) < 1.0),
               colour=style.BLACK_INK, align="center")

    # ---- team-colour pieces: a dark edge where they meet the paint
    c.seam(ay - g["hc_tip_y"], hcw & (np.abs(ay - g["hc_tip_y"]) < 0.12) & (z < 7.5), w=0.03)
    c.seam(z - g["hc_fin_z"], hcw & (np.abs(z - g["hc_fin_z"]) < 0.12) & (ay < 0.6), w=0.03)
    c.seam(ay - g["hc_stab_y"], hcw & (np.abs(ay - g["hc_stab_y"]) < 0.12) & (z > 12.5), w=0.03)
    c.seam(_nearest(s, [6.1, 7.7]), hcw & (s > 5.9) & (s < 7.9), w=0.03)


def dark_weight(c):
    """The radome and the anti-glare panel ahead of the windscreen: the dark grey."""
    s = -c.x
    rad = (s < 1.9)
    glare = (s >= 1.9) & (s < 2.6) & (c.z > 3.6) & (np.abs(c.y) < 1.4)
    m = c.cov & (c.obj == OBJ_FUSE) & (c.group == G_FUSE) & (rad | glare)
    return m.astype(np.float32)


# ------------------------------------------------------------------------------------------- compose
def extras(c, col, s):
    """Fans: dark blade gaps on a light metal disc, a dark spinner with a white mark; the nozzles hot metal."""
    g = c.geo
    sh = np.clip(s, 0, 1.6)[..., None]
    fan = c.cov & np.isin(c.obj, list(OBJ_FANS))
    ang = np.zeros(c.cov.shape, np.float32)
    rad = np.full(c.cov.shape, 9.0, np.float32)
    for ey in g["engines"]:
        zc = g["nac_z"][str(abs(ey))]
        r = np.hypot(c.y - ey, c.z - zc)
        m = r < rad
        rad = np.where(m, r, rad)
        ang = np.where(m, np.arctan2(c.z - zc, c.y - ey), ang)
    blades = (np.abs(((ang + 0.45 * rad) / (2 * math.pi) * 20) % 1.0 - 0.5) < 0.18)
    disc = fan & (rad > 0.28)
    col = np.where((disc & blades)[..., None], np.array((0.10, 0.10, 0.11), np.float32) * (0.6 + 0.4 * sh), col)
    col = np.where((disc & ~blades)[..., None], np.array((0.55, 0.56, 0.58), np.float32) * (0.45 + 0.6 * sh), col)
    spin = fan & (rad <= 0.28)
    mark = (np.abs(((ang + 5.0 * rad) / (2 * math.pi)) % 1.0 - 0.5) < 0.12)
    col = np.where((spin & mark)[..., None], np.array(style.WHITE, np.float32) * (0.6 + 0.4 * sh), col)
    col = np.where((spin & ~mark)[..., None], np.array((0.12, 0.12, 0.13), np.float32) * (0.6 + 0.4 * sh), col)
    nz = c.cov & (c.obj == OBJ_WINGS) & (c.paint == METAL)
    col = np.where(nz[..., None], col * np.array((1.0, 0.93, 0.85), np.float32), col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged'."""
    c = Canvas(maps, geo)
    detail(c)
    wd = dark_weight(c)
    grime = style.GRIME
    style.GRIME = 0.08
    try:
        return style.compose(c, variant, layers=[("plaaf_grey", 1.0 - wd), ("plaaf_dark", wd)], extra=extras, weather=WEATHER)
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
