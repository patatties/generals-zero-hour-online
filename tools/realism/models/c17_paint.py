"""Paints the C-17A Globemaster III atlas (c17.py) in the Zero Hour style (style.py, "style 2"; pure numpy).

USAF "Globemaster grey" all over (a scheme made here, between style's air_grey and air_dark: bright tops, dark sides
and belly, like the original USA aircraft at RTS distance). Detail: fuselage frames and the longitudinal panel lines,
the crew door, both paratroop doors, the aft cargo door and the ramp (ribs, yellow/black hazard edge), the gear
sponsons' doors, the flight-deck glazing, wing slats, flaps, spoilers and ailerons, cowling rings, fan blades with a
white spinner mark (it shows the fans turning), the rudder and elevators, rivet rows. Decals (generic, our own): our
USA emblem on the aft fuselage sides and on both upper wings, "U.S. AIR FORCE" along the forward fuselage, a black
"AF" tail code with a serial and a yellow band under the team-colour fin top, red intake danger bands, NO STEP and
walkway lines on the wings, formation lights, exhaust soot on the blown flaps.

    python c17_paint.py <bake.npz> <outdir> [variants]      (paints from saved bakes, for tuning; needs Pillow)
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
FORMATION = (0.72, 0.88, 0.50)

_q = (np.array([0.30, 0.48, 0.63, 0.73, 0.80]), np.array([0.12, 0.20, 0.30, 0.41, 0.52]))
style.scheme("c17_grey", [(0.055, 0.06, 0.065), (0.16, 0.17, 0.19), (0.31, 0.33, 0.36), (0.46, 0.49, 0.52),
                          (0.62, 0.65, 0.68), (0.79, 0.81, 0.84), (0.90, 0.91, 0.93)], *_q)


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
    fside = fuse & side & (ay > 2.0)
    u_side = -np.sign(c.ny) * x                 # reads left to right on both sides
    hinge, rend = g["hinge"], g["ramp_end"]

    # ---- fuselage: frames, longitudinal lines, rivet rows
    c.seam(_nearest(s, [2.2, 5.4, 9.5, 14.0, 18.5, 23.0, 27.5, 31.0, 35.5, 39.5, 43.8]), fuse & (s < 47.5), w=0.03)
    for zl in (1.7, 5.9):
        c.seam(z - zl, fside & (s > 5.0) & (s < 40.0), w=0.025)
        c.bolts(_periodic(s, 0.45), z - zl - 0.14, fside & (np.abs(z - zl - 0.14) < 0.05) & (s > 5.5) & (s < 39.0), r=0.035)
    c.seam(y, fuse & top & (s > 5.0) & (s < 15.5), w=0.02)
    # doors: crew entrance (left, forward), paratroop doors (both sides, aft), the aft cargo door under the tail
    c.rect(s, z, 6.3, 1.35, 0.55, 1.05, fside & (y > 0) & (s < 8.0), w=0.03)
    c.rect(s, z, 31.6, 1.75, 0.55, 1.25, fside & (s > 30.5) & (s < 32.8), w=0.03)
    aft = fuse & (c.nz < -0.25) & (s > rend - 0.2) & (s < 45.5)
    c.rect(s, y, (rend + 45.0) / 2, 0.0, (45.0 - rend) / 2, 2.3, aft, w=0.03)
    c.seam(_periodic(s, 1.1, rend), aft & (ay < 2.2), w=0.015, k=0.45)
    # sponsons: gear doors
    c.rect(s, z, 25.0, 1.3, 5.0, 0.95, spon & side, w=0.03)
    c.seam(_nearest(s, [22.0, 26.5]), spon & side & (np.abs(z - 1.3) < 0.95), w=0.025)
    # flight-deck glazing: windscreen and side windows, with frames
    gl = fuse & (s > 2.3) & (s < 4.9) & (z > 4.7) & (z < 6.3) & (c.nz < 0.9)
    frames = ((np.abs(_periodic(s, 0.62, 2.3)) < 0.06) & side) | ((np.abs(_periodic(y, 0.75, 0.0)) < 0.06) & (c.nx > 0.35))
    c.decal(gl & ~frames, GLASS_RGB)
    c.decal(fuse & side & (s > 5.6) & (s < 7.2) & (np.abs(z - 5.75) < 0.22) & (np.abs(_periodic(s, 0.8, 5.8)) < 0.25), GLASS_RGB)
    # refuelling receptacle on the spine: a white outline
    rr = fuse & (c.nz > 0.3) & (np.abs(s - 5.6) < 0.75) & (ay < 0.5)
    c.decal(rr & ((np.abs(np.abs(s - 5.6) - 0.68) < 0.06) | (np.abs(ay - 0.44) < 0.06)), style.WHITE)
    # radome joint
    c.bolts(_periodic(np.arctan2(z - 3.2, y) * 2.0, 0.3), s - 2.05, fuse & (np.abs(s - 2.05) < 0.05), r=0.035)

    # ---- the ramp: ribs, outline, hazard edge
    c.seam(_periodic(s, 0.9, hinge), rmp & (c.nz < -0.3) & (s > hinge + 0.3) & (s < rend - 0.3), w=0.02, k=0.5)
    style.hazard(c, s - (rend - 0.35), y, 0.32, 2.3, rmp & (c.nz < -0.3), width=0.35)
    c.seam(s - hinge - 0.1, rmp, w=0.03)

    # ---- wings: slats, flaps, spoilers, ailerons, panel breaks, rivets
    wt = wing & (np.abs(c.nz) > 0.5) & (ay > 3.6)
    c.seam(s - (te - 0.28 * chord), wt, w=0.03)
    c.seam(s - (le + 0.12 * chord), wt, w=0.025)
    c.seam(s - (te - 0.42 * chord), wt & top & (ay < 17.0) & (s < te - 0.28 * chord), w=0.02)
    c.seam(_nearest(ay, [5.6, 11.2, 17.0, 21.8]), wt & (s > te - 0.42 * chord), w=0.025)
    c.bolts(_periodic(ay, 0.5), s - (le + 0.35 * chord), wt & top & (np.abs(s - (le + 0.35 * chord)) < 0.05), r=0.035)
    # walkway lines and NO STEP over the inner wing
    c.decal(wing & top & (ay > 3.6) & (ay < 7.0) & (np.abs(np.abs(s - (le + 0.5 * chord)) - 1.3) < 0.05), style.BLACK_INK)
    s_ns = te0 + tek * 9.6 - 0.38 * (te0 - le0 + (tek - lek) * 9.6)
    for sg in (1, -1):
        m = wing & top & (sy == sg) & (np.abs(ay - 9.6) < 1.4) & (np.abs(s - s_ns) < 0.5)
        style.no_step(c, -y, x, -sg * 9.6 - 0.75, -s_ns - 0.11, 0.22, m)
    # our USA emblem on both upper wings
    for sg in (1, -1):
        yc = sg * 17.5
        sc = le0 + lek * 17.5 + 0.5 * (te0 - le0 + (tek - lek) * 17.5)
        style.emblem(c, -(y - yc), x + sc, 1.5, wing & top & (sy == sg) & (np.abs(ay - 17.5) < 1.6) & (np.abs(s - sc) < 1.8))

    # ---- nacelles: cowling rings, intake lip, intake danger band, soot behind the nozzles on the flaps
    for ey in g["engines"]:
        a_ = abs(ey)
        si = g["intake"][str(a_)]
        zc = g["nac_z"][str(a_)]
        r = np.hypot(y - ey, z - zc)
        n_ = nac & (np.abs(y - ey) < 1.6)
        c.seam(_nearest(s, [si + 0.9, si + 3.2, si + 5.0]), n_ & (r > 1.2), w=0.03)
        c.decal(n_ & (r > 1.15) & (np.abs(s - si - 1.45) < 0.13), style.RED)
        c.fill(n_ & (r < 1.12) & (s > si + 0.06), "dark", 0.92)
        c.fill(n_ & (s < si + 0.08), "lite", 0.5)
        sw = np.abs(y - ey) < 1.0 + 0.10 * np.clip(s - si - 7.0, 0, None)
        soot = (wing | nac) & sw & (s > si + 6.0) & (s < te + 0.1) & (np.abs(y - ey) < 2.0)
        c.fill(soot & (c.nz < 0.3), "dark", 0.55)
        c.fill(soot & (c.nz >= 0.3) & (s > te - 0.3 * chord), "dark", 0.35)

    # ---- tail: rudder, elevators, code and serial, yellow band, formation lights
    fs, fc, fz0, ftop = g["fin"]
    fle = fs + (z - fz0) * 0.795
    fch = fc + (5.3 - fc) * (z - fz0) / (ftop - fz0)
    c.seam(s - (fle + 0.68 * fch), fin & (z > 7.6) & (z < g["hc_fin_z"]), w=0.03)
    c.seam(_nearest(z, [9.0, 11.0]), fin & (s > fle + 0.68 * fch), w=0.025)
    sz, sle0, sc0, slek, stip, sct = g["stab"]
    sle = sle0 + slek * ay
    sch = sc0 + (sct - sc0) * ay / stip
    c.seam(s - (sle + 0.68 * sch), stab & (np.abs(c.nz) > 0.5) & (ay > 0.7), w=0.03)
    fface = fin & (np.abs(c.ny) > 0.7)
    fx = np.where(c.ny > 0, 42.2, -42.2)
    style.text(c, u_side, z, "AF", fx, 9.1, 1.5, fface, colour=style.BLACK_INK, align="center")
    style.text(c, u_side, z, "07-7182", fx, 8.2, 0.45, fface, colour=style.BLACK_INK, align="center")
    style.stripe(c, fface & (z > g["hc_fin_z"] - 0.65) & (z < g["hc_fin_z"] - 0.2), style.YELLOW)
    c.decal(fface & (np.abs(s - (fle + 0.9)) < 0.06) & (z > 8.0) & (z < 11.5), FORMATION)
    c.decal(fside & (np.abs(z - 5.2) < 0.06) & (np.abs(_nearest(s, [9.0, 20.0, 33.5])) < 0.7), FORMATION)

    # ---- fuselage decals: emblem on the aft sides, "U.S. AIR FORCE" forward, a chevron and a tactical number
    style.emblem(c, u_side - np.sign(c.ny) * 35.6, z - 4.4, 1.4, fside & (s > 33.7) & (s < 37.5))
    style.text(c, u_side, z, "U.S. AIR FORCE", np.where(c.ny > 0, 8.8, -15.3), 5.95, 0.48, fside & (s > 8.4) & (s < 15.6))
    style.chevron(c, u_side - np.sign(c.ny) * 12.0, z - 3.4, 0.9, fside & (np.abs(s - 12.0) < 0.8))
    style.text(c, u_side, z, "C-17", np.where(c.ny > 0, 29.3, -29.3), 3.35, 0.36, fside & (np.abs(s - 29.3) < 1.0), align="center")
    # danger arrows pointing at the intakes on the fuselage? (no: the nacelles carry the red bands)

    # ---- team-colour pieces: a dark edge where they meet the paint
    c.seam(ay - g["hc_tip_y"], hcw & (np.abs(ay - g["hc_tip_y"]) < 0.12) & (z < 8.5), w=0.03)
    c.seam(z - g["hc_fin_z"], hcw & (np.abs(z - g["hc_fin_z"]) < 0.12) & (ay < 0.6), w=0.03)
    c.seam(ay - 5.6, hcw & (np.abs(ay - 5.6) < 0.12) & (z > 13.5), w=0.03)
    nb = hcw & (s > 6.0) & (s < 8.6)
    c.seam(_nearest(s, [6.4, 8.2]), nb, w=0.03)


# ------------------------------------------------------------------------------------------- compose
def extras(c, col, s):
    """Fans: dark blade gaps on a light metal disc, a dark spinner with a white mark; the nozzles hot metal."""
    g = c.geo
    sh = np.clip(s, 0, 1.6)[..., None]
    fan = c.cov & np.isin(c.obj, list(OBJ_FANS))
    st_ = -c.x
    ang = np.zeros(c.cov.shape, np.float32)
    rad = np.full(c.cov.shape, 9.0, np.float32)
    for ey in g["engines"]:
        zc = g["nac_z"][str(abs(ey))]
        r = np.hypot(c.y - ey, c.z - zc)
        m = r < rad
        rad = np.where(m, r, rad)
        ang = np.where(m, np.arctan2(c.z - zc, c.y - ey), ang)
    blades = (np.abs(((ang + 0.35 * rad) / (2 * math.pi) * 22) % 1.0 - 0.5) < 0.18)
    disc = fan & (rad > 0.36)
    col = np.where((disc & blades)[..., None], np.array((0.10, 0.10, 0.11), np.float32) * (0.6 + 0.4 * sh), col)
    col = np.where((disc & ~blades)[..., None], np.array((0.55, 0.56, 0.58), np.float32) * (0.45 + 0.6 * sh), col)
    spin = fan & (rad <= 0.36)
    mark = (np.abs(((ang + 4.0 * rad) / (2 * math.pi)) % 1.0 - 0.5) < 0.12)
    col = np.where((spin & mark)[..., None], np.array(style.WHITE, np.float32) * (0.6 + 0.4 * sh), col)
    col = np.where((spin & ~mark)[..., None], np.array((0.12, 0.12, 0.13), np.float32) * (0.6 + 0.4 * sh), col)
    # nozzles: heat-tinted metal
    nz = c.cov & (c.obj == 1) & (c.paint == METAL)
    col = np.where(nz[..., None], col * np.array((1.0, 0.93, 0.85), np.float32), col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged'."""
    c = Canvas(maps, geo)
    detail(c)
    # big smooth panels: the shared grime patches read as blotches on a 50 m airframe, so less of them here
    grime = style.GRIME
    style.GRIME = 0.08
    try:
        return style.compose(c, variant, layers=[("c17_grey", None)], extra=extras, weather=WEATHER)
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
