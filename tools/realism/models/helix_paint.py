"""Paints the Mi-17 atlas (helix.py) in the shared style (style.py, "style 2", pure numpy): PLA Army Aviation olive
with soft dark green-brown blotches (EA's Helix is olive too), the aircraft brightness targets, the sides a little
darker; then a weathering pass for depth (as EA's hand-painted textures have it).

Painted detail: frame seams and rivet rows on the cabin, the round cabin windows with their rims, the sliding door at
the left front, the clamshell doors under the boom, the Mi-8 nose glazing (windscreen, side windows, the lower nose
glazing round the gun ball), the cowling's panels, louvres and the dust filters' rings, the tanks' seams and filler
caps, the boom's seams. Decals (generic, our own): a red star with a yellow ring and red bars with yellow edges on the
boom sides, small stars on the outrigger tops, a white nose number "17", a white fictional serial "G-1717" (letter
prefix: cannot be a real one) on the boom, a yellow boom band, red / white tail rotor blades, yellow / white main blade
tips, hazard stripes on the tail bumper, NO STEP on the cockpit roof, FUEL on the tanks; the napalm canisters with a
red band.

Weathering (weather()): painted ambient occlusion in the recesses (short-range bake), panel gaps darker still,
light worn edges and paint chips on raised edges, oily dirt low on the belly, the tanks and the gear, rain streaks down
the sides, and soot streaks from the two exhausts back along the cowling sides and the tail boom.
"""
import numpy as np

import style
from style import Canvas, _nearest, _periodic, _vnoise

BODY, RUBBER, METAL, GLASS, BLACK, GRILLE, TARP, LIGHT = range(8)
(OBJ_CH, OBJ_HUB, OBJ_BLADES, OBJ_TAIL, OBJ_HC, OBJ_WING, OBJ_MG, OBJ_T01, OBJ_TEL, OBJ_BARREL, OBJ_HCUP, OBJ_SPK,
 OBJ_BK, OBJ_BROKEN, OBJ_HC2) = range(15)
# helix.py's face groups used here
G_TANK_L, G_TANK_R, G_PZU, G_JAM, G_EXH = 1, 2, 11, 12, 13
G_WING_L, G_WING_R, G_POD = 55, 56, 58

# PLA olive (style's pla_green colours) with the aircraft targets; the sides a little darker than air_grey's
_air_top = np.array([0.36, 0.58, 0.76, 0.85, 0.90])
_air_side = np.array([0.22, 0.38, 0.56, 0.70, 0.80])
style.scheme("mi17_olive", [(0.085, 0.09, 0.05), (0.18, 0.195, 0.10), (0.29, 0.31, 0.17), (0.41, 0.44, 0.25),
                            (0.55, 0.59, 0.37), (0.73, 0.77, 0.57), (0.86, 0.88, 0.74)], _air_top * 0.85,
             _air_side * 0.72)
style.scheme("mi17_brown", [(0.08, 0.07, 0.05), (0.17, 0.15, 0.10), (0.27, 0.24, 0.16), (0.38, 0.34, 0.23),
                            (0.50, 0.46, 0.33), (0.66, 0.62, 0.50), (0.78, 0.75, 0.64)], _air_top * 0.68,
             _air_side * 0.60)
GLASS_RGB = (0.10, 0.15, 0.18)


def star_bars(c, u, v, R, where):
    """Our generic "star and bars": a red star in a yellow ring, red bars with yellow edges either side."""
    edge = (np.abs(v) < 0.44 * R) & (np.abs(u) > R * 1.22) & (np.abs(u) < R * 2.66)
    bar = (np.abs(v) < 0.29 * R) & (np.abs(u) > R * 1.36) & (np.abs(u) < R * 2.52)
    c.decal(where & edge, style.YELLOW)
    c.decal(where & bar, style.RED)
    style.small_star(c, u, v, R, where, colour=style.RED, ring=style.YELLOW)


