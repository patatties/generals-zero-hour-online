"""Paints the AC-130J Ghostrider atlas (ac130.py) in the Zero Hour style (style.py, "style 2"; pure numpy).

Gunship grey all over (one scheme made here: the FS 36118-like gunship grey, kept a little lighter than style's
air_dark so it sits in the originals' brightness range; light tops, dark sides and belly). Detail: fuselage frames,
the radome joint, crew and paratroop doors, the cargo ramp and its door, the flight-deck glazing, wing flaps and
ailerons, nacelle cowlings, rudder and elevators, rivet rows. Decals (generic, our own): our USA emblem on the rear
fuselage sides and both upper wings, "U.S. AIR FORCE" along the forward fuselage, a black "AF" tail code with a
serial and a yellow band under the team-colour fin top, red propeller-danger lines on the fuselage, yellow/black
hazard frames round the gun ports, NO STEP on the wings, the anti-glare panel ahead of the windscreen, yellow prop
tips, formation lights, gun and exhaust soot, light grey tanks and bombs with yellow bands.

    python ac130_paint.py <bake.npz> <outdir> [variants]      (paints from saved bakes, for tuning; needs Pillow)
"""
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust=0.0, streak_len=0.35, fade=0.6, light=0.45, mottle=0.6)   # aircraft: no ground dust, short exhaust / oil streaks
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_FUSE, OBJ_WINGS, OBJ_PROPS, OBJ_G105, OBJ_G30, OBJ_HC, OBJ_HC105, OBJ_HCGUN = range(8)
G_FUSE, G_WING_C, G_WING_L, G_WING_R, G_FIN, G_STAB = 0, 1, 2, 3, 4, 5
G_NAC = (11, 12, 13, 14)
G_MOUNT = 36
ANTIGLARE = (0.09, 0.09, 0.10)
GLASS_RGB = (0.10, 0.15, 0.19)
FORMATION = (0.72, 0.88, 0.50)

_q = (np.array([0.27, 0.46, 0.62, 0.72, 0.79]), np.array([0.11, 0.19, 0.29, 0.40, 0.52]))
style.scheme("gunship_grey", [(0.05, 0.055, 0.06), (0.15, 0.16, 0.18), (0.29, 0.31, 0.34), (0.43, 0.46, 0.49),
                              (0.58, 0.61, 0.64), (0.75, 0.77, 0.80), (0.86, 0.88, 0.90)], *_q)


def wing_le(ay):
    return 10.6 + 0.04 * np.clip(ay - 5.2, 0, None)


def wing_te(ay):
    return 15.48 - 0.106 * np.clip(ay - 5.2, 0, None)


