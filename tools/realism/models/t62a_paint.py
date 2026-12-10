"""Paints the T-62A atlas (t62a.py) in the realism mod's shared style 2 (style.py), PLA olive (pla_green_deep: pla_green with a wider top value spread).

This file only draws the tank's own detail: deck seams and bolt rows, grille slats, the "starfish" road wheels (five
round holes and a bolt circle per wheel), straps on the fender boxes and fuel tanks, and the decals: a big red star
with a cream rim on each side of the dome and on the glacis, the black stencilled turret number "407" behind it, bumper codes
"3-07" on the front mud guards and the rear plate, red / white stripes on the mud guards' fronts, a red pinstripe along
the hull sides, red bands on the drums and on the bore evacuator, a wooden unditching log, hazard stripes at the tow
hooks. The Nuke general's texture (ng=True) puts radiation trefoils on the dome instead of the number, paints the
canister yellow with trefoils and hazard bands and adds hazard stripes on its gun.

Input: the baked maps and GEO from t62a.py. Output: HxWx3 float images, top row first.
    python t62a_paint.py <bake.npz> <outdir> [variants] [ng]   paints from saved bakes (needs Pillow)
"""
import math
import numpy as np

import style
import weather  # noqa: E402
WEATHER = weather.Weather(dust_rgb=(0.64, 0.58, 0.45), grime_rgb=(0.17, 0.16, 0.11))   # light dust
from style import Canvas, _nearest, _periodic
from battlemaster_paint import trefoil
from abrams_paint import _vnoise

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
(OBJ_CHASSIS, OBJ_WHEELS, OBJ_TURRET, OBJ_BARREL, OBJ_HC01, OBJ_HC02, OBJ_HC03, OBJ_REACTOR, OBJ_BARREL_NG,
 OBJ_HC02_NG) = range(10)
GROUND = 0.0
# PLA olive with a wider top value spread than the shared pla_green (same colours): deeper shadows and occlusion on the
# big tops (the dome, the deck), highlights as light as before
SCHEME = style.scheme("pla_green_deep", [(0.09, 0.11, 0.07), (0.19, 0.22, 0.13), (0.30, 0.35, 0.21), (0.44, 0.50, 0.32),
                                          (0.60, 0.66, 0.46), (0.79, 0.83, 0.67), (0.90, 0.92, 0.81)],
                      np.array([0.26, 0.48, 0.66, 0.79, 0.87]), np.array([0.05, 0.09, 0.16, 0.27, 0.42]))
NUMBER = "407"
CODE = "3-07"
G_BOX_L = (10, 11, 12)
G_TANK_R = (20, 21, 22)
G_BOX_RF = 23
G_DRUM = (30, 31)
G_LOG = 32
G_CANISTER = 50
WOOD = (0.42, 0.29, 0.16)


