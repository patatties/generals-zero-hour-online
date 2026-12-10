"""Paints the AH-64E Apache atlas (apache.py) in the shared style (style.py, "style 2", pure numpy).

US Army olive drab ('army'), toned light like the NATO green so it sits next to the tan USA units (a mid gunship grey,
'grey', is there too but not used: the Airforce general's AVComancheAG shares the cameo, so it stays olive). The painted detail
is the Apache's own: framed canopy panels, panel seams and bolt rows on the avionics bays, nacelles and boom, the
engine intakes and exhaust soot, dark rotor blades with yellow tips, olive Hellfires with a yellow band, the rocket
pods' tube openings. Decals (vanilla density): the USA shield emblem on both avionics bays, "U.S. ARMY" (or
"USAF" on the grey one) on the boom, a serial on the fin, NO STEP on the stub wings, a small star on the nacelles,
a chevron on the nose, hazard stripes on the tail wheel strut root.
"""
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust=0.0, streak_len=0.35, fade=0.6, light=0.45, mottle=0.6)   # aircraft: no ground dust, short exhaust / oil streaks
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_CHASSIS, OBJ_HUB, OBJ_BLADES, OBJ_TROTOR, OBJ_PODS, OBJ_HC, OBJ_BROKEN = range(7)

_gq = (np.array([0.40, 0.60, 0.72, 0.80, 0.85]), np.array([0.11, 0.19, 0.30, 0.43, 0.56]))
style.scheme("apache_od", [(0.09, 0.10, 0.06), (0.19, 0.21, 0.12), (0.30, 0.33, 0.20), (0.44, 0.47, 0.31),
                           (0.60, 0.63, 0.46), (0.79, 0.81, 0.67), (0.90, 0.91, 0.81)], *_gq)
style.scheme("apache_grey", [(0.06, 0.065, 0.07), (0.17, 0.18, 0.20), (0.32, 0.34, 0.37), (0.48, 0.50, 0.53),
                             (0.64, 0.66, 0.69), (0.81, 0.83, 0.85), (0.91, 0.92, 0.93)],
             np.array([0.38, 0.58, 0.72, 0.81, 0.86]), np.array([0.13, 0.22, 0.34, 0.47, 0.60]))


def design_x(g, xr):
    """Real x to the airframe's design frame (apache.wx undone: the nose and the boom were stretched)."""
    nx0, nk, tx0, tk = g["warp"]
    return np.where(xr > nx0, nx0 + (xr - nx0) / nk, np.where(xr < tx0, tx0 + (xr - tx0) / tk, xr))


