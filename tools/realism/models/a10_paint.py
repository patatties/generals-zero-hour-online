"""Paints the A-10C Thunderbolt II atlas (a10.py) in the Zero Hour style (style.py, "style 2"; pure numpy).

The A-10's two greys (FS 36270-like light grey with a wrap-around pattern of the darker FS 36118-like gunship grey),
as two schemes made here (style.scheme: a little darker than the fighters' air_grey / air_dark, so the A-10 reads as
the heavier, darker jet, still in the originals' value range). Detail: panel seams (radome, frames, gun bay, the
spine, flaps, the split ailerons, leading-edge slats, the nacelles' cowlings and the rudders), rivet rows. Decals
(generic, our own): a shark mouth with teeth and an eye on the nose, the black anti-glare panel ahead of the
canopy, our USA emblem on the fuselage sides and both upper wings, an "AF" tail code with a serial and a yellow
band under the team-colour fin tops, NO STEP on the wing roots, a yellow rescue arrow, red intake warning chevrons on
the nacelles, pale green formation lights, gun soot. Stores: olive Mavericks and GBU-12s with yellow bands.

    python a10_paint.py <bake.npz> <outdir> [variants]      (paints from saved bakes, for tuning; needs Pillow)
"""
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust=0.0, streak_len=0.35, fade=0.6, light=0.45, mottle=0.6)   # aircraft: no ground dust, short exhaust / oil streaks
from style import Canvas, _nearest, _periodic

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
OBJ_FUSE, OBJ_WINGS, OBJ_STORES, OBJ_HC = range(4)
G_WING_L, G_WING_R, G_FIN_L, G_FIN_R, G_STAB, G_CANOPY, G_NAC_L, G_NAC_R, G_GUN, G_ROOT = range(1, 11)
G_PYL_L, G_PYL_R, G_NPYL = 13, 14, 15
FORMATION = (0.72, 0.88, 0.50)
ANTIGLARE = (0.10, 0.10, 0.11)
MOUTH_RED = (0.68, 0.10, 0.07)

# the A-10's greys: the fighters' ramps, a little darker targets
_q = (np.array([0.30, 0.47, 0.62, 0.71, 0.78]), np.array([0.18, 0.30, 0.44, 0.56, 0.66]))
style.scheme("a10_light", [(0.07, 0.075, 0.085), (0.20, 0.215, 0.235), (0.38, 0.40, 0.43), (0.56, 0.59, 0.62),
                           (0.72, 0.75, 0.78), (0.88, 0.90, 0.92), (0.95, 0.96, 0.97)], *_q)
style.scheme("a10_dark", [(0.045, 0.05, 0.055), (0.14, 0.15, 0.17), (0.27, 0.29, 0.32), (0.40, 0.43, 0.46),
                          (0.54, 0.57, 0.60), (0.70, 0.72, 0.75), (0.80, 0.82, 0.84)], *(q * 0.66 for q in _q))


def wing_le(ay):
    return np.where(ay <= 3.1, 6.65, 6.65 + (ay - 3.1) * 0.096)


def wing_te(ay):
    return np.where(ay <= 3.1, 9.75, 9.75 - (ay - 3.1) * 0.115)


def shark_mouth(c, s, z, where):
    """A generic shark mouth on one nose side: red mouth, white teeth on both lips, a black outline, and an eye."""
    t = np.clip((s - 0.62) / 1.55, 0, 1)
    zu = 0.10 - 0.14 * t ** 1.5
    zl = -0.36 + 0.32 * t ** 0.9
    inside = (s > 0.62) & (s < 2.17) & (z < zu) & (z > zl)
    rim = (s > 0.58) & (s < 2.22) & (z < zu + 0.04) & (z > zl - 0.04) & ~inside
    c.decal(where & rim, style.BLACK_INK)
    c.decal(where & inside, MOUTH_RED)
    fr = ((s - 0.62) / 0.12) % 1.0
    tri = 1 - np.abs(fr - 0.5) * 2
    teeth = inside & (((z > zu - 0.10 * tri) & (t < 0.88)) | ((z < zl + 0.09 * tri) & (t < 0.85)))
    c.decal(where & teeth, style.WHITE)
    # the eye: white with a black pupil and outline
    e = np.hypot((s - 2.05) / 0.12, (z - 0.30) / 0.08)
    c.decal(where & (e < 1.25), style.BLACK_INK)
    c.decal(where & (e < 1.0), style.WHITE)
    c.decal(where & (np.hypot((s - 2.02) / 0.05, (z - 0.29) / 0.05) < 1.0), style.BLACK_INK)