def detail(c: Canvas, ng=False):
    g = c.geo
    body = c.cov & (c.paint == BODY)
    hull = body & (c.obj == OBJ_CHASSIS)
    tur = body & (c.obj == OBJ_TURRET)
    x, y, z = c.x, c.y, c.z
    ay = np.abs(y)
    sy = np.sign(y)
    deck_z, tx, t_z1, gz, m = g["deck"], g["tx"], g["t_z1"], g["gz"], g["muzzle_x"]
    nose, tail = g["nose"], g["tail"]
    hy, fy, spz = g["hull_y"], g["fend_y"], g["spon_z"]

    # ---- deck: plate seams, a bolt row along the edges, the engine deck's access hatch frame
    deck = hull & c.top(0.9) & (np.abs(z - deck_z) < 0.03)
    c.seam(_nearest(x, [tx - 1.25, tail + 0.80]), deck & (ay < hy - 0.04))
    c.bolts(_periodic(x, 0.25, 0.0), ay - (hy - 0.05), deck & (np.abs(ay - (hy - 0.05)) < 0.04), r=0.022)
    # glacis: weld line at the top, a bolt row along the nose edge
    gl = hull & (c.nx > 0.25) & (c.nz > 0.6) & (x > g["glacis"][1][0] - 0.02)
    c.seam(_nearest(x, [g["glacis"][1][0] + 0.06]), gl & (ay < hy))
    c.bolts(_periodic(y, 0.22, 0.0), x - (nose - 0.10), gl & (np.abs(x - (nose - 0.10)) < 0.03), r=0.02)
    # a big red star on the glacis (left of the splash board's middle, clear of the driver's hatch)
    gx0, gz0 = nose - 0.78, None
    style.small_star(c, y + 0.70, x - gx0, 0.24, gl & (ay < hy), colour=style.RED, ring=style.CREAM)
    # hull sides above the fenders: a red pinstripe, a bolt row under it
    hs = hull & c.side(0.85) & (np.abs(ay - hy) < 0.01) & (z > spz + 0.04) & (z < deck_z)
    style.stripe(c, hs & (np.abs(z - (deck_z - 0.07)) < 0.03), style.RED)
    c.bolts(_periodic(x, 0.30, 0.0), z - (deck_z - 0.16), hs & (np.abs(z - (deck_z - 0.16)) < 0.03), r=0.02)

    # ---- lower front plate: hazard stripes at the tow hooks
    fr = hull & c.front(0.55) & (x > nose - 0.35) & (z < 0.85) & (ay < 1.04)
    for s in (1, -1):
        style.hazard(c, y - s * 0.72, z - 0.66, 0.18, 0.12, fr, width=0.07)
    # front mud guards: red / white stripes on the sloped tops, the bumper code beside them on the glacis' corners
    mg = hull & (c.nz > 0.5) & (ay > hy - 0.03) & (x > g["glacis"][0][0] - 0.45) & (z < spz + 0.06)
    style.hazard(c, ay, x, 0.60, 2.0, mg, width=0.10, colours=(style.RED, style.WHITE))
    mgf = hull & c.front(0.5) & (ay > hy - 0.03) & (x > nose - 0.02)
    c.fill(mgf, "dark", 0.4)
    # fender edges: a light line along the outer edge (the originals' bevel, bolder)
    fe = hull & c.side(0.8) & (ay > fy - 0.01) & (z > spz - 0.01) & (z < spz + 0.05)
    style.stripe(c, fe, style.CREAM)
    # rear plate: the code, the drums' red bands, the wooden log
    rr = hull & c.rear(0.7) & (x < tail + 0.10)
    style.text(c, -y, z, CODE, 0.0, 1.00, 0.10, rr & (z > 0.92) & (z < 1.12) & (ay < 0.5), colour=style.WHITE,
               align="center")
    drum = hull & np.isin(c.group, G_DRUM)
    style.stripe(c, drum & ((np.abs(ay - 0.55) < 0.07)), style.RED)
    log = hull & (c.group == G_LOG)
    c.decal(log, WOOD)
    c.fill(log & (np.abs(_periodic(ay, 0.40)) < 0.012), "dark", 0.8)
    c.fill(log & (np.abs(_periodic(x * 3.0 + z * 7.0 + ay * 0.3, 0.35)) < 0.02), "dark", 0.25)
    # exhaust frame
    c.rect(x, z, tail + 0.95, spz + 0.20, 0.28, 0.12, hull & c.side(0.8) & (ay > hy + 0.04) &
           (np.abs(x - (tail + 0.95)) < 0.40), w=0.012)

    # ---- grilles: slats (the louvres run across)
    gr = c.cov & (c.paint == GRILLE)
    tg = gr & c.top(0.8)
    c.fill(tg & (np.abs(_periodic(x, 0.10)) < 0.026), "dark", 0.92)
    c.fill(tg & (np.abs(_periodic(x, 0.10) - 0.040) < 0.008), "lite", 0.30)
    vg = gr & ~c.top(0.8)
    c.fill(vg & (np.abs(_periodic(z, 0.05)) < 0.014), "dark", 0.95)
    c.fill(vg & (np.abs(_periodic(z, 0.05) - 0.022) < 0.006), "lite", 0.25)

    # ---- turret: casting seam round the dome, the star, the number (or the NG's trefoils), roof bolts
    c.seam(z - 1.82, tur & c.side(0.5) & (np.abs(z - 1.82) < 0.05) & (x < tx + 0.9))
    dside = tur & c.side(0.45) & (z > 1.74) & (z < 2.20) & (ay > 0.55)
    style.small_star(c, (x - (tx + 0.42)) * sy, z - 1.96, 0.20, dside & (x > tx + 0.10), colour=style.RED,
                     ring=style.CREAM)
    if ng:
        trefoil(c, (x - (tx - 0.42)) * sy, z - 1.95, 0.17, dside & (x < tx + 0.05))
    else:
        style.text(c, (x - (tx - 0.42)) * (-sy), z, NUMBER, 0.0, 1.82, 0.27, dside & (x < tx + 0.10) &
                   (x > tx - 1.20), colour=style.BLACK_INK, align="center")
    roof = tur & c.top(0.9) & (z > t_z1 - 0.01)
    rr2 = np.hypot(x - tx, y)
    c.bolts(np.arctan2(y, x - tx) * 0.50, rr2 - 0.52, roof & (np.abs(rr2 - 0.52) < 0.03), r=0.018)

    # ---- gun: red bands at both ends of the bore evacuator
    fe0 = m - 1.55
    gun = body & np.isin(c.obj, [OBJ_BARREL, OBJ_BARREL_NG])
    style.stripe(c, gun & ((np.abs(x - (fe0 + 0.06)) < 0.05) | (np.abs(x - (fe0 + 0.44)) < 0.05)), style.RED)
    if ng:
        ngun = body & (c.obj == OBJ_BARREL_NG) & (c.nz > 0.2)
        style.hazard(c, x - (fe0 - 0.90), y, 0.30, 0.30, ngun, width=0.10)

    # ---- the NG's canister: yellow, black trefoils on its rear face and top, hazard bands at the ends
    can = body & (c.obj == OBJ_REACTOR) & (c.group == G_CANISTER)
    if can.any():
        xc = float(np.median(x[can]))
        zc = 2.02
        style.stripe(c, can, style.YELLOW)
        for s in (1, -1):
            trefoil(c, -y + s * 0.48, z - zc, 0.19, can & c.rear(0.6), disc=style.YELLOW)
            style.hazard(c, ay - 0.82, x - xc + z, 0.08, 3.0, can & (np.abs(ay - 0.82) < 0.08), width=0.12)
        trefoil(c, -y, x - xc, 0.21, can & c.top(0.8) & (ay < 0.4), disc=style.YELLOW)

    # ---- road wheels ("starfish"): rim lip, five round holes, bolt circle; the idler a bolt circle only
    wo = c.cov & c.side(0.8) & (ay > 1.58) & (c.obj == OBJ_WHEELS) & (c.paint == BODY)
    wheels = [(wx, g["wheel_z"], g["wheel_r"], True) for wx in g["road_x"]]
    ix, iz, ir = g["idler"]
    wheels.append((ix, iz, ir, False))
    best = np.full(x.shape, 9.0, np.float32)
    rad = np.full(x.shape, 1.0, np.float32)
    ux = np.zeros_like(x)
    uz = np.zeros_like(x)
    star = np.zeros(x.shape, bool)
    for wx, wz, wr, st in wheels:
        d = np.hypot(x - wx, z - wz)
        sel = d < best
        best = np.where(sel, d, best)
        rad = np.where(sel, wr, rad)
        ux = np.where(sel, x - wx, ux)
        uz = np.where(sel, z - wz, uz)
        star = np.where(sel, st, star)
    disc = wo & (best < rad - 0.05)
    c.seam(best - (rad - 0.09), disc, w=0.012, k=0.7)
    ang = np.arctan2(uz, ux)
    rh = rad * 0.55
    a5 = ((ang / (2 * math.pi) * 5) % 1.0 - 0.5) * (2 * math.pi / 5) * rh
    hole = disc & star & (np.hypot(a5, best - rh) < 0.075)
    c.fill(hole, "dark", 0.95)
    rb = rad * 0.30
    a8 = ((ang / (2 * math.pi) * 8) % 1.0 - 0.5) * (2 * math.pi / 8) * rb
    c.bolts(a8, best - rb, disc & (np.abs(best - rb) < 0.03), r=0.016)

    # ---- team-colour parts: straps over the fender boxes and tanks, lid lines; straps over the tarp roll
    hc = c.cov & np.isin(c.obj, [OBJ_HC01, OBJ_HC02, OBJ_HC03, OBJ_HC02_NG])
    hc1 = hc & (c.obj == OBJ_HC01)
    lid = hc1 & c.side(0.7) & (np.abs(z - (spz + 0.04 + 0.30)) < 0.012) & np.isin(c.group, list(G_BOX_L) + [G_BOX_RF])
    c.fill(lid, "dark", 0.85)
    tank = hc1 & np.isin(c.group, G_TANK_R)
    c.fill(tank & c.side(0.6) & (np.abs(_periodic(z, 0.12)) < 0.006) & (z < spz + 0.36), "dark", 0.25)
    tarp = hc & (c.paint == TARP)
    c.fill(tarp & (np.abs(_periodic(y, 0.48)) < 0.018), "dark", 0.55)


