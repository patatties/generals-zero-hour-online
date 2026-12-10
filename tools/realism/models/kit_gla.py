"""GLA kit for the realism soldiers (soldier.py, kit.py): militia and civilian clothing of the early 2000s, the
shemagh, the Chinese-pattern chest rig, an explosive vest, a long coat, and the weapons: AK-47 (Type 56), RPG-7,
SA-7 (Strela-2) and SVD. Built with a soldier.Skin in model space at the bind pose, as kit.py.

Patterns are registered in infantry_paint.CAMO on import (shemagh_red, shemagh_black, dcu6, denim), so a
palette can say MAT_CLOTH: dict(camo="shemagh_red").
"""
import math
import numpy as np
from mathutils import Vector

import soldier as so
import kit
import infantry_paint as ip
from kit import Gun, _gbox, _gcyl, _slant
from soldier import (MAT_SKIN, MAT_UNIFORM, MAT_TEAM, MAT_GEAR, MAT_BLACK, MAT_METAL, MAT_BOOT, MAT_HELMET,  # noqa: F401
                     MAT_GLOVE, MAT_GLASS, MAT_HAIR, MAT_STRAP, MAT_TEAM2, MAT_SOLE, MAT_PAD, MAT_FURN, MAT_OPTIC,
                     MAT_CLOTH, MAT_LIGHT, MAT_WARHEAD, MAT_TUBE)


# ------------------------------------------------------------------------------------------- patterns
def _checks(P, period, line, col_bg, col_line):
    """A shemagh: woven checks (lines every 'period' metres, 'line' wide) over a cloth colour."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    u = (x + y * 0.7) / period
    v = (z + y * 0.3) / period
    fu = np.abs(u - np.round(u))
    fv = np.abs(v - np.round(v))
    m = np.clip(((line / period) - np.minimum(fu, fv)) / 0.05, 0, 1)
    # a small diamond in every cell, as the woven pattern
    d = np.clip((0.18 - (np.abs(fu - 0.5) + np.abs(fv - 0.5)) * 0.5) / 0.04, 0, 1) * 0.6
    m = np.maximum(m, d)
    bg = np.asarray(col_bg, np.float32)
    ln = np.asarray(col_line, np.float32)
    return bg * (1 - m[..., None]) + ln * m[..., None]


def camo_shemagh_red(P):
    return _checks(P, 0.030, 0.006, (0.86, 0.84, 0.80), (0.62, 0.10, 0.09))


def camo_shemagh_black(P):
    return _checks(P, 0.030, 0.006, (0.84, 0.82, 0.78), (0.10, 0.10, 0.10))


def camo_dcu6(P):
    """Six-colour desert ('chocolate chip', US surplus all over the region in 2003): tan with brown and dark
    brown blotches and small black and white 'chips'."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2] * 0.8
    layers = [
        (ip._blot(x, y, z, 6.0, 0.55, 51), (0.62, 0.55, 0.40)),
        (ip._blot(x, y, z, 7.0, 0.60, 53), (0.44, 0.34, 0.24)),
        (ip._blot(x, y, z, 30.0, 0.80, 57, soft=0.02), (0.10, 0.09, 0.08)),
        (ip._blot(x, y, z, 32.0, 0.80, 59, soft=0.02), (0.88, 0.86, 0.80)),
    ]
    return ip._mix(layers, (0.76, 0.69, 0.53))