def detail(c: Canvas):
    g = c.geo
    x, y, z = c.x, c.y, c.z
    s = -x
    ay, sy = np.abs(y), np.sign(y)
    body = c.cov & (c.paint == BODY)
    fobj = body & (c.obj == OBJ_FUSE)
    fuse = fobj & (c.group == G_FUSE)
    wobj = body & (c.obj == OBJ_WINGS)
    wing = wobj & np.isin(c.group, [G_WING_C, G_WING_L, G_WING_R])
    fin = wobj & (c.group == G_FIN)
    stab = wobj & (c.group == G_STAB)
    nac = wobj & np.isin(c.group, list(G_NAC))
    hcw = c.cov & (c.obj == OBJ_HC)
    top = c.top(0.6)
    side = c.side(0.55)
    fside = fuse & side & (ay > 1.5)
    u_side = -np.sign(c.ny) * x                 # reads left to right on both sides (front to the left on the left)

    # ---- fuselage: radome joint, frames, the top centre line, rivet rows along the frames
    c.seam(_nearest(s, [1.95, 4.4, 6.0, 9.8, 12.2, 16.9, 19.7, 23.4, 26.5]), fuse & (s < 29.0))
    c.seam(y, fuse & top & (s > 5.0) & (s < 19.0), w=0.012)
    c.bolts(_periodic(s, 0.30), z - 1.25, fside & (np.abs(z - 1.25) < 0.03) & (s > 4.5) & (s < 22.0), r=0.022)
    c.bolts(_periodic(s, 0.30), z + 1.55, fside & (np.abs(z + 1.55) < 0.03) & (s > 4.5) & (s < 19.5), r=0.022)
    # crew entrance door (left, forward), the right paratroop door (the 105 fills the left one), the ramp and the upper cargo door
    c.rect(s, z, 5.45, -0.75, 0.45, 0.95, fside & (y > 0), w=0.016)
    c.rect(s, z, 18.9, -0.35, 0.45, 1.05, fside & (s > 18.0) & (s < 19.8) & (y < 0), w=0.016)   # the left one is the 105 port
    ramp = fuse & (c.nz < -0.25) & (s > 19.6) & (s < 27.2)
    c.seam(np.minimum(np.abs(s - 19.7), np.abs(ay - 1.55)) * np.where(ay < 1.55, 1, -1), ramp & ((np.abs(s - 19.7) < 0.1) | (np.abs(ay - 1.55) < 0.1)))
    c.seam(s - 23.6, ramp & (ay < 1.55), w=0.016)
    c.seam(_periodic(s, 0.6), ramp & (ay < 1.45) & (s > 20.0), w=0.008, k=0.4)
    # main-gear sponsons: the gear doors
    sp = fobj & (c.group == G_FUSE) & (ay > 2.15) & (z < -0.1) & (s > 10.0) & (s < 16.7)
    c.rect(s, z, 13.3, -1.15, 2.2, 0.75, sp & side, w=0.016)
    c.seam(s - 13.3, sp & side & (np.abs(z + 1.15) < 0.75), w=0.012)
    # nose: anti-glare panel, the flight-deck glazing (windscreen and side windows with frames)
    c.decal(fuse & (c.nz > 0.35) & (s > 1.55) & (s < 2.05) & (ay < 0.75), ANTIGLARE)
    gl = fuse & (s > 2.05) & (s < 4.05) & (z > 0.95) & (z < 1.75) & (c.nz < 0.85)
    frames = ((np.abs(_periodic(s, 0.52, 2.05)) < 0.045) & side) | ((np.abs(_periodic(y, 0.55, 0.0)) < 0.045) & (c.nx > 0.4))
    c.decal(gl & ~frames, GLASS_RGB)
    c.decal(fuse & (s > 2.5) & (s < 3.9) & (np.abs(z - 1.88) < 0.06) & side & (ay > 1.7) & (np.abs(_periodic(s, 0.45, 2.7)) < 0.17), GLASS_RGB)
    # radome joint bolt ring, refuelling receptacle markings (a white outline on the spine)
    c.bolts(_periodic(np.arctan2(z, y) * 1.4, 0.18), s - 1.85, fuse & (np.abs(s - 1.85) < 0.03), r=0.02)
    rr = fuse & top & (np.abs(s - 4.6) < 0.62) & (ay < 0.45)
    c.decal(rr & ((np.abs(np.abs(s - 4.6) - 0.55) < 0.04) | (np.abs(ay - 0.40) < 0.04)), style.WHITE)

    # ---- wings: flaps and ailerons, the front spar line, rivet rows, de-icing boot (dark leading edge)
    wt = wing & (np.abs(c.nz) > 0.5)
    le, te = wing_le(ay), wing_te(ay)
    c.seam(s - (te - 0.95), wt & (ay > 2.3) & (ay < 19.8))
    c.seam(_nearest(ay, [2.3, 7.6, 13.0]), wt & (s > te - 0.95), w=0.014)
    c.seam(s - (le + 0.55), wt & (ay > 2.3), w=0.014)
    c.bolts(_periodic(ay, 0.30), s - (le + 1.4), wt & top & (np.abs(s - (le + 1.4)) < 0.04) & (ay > 2.3), r=0.02)
    c.fill(wing & (s < le + 0.32) & (c.nx > -0.2), "dark", 0.45)
    # ---- nacelles: cowling rings, the panel line, exhaust soot on the wing behind the stubs
    c.seam(_nearest(s, [7.95, 9.6, 12.0]), nac, w=0.016)
    for k, ey in enumerate(g["engines"]):
        sgi = -1 if ey > 0 else 1
        soot = (wing | nac) & top & (np.abs(y - (ey + sgi * 0.4)) < 0.25 + 0.04 * np.clip(s - 12.9, 0, None)) & (s > 12.8) & (s < 16.5)
        c.fill(soot, "dark", 0.55 * np.clip(1 - (s - 12.8) / 4.0, 0, 1))
    # ---- fin and stabiliser: rudder, elevators
    c.seam(s - (29.2 - (z - 1.9) * 0.12 - 1.5), fin & (z > 2.4) & (z < 6.4))
    c.seam(s - 27.4, stab & (np.abs(c.nz) > 0.5) & (ay > 0.9) & (ay < 6.6))

    # ---- decals
    # our USA emblem on the rear fuselage sides and both upper wings
    style.emblem(c, u_side - np.sign(c.ny) * 21.3, z - 0.35, 0.72, fside & (s > 20.4) & (s < 22.3))
    style.emblem(c, -(y - sy * 15.6), x + 12.7, 0.95, wing & top & (ay > 14.3) & (ay < 16.9))
    # "U.S. AIR FORCE" high on the forward fuselage, both sides
    style.text(c, u_side, z, "U.S. AIR FORCE", np.where(c.ny > 0, 6.6, -10.6), 1.0, 0.30, fside & (s > 6.4) & (s < 10.8),
               colour=style.BLACK_INK)
    # tail: "AF" code and a serial, a yellow band under the team-colour top
    fface = fin & (np.abs(c.ny) > 0.7)
    fx = np.where(c.ny > 0, 26.2, -26.2)
    style.text(c, u_side, z, "AF", fx, 4.2, 1.05, fface, colour=style.BLACK_INK, align="center")
    style.text(c, u_side, z, "12-0761", fx, 3.4, 0.28, fface, colour=style.BLACK_INK, align="center")
    style.stripe(c, fface & (z > 6.0) & (z < 6.38), style.YELLOW)
    # propeller-danger lines on the fuselage sides in the propellers' plane, red
    c.decal(fuse & side & (np.abs(s - g["prop_s"]) < 0.09) & (z > -1.4) & (z < 1.7), style.RED)
    # gun ports: yellow / black hazard frames, soot
    s30, y30, z30 = g["g30"]
    hz30 = fside & (y > 0) & (np.abs(s - s30) < 1.15) & (np.abs(z - z30) < 1.1) & ~((np.abs(s - s30) < 0.85) & (np.abs(z - z30) < 0.8))
    style.hazard(c, s - s30, z - z30, 1.15, 1.1, hz30, width=0.22)
    mt = c.cov & (c.obj == OBJ_FUSE) & (c.group == G_MOUNT)
    hz105 = mt & (np.abs(c.ny) > 0.7) & (np.abs(s - g["s105"]) > 0.55)
    style.hazard(c, s - g["s105"], z - g["z105"], 0.8, 0.75, hz105, width=0.2)
    c.fill(fside & (y > 0) & (np.hypot(s - g["s105"], z - g["z105"]) < 1.3) & ~mt, "dark",
           0.4 * np.clip(1 - np.hypot(s - g["s105"], z - g["z105"]) / 1.3, 0, 1))
    g105 = c.cov & (c.obj == OBJ_G105)
    c.fill(g105 & (y > g["y105"] - 0.5), "dark", 0.5)
    g30o = c.cov & (c.obj == OBJ_G30)
    c.fill(g30o & (y > g["y30"] - 0.35), "dark", 0.5)
    # NO STEP on the wing roots and flaps, walkway lines over the centre wing
    for sg in (1, -1):
        m = wing & top & (sy == sg) & (np.abs(ay - 4.0) < 0.8) & (np.abs(s - 14.3) < 0.3)
        style.no_step(c, -y, x, -sg * 4.0 - 0.45, -14.38, 0.14, m)
    c.decal(wing & top & (ay < 7.5) & (np.abs(_nearest(s, [11.4, 13.9])) < 0.025), style.BLACK_INK)
    # formation lights: fuselage sides, the fin
    c.decal(fside & (np.abs(z - 1.55) < 0.04) & (np.abs(_nearest(s, [8.0, 15.0, 22.0])) < 0.40), FORMATION)
    c.decal(fface & (np.abs(s - (21.7 + (z - 1.9) * 0.62 + 0.6)) < 0.04) & (z > 3.0) & (z < 5.4), FORMATION)
    # sensor balls: a dark window band
    # ---- team-colour pieces: a dark edge where they meet the paint
    c.seam(ay - 17.32, hcw & (ay < 17.45), w=0.016)
    c.seam(z - 6.42, hcw & (z < 6.55) & (ay < 0.4), w=0.016)
    c.seam(ay - 6.62, hcw & (ay < 6.75) & (z < 2.2), w=0.016)