def depth(c: Canvas):
    """The originals' painted depth (owner: "more Generals-style depth and shadows, fewer flat open areas"): deeper
    contact shadows than the bake gives, a broad airbrushed light / dark mottle, rain streaks down the sides, a pitted
    cast dome with its weld bead, and plate seams with bolt rows on every big face."""
    g = c.geo
    x, y, z = c.x, c.y, c.z
    ay, sy = np.abs(y), np.sign(y)
    deck_z, tx, nose, tail = g["deck"], g["tx"], g["nose"], g["tail"]
    hy, fy, spz = g["hull_y"], g["fend_y"], g["spon_z"]
    body = c.cov & (c.paint == BODY)
    steel = body & np.isin(c.obj, [OBJ_CHASSIS, OBJ_TURRET, OBJ_BARREL, OBJ_REACTOR, OBJ_BARREL_NG])
    hull = body & (c.obj == OBJ_CHASSIS)
    tur = body & (c.obj == OBJ_TURRET)
    # These shade the final colour after the tone match (compose's extra hook): the lit tops all sit above the match's
    # 90th percentile, where it squeezes everything into the last few per cent, so darkening before it hardly shows.
    c.post = np.zeros(c.cov.shape, np.float32)

    def post(where, amount):
        c.post = np.maximum(c.post, np.where(where, amount, 0).astype(np.float32))

    # contact shadows under and around every part (deeper than the sun bake alone)
    # (short-range AO only: the long-range AO is near 0 on most faces of a closed hull and would darken everything)
    c.fill(steel, "dark", np.clip((0.75 - c.aos) * 1.2, 0, 0.50))
    # broad airbrushed mottle: no big face one flat tone
    n = _vnoise(x, y, z, 2.2, 3, seed=11)
    post(steel, np.clip((n - 0.50) * 0.9, 0, 0.18))
    c.fill(steel & c.top(0.5), "lite", np.clip((0.46 - n) * 1.0, 0, 0.22))
    # airbrushed plate vignettes (the originals: light middle, dark towards every plate edge) on the big flat faces
    def vignette(where, u, v, k=0.45, start=0.35):
        r = np.maximum(np.abs(u), np.abs(v))
        post(where, np.clip((r - start) / (1 - start), 0, 1) ** 1.2 * k)
    gx0, gx1 = g["glacis"][1][0], g["glacis"][0][0]
    glc = hull & (c.nx > 0.25) & (c.nz > 0.6) & (x > gx0 - 0.02)
    vignette(glc, y / hy, (x - (gx0 + gx1) / 2) / ((gx1 - gx0) / 2))
    dk = hull & c.top(0.9) & (np.abs(z - deck_z) < 0.04) & (ay < hy)
    fx0, fx1 = tx - 1.35, gx0                               # front deck (beside the turret)
    vignette(dk & (x > fx0), y / hy, (x - (fx0 + fx1) / 2) / ((fx1 - fx0) / 2), k=0.35)
    ex0, ex1 = tail, tx - 1.35                              # engine deck
    vignette(dk & (x <= fx0), y / hy, (x - (ex0 + ex1) / 2) / ((ex1 - ex0) / 2))
    fdt = hull & c.top(0.8) & (ay > hy) & (np.abs(z - (spz + 0.04)) < 0.02)
    vignette(fdt, (ay - (hy + fy) / 2) / ((fy - hy) / 2), _periodic(x, 0.70, 0.35) / 0.35, k=0.35, start=0.3)
    hsd = hull & c.side(0.85) & (np.abs(ay - hy) < 0.012) & (z > spz + 0.04)
    vignette(hsd, _periodic(x, 1.20, 0.50) / 0.60, (z - (spz + deck_z) / 2) / ((deck_z - spz) / 2), k=0.30)
    rrp = hull & c.rear(0.7) & (x < tail + 0.12)
    vignette(rrp, y / hy, (z - 0.95) / 0.45, k=0.35)
    # the dome: darker towards its flanks and skirt, light crown
    tr = np.hypot(x - tx, y)
    post(tur & (z > deck_z), np.clip((tr - 0.50) / 0.75, 0, 1) ** 1.3 * 0.38)
    # rain and dust streaks down the vertical faces
    vert = np.abs(c.nz) < 0.45
    st = _vnoise(x, y, z, 3.0, 2, seed=13, sz=0.12)
    post(steel & vert, np.clip((st - 0.50) * 1.2, 0, 0.28))
    # the cast dome: fine pitting, a darker skirt low on the dome, the weld bead round its base
    pit = _vnoise(x, y, z, 16.0, 2, seed=12)
    c.fill(tur & (pit > 0.64), "dark", 0.30)
    post(tur & vert, np.clip((1.75 - z) * 1.2, 0, 0.30))
    c.seam(z - (deck_z + 0.07), tur & (np.abs(z - (deck_z + 0.07)) < 0.05), w=0.022, k=0.85)
    # hull sides above the fenders: vertical plate seams, a bolt row at the deck edge
    hs = hull & c.side(0.85) & (np.abs(ay - hy) < 0.012) & (z > spz + 0.04)
    c.seam(_nearest(x, [tx + 1.10, tx - 0.10, tx - 1.30, tx - 2.50]), hs)
    # fenders: section seams across, a bolt row along the outer edge
    fd = hull & c.top(0.8) & (ay > hy) & (np.abs(z - (spz + 0.04)) < 0.02)
    c.seam(_periodic(x, 0.70, 0.0), fd)
    c.bolts(_periodic(x, 0.20, 0.05), ay - (fy - 0.04), fd & (np.abs(ay - (fy - 0.04)) < 0.03), r=0.018)
    # glacis: the two plate joints beside the driver's plate, a bolt row along the top weld
    gl = hull & (c.nx > 0.25) & (c.nz > 0.6) & (x > g["glacis"][1][0] - 0.02)
    c.seam(_nearest(ay, [0.95]) * sy, gl)
    c.bolts(_periodic(y, 0.18, 0.05), x - (g["glacis"][1][0] + 0.15), gl & (np.abs(x - (g["glacis"][1][0] + 0.15)) < 0.03),
            r=0.018)
    # deck: the engine deck's plate outline with bolts, seams across the front deck
    deck = hull & c.top(0.9) & (np.abs(z - deck_z) < 0.03)
    c.rect(x, y, (tx - 1.55 + tail + 0.15) / 2, 0.0, (tx - 1.55 - tail - 0.15) / 2, hy - 0.20, deck, w=0.016)
    edge_d = np.minimum((tx - 1.55 - tail - 0.15) / 2 - np.abs(x - (tx - 1.55 + tail + 0.15) / 2), (hy - 0.20) - ay)
    c.bolts(_periodic(x + y, 0.22, 0.0), edge_d - 0.06, deck & (np.abs(edge_d - 0.06) < 0.03), r=0.016)
    c.seam(_nearest(x, [tx + 1.30]), deck & (ay < hy - 0.05))
    # rear plate: a panel outline and its bolts
    rr = hull & c.rear(0.7) & (x < tail + 0.12) & (z > 0.80)
    c.rect(-y, z, 0.0, 1.15, hy - 0.15, 0.17, rr, w=0.014)
    # the gun: section joints
    gun = body & np.isin(c.obj, [OBJ_BARREL, OBJ_BARREL_NG])
    c.seam(_nearest(x, [g["muzzle_x"] - 2.40, g["muzzle_x"] - 3.10]), gun, w=0.012)