def camo_denim(P):
    """Worn blue denim."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    n = ip._vnoise(x, y, z, 14.0, 2, seed=61)
    base = np.asarray((0.22, 0.30, 0.44), np.float32)
    return base * (0.85 + 0.35 * n)[..., None]


ip.CAMO.update(shemagh_red=camo_shemagh_red, shemagh_black=camo_shemagh_black, dcu6=camo_dcu6, denim=camo_denim)


# ------------------------------------------------------------------------------------------- head
def shemagh(sk, info, mat=MAT_CLOTH, style="wrap"):
    """wrap: wound round the head and over the nose and mouth (only the eyes free); turban: wound round the head,
    face free, a tail at the back; scarf: loose round the neck and shoulders."""
    H = info["H"]
    hc = info["head_c"]
    sk.on(bone="head")
    sk.group = mat
    if style in ("wrap", "turban"):
        c = hc + Vector((-0.006 * H, 0, 0.030 * H))
        sk.ellipsoid(c, 0.128 * H, 0.116 * H, 0.122 * H, seg=14, rings=6, z0=-0.05 if style == "wrap" else 0.0, z1=1.0,
                     squash_top=0.85)
        # the wound band round the brow, proud of the crown
        sk.ellipsoid(c + Vector((0, 0, -0.005 * H)), 0.136 * H, 0.124 * H, 0.05 * H, seg=14, rings=2)
        # the tail hanging at the back of the neck
        sk.sweep([c + Vector((-0.11 * H, 0, -0.02 * H)), c + Vector((-0.14 * H, 0, -0.16 * H)),
                  c + Vector((-0.13 * H, 0, -0.30 * H))], [(0.050 * H, 0.012 * H), (0.055 * H, 0.012 * H), (0.040 * H, 0.010 * H)],
                 seg=6, up=Vector((1, 0, 0)), caps=(True, True))
    if style == "wrap":
        # over the nose, mouth and chin, to the neck
        sk.ellipsoid(hc + Vector((0.020 * H, 0, -0.065 * H)), 0.108 * H, 0.110 * H, 0.085 * H, seg=14, rings=5,
                     z0=-1.0, z1=0.55, front=0.06)
    if style in ("wrap", "scarf"):
        sk.on(bone="chest")
        nz = info["sh_z"] + (hc.z - info["sh_z"]) * 0.25
        sk.ellipsoid(Vector((info["cx"](nz) + 0.01 * H, 0, nz)), 0.12 * H, 0.15 * H, 0.06 * H, seg=14, rings=3)
        sk.on(bone="head")


def balaclava(sk, info, mat=MAT_BLACK):
    """A knitted face mask over the whole head, the eyes free (the paint keeps the eye area dark anyway)."""
    H = info["H"]
    hc = info["head_c"]
    sk.on(bone="head")
    sk.group = mat
    sk.ellipsoid(hc + Vector((0.002 * H, 0, 0.004 * H)), 0.112 * H, 0.094 * H, 0.134 * H, seg=14, rings=8, front=0.08)
    sk.ellipsoid(hc + Vector((0.036 * H, 0, -0.078 * H)), 0.066 * H, 0.068 * H, 0.056 * H, seg=10, rings=4)


def beanie(sk, info, mat=MAT_BLACK, band=None):
    """A watch cap (beanie), optionally a band (team colour) at the turn-up."""
    H = info["H"]
    c = info["head_c"] + Vector((-0.006 * H, 0, 0.040 * H))
    sk.on(bone="head")
    sk.group = mat
    sk.ellipsoid(c, 0.118 * H, 0.106 * H, 0.112 * H, seg=12, rings=5, z0=-0.2, z1=1.0, squash_top=0.9)
    sk.group = band if band is not None else mat
    sk.ellipsoid(c + Vector((0, 0, -0.012 * H)), 0.124 * H, 0.112 * H, 0.032 * H, seg=12, rings=2)


def kufi(sk, info, mat=MAT_CLOTH):
    """A round knitted skull cap."""
    H = info["H"]
    c = info["head_c"] + Vector((-0.006 * H, 0, 0.060 * H))
    sk.on(bone="head")
    sk.group = mat
    sk.ellipsoid(c, 0.112 * H, 0.100 * H, 0.090 * H, seg=12, rings=4, z0=0.0, z1=1.0, squash_top=0.7)


def hard_hat(sk, info, mat=MAT_TEAM2):
    """A worker's hard hat with its brim."""
    H = info["H"]
    c = info["head_c"] + Vector((-0.004 * H, 0, 0.050 * H))
    sk.on(bone="head")
    sk.group = mat
    sk.ellipsoid(c, 0.126 * H, 0.114 * H, 0.112 * H, seg=14, rings=5, z0=-0.1, z1=1.0, squash_top=0.85)
    brim = [[c + Vector((r * 1.06 * math.cos(2 * math.pi * i / 14) + (0.03 * H if math.cos(2 * math.pi * i / 14) > 0.5 else 0),
                         r * math.sin(2 * math.pi * i / 14), dz * H)) for i in range(14)]
            for r, dz in ((0.118 * H, -0.004), (0.140 * H, -0.030))]
    sk.loft(brim, cap_start=False, cap_end=False)
    sk.loft(list(reversed([[p + Vector((0, 0, -0.010 * H)) for p in r] for r in brim])), cap_start=False, cap_end=False)
    sk.ellipsoid(c + Vector((0, 0, 0.082 * H)), 0.10 * H, 0.020 * H, 0.016 * H, seg=8, rings=3)  # the ridge, low