def detail(c: Canvas, scheme="army"):
    """Seams and masks in the airframe's design frame (x, z: the stretch and the drop under the mast undone, so
    the panel lines stretch with the mesh); decals placed along the real x (xr), so they are not stretched."""
    g = c.geo
    xr, y = c.x, c.y
    x, z = design_x(g, xr), c.z - g["dz"]
    ay = np.abs(y)
    body = c.cov & (c.paint == BODY)
    ch = body & (c.obj == OBJ_CHASSIS)

    # ---- canopy: dark frames along the panel edges and the cross frames
    gl = c.cov & (c.paint == GLASS) & (c.obj == OBJ_CHASSIS) & (x > 1.2) & (x < 4.3)
    c.fill(gl & (c.edge > 0.25), "dark", 0.9)
    c.seam(_nearest(x, [3.55, 2.72, 2.40, 1.80]), gl, w=0.03, k=0.95)

    # ---- fuselage sides: panel seams, bolt rows; avionics bays: access panels
    side = ch & c.side(0.6)
    c.seam(_nearest(x, [3.95, 2.62, 1.25, -0.70, -1.95, -3.35]), side & (ay < 0.62) & (z > -2.6) & (x > -4.0))
    c.seam(z + 1.55, side & (ay < 0.62) & (x > 1.3) & (x < 4.0))
    spon = ch & c.side(0.8) & (ay > 0.96) & (z < -1.8)
    for cx, hx in ((2.85, 0.32), (1.35, 0.55), (0.05, 0.45)):
        c.rect(x, z, cx, -2.30 if cx < 2.5 else -2.40, hx, 0.26 if cx < 2.5 else 0.20, spon, w=0.012, k=0.7)
    c.bolts(_periodic(x, 0.22, 0.0), z + 1.86, spon & (np.abs(z + 1.86) < 0.03), r=0.016)
    spt = ch & c.top(0.8) & (ay > 0.5) & (ay < 1.0) & (x < 3.3) & (x > -0.9) & (z < -1.7)
    c.seam(_nearest(x, [2.2, 0.8, -0.3]), spt, w=0.012)
    # nacelles: rings, an access door; the top of the doghouse: seams and bolts
    nac = ch & (np.hypot(ay - 0.93, z + 1.22) < 0.45) & (x < 1.0) & (x > -1.9)
    c.seam(_nearest(x, [0.55, -0.40, -1.35]), nac, w=0.012)
    c.bolts(_periodic(x, 0.20, 0.0), z + 0.84, nac & (np.abs(z + 0.84) < 0.03), r=0.015)
    dog = ch & c.top(0.8) & (z > -1.05) & (x < 1.0) & (x > -2.4) & (ay < 0.5)
    c.seam(_nearest(x, [0.40, -1.60]), dog, w=0.012)
    # exhaust soot: on and behind the suppressors
    soot = ch & (x < -1.75) & (x > -3.2) & (ay > 0.55) & (z > -1.55) & (z < -0.85)
    c.fill(soot, "dark", 0.55)
    # boom: seams and a bolt row on top
    boom = ch & (x < -3.4) & (x > -7.4) & (z > -2.0) & (z < -1.3) & (ay < 0.3)
    c.seam(_nearest(x, [-5.0, -6.0]), boom, w=0.012)
    c.bolts(_periodic(x, 0.25, 0.0), ay - 0.0, boom & c.top(0.9), r=0.014)
    # wings: hinge line of the flaps, bolt row at the root
    wing = ch & c.top(0.7) & (ay > 0.6) & (ay < 2.92) & (z < -1.85) & (z > -2.1)
    c.seam(x + 0.12, wing, w=0.012)
    c.bolts(_periodic(x, 0.18, 0.0), ay - 0.66, wing & (np.abs(ay - 0.66) < 0.03), r=0.015)

    # ---- rocket pods: 19 tube openings in a hex pattern on the front faces
    pod = c.cov & (c.obj == OBJ_PODS) & (c.nx > 0.8)
    pu, pv = ay - g["wb_in"], c.z - g["wb_z"]
    row = np.floor(pv / 0.087 + 0.5)
    hx2 = _periodic(pu + np.where(row % 2 == 0, 0.0, 0.05), 0.10, 0.0)
    hy = pv - row * 0.087
    hole = (np.hypot(hx2, hy) < 0.035) & (np.hypot(pu, pv) < 0.22)
    c.fill(pod & hole, "dark", 0.95)

    # ---- decals
    u_side = np.where(y > 0, -xr, xr)                   # u runs to the viewer's right on each side (real x)
    spon_out = ch & c.side(0.85) & (ay > 0.96) & (z < -1.8) & (z > -2.75)
    style.emblem(c, u_side - np.where(y > 0, -2.72, 2.72), z + 2.33, 0.25, spon_out & (x > 2.35) & (x < 3.15))
    word = "U.S. ARMY" if scheme == "army" else "USAF"
    bside = ch & c.side(0.75) & (x < -5.2) & (x > -6.3) & (z > -1.95)       # behind the stabilator
    h = 0.16
    w = style.text_width(word, h)
    style.text(c, u_side, z, word, np.where(y > 0, 6.05, -6.05 - w), -1.66, h, bside, colour=style.CREAM)
    fin = ch & c.side(0.75) & (x < -5.9) & (z > -1.45) & (z < -0.5)
    style.text(c, u_side, z, "09-05579", np.where(y > 0, 8.05, -8.05), -1.30, 0.12, fin,
               colour=style.CREAM, align="center")
    style.text(c, u_side, z, "AH-64E", np.where(y > 0, 8.05, -8.05), -1.05, 0.12, fin,
               colour=style.CREAM, align="center")
    wt = ch & c.top(0.8) & (ay > 0.8) & (ay < 2.85) & (z < -1.85) & (z > -2.1)
    for sgn in (1, -1):
        e = wt & (sgn * y > 0)
        style.no_step(c, sgn * y, x, 1.05 if sgn > 0 else -2.10, -0.05, 0.09, e)
    nac_s = ch & c.side(0.6) & (np.hypot(ay - 0.93, z + 1.22) < 0.45) & (x < 0.2) & (x > -1.2)
    style.small_star(c, u_side - np.where(y > 0, 0.55, -0.55), z + 1.22, 0.20, nac_s, colour=style.WHITE,
                     ring=style.BLACK_INK)
    nose = ch & c.top(0.6) & (x > 4.15) & (x < 4.7)
    style.chevron(c, y, xr - 4.76, 0.20, nose, colour=style.BLACK_INK)
    tw = ch & (c.paint == BODY) & c.side(0.7) & (xr < -7.0) & (xr > -7.6) & (z < -1.72) & (z > -2.0)
    style.hazard(c, xr + 7.30, z + 1.85, 0.25, 0.10, tw)