# ------------------------------------------------------------------------------------------- compose
def extras(c, col, s):
    """Propellers (black blades, yellow tips, grey spinners), stores (light grey tanks, bombs with yellow bands)."""
    g = c.geo
    sh = np.clip(s, 0, 1.6)[..., None]
    pr = c.cov & (c.obj == OBJ_PROPS)
    r = np.full(c.cov.shape, 99.0, np.float32)
    for ey in g["engines"]:
        zc = g["wing_z"] + abs(ey) * g["dihedral"] - 0.28
        r = np.minimum(r, np.hypot(c.y - ey, c.z - zc))
    tip = pr & (c.paint == BLACK) & (r > g["prop_r"] - 0.38)
    col = np.where(tip[..., None], np.array(style.YELLOW, np.float32) * (0.45 + 0.7 * sh), col)
    grey = np.array((0.62, 0.64, 0.66), np.float32)
    for gid, (nose, length, kind) in g["stores"].items():
        m = c.cov & (c.obj == 1) & (c.group == int(gid)) & (c.paint == BODY)
        if not m.any():
            continue
        u = (-c.x - nose) / length
        if kind == "tank":
            band = np.abs(u - 0.5) < 0.012
            mc = np.where(band[..., None], np.array((0.15, 0.15, 0.16), np.float32), grey)
        else:
            band = np.abs(u - 0.22) < 0.03
            mc = np.where(band[..., None], np.array(style.YELLOW, np.float32), np.array((0.70, 0.71, 0.70), np.float32))
        col = np.where(m[..., None], mc * (0.40 + 0.70 * sh), col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged'."""
    c = Canvas(maps, geo)
    detail(c)
    return style.compose(c, variant, layers=[("gunship_grey", None)], extra=extras, weather=WEATHER)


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