def sunglasses(sk, info):
    kit.eyepro(sk, info, mat=so.MAT_GLASS)


# ------------------------------------------------------------------------------------------- torso
def chest_rig(sk, body, info, mat=MAT_TEAM, pouches=3, straps=MAT_TEAM):
    """The Chinese-pattern (Type 56) chest rig every militia had: a wide pouch panel across the belly with
    magazine pockets, straps over the shoulders crossing on the back. Chest bone."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    cx = info["cx"]
    belt, sh = info["belt_z"], info["sh_z"]
    sk.on(bone="chest")
    zc = belt + (sh - belt) * 0.30
    hw, hd, bulge = at(zc)
    xf = cx(zc) + hd * (1 + bulge)
    sk.group = mat
    # the panel follows the belly round to the sides
    rings = []
    for z in (zc - m(0.085), zc + m(0.085)):
        hw_, hd_, b_ = at(z)
        r_ = []
        for k in range(9):
            a = math.radians(-80 + k * 20)
            r_.append(Vector((cx(z) + (hd_ * (1 + b_) + m(0.035)) * math.cos(a), (hw_ + m(0.03)) * math.sin(a), z)))
        rings.append(r_)
    sk.loft([[p + (p - Vector((cx(p.z), 0, p.z))).normalized() * m(0.025) for p in r] for r in rings] + rings[::-1],
            cap_start=False, cap_end=False, closed=False)
    sk.loft(rings, cap_start=False, cap_end=False, closed=False)
    # magazine pockets standing out of the panel, with their flaps
    for i in range(pouches):
        y = (i - (pouches - 1) / 2) * m(0.075)
        sk.group = mat
        sk.rbox(Vector((xf + m(0.055), y, zc + m(0.005))), (m(0.05), m(0.066), m(0.15)), r=0.3)
        sk.group = MAT_STRAP if straps != MAT_STRAP else mat
        sk.rbox(Vector((xf + m(0.058), y, zc + m(0.075))), (m(0.054), m(0.062), m(0.03)), r=0.3)
    # shoulder straps up the front, over the shoulders, crossing down the back
    sk.group = straps
    for s in (1, -1):
        y = s * m(0.10)
        top = sh + m(0.03)
        hw_, hd_, _ = at(sh - m(0.05))
        so.strap(sk, Vector((xf + m(0.02), y * 0.8, zc + m(0.08))), Vector((cx(sh) + hd_ * 0.6, y, sh)), m(0.045), m(0.012),
                 normal=Vector((1, 0, 0.3)))
        so.strap(sk, Vector((cx(sh) + hd_ * 0.6, y, sh)), Vector((cx(top), y, top + m(0.01))), m(0.045), m(0.012),
                 normal=Vector((0.3, 0, 1)))
        so.strap(sk, Vector((cx(top), y, top + m(0.01))), Vector((cx(zc) - hd - m(0.03), -y * 0.9, zc + m(0.05))), m(0.045),
                 m(0.012), normal=Vector((-1, 0, 0.3)))


def explosive_vest(sk, body, info, mat=MAT_TEAM, charges=MAT_TUBE, wires=MAT_BLACK):
    """A suicide vest: a cloth vest with pipe charges in rows round the belly and chest, wires, and the
    detonator on the chest. Chest bone."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    cx = info["cx"]
    belt, sh = info["belt_z"], info["sh_z"]
    sk.on(bone="chest")
    sk.group = mat
    z0, z1 = belt + m(0.02), sh - m(0.05)
    zs = [z0 + (z1 - z0) * t for t in (0, 0.33, 0.66, 1.0)]
    sk.loft([ring(z, m(0.016), 16) for z in zs], cap_start=True, cap_end=True)
    sk.group = charges
    for row, z in enumerate((z0 + m(0.07), z0 + m(0.20))):
        hw, hd, bulge = at(z)
        for k in range(12):
            a = math.radians(-150 + k * (300 / 11))
            r = Vector(((hd * (1 + (bulge if math.cos(a) > 0 else 0)) + m(0.045)) * math.cos(a), (hw + m(0.04)) * math.sin(a), 0))
            p = Vector((cx(z), 0, z)) + r
            sk.cyl(p - Vector((0, 0, m(0.06))), p + Vector((0, 0, m(0.06))), m(0.026), seg=8)
    sk.group = wires
    zt = z0 + m(0.13)
    hw, hd, bulge = at(zt)
    xf = cx(zt) + hd * (1 + bulge) + m(0.07)
    sk.rbox(Vector((xf + m(0.01), 0, zt + m(0.13))), (m(0.04), m(0.10), m(0.07)), r=0.3)     # detonator box
    for s in (1, -1):
        sk.cyl(Vector((xf, s * m(0.05), zt + m(0.10))), Vector((xf - m(0.01), s * m(0.16), zt)), m(0.006), seg=4)


