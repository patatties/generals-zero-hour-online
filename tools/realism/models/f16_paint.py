"""Paints the F-16C atlas in the Zero Hour style (style.py, "style 2", as the F-22, F-35 and A-10; pure numpy).

The scheme: the USAF "Hill Gray II" two-tone, comic-sized: style.py's light aircraft grey (air_grey) with the darker
gunship grey (air_dark) on the spine, the strakes and the inner upper wing, soft-sprayed edges. Detail: bold panel
seams (radome joint, frames, the chine line, access panels, leading-edge flap and flaperon lines, rudder), darker
leading edges, rivet rows on the wing, walkway lines, the refuelling receptacle, a gun port with soot, pale green
formation-light strips. Decals (generic, style.py's): our USA emblem on the intake sides and both upper wings, a big
"AF" tail code with a fictional serial, a red / white checked fin flash under the team-colour fin cap, NO STEP on the
wing roots, a red rescue arrow by the cockpit, red intake warning chevrons, the nose number. Extra paint classes: the
gold-tinted bubble canopy (seat and helmet inside), the heat-tinted nozzle petals, the stores (white AIM-9 / AIM-120
with their bands, olive AGM-65 with the yellow warhead band on grey LAU-117 rails, the grey tank and pods).

Input: the baked maps (coverage, ao, aoshort, light, mask, noise, noise2, pos, nrm, ids) and GEO from f16.py.
Output: HxWx3 float images, top row first.

    python f16_paint.py <bake.npz> <outdir> [variants]      (paints from saved bakes, for tuning; needs Pillow)
"""
import math
import numpy as np

import style
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_FUSE, OBJ_WINGS, OBJ_STORES, OBJ_HC = range(4)
G_WING_L, G_WING_R, G_STAB_L, G_STAB_R, G_FIN, G_VENTRAL, G_CANOPY = 1, 2, 3, 4, 5, 6, 7
FORMATION = (0.72, 0.88, 0.50)
GOLD = (0.42, 0.34, 0.14)
WING_TE = 11.22


def wing_le(y):
    return 6.19 + 0.839 * np.abs(y)


def fin_le(z):
    return 10.3 + (z - 0.5) * 1.072


def _smooth(d, w):
    return np.clip(d / w + 0.5, 0, 1)


def dark_weight(c):
    """1 where the paint is the darker grey (FS 36118 on the real jet), soft-sprayed edges."""
    s = -c.x
    ay = np.abs(c.y)
    fuse = c.obj == OBJ_FUSE
    wing = (c.obj == OBJ_WINGS) & ~np.isin(c.group, [G_STAB_L, G_STAB_R, G_FIN, G_VENTRAL])
    line = 0.30 + 0.09 * np.sin(s * 1.25 + 0.4) + 0.04 * np.sin(s * 3.3)
    d_fuse = _smooth(c.z - line, 0.08) * ((s > 2.3) & (s < 14.2))
    d_fuse *= _smooth(s - 2.95 - 0.12 * np.sin(c.y * 5), 0.25)
    strake = _smooth(c.nz - 0.45, 0.2) * (ay > 0.5) * (s > 3.6)
    edge = 2.25 + 0.22 * np.sin(s * 0.9 + 1.2) + 0.06 * np.sin(s * 3.0)
    d_wing = _smooth(edge - ay, 0.12) * _smooth(c.nz - 0.2, 0.2)
    return np.clip(np.where(fuse, np.maximum(d_fuse, strake), 0) + np.where(wing, d_wing, 0), 0, 1)