def detail(c: Canvas):
    g = c.geo
    xr, y, z = c.x, c.y, c.z
    nx0, nk = g["nose"]
    x = np.where(xr > nx0, nx0 + (xr - nx0) / nk, xr)          # design x (the nose stretch undone)
    ay = np.abs(y)
    W, zb, zt = g["cab"]
    body = c.cov & (c.paint == BODY)
    ch = body & (c.obj == OBJ_CH)
    tanks = np.isin(c.group, [G_TANK_L, G_TANK_R])
    u_side = np.where(y > 0, -xr, xr)                         # reads left to right on both sides
    side = ch & c.side(0.70) & (ay > W - 0.06) & (ay < W + 0.05) & ~tanks
    cab_side = side & (x < 3.2) & (x > -3.4)

    # ---- cabin: frame seams, stringers, rivet rows
    frames = [2.9 - 0.88 * i for i in range(8)]
    c.seam(_nearest(x, frames), cab_side & (z > 0.75) & (z < 2.95), w=0.010)
    c.seam(_nearest(z, [1.02, 2.62]), cab_side, w=0.010)
    for zz in (1.09, 2.55):
        c.bolts(_periodic(x, 0.17), z - zz, cab_side & (np.abs(z - zz) < 0.03), r=0.013)
    roof = ch & c.top(0.85) & (z > zt - 0.06) & (ay < W) & (x < 3.2) & (x > -5.0)
    c.seam(_nearest(x, frames), roof & (ay > 1.0), w=0.010)
    # round windows (painted, rimmed): left behind the door, right the full row
    wl = [1.95, 0.75, -0.35, -1.45, -2.55]
    wr = [2.60, 1.55, 0.50, -0.55, -1.60, -2.65]
    glass = np.zeros(c.cov.shape, bool)
    for s, xs in ((1, wl), (-1, wr)):
        for xc in xs:
            r = np.hypot(x - xc, z - 2.12)
            m = cab_side & (s * y > 0)
            glass |= m & (r < 0.19)
            c.seam(r - 0.235, m & (r < 0.30), w=0.012, k=0.85)
    # sliding door (left front) on its rail
    door = cab_side & (y > 0) & (np.abs(x - 1.95) < 0.75) & (z < 2.78)
    c.rect(x, z, 1.95, 1.72, 0.62, 0.98, cab_side & (y > 0) & (np.abs(x - 1.95) < 0.75), w=0.016, k=0.9)
    c.fill(door & (np.abs(x - 1.48) < 0.03) & (np.abs(z - 1.70) < 0.12), "dark", 0.9)    # handle
    # clamshell doors: centre seam under the tail, the hinge lines and the doors' upper edge
    rear = ch & (x < -3.25) & (x > -5.75) & (z < 2.75)
    c.seam(y, rear & (c.nz < 0.2) & (ay < 0.08), w=0.014, k=0.9)
    c.seam(x + 3.32, ch & (np.abs(x + 3.32) < 0.05) & (z > 0.8) & (z < 2.75), w=0.014, k=0.9)
    c.seam(z - 2.70, ch & (x < -3.3) & (x > -5.6) & (np.abs(z - 2.70) < 0.04) & c.side(0.4), w=0.012)
    c.bolts(_periodic(z, 0.22), x + 3.42, ch & (np.abs(x + 3.42) < 0.03) & (z > 0.9) & (z < 2.6), r=0.016)
    # ---- cockpit: windscreen, upper side windows, lower nose glazing round the gun ball
    nose = ch & (x > 3.2)
    glass |= nose & (x > 4.35) & (c.nx > 0.30) & (z > 2.06) & (z < 2.78) & (ay > 0.06) & (ay < 1.0)
    glass |= nose & c.side(0.5) & (x > 3.4) & (x < 4.55) & (z > 2.70) & (z < 2.90)
    glass |= nose & (x > 4.95) & (c.nx > 0.15) & (z > 1.05) & (z < 1.85) & (ay > 0.10) & (ay < 0.62) & \
        (np.hypot(ay, z - g["ball"][2]) > 0.28)
    c.decal(glass, GLASS_RGB)
    c.decal(glass & (np.abs(_periodic(xr * 0.8 + z, 0.9)) < 0.06), (0.42, 0.52, 0.56))
    c.seam(_nearest(y, [0.0]), nose & (c.nx > 0.25) & (z > 2.0), w=0.02, k=0.95)
    c.seam(_nearest(z, [1.45]), nose & glass & (x > 4.95) & (z < 1.9), w=0.014, k=0.9)
    c.seam(_nearest(y, [0.35, -0.35]), nose & glass & (x > 4.95) & (z < 1.9), w=0.014, k=0.9)
    c.seam(z - 2.04, nose & (x > 4.2) & (np.abs(z - 2.04) < 0.05), w=0.012)
    c.seam(x - 3.25, ch & (np.abs(x - 3.25) < 0.05) & (z > 0.7) & (z < 2.96), w=0.012)   # cockpit / cabin joint
    # ---- cowling: panels, hinge bolts, louvres, dust filter rings
    fair = ch & (z > 2.97) & (ay < 1.1) & (x < 3.3) & (x > -4.1) & ~np.isin(c.group, [G_PZU, G_EXH])
    c.seam(_nearest(x, [2.90, 1.85, 0.75, -0.75, -1.95, -3.00]), fair, w=0.012)
    c.seam(z - 3.30, fair & c.side(0.6), w=0.010)
    c.seam(y, fair & c.top(0.9) & (x > 0.8), w=0.010)
    c.bolts(_periodic(x, 0.20), z - 3.23, fair & c.side(0.6) & (np.abs(z - 3.23) < 0.03), r=0.014)
    u_f = u_side - np.where(y > 0, 2.45, -2.45)
    style.vent(c, u_f, z - 3.56, 0.32, 0.10, fair & c.side(0.6) & (x < -2.0) & (x > -2.9), n=6)
    pzu = c.cov & (c.group == G_PZU) & (c.paint == BODY)
    for s in (1, -1):
        rr = np.hypot(y - s * 0.50, z - 3.36)
        c.seam(_nearest(rr, [0.16, 0.30]), pzu & (s * y > 0) & (x > 3.5), w=0.010, k=0.75)
        c.seam(x - 3.42, pzu & (s * y > 0) & (np.abs(x - 3.42) < 0.05), w=0.012, k=0.9)
    # cockpit roof stencil
    croof = ch & c.top(0.8) & (x > 3.35) & (x < 4.6) & (ay < 0.7) & (z > 2.9)
    style.no_step(c, y, -x, -0.24, -4.35, 0.08, croof)
    # ---- fuel tanks: seams, filler caps, FUEL
    tk = c.cov & tanks & (c.paint == BODY) & (c.obj == OBJ_CH)
    tky, tkr, tkz = g["tank"]
    for k, s in (("1", 1), ("-1", -1)):
        x0, x1 = g["tanks"][k]
        m = tk & (s * y > 0)
        c.seam(_nearest(x, [x0 - 0.28, x1 + 0.28, (x0 + x1) / 2]), m & (x < x0 - 0.1) & (x > x1 + 0.1), w=0.010)
        c.fill(m & c.top(0.6) & (np.hypot(x - (x0 - 0.75), ay - tky) < 0.08), "dark", 0.75)
        tside = m & c.side(0.7) & (ay > tky + 0.25)
        style.text(c, u_side, z, "FUEL", s * -(x0 + x1) / 2, tkz - 0.06, 0.11, tside,
                   colour=style.BLACK_INK, align="center")
    # ---- tail boom and pylon: seams, rivets, band, bumper hazard
    tl = ch & (x < -5.6) & (z > 1.9)
    c.seam(_nearest(x, [-6.4, -7.3, -8.2, -9.1, -10.0, -10.9, -11.8]), tl & (x > -11.9), w=0.011)
    c.bolts(_periodic(x, 0.20), z - 3.0, tl & c.top(0.5) & (x > -11.9) & (ay < 0.06), r=0.013)
    band = ch & (x < -9.20) & (x > -9.62) & (z > 2.3) & (ay < 0.5)
    style.stripe(c, band, style.YELLOW)
    fin = ch & (x < -10.9) & (z > 2.9) & c.side(0.6)
    c.seam(z - 3.80, fin & (np.abs(z - 3.80) < 0.05), w=0.010)
    bump = c.cov & (c.obj == OBJ_CH) & (x < -10.7) & (x > -11.2) & (z < 1.78)
    style.hazard(c, x + 10.95, z - 1.68, 0.25, 0.10, bump)

    # ---- markings: star and bars on the boom, nose number, serial
    boom_side = ch & c.side(0.6) & (x < -5.9) & (x > -8.0) & (z > 2.1)
    star_bars(c, u_side - np.where(y > 0, 6.95, -6.95), z - 2.60, 0.27, boom_side)
    nose_side = ch & c.side(0.45) & (x > 3.3) & (x < 4.6) & (z > 1.05) & (z < 2.0)
    xn = 3.95
    style.text(c, u_side, z, "17", np.where(y > 0, -xn, xn), 1.22, 0.52, nose_side, colour=style.WHITE,
               align="center")
    ser_side = ch & c.side(0.6) & (x < -9.75) & (x > -11.7) & (z > 2.5)
    style.text(c, u_side, z, "G-1717", np.where(y > 0, 10.72, -10.72), 2.78, 0.20, ser_side, colour=style.WHITE,
               align="center")
    # warning arrow by the door
    style.arrow(c, u_side - np.where(y > 0, -1.15, 1.15), z - 2.65, 0.26, cab_side & (y > 0)
                & (np.abs(x - 1.15) < 0.2) & (np.abs(z - 2.65) < 0.2), colour=style.YELLOW)

    # ---- rotor blades: yellow / white tips, a dark root cuff
    hub = g["hub"]
    for o, hx in ((OBJ_BLADES, hub[0]), (OBJ_BROKEN, -(g["pivot"][0]) / g["S"])):
        bl = c.cov & (c.obj == o)
        r = np.hypot(xr - hx, y)
        L = g["r_main"]
        if o == OBJ_BLADES:
            style.stripe(c, bl & (r > L - 0.62) & (r < L - 0.32), style.YELLOW)
            style.stripe(c, bl & (r > L - 0.32) & (r < L - 0.16), style.WHITE)
        c.fill(bl & (r < 1.55), "dark", 0.4)
        c.seam(r - 1.55, bl, w=0.012)
    trr = c.cov & (c.obj == OBJ_TAIL) & (c.paint == BODY)
    tr = g["tr"]
    rt = np.hypot(xr - tr[0], z - tr[2])
    for k in range(4):
        r0 = 0.50 + k * 0.36
        style.stripe(c, trr & (rt > r0) & (rt < r0 + 0.18) & (rt > 0.45), style.RED if k % 2 == 0 else style.WHITE)

    # ---- outriggers: small stars on the tops, bands on the canisters, the pod's rings
    wg = c.cov & (c.obj == OBJ_WING)
    wtop = wg & (c.paint == BODY) & c.top(0.6) & np.isin(c.group, [G_WING_L, G_WING_R])
    wax, way = g["wa"][0], abs(g["wa"][1])
    for s in (1, -1):
        e = wtop & (s * y > 1.40) & (s * y < way + 0.4)
        style.small_star(c, s * (y - s * (1.3 + way) / 2), x - wax, 0.17, e, colour=style.RED, ring=style.YELLOW)
    can = wg & (c.paint == TARP)
    style.stripe(c, can & (np.abs(xr - (wax + 0.70)) < 0.09), style.RED)
    style.stripe(c, can & (np.abs(xr - (wax - 0.30)) < 0.05), style.YELLOW)
    pod = wg & (c.group == G_POD) & (c.paint == BODY)
    c.seam(xr - (wax + 0.55), pod, w=0.010)
    c.seam(xr - (wax - 0.45), pod, w=0.010)

    # ---- bunker: plate seams, bolt rows, a small star
    bk = body & (c.obj == OBJ_BK)
    bkx = g["bk"][0]
    c.seam(_nearest(x, [bkx + 0.52, bkx - 0.52]), bk & c.side(0.7), w=0.012)
    for zz in (2.62, 1.78):
        c.bolts(_periodic(x, 0.24), z - zz, bk & c.side(0.7) & (np.abs(z - zz) < 0.03), r=0.018)
    style.small_star(c, u_side - np.where(y > 0, -(bkx + 1.32), bkx + 1.32), z - 2.02, 0.15, bk & c.side(0.7),
                     colour=style.RED, ring=style.YELLOW)
    # ---- speakers: grille lines on the amplifier boxes
    spk = body & (c.obj == OBJ_SPK)
    c.seam(_periodic(z, 0.08), spk & (np.abs(c.nx) > 0.7) & (z > 1.92) & (z < 2.28) & (ay > W + 0.04)
           & (ay < W + 0.52), w=0.008, k=0.6)
    # ---- gattling: housing seams
    gat = body & np.isin(c.obj, [OBJ_T01, OBJ_TEL, OBJ_BARREL])
    c.fill(gat & (c.edge > 0.3), "dark", 0.3)

    # ---- team colour: thin dark lines framing the panels (kept by the hc texture)
    hc = c.cov & (c.obj == OBJ_HC)
    c.fill(hc & (c.edge > 0.35), "dark", 0.5)