def waistcoat(sk, body, info, mat=MAT_TEAM, open_front=True):
    """An open waistcoat / work vest over the shirt (worker, mob): the vest body without the front middle."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    cx = info["cx"]
    belt, sh = info["belt_z"], info["sh_z"]
    sk.on(bone="chest")
    sk.group = mat
    zs = [belt - m(0.02), belt + (sh - belt) * 0.5, sh - m(0.035)]
    rings = []
    for z in zs:
        hw, hd, bulge = at(z)
        r_ = []
        for k in range(15):
            a = math.radians(28 + k * (304 / 14)) if open_front else math.radians(k * 360 / 15)
            r_.append(Vector((cx(z) + (hd * (1 + (bulge if math.cos(a) > 0 else 0)) + m(0.016)) * math.cos(a),
                              (hw + m(0.016)) * math.sin(a), z)))
        rings.append(r_)
    sk.loft(rings, cap_start=False, cap_end=False, closed=not open_front)
    sk.loft([[p + (p - Vector((cx(p.z), 0, p.z))).normalized() * (-m(0.006)) for p in r] for r in rings][::-1],
            cap_start=False, cap_end=False, closed=not open_front)


def reflective_stripes(sk, body, info, mat=MAT_LIGHT):
    """Two reflective bands round a work vest (worker)."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    belt, sh = info["belt_z"], info["sh_z"]
    sk.on(bone="chest")
    sk.group = mat
    for t in (0.20, 0.45):
        z = belt + (sh - belt) * t
        sk.loft([ring(z - m(0.02), m(0.024), 16), ring(z + m(0.02), m(0.024), 16)], cap_start=False, cap_end=False)


def track_stripes(sk, body, rig, info, mat=MAT_LIGHT):
    """The two white stripes down the sleeves of a track jacket."""
    m = body.m
    j = rig.j
    sk.group = mat
    for s, sg in (("l", 1), ("r", -1)):
        sh, wr = j["shoulder_" + s], j["wrist_" + s]
        d = (wr - sh).normalized()
        sk.on(chain=("arm", s))
        for dz in (0.068, 0.058):
            a = sh + d * m(0.04) + Vector((0, 0, m(dz)))
            b = wr - d * m(0.08) + Vector((0, 0, m(dz - 0.016)))
            so.strap(sk, a, b, m(0.012), m(0.004), normal=Vector((0, 0, 1)))