def extra(c, col, s):
    """Rotor blades dark grey with yellow tips, Hellfires olive with a yellow band, the hub and pods' metal."""
    g = c.geo
    sh = np.clip(s, 0, 1.6)[..., None]
    x, y, z = c.x, c.y, c.z
    bl = c.cov & np.isin(c.obj, [OBJ_BLADES, OBJ_TROTOR, OBJ_BROKEN]) & (c.paint == BODY)
    col = np.where(bl[..., None], np.array((0.20, 0.21, 0.21), np.float32) * (0.35 + 0.85 * sh), col)
    r_main = np.hypot(x, y)
    tr = g["tr"]
    r_tail = np.hypot(x - tr[0], z - tr[2])
    tip = (bl & (c.obj == OBJ_BLADES) & (r_main > g["r_rot"] - 0.42)) | \
          (bl & (c.obj == OBJ_TROTOR) & (r_tail > g["tr_r"] - 0.18))
    col = np.where(tip[..., None], np.array(style.YELLOW, np.float32) * (0.45 + 0.65 * sh), col)
    hf = c.cov & (c.paint == TARP) & (c.obj == OBJ_CHASSIS)
    band = hf & (np.abs(x - 0.55) < 0.05)
    col = np.where(hf[..., None], np.array((0.26, 0.28, 0.20), np.float32) * (0.40 + 0.85 * sh), col)
    col = np.where(band[..., None], np.array(style.YELLOW, np.float32) * (0.45 + 0.6 * sh), col)
    return col


def paint(maps, geo, variant="new", scheme="army"):
    """variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged'; scheme: 'army' (olive drab) or 'grey' (AG)."""
    c = Canvas(maps, geo)
    detail(c, scheme)
    sch = "apache_od" if scheme == "army" else "apache_grey"
    return style.compose(c, variant, layers=[(sch, None)], extra=extra, weather=WEATHER)


if __name__ == "__main__":
    # python apache_paint.py <bake.npz> <outdir> [variant:scheme,...]: paints from saved bakes (needs Pillow)
    import json, os, sys
    from PIL import Image
    zf = np.load(sys.argv[1])
    maps = {k: zf[k] for k in zf.files if k != "geo"}
    geo = json.loads(str(zf["geo"]))
    os.makedirs(sys.argv[2], exist_ok=True)
    for vs in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new:army", "new:grey", "damaged:army", "hc:army"]):
        var, sch = vs.split(":")
        img, cv = paint(maps, geo, var, sch)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}_{sch}.png"))
        print(vs, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