def extra(c, col, s):
    """Blades dark grey, hubs and gun parts in darker tones, the IR jammer's glass dark red."""
    sh = np.clip(s, 0, 1.6)[..., None]
    blades = c.cov & np.isin(c.obj, [OBJ_BLADES, OBJ_BROKEN, OBJ_TAIL]) & (c.paint == BODY)
    col = np.where(blades[..., None], np.array((0.12, 0.125, 0.12), np.float32) * (0.45 + 0.60 * sh), col)
    hubs = c.cov & np.isin(c.obj, [OBJ_HUB, OBJ_T01, OBJ_TEL]) & (c.paint == BODY)
    col = np.where(hubs[..., None], col * 0.85, col)
    jam = c.cov & (c.obj == OBJ_CH) & (c.paint == GLASS) & (c.group == G_JAM)
    col = np.where(jam[..., None], np.array((0.30, 0.06, 0.05), np.float32) * (0.5 + 0.6 * sh), col)
    return col


def weather(c, img, variant):
    """Depth and wear on top of the style's paint (EA's textures have this painted in): AO in the recesses, darker
    panel gaps, worn light edges and chips, oily dirt low down, rain streaks, exhaust soot along the cowling and the
    boom. Team-colour textures get the AO, gaps and dirt at half strength (they must stay light)."""
    g = c.geo
    cov = c.cov
    hc = variant.startswith("hc")
    k = 0.5 if hc else 1.0
    paintable = cov & np.isin(c.paint, [BODY, TARP, METAL, RUBBER, GRILLE])
    body = cov & np.isin(c.paint, [BODY, TARP])
    out = img.copy()
    # painted AO: short-range occlusion (corners, under lips, round the tanks) and a little of the long range
    ao = 1 - k * (0.42 * (1 - c.aos) ** 1.15 + 0.12 * (1 - c.ao))
    out = np.where(paintable[..., None], out * ao[..., None], out)
    # panel gaps darker (the seams' dark core)
    gap = np.clip(c.dark, 0, 1) * k
    out = np.where(body[..., None], out * (1 - 0.30 * gap)[..., None], out)
    if not hc:
        # worn edges: raised edges facing up get lighter (paint rubbed thin), some chips to the bare metal
        up = np.clip((c.nz + 0.3) / 0.8, 0, 1)
        edge = np.clip((c.edge - 0.25) / 0.4, 0, 1) * up
        out = np.where(body[..., None], out + (0.16 * edge)[..., None] * (1.0 - out), out)
        chip_n = _vnoise(c.x, c.y, c.z, 9.0, 2, seed=21)
        chips = body & (c.edge > 0.30) & (chip_n > 0.70) & (c.speck > 0.55)
        chips |= body & (c.speck > 0.985) & (c.hz < 1.6)
        metal = np.array((0.50, 0.50, 0.47), np.float32)
        lit = (0.7 + 0.3 * np.clip(c.light, 0, 1))[..., None]
        out = np.where(chips[..., None], out * 0.35 + metal * 0.65 * lit, out)
    # oily dirt low down: belly, tanks, the lower sides and the gear
    low = np.clip(1 - c.hz / 1.45, 0, 1) ** 1.4
    belly = np.clip((-c.nz - 0.2) / 0.6, 0, 1)
    dn = _vnoise(c.x, c.y, c.z, 1.6, 3, seed=31)
    dirt = np.clip((0.55 * low + 0.35 * belly) * (0.55 + 0.9 * dn), 0, 0.75) * k
    dirt_rgb = np.array((0.17, 0.14, 0.10), np.float32)
    out = np.where(paintable[..., None], out * (1 - dirt[..., None]) + dirt_rgb * dirt[..., None], out)
    # rain streaks down the vertical faces (noise squashed along z)
    vert = np.clip(1 - np.abs(c.nz) * 1.6, 0, 1)
    rn = _vnoise(c.x, c.y, c.z, 6.0, 2, seed=41, sz=0.08)
    rain = np.clip((rn - 0.58) * 3.0, 0, 1) * vert * 0.22 * k
    out = np.where(body[..., None], out * (1 - rain[..., None]), out)
    # exhaust soot: from each exhaust back along the cowling side, then the boom side, fading with distance
    xr, y, z = c.x, c.y, c.z
    soot = np.zeros(cov.shape, np.float32)
    sn = _vnoise(c.x * 0.12, c.y, c.z, 7.0, 3, seed=51)             # streaks running along x
    for sx, sy, sz in g["smoke"]:
        s = np.sign(sy)
        d = sx - xr
        on = (d > -0.05) & (s * y > 0.05) & (c.obj == OBJ_CH)
        zc = sz - 0.04 * np.clip(d, 0, None) - 0.10
        hw = 0.20 + 0.055 * np.clip(d, 0, None)
        lat = np.clip(1 - np.abs(z - zc) / hw, 0, 1)
        fade = np.clip(1 - d / 10.5, 0, 1) ** 1.2
        near = np.clip(1 - np.abs(np.abs(y) - abs(sy)) / 1.6, 0, 1)
        soot = np.maximum(soot, on * lat * fade * (0.45 + 0.75 * sn) * (0.4 + 0.6 * near))
    soot = np.clip(soot, 0, 0.85) * k
    soot_rgb = np.array((0.045, 0.040, 0.035), np.float32)
    out = np.where(paintable[..., None], out * (1 - soot[..., None]) + soot_rgb * soot[..., None], out)
    return np.clip(out, 0, 1)


def paint(maps, geo, variant="new"):
    """variant: 'new', 'damaged', 'hulk', 'hc', 'hc_damaged'."""
    c = Canvas(maps, geo)
    detail(c)
    body = c.cov & np.isin(c.paint, [BODY, TARP])
    w_base, w_brown = style.camo_weights(c, [0.30], sel=body & (c.obj == OBJ_CH), scale=0.75, seed=47, soft=0.02)
    img, c = style.compose(c, variant, layers=[("mi17_olive", w_base), ("mi17_brown", w_brown)], extra=extra)
    return weather(c, img, variant), c


if __name__ == "__main__":
    # python helix_paint.py <bake.npz> <outdir> [variants]: paints from saved bakes (for tuning, needs Pillow)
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