def _strip(sk, rows, width_dir, chain, thick):
    """A two-sided strip of cloth through rows of points (each row: a list across), its vertices on the nearest
    segment of 'chain' (soldier 'segs': (bone key, a, b)), so each part rides its own bone."""
    sk.on(chain=("segs", tuple((k, tuple(a), tuple(b)) for k, a, b in chain)))
    sk.loft(rows, cap_start=False, cap_end=False, closed=False)
    sk.loft([[p + thick for p in r] for r in rows][::-1], cap_start=False, cap_end=False, closed=False)


def long_coat(sk, body, rig, info, mat=MAT_UNIFORM, length=0.55):
    """A long coat (duster): the tails behind ride EA's cloth bones where the skeleton has them (Jarmen Kell:
    BONE_CLOTH_06/05/04 above 01/02/03, left / middle / right, trailing back at the bind pose as EA's coat did), the
    side panels ride the thighs; open at the front."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    cx = info["cx"]
    z0 = info["belt_z"] - m(0.03)
    hw, hd, bulge = at(z0)
    xb = cx(z0) - hd - m(0.03)
    cols = [("BONE_CLOTH_06", "BONE_CLOTH_01"), ("BONE_CLOTH_05", "BONE_CLOTH_02"), ("BONE_CLOTH_04", "BONE_CLOTH_03")]
    idx = [(rig.find(a), rig.find(b)) for a, b in cols]
    sk.group = mat
    if all(a is not None and b is not None for a, b in idx):
        chain, rows = [], [[], [], [], []]
        for (ka, kb), (ia, ib) in zip(cols, idx):
            rig.b[ka.lower()], rig.b[kb.lower()] = ia, ib
            pa, pb = Vector(rig.bind[ia][0]), Vector(rig.bind[ib][0])
            end = pb + (pb - pa) * 0.25
            top = Vector((xb, pa.y * 0.95, z0))
            rows[0].append(top)
            rows[1].append(pa)
            rows[2].append(pa.lerp(pb, 0.55))
            rows[3].append(end)
            chain += [("body", top, top), (ka.lower(), pa, pa.lerp(pb, 0.35)), (kb.lower(), pa.lerp(pb, 0.4), end)]
        _strip(sk, rows, None, chain, Vector((m(0.012), 0, 0)))
    # side panels on the thighs, from the hip round to the back seam
    for s, sg in (("l", 1), ("r", -1)):
        sk.on(bone="thigh_" + s)
        top, bot = [], []
        for k in range(6):
            a = math.radians(55 + k * 22)
            p = Vector((cx(z0) + (hd * (1 + (bulge if math.cos(a) > 0 else 0)) + m(0.03)) * math.cos(a),
                        sg * (hw + m(0.03)) * math.sin(a), z0))
            top.append(p)
            bot.append(Vector((cx(z0) + (p.x - cx(z0)) * 1.15, p.y * 1.25, z0 - m(length))))
        rows = [top, bot] if sg > 0 else [bot, top]
        sk.loft(rows, cap_start=False, cap_end=False, closed=False)
        sk.loft(rows[::-1], cap_start=False, cap_end=False, closed=False)


def scarf_tail(sk, body, rig, info, mat=MAT_TEAM2, width=0.10):
    """The scarf's loose end streaming behind on EA's cloth bones (Jarmen Kell: BONE_CLOTH_07..09 from the back
    of the neck)."""
    m = body.m
    ids = [rig.find("BONE_CLOTH_%02d" % i) for i in (7, 8, 9)]
    if any(i is None for i in ids):
        return
    pts = [Vector(rig.bind[i][0]) for i in ids]
    for n, i in zip(("bone_cloth_07", "bone_cloth_08", "bone_cloth_09"), ids):
        rig.b[n] = i
    nz = info["sh_z"] + m(0.06)
    neck = Vector((info["cx"](nz) - m(0.08), pts[0].y * 0.3, nz))
    line = [neck, pts[0], pts[1], pts[2], pts[2] + (pts[2] - pts[1]) * 0.6]
    w = Vector((0, m(width) / 2, 0))
    rows = [[p - w, p + w] for p in line]
    chain = [("chest", neck, neck), ("bone_cloth_07", pts[0], pts[0].lerp(pts[1], 0.5)),
             ("bone_cloth_08", pts[0].lerp(pts[1], 0.55), pts[1].lerp(pts[2], 0.5)),
             ("bone_cloth_09", pts[1].lerp(pts[2], 0.55), line[-1])]
    sk.group = mat
    _strip(sk, rows, None, chain, Vector((0, 0, -m(0.01))))


# ------------------------------------------------------------------------------------------- weapons
def ak47(sk, rig, folding=False):
    """AK-47 / Type 56: wooden stock, pistol grip and handguard, the curved 30-round magazine, gas tube over the
    barrel, front sight post. Grip to muzzle ~0.62 m."""
    g = Gun(sk, rig, 0.62)
    W, B, M = MAT_FURN, MAT_BLACK, MAT_METAL
    _gbox(sk, -0.06, 0.20, 0.034, -0.030, 0.045, M)              # receiver
    _gbox(sk, -0.05, 0.19, 0.030, 0.045, 0.060, M, r=0.5)        # dust cover
    _gbox(sk, 0.20, 0.36, 0.044, -0.025, 0.030, W, r=0.5)        # lower handguard (wood)
    _gbox(sk, 0.21, 0.35, 0.030, 0.030, 0.058, W, r=0.6)         # upper handguard over the gas tube
    _gcyl(sk, 0.36, 0.48, 0.009, z=0.040, mat=M)                  # gas tube
    _gcyl(sk, 0.20, 0.60, 0.010, z=0.005, mat=M)                  # barrel
    _gcyl(sk, 0.58, 0.62, 0.013, z=0.005, mat=B)                  # muzzle brake
    _gbox(sk, 0.50, 0.52, 0.010, 0.005, 0.070, M, r=0.0)          # front sight post
    if folding:
        _gbox(sk, -0.38, -0.06, 0.012, -0.005, 0.015, M, r=0.0)   # underfolder arms
    else:
        sk.group = W
        sk.poly([Vector((-0.06, 0.019, 0.040)), Vector((-0.40, 0.022, -0.020)), Vector((-0.40, 0.022, -0.110)),
                 Vector((-0.06, 0.019, -0.030))])
        sk.poly([Vector((-0.06, -0.019, -0.030)), Vector((-0.40, -0.022, -0.110)), Vector((-0.40, -0.022, -0.020)),
                 Vector((-0.06, -0.019, 0.040))])
        _gbox(sk, -0.40, -0.06, 0.040, -0.085, 0.010, W, r=0.5)  # the stock's body
    _slant(sk, 0.0, -0.025, 0.026, 0.034, 0.10, 20, W)            # pistol grip
    # the curved magazine: three leaning pieces
    for i, (x, ang) in enumerate(((0.10, 10), (0.115, 22), (0.135, 34))):
        _slant(sk, x, -0.03 - i * 0.065, 0.026, 0.048, 0.07, ang, B if i else M)
    return g


def rpg7(sk, rig):
    """RPG-7: the launch tube (0.95 m) with the wooden heat guard, the flared rear venturi, pistol grip and trigger,
    the PGO-7 optic on the left. EA's gun bone sits where the tube rests on the shoulder, so the frame's origin is
    there (0.15 m from the rear) and the tube's front meets MUZZLE01, where EA's WARHEAD sub-object (the loaded
    rocket, hidden after the shot) sits. Origin to muzzle 0.80 m."""
    g = Gun(sk, rig, 0.80, cap=1.35)
    W, B, M = MAT_FURN, MAT_BLACK, MAT_TUBE
    _gcyl(sk, -0.12, 0.80, 0.022, mat=M, seg=10)                   # tube
    _gcyl(sk, 0.76, 0.80, 0.027, mat=M, seg=10)                    # muzzle ring
    _gcyl(sk, 0.12, 0.46, 0.033, mat=W, seg=10)                    # wooden heat guard
    sk.group = M
    sk.cyl(Vector((-0.12, 0, 0)), Vector((-0.24, 0, 0)), 0.024, 0.048, seg=10)   # venturi bell
    _slant(sk, 0.40, -0.02, 0.026, 0.032, 0.10, 12, B)             # pistol grip
    _slant(sk, 0.58, -0.02, 0.024, 0.028, 0.08, 6, B)              # front grip
    sk.group = B
    sk.rbox(Vector((0.44, 0.045, 0.030)), (0.12, 0.030, 0.050), r=0.3)    # PGO-7 sight
    sk.cyl(Vector((0.38, 0.045, 0.035)), Vector((0.34, 0.045, 0.035)), 0.013, seg=8)
    return g


def sa7(sk, rig):
    """9K32 Strela-2 (SA-7 'Grail'): the olive launch tube (1.2 m here, a little short of the real 1.44 m), the
    gripstock with the trigger under it, the thermal battery in front of the grip, the folding sight frames. As
    EA's, the frame's origin is where the tube rests on the shoulder and the front meets MUZZLE01: origin to
    muzzle 0.55 m."""
    g = Gun(sk, rig, 0.55, cap=1.35)
    T, B = MAT_TUBE, MAT_BLACK
    _gcyl(sk, -0.65, 0.55, 0.036, mat=T, seg=10)
    _gcyl(sk, 0.50, 0.55, 0.042, mat=B, seg=10)                   # front ring
    _gcyl(sk, -0.65, -0.58, 0.044, mat=B, seg=10)                 # rear ring
    sk.group = T
    sk.rbox(Vector((0.17, 0, -0.045)), (0.22, 0.045, 0.04), r=0.3)    # gripstock along the tube
    _slant(sk, 0.14, -0.06, 0.028, 0.034, 0.10, 14, B)             # pistol grip
    sk.group = B
    sk.cyl(Vector((0.30, 0, -0.06)), Vector((0.30, 0, -0.15)), 0.022, seg=8)   # thermal battery
    for x in (0.08, 0.36):
        sk.rbox(Vector((x, 0.0, 0.065)), (0.010, 0.05, 0.035), r=0.0)  # sight frames
    return g


def svd(sk, rig):
    """SVD Dragunov: long thin barrel with the slotted flash hider, wooden thumbhole stock and handguard, the
    10-round magazine, the PSO-1 scope on the left rail. Grip to muzzle ~0.88 m."""
    g = Gun(sk, rig, 0.88)
    W, B, M = MAT_FURN, MAT_BLACK, MAT_METAL
    _gbox(sk, -0.05, 0.20, 0.032, -0.030, 0.045, M)              # receiver
    _gbox(sk, 0.20, 0.44, 0.040, -0.025, 0.040, W, r=0.5)        # handguard
    _gcyl(sk, 0.20, 0.84, 0.009, z=0.008, mat=M)                  # barrel
    _gcyl(sk, 0.80, 0.88, 0.012, z=0.008, mat=B)                  # flash hider
    sk.group = W
    # the thumbhole stock: an open frame (top comb, butt, lower bar)
    _gbox(sk, -0.42, -0.06, 0.034, 0.010, 0.050, W, r=0.4)
    _gbox(sk, -0.44, -0.36, 0.036, -0.12, 0.050, W, r=0.4)
    _gbox(sk, -0.36, -0.10, 0.030, -0.11, -0.08, W, r=0.4)
    _slant(sk, -0.03, -0.025, 0.026, 0.032, 0.09, 20, W)          # grip
    _slant(sk, 0.09, -0.03, 0.024, 0.040, 0.10, 10, B)            # magazine
    _gcyl(sk, -0.02, 0.20, 0.016, z=0.09, mat=B, seg=10)          # PSO-1
    _gcyl(sk, 0.15, 0.22, 0.022, z=0.09, mat=B, seg=10)
    _gbox(sk, 0.05, 0.10, 0.030, 0.06, 0.12, B, r=0.3)            # turrets
    sk.group = MAT_OPTIC
    sk.cyl(Vector((0.22, 0, 0.09)), Vector((0.222, 0, 0.09)), 0.020, seg=8)
    return g


def satchel(sk, body, info, mat=MAT_GEAR, side=1, size=1.0):
    """A canvas satchel on the hip with its strap across the chest (chest / pelvis bones)."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    cx = info["cx"]
    z = info["belt_z"] - m(0.06)
    hw, hd, _ = at(z)
    sk.on(bone="pelvis")
    sk.group = mat
    sk.rbox(Vector((cx(z) - m(0.02), side * (hw + m(0.05)), z)), (m(0.20 * size), m(0.07 * size), m(0.18 * size)), r=0.3)
    sk.on(bone="chest")
    sh = info["sh_z"]
    hw2, hd2, b2 = at(sh - m(0.06))
    sk.group = MAT_STRAP
    so.strap(sk, Vector((cx(sh) + hd2 * (1 + b2) + m(0.012), -side * m(0.10), sh - m(0.01))),
             Vector((cx(z) + hd + m(0.03), side * (hw - m(0.02)), z + m(0.08))), m(0.04), m(0.01), normal=Vector((1, 0, 0)))