def detail(c: Canvas):
    x, y, z = c.x, c.y, c.z
    s = -x                                  # station (metres aft of the pitot tip)
    ay, sy = np.abs(y), np.where(y >= 0, 1.0, -1.0)
    body = c.cov & (c.paint == BODY)
    fuse = body & (c.obj == OBJ_FUSE)
    wobj = body & (c.obj == OBJ_WINGS)
    hcw = c.cov & (c.obj == OBJ_HC)
    wing = wobj & np.isin(c.group, [0, G_WING_L, G_WING_R])
    fin = wobj & (c.group == G_FIN)
    stab = wobj & np.isin(c.group, [G_STAB_L, G_STAB_R])
    side = c.side(0.55)
    top = c.top(0.6)

    # ---- fuselage: radome joint, frames, the chine line, access panels, rivet rows
    c.seam(_nearest(s, [1.30, 2.62, 7.45, 8.70, 10.15, 11.55, 12.9, 14.05]), fuse & (ay < 0.8))
    c.seam(z - 0.16, fuse & side & (s > 2.6) & (s < 13.9) & (z > -0.1) & (z < 0.4), w=0.012)
    for cs, cz, hs, hz in ((3.4, -0.12, 0.35, 0.10), (8.0, 0.32, 0.45, 0.11), (9.6, 0.30, 0.38, 0.10),
                           (12.2, 0.25, 0.30, 0.10), (9.2, -0.75, 0.50, 0.10)):
        c.rect(s, z, cs, cz, hs, hz, fuse & side, w=0.012)
    c.bolts(_periodic(s, 0.22), z - 0.21, fuse & side & (np.abs(z - 0.21) < 0.05) & (s > 7.5) & (s < 13.8), r=0.016)
    c.seam(y, fuse & top & (s > 8.9) & (s < 10.2), w=0.010)
    c.rect(s, y, 9.55, 0.0, 0.55, 0.30, fuse & top & (s > 8.9) & (s < 10.2), w=0.012)
    # walkway lines on the spine (dashed)
    walk = fuse & top & (s > 8.0) & (s < 12.6) & (np.abs(_periodic(s, 0.5)) < 0.17)
    c.fill(walk & (np.abs(ay - 0.30) < 0.02), "dark", 0.85)
    # refuelling receptacle behind the canopy, gun port on the left strake root with its soot
    c.fill(fuse & top & (np.abs(s - 7.55) < 0.22) & (ay < 0.14), "dark", 0.9)
    gp = fuse & (np.hypot((s - 5.6) / 0.24, (y - 0.66) / 0.07) < 1) & (c.nz > 0.0)
    c.fill(gp, "dark", 0.95)
    soot = fuse & (np.hypot((s - 6.4) / 1.0, (y - 0.68) / 0.15) < 1) & (s > 5.6) & (c.nz > 0.0)
    c.fill(soot, "dark", 0.35)

    # ---- wings: leading-edge flap and flaperon hinge lines, ribs, rivet rows
    le = wing_le(y)
    on_wing = (wing | hcw) & (np.abs(c.nz) > 0.5) & (c.obj != OBJ_FUSE)
    c.seam(s - (le + 0.42), on_wing & (ay > 1.25) & (ay < 4.7))
    c.seam(s - (WING_TE - 0.72), on_wing & (ay > 0.95) & (ay < 3.65))
    c.seam(ay - 3.65, on_wing & (s > WING_TE - 0.75))
    c.seam(_nearest(ay, [1.95, 2.85]), on_wing & (s > le + 0.42) & (s < WING_TE - 0.72), w=0.010, k=0.5)
    c.bolts(_periodic(ay, 0.22), s - (le + 0.52), on_wing & (np.abs(s - (le + 0.52)) < 0.05) & (ay > 1.3) & (ay < 4.6))
    # tail: rudder, stabiliser pivot
    rud = 12.95 + 0.05 * (z - 0.6)
    c.seam(s - rud, fin & side & (z > 0.65) & (z < 2.1))
    c.seam(_nearest(z, [0.65, 2.1]), fin & side & (s > rud), w=0.012)
    c.seam(_nearest(ay, [1.6]), stab & (np.abs(c.nz) > 0.5), w=0.012, k=0.6)
    # leading edges a shade darker (the originals' dark leading edges)
    lead = (wing | hcw) & (c.obj != OBJ_FUSE) & (s < le + 0.10) & (ay > 1.2)
    lead |= fin & (s < fin_le(z) + 0.10)
    lead |= stab & (s < 12.45 + (ay - 0.95) * 0.839 + 0.08)
    c.fill(lead & (c.nx > -0.2), "dark", 0.40)

    # ---- decals
    # emblem on the intake sides and on both upper wings (big: the RTS camera sees them)
    isd = fuse & side & (z < -0.48) & (s > 5.9) & (s < 8.1)
    style.emblem(c, sy * (s - 7.0), z + 0.86, 0.32, isd)
    style.emblem(c, -(y - sy * 2.95), x + 9.85, 0.44, wing & top)
    for sg in (1, -1):
        m = wing & top & (sy == sg) & (np.abs(ay - 1.75) < 0.5) & (np.abs(s - 10.6) < 0.4)
        style.no_step(c, -y, x, -sg * 1.75 - 0.27, -10.65, 0.10, m)
    # tail: "AF" code and a serial on both faces, the red / white checked flash under the team-colour cap
    fface = fin & (np.abs(c.nz) < 0.7)
    fs = np.where(c.ny > 0, 1.0, -1.0)
    u = fs * s                                              # reads left to right on both faces
    style.text(c, u, z, "AF", fs * 12.05, 1.15, 0.42, fface & (z > 1.0) & (z < 1.7), colour=style.BLACK_INK,
               align="center")
    style.text(c, u, z, "90-0716", fs * 11.95, 0.86, 0.11, fface & (z > 0.75) & (z < 1.05), align="center")
    band = fface & (z > 1.84) & (z < 2.08)
    chk = (np.floor(s / 0.16) + np.floor(z / 0.08)) % 2 == 0
    style.stripe(c, band & chk, style.RED)
    style.stripe(c, band & ~chk, style.WHITE)
    # formation-light strips: nose sides, aft fuselage, fin
    fside = fuse & side & (c.group == 0)
    c.decal(fside & (np.abs(s - 4.3) < 0.32) & (np.abs(z - 0.02) < 0.03), FORMATION)
    c.decal(fside & (np.abs(s - 12.6) < 0.32) & (np.abs(z - 0.02) < 0.03), FORMATION)
    c.decal(fface & (np.abs(s - (fin_le(z) + 0.45)) < 0.03) & (z > 0.9) & (z < 1.7), FORMATION)
    # red rescue arrow by the cockpit, red warning chevrons on the intake, the nose number
    nside = fside & (s > 3.0) & (s < 4.4) & (z > -0.1)
    style.arrow(c, sy * (s - 3.7), z - 0.12, 0.30, nside, colour=style.RED)
    style.chevron(c, sy * (s - 5.15), -(z + 0.75), 0.20, fuse & side & (z < -0.48) & (s > 4.6) & (s < 5.6),
                  colour=style.RED, up=False)
    style.text(c, sy * s, z, "716", sy * 1.95, -0.15, 0.13, fuse & side & (np.abs(s - 1.95) < 0.35) & (z > -0.2),
               colour=style.BLACK_INK, align="center")

    # ---- team-colour pieces: a dark edge where they meet the paint
    c.seam(ay - 4.0, hcw & (np.abs(ay - 4.0) < 0.06), w=0.014)
    c.seam(z - 2.15, hcw & (np.abs(z - 2.15) < 0.06) & (ay < 0.3), w=0.014)