def detail(c: Canvas):
    g = c.geo
    x, y, z = c.x, c.y, c.z
    s = -x
    ay, sy = np.abs(y), np.sign(y)
    body = c.cov & (c.paint == BODY)
    fuse = body & (c.obj == OBJ_FUSE) & (c.group == 0)
    wobj = body & (c.obj == OBJ_WINGS)
    wing = wobj & np.isin(c.group, [G_WING_L, G_WING_R, G_ROOT])
    fin = wobj & np.isin(c.group, [G_FIN_L, G_FIN_R])
    stab = wobj & (c.group == G_STAB)
    nac = body & (c.obj == OBJ_FUSE) & np.isin(c.group, [G_NAC_L, G_NAC_R])
    hcw = c.cov & (c.obj == OBJ_HC)
    top = c.top(0.6)
    side = c.side(0.45)
    u_side = -np.sign(c.ny) * x                 # reads left to right on both sides

    # ---- fuselage: radome joint, frames, the spine line, gun bay and avionics doors, rivet rows
    c.seam(_nearest(s, [0.85, 2.3, 5.25, 7.4, 9.8, 12.3, 14.8]), fuse)
    c.seam(y, fuse & top & (s > 7.3) & (s < 15.5), w=0.010)
    c.rect(s, z, 1.55, -0.12, 0.55, 0.18, fuse & side, w=0.012)
    c.rect(s, z, 6.0, 0.95, 0.45, 0.16, fuse & side, w=0.012)
    c.rect(s, z, 10.6, 0.75, 0.55, 0.16, fuse & side, w=0.012)
    c.rect(s, y, 3.2, 0.0, 0.85, 0.30, fuse & (c.nz < -0.6), w=0.014)          # nose gear doors
    c.bolts(_periodic(s, 0.22), z - 0.05, fuse & side & (np.abs(z - 0.05) < 0.03) & (s > 2.4) & (s < 12.0), r=0.016)
    # refuelling receptacle on the nose (the A-10's sits ahead of the windscreen)
    rr = fuse & top & (np.abs(s - 1.55) < 0.16) & (ay < 0.12)
    c.fill(rr, "dark", 0.8)

    # ---- wings: slats, flaps and the split ailerons, ribs; gear pod seams
    wt = wing & (np.abs(c.nz) > 0.5)
    le, te = wing_le(ay), wing_te(ay)
    c.seam(s - (te - 0.70), wt & (ay > 1.0) & (ay < 7.6))
    c.seam(ay - 5.6, wt & (s > te - 0.70))
    c.seam(s - (le + 0.35), wt & (ay > 1.4) & (ay < 4.0))
    c.seam(_nearest(ay, [1.4, 3.1]), wt & (s > le + 0.05), w=0.012)
    c.bolts(_periodic(ay, 0.22), s - (le + 0.45), wt & top & (np.abs(s - (le + 0.45)) < 0.04) & (ay > 1.4), r=0.016)
    pod = wobj & np.isin(c.group, [G_WING_L, G_WING_R]) & (np.abs(ay - 2.1) < 0.34) & (z < 0.42)
    c.seam(_nearest(s, [5.85, 7.0]), pod, w=0.012)
    # ---- fins and stabiliser: rudders, elevators
    fl = 13.45 + (z - 0.5) * 0.14
    fc = 2.30 - (z - 0.5) * 0.18
    c.seam(s - (fl + fc - 0.65), fin & (z > 0.8) & (z < 2.4))
    c.seam(s - 15.25, stab & (np.abs(c.nz) > 0.5) & (ay < 2.7))
    # ---- nacelles: cowling rings and the access panel line
    c.seam(_nearest(s, [g["nac"][2] + 0.62, g["nac"][2] + 2.35]), nac)
    c.seam(z - g["nac"][1], nac & side & (s > g["nac"][2] + 0.62) & (s < g["nac"][2] + 2.35), w=0.012)

    # ---- decals
    # shark mouth on both nose sides, the anti-glare panel ahead of the canopy
    shark_mouth(c, s, z, fuse & side & (s < 2.4))
    c.decal(fuse & (c.nz > 0.45) & (s > 0.9) & (s < 2.5) & (ay < 0.55), ANTIGLARE)
    # the emblem on the fuselage sides (under the canopy hump) and on both upper wings
    style.emblem(c, u_side - np.sign(c.ny) * 5.55, z - 0.62, 0.34, fuse & side & (s > 5.0) & (s < 6.2))
    style.emblem(c, -(y - sy * 5.0), x + 8.1, 0.62, wing & top)
    for sg in (1, -1):
        m = wing & top & (sy == sg) & (np.abs(ay - 1.9) < 0.6) & (np.abs(s - 8.4) < 0.4)
        style.no_step(c, -y, x, -sg * 1.9 - 0.27, -8.45, 0.10, m)
    # tail: "AF" code and a serial on both faces of each fin, a yellow band under the team-colour tops
    fface = fin & (np.abs(c.ny) > 0.7)
    fx = -np.sign(c.ny) * -14.5
    style.text(c, u_side, z, "AF", fx, 1.45, 0.50, fface, colour=style.BLACK_INK, align="center")
    style.text(c, u_side, z, "81-962", fx, 1.12, 0.13, fface, colour=style.BLACK_INK, align="center")
    style.stripe(c, fface & (z > 2.24) & (z < 2.43), style.YELLOW)
    # nacelles: red intake warning chevrons, a stencil
    nside = nac & side & (s > g["nac"][2] + 0.7) & (s < g["nac"][2] + 1.5)
    style.chevron(c, u_side + np.sign(c.ny) * (-(g["nac"][2] + 1.05)), -(z - g["nac"][1] - 0.05), 0.22, nside,
                  colour=style.RED, up=False)
    # rescue arrow by the cockpit, formation lights on the nose, the tail cone and the fins
    style.arrow(c, u_side - np.sign(c.ny) * 3.6, z - 0.75, 0.34, fuse & side & (s > 3.2) & (s < 4.0),
                colour=style.YELLOW)
    c.decal(fuse & side & (np.abs(s - 4.6) < 0.40) & (np.abs(z - 0.45) < 0.035), FORMATION)
    c.decal(fuse & side & (np.abs(s - 13.4) < 0.45) & (np.abs(z - 0.92) < 0.035), FORMATION)
    c.decal(fface & (np.abs(s - (fl + 0.35)) < 0.035) & (z > 1.5) & (z < 2.1), FORMATION)
    # gun gas soot under the nose
    soot = fuse & (s < 2.6) & (z < 0.25) & (np.abs(y - g["gun_y"]) < 0.6)
    c.fill(soot, "dark", 0.35 * np.clip(1 - (s - 0.6) / 2.0, 0, 1))

    # ---- team-colour pieces: a dark edge where they meet the paint
    c.seam(ay - 7.57, hcw & (ay < 7.7), w=0.014)
    c.seam(z - 2.47, hcw & (np.abs(ay - 2.88) < 0.2) & (z < 2.6), w=0.014)