def rocket_bag(sk, body, info, mat=MAT_GEAR, n=2):
    """A back carrier with spare RPG rounds (warheads up)."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    z = info["chest_z"] - m(0.06)
    hw, hd, _ = at(z)
    x = info["cx"](z) - hd - m(0.07)
    sk.on(bone="chest")
    sk.group = mat
    sk.rbox(Vector((x, 0, z - m(0.04))), (m(0.12), m(0.30), m(0.30)), r=0.3)
    sk.group = MAT_WARHEAD
    for i in range(n):
        y = (i - (n - 1) / 2) * m(0.11)
        sk.cyl(Vector((x - m(0.01), y, z + m(0.10))), Vector((x - m(0.01), y, z + m(0.26))), m(0.045), m(0.02), seg=8)


def headband(sk, info, mat=MAT_TEAM):
    """A cloth band round the brow with its two tails at the back (the 'martyr's' headband)."""
    H = info["H"]
    c = info["head_c"] + Vector((-0.004 * H, 0, 0.045 * H))
    sk.on(bone="head")
    sk.group = mat
    sk.ellipsoid(c, 0.122 * H, 0.106 * H, 0.030 * H, seg=14, rings=2)
    for s in (1, -1):
        p = c + Vector((-0.115 * H, s * 0.02 * H, 0))
        so.strap(sk, p, p + Vector((-0.05 * H, s * 0.03 * H, -0.16 * H)), 0.030 * H, 0.008 * H, normal=Vector((-1, 0, 0)))


def bandolier(sk, body, info, mat=MAT_TEAM, side=1):
    """An ammunition bandolier over one shoulder and across the chest to the opposite hip, with its pockets."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    cx = info["cx"]
    sh, belt = info["sh_z"], info["belt_z"]
    sk.on(bone="chest")
    sk.group = mat
    zs = [sh + m(0.02), sh - m(0.10), belt + (sh - belt) * 0.45, belt + m(0.02)]
    ys = [side * m(0.12), side * m(0.06), -side * m(0.06), -side * m(0.15)]
    for face in (1, -1):
        pts = []
        for z, y in zip(zs, ys):
            hw, hd, b = at(min(z, sh - m(0.03)))
            pts.append(Vector((cx(z) + face * (hd * (1 + (b if face > 0 else 0)) + m(0.02)), y * face, z)))
        for a, b_ in zip(pts, pts[1:]):
            so.strap(sk, a, b_, m(0.06), m(0.014), normal=Vector((face, 0, 0)))
        if face > 0:
            for a, b_ in zip(pts[1:], pts[2:]):
                for t in (0.3, 0.7):
                    p = a.lerp(b_, t) + Vector((m(0.018), 0, 0))
                    sk.rbox(p, (m(0.03), m(0.05), m(0.06)), r=0.3)