def paint(maps, geo, variant="new", ng=False):
    """variant: 'new', 'damaged', 'hulk', or 'hc' / 'hc_damaged'; ng: the Nuke general's decals."""
    c = Canvas(maps, geo)
    depth(c)
    detail(c, ng)
    # this unit gets more grime and dust than the style's default (the originals' weathered look)
    keep = style.GRIME, style.DUST, style.CHIPS
    style.GRIME, style.DUST, style.CHIPS = 0.70, 0.55, 0.45
    try:
        return style.compose(c, variant, layers=[(SCHEME, None)],
                             extra=lambda c, col, s: col * (1 - c.post[..., None]), weather=WEATHER)
    finally:
        style.GRIME, style.DUST, style.CHIPS = keep


if __name__ == "__main__":
    import json, os, sys
    from PIL import Image
    z = np.load(sys.argv[1])
    maps = {k: z[k] for k in z.files if k != "geo"}
    geo = json.loads(str(z["geo"]))
    os.makedirs(sys.argv[2], exist_ok=True)
    ngf = len(sys.argv) > 4 and sys.argv[4] == "ng"
    for var in (sys.argv[3].split(",") if len(sys.argv) > 3 else ["new", "damaged", "hulk", "hc"]):
        img, cv = paint(maps, geo, var, ngf)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(os.path.join(sys.argv[2], f"{var}{'_ng' if ngf else ''}.png"))
        print(var, "px(m)", round(cv.px, 4), "mean", img[cv.cov].mean(0).round(3))