# ------------------------------------------------------------------------------------------- compose
def extras(c, col, s):
    """Stores (olive Mavericks with yellow and brown bands, olive GBU-12 with yellow bands and a grey seeker),
    dark nacelle exhausts and soot on the tail behind them."""
    sh = np.clip(s, 0, 1.6)[..., None]
    olive = np.array((0.36, 0.37, 0.27), np.float32)
    for gid, (nose, length, kind) in c.geo["stores"].items():
        gid = int(gid)
        m = c.cov & (c.obj == OBJ_STORES) & (c.group == gid) & (c.paint == BODY)
        if not m.any():
            continue
        u = (-c.x - nose) / length
        mc = np.broadcast_to(olive, col.shape).copy()
        if kind == "mav":
            band = (np.abs(u - 0.18) < 0.025)
            brown = np.abs(u - 0.62) < 0.025
        else:
            band = (np.abs(u - 0.30) < 0.02) | (np.abs(u - 0.38) < 0.02)
            brown = np.zeros_like(band)
            mc = np.where((u < 0.24)[..., None], np.array((0.55, 0.56, 0.55), np.float32), mc)
        mc = np.where(band[..., None], np.array(style.YELLOW, np.float32), mc)
        mc = np.where(brown[..., None], np.array((0.48, 0.32, 0.16), np.float32), mc)
        col = np.where(m[..., None], mc * (0.40 + 0.75 * sh), col)
    # canopy: clear, dark-tinted glass with one soft highlight along its crown (no stripes)
    gl = c.cov & (c.paint == GLASS) & (c.obj == OBJ_FUSE)
    gcol = np.array((0.16, 0.22, 0.26), np.float32) * (0.45 + 0.70 * sh)
    crown = (np.clip(1 - np.abs(c.y) / 0.20, 0, 1) * np.clip(c.nz, 0, 1))[..., None]
    gcol = gcol + 0.35 * crown * np.array((0.85, 0.92, 1.0), np.float32)
    col = np.where(gl[..., None], gcol, col)
    return col


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged'."""
    c = Canvas(maps, geo)
    detail(c)
    w_lo, w_dk = style.camo_weights(c, [0.46], scale=0.24, seed=37, soft=0.010)
    return style.compose(c, variant, layers=[("a10_light", w_lo), ("a10_dark", w_dk)], extra=extras, weather=WEATHER)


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