# ------------------------------------------------------------------------------------------- compose
def extras(c, col, s):
    """Stores, the gold canopy with seat and helmet, the heat-tinted nozzle petals."""
    sh = np.clip(s, 0, 1.6)[..., None]
    lit = lambda rgb: np.array(rgb, np.float32) * (0.30 + 0.95 * sh)
    st_ = -c.x
    for g, (nose, length, kind) in (c.geo.get("stores") or {}).items():
        m = c.cov & (c.obj == OBJ_STORES) & (c.group == int(g)) & (c.paint == BODY)
        if not m.any():
            continue
        u = (st_ - nose) / length
        if kind in ("aim9", "aim120"):
            sc = lit((0.86, 0.86, 0.84))
            sc = np.where(((np.abs(u - 0.20) < 0.014) | (np.abs(u - 0.26) < 0.014))[..., None], lit(style.YELLOW), sc)
            sc = np.where((np.abs(u - 0.45) < 0.014)[..., None], lit((0.48, 0.32, 0.16)), sc)
        elif kind == "agm65":
            sc = lit((0.34, 0.35, 0.25))
            sc = np.where((np.abs(u - 0.30) < 0.03)[..., None], lit(style.YELLOW), sc)
            sc = np.where((np.abs(u - 0.62) < 0.02)[..., None], lit((0.48, 0.32, 0.16)), sc)
            rail = c.z > (c.z[m].min() + 0.30)                # the LAU-117 rail on top: grey
            sc = np.where(rail[..., None], lit((0.40, 0.41, 0.42)), sc)
        elif kind == "tank":
            sc = lit((0.62, 0.64, 0.66))
            sc = np.where((np.abs(u - 0.12) < 0.012)[..., None], lit((0.20, 0.20, 0.22)), sc)
        else:   # pods
            sc = lit((0.40, 0.42, 0.45))
        col = np.where(m[..., None], sc, col)
    # nozzle: petal lines and heat tint (bronze to blue towards the exit)
    noz = c.cov & (c.paint == METAL) & (st_ > 14.1) & (np.hypot(c.y, c.z - c.geo["nozzle_z"]) > 0.45)
    ang = np.arctan2(c.z - c.geo["nozzle_z"], c.y)
    pet = np.abs(((ang / (2 * math.pi) * 16) % 1.0) - 0.5) > 0.42
    heat = np.clip((st_ - 14.15) / 0.8, 0, 1)[..., None]
    tint = np.array((0.46, 0.38, 0.27), np.float32) * (1 - heat) + np.array((0.28, 0.29, 0.36), np.float32) * heat
    ncol = tint * (0.35 + 0.9 * sh)
    ncol = np.where(pet[..., None], ncol * 0.45, ncol)
    col = np.where(noz[..., None], ncol, col)
    # canopy: gold-tinted glass, one soft highlight on the crown, the seat and the helmet inside, the frame bow
    gl = c.cov & (c.paint == GLASS) & (c.obj == OBJ_FUSE) & (st_ > 2.7)
    gold = np.array(GOLD, np.float32) * (0.45 + 0.75 * sh)
    crown = np.clip(1 - np.abs(c.y) / 0.14, 0, 1)[..., None] * np.clip(c.nz, 0, 1)[..., None]
    gold = gold + 0.30 * crown * np.array((1.0, 0.92, 0.70), np.float32)
    seat = (np.hypot((st_ - 5.25) / 0.22, c.y / 0.17) < 1) | (np.hypot((st_ - 4.95) / 0.13, c.y / 0.12) < 1)
    gold = np.where((seat & (c.nz > 0.3))[..., None], gold * 0.45, gold)
    frame = (np.abs(st_ - 6.25) < 0.06) | (c.z < 0.66)
    gold = np.where(frame[..., None], np.array((0.10, 0.10, 0.11), np.float32) * (0.5 + 0.6 * sh), gold)
    col = np.where(gl[..., None], gold, col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged' (grey: the engine multiplies the team colour in)."""
    c = Canvas(maps, geo)
    detail(c)
    wd = dark_weight(c)
    return style.compose(c, variant, layers=[("air_grey", 1 - wd), ("air_dark", wd)], extra=extras)


if __name__ == "__main__":
    import json, os, sys
    from PIL import Image
    z = np.load(sys.argv[1])
    maps = {k: z[k] for k in z.files if k != "geo"}
    geo = json.loads(str(z["geo"]))
    os.makedirs(sys.argv[2], exist_ok=True)
    for var in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new", "damaged", "hulk", "hc"]):
        img, cv = paint(maps, geo, var)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}.png"))
        print(var, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
