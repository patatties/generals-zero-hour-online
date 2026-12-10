"""Kit for the realism soldiers (soldier.py): helmets, vests, pouches, packs, weapons, the flag of the flag-raising
models. Built with a soldier.Skin in model space (game units) at the bind pose; each piece says which bone it rides.

Weapons are built in their own frame in metres (x to the muzzle, y left, z up, origin at the trigger guard /
pistol grip, where the hand holds it) and placed on the gun bone through Rig.gun_frame(). Their scale is the
gun bone's muzzle distance over the real grip-to-muzzle length, capped at 1.3 times the soldier's scale (the
originals' weapons are about 1.5 times too big; a little oversize keeps the Generals look and the silhouette
readable). A weapon that is then too short for MUZZLE01 gets its muzzle flash at its own muzzle.
"""
import math
from mathutils import Matrix, Vector

import soldier as so
from soldier import (MAT_SKIN, MAT_UNIFORM, MAT_TEAM, MAT_GEAR, MAT_BLACK, MAT_METAL, MAT_BOOT, MAT_HELMET,  # noqa: F401
                     MAT_GLOVE, MAT_GLASS, MAT_HAIR, MAT_STRAP, MAT_TEAM2, MAT_SOLE, MAT_PAD, MAT_FURN, MAT_OPTIC,
                     MAT_EYES, MAT_FLAG, MAT_POLE, MAT_CLOTH, MAT_LIGHT, MAT_WARHEAD, MAT_TUBE)


# ------------------------------------------------------------------------------------------- head
def helmet(sk, info, style="ach", mat=MAT_HELMET, band=None, nvg=True):
    """ach: the US Army's ECH/ACH (high cut over the ears, NVG shroud, side rails); qgf: the PLA's QGF-03 (fuller
    cut over the ears and the neck, a rim). band: material of a cover band round it (team colour)."""
    H = info["H"]
    c = info["head_c"] + Vector((-0.004 * H, 0, 0.030 * H))
    sk.on(bone="head")
    sk.group = mat
    if style == "ach":
        sk.ellipsoid(c, 0.134 * H, 0.118 * H, 0.130 * H, seg=14, rings=6, z0=-0.20, z1=1.0, squash_top=0.92)
        # the brim at the back comes lower (neck), the front stays over the brow: a lowered rear shell piece
        sk.ellipsoid(c + Vector((-0.04 * H, 0, -0.03 * H)), 0.10 * H, 0.112 * H, 0.10 * H, seg=10, rings=3, z0=-0.55, z1=-0.1)
        if nvg:
            sk.group = MAT_BLACK
            sk.rbox(c + Vector((0.128 * H, 0, 0.055 * H)), (0.018 * H, 0.050 * H, 0.040 * H), r=0.3)
            for s in (1, -1):
                sk.rbox(c + Vector((0.0, s * 0.118 * H, 0.01 * H)), (0.11 * H, 0.012 * H, 0.020 * H), r=0.0)
            # counterweight / battery pack at the back
            sk.group = MAT_GEAR
            sk.rbox(c + Vector((-0.132 * H, 0, 0.03 * H)), (0.025 * H, 0.070 * H, 0.045 * H), r=0.3)
    else:
        sk.ellipsoid(c + Vector((0, 0, 0.004 * H)), 0.136 * H, 0.124 * H, 0.132 * H, seg=14, rings=6, z0=-0.42, z1=1.0,
                     squash_top=0.95)
        sk.ellipsoid(c + Vector((0, 0, 0.004 * H)), 0.142 * H, 0.130 * H, 0.05 * H, seg=14, rings=1, z0=-1.0, z1=-0.7)
        if nvg:
            sk.group = MAT_BLACK
            sk.rbox(c + Vector((0.132 * H, 0, 0.05 * H)), (0.016 * H, 0.046 * H, 0.034 * H), r=0.3)
    if band is not None:
        sk.group = band
        # a cover band standing proud of the shell all round (it must read as team colour from above)
        rx, ry = (0.141, 0.130) if style == "qgf" else (0.139, 0.123)
        bands = []
        for dz, k in ((-0.012, 1.0), (0.050, 0.985)):
            bands.append([c + Vector((rx * H * k * math.cos(2 * math.pi * i / 16), ry * H * k * math.sin(2 * math.pi * i / 16),
                                      dz * H)) for i in range(16)])
        sk.loft(bands, cap_start=False, cap_end=False)
    # chin strap
    sk.group = MAT_STRAP
    for s in (1, -1):
        so.strap(sk, c + Vector((0.01 * H, s * 0.095 * H, -0.08 * H)), info["head_c"] + Vector((0.07 * H, s * 0.05 * H, -0.12 * H)),
                 0.012 * H, 0.006 * H, normal=Vector((0, s, 0)))


def eyepro(sk, info, mat=MAT_GLASS):
    """Ballistic glasses (dark lenses) across the eyes."""
    H = info["H"]
    c = info["head_c"] + Vector((0.100 * H, 0, 0.022 * H))
    sk.on(bone="head")
    sk.group = mat
    sk.rbox(c, (0.020 * H, 0.150 * H, 0.032 * H), r=0.5)


def headset(sk, info):
    """Comms headset ear cups (the US Army's IHPS / Comtac style)."""
    H = info["H"]
    sk.on(bone="head")
    sk.group = MAT_BLACK
    for s in (1, -1):
        sk.cyl(info["head_c"] + Vector((-0.005 * H, s * 0.085 * H, -0.005 * H)), info["head_c"] + Vector((-0.005 * H, s * 0.112 * H, -0.005 * H)),
               0.040 * H, seg=10)


# ------------------------------------------------------------------------------------------- torso kit
def plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_GEAR, front_mags=3, radio=True, kind="plates"):
    """A plate carrier (US: front and back plates, cummerbund, shoulder straps, magazine pouches) or, kind='vest',
    a load-bearing vest (PLA Type 06/15 style: a fuller vest, pouches all round). All on the chest bone."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    belt = info["belt_z"]
    sh_z = info["sh_z"]
    cx = info["cx"]
    sk.on(bone="chest")
    sk.group = mat
    z0, z1 = belt + m(0.035), sh_z - m(0.035)
    # cummerbund / vest body: a band round the torso grown out
    zs = [z0 + (z1 - z0) * t for t in (0.0, 0.25, 0.5, 0.75, 1.0)] if kind == "vest" else [z0, z0 + m(0.07), z0 + m(0.15)]
    sk.loft([ring(z, m(0.022) if kind == "vest" else m(0.016), 16) for z in zs], cap_start=True, cap_end=True)
    # plates: front and back
    for side in (1, -1):
        zc = (z0 + z1) / 2 + m(0.02)
        hw, hd, bulge = at(zc)
        x = cx(zc) + side * (hd * (1 + (bulge if side > 0 else 0)) + m(0.022))
        h = (z1 - z0) - m(0.01)
        sk.rbox(Vector((x, 0, zc)), (m(0.050), m(0.290), h), r=0.35)
    # shoulder straps
    for s in (1, -1):
        y = s * m(0.095)
        top = sh_z + m(0.035)
        hw, hd, _ = at(z1)
        so.strap(sk, Vector((cx(z1) + hd + m(0.03), y, z1)), Vector((cx(top), y, top + m(0.012))), m(0.07), m(0.022),
                 normal=Vector((0.3, 0, 1)))
        so.strap(sk, Vector((cx(top), y, top + m(0.012))), Vector((cx(z1) - hd - m(0.03), y, z1)), m(0.07), m(0.022),
                 normal=Vector((-0.3, 0, 1)))
    # magazine pouches on the front plate's lower half
    sk.group = pouches
    zc = z0 + m(0.09)
    hw, hd, bulge = at(zc)
    xf = cx(zc) + hd * (1 + bulge) + m(0.022 + 0.025 + 0.028)
    n = front_mags
    for i in range(n):
        y = (i - (n - 1) / 2) * m(0.088)
        sk.rbox(Vector((xf, y, zc)), (m(0.055), m(0.078), m(0.15)), r=0.3)
        sk.group = MAT_STRAP
        sk.rbox(Vector((xf + m(0.004), y, zc + m(0.07))), (m(0.058), m(0.070), m(0.03)), r=0.3)    # flap
        sk.group = pouches
    # admin pouch above
    sk.rbox(Vector((xf - m(0.012), 0, zc + m(0.14))), (m(0.035), m(0.20), m(0.10)), r=0.3)
    if radio:
        # radio pouch with antenna on the left rear
        zr = z1 - m(0.08)
        hw, hd, _ = at(zr)
        sk.rbox(Vector((cx(zr) - hd - m(0.07), m(0.07), zr)), (m(0.06), m(0.08), m(0.17)), r=0.3)
        sk.group = MAT_BLACK
        sk.cyl(Vector((cx(zr) - hd - m(0.075), m(0.09), zr + m(0.08))), Vector((cx(zr) - hd - m(0.09), m(0.10), zr + m(0.42))),
               m(0.007), seg=4)
    if kind == "vest":
        # side pouches and a pouch row on the back
        sk.group = pouches
        for s in (1, -1):
            z = z0 + m(0.10)
            hw, hd, _ = at(z)
            sk.rbox(Vector((cx(z), s * (hw + m(0.04)), z)), (m(0.12), m(0.05), m(0.12)), r=0.3)


def belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, holster=False, ifak=True):
    """Battle belt with a few pouches (pelvis bone)."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    z = info["belt_z"]
    sk.on(bone="pelvis")
    sk.group = mat
    sk.loft([ring(z - m(0.025), m(0.018), 16), ring(z + m(0.025), m(0.018), 16)], cap_start=True, cap_end=True)
    hw, hd, _ = at(z)
    cx = info["cx"](z)
    sk.group = pouches
    for s in (1, -1):
        sk.rbox(Vector((cx - m(0.04), s * (hw + m(0.03)), z - m(0.03))), (m(0.10), m(0.05), m(0.10)), r=0.3)
    if ifak:
        sk.rbox(Vector((cx - hd - m(0.045), 0, z - m(0.02))), (m(0.06), m(0.16), m(0.10)), r=0.3)


def assault_pack(sk, body, info, mat=MAT_GEAR, size=1.0, bedroll=False):
    """A small assault pack / hydration carrier on the back (chest bone)."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    z = info["chest_z"] - m(0.04)
    hw, hd, _ = at(z)
    x = info["cx"](z) - hd - m(0.03 + 0.06 * size)
    sk.on(bone="chest")
    sk.group = mat
    sk.rbox(Vector((x, 0, z)), (m(0.12 * size), m(0.26 * size), m(0.34 * size)), r=0.35)
    sk.rbox(Vector((x - m(0.07 * size), 0, z - m(0.06 * size))), (m(0.04 * size), m(0.20 * size), m(0.16 * size)), r=0.4)
    if bedroll:
        sk.group = MAT_CLOTH
        sk.cyl(Vector((x, m(0.15 * size), z + m(0.20 * size))), Vector((x, -m(0.15 * size), z + m(0.20 * size))), m(0.055 * size), seg=10)


def knee_pads(sk, body, rig, mat=MAT_PAD):
    m = body.m
    for s in "lr":
        kn = rig.j["knee_" + s]
        sk.on(chain=("leg", s)) if rig.has["calf_l"] else sk.on(bone="thigh_" + s)   # no calf bone: rides the thigh
        sk.group = mat
        sk.rbox(kn + Vector((m(0.075), 0, -m(0.01))), (m(0.035), m(0.10), m(0.13)), r=0.45)


def elbow_pads(sk, body, rig, mat=MAT_PAD):
    m = body.m
    for s in "lr":
        el = rig.j["elbow_" + s]
        sk.on(chain=("arm", s))
        sk.group = mat
        sk.rbox(el + Vector((-m(0.055), 0, 0)), (m(0.03), m(0.09), m(0.08)), r=0.45)


def shoulder_patch(sk, body, rig, side="l", mat=MAT_TEAM2):
    """A team-coloured armband / shoulder patch on the upper arm."""
    m = body.m
    sh, el = rig.j["shoulder_" + side], rig.j["elbow_" + side]
    d = (el - sh).normalized()
    p = sh.lerp(el, 0.35)
    sk.on(chain=("arm", side))
    sk.group = mat
    sk.sweep([p - d * m(0.05), p + d * m(0.05)], [(m(0.066), m(0.069)), (m(0.063), m(0.066))], seg=9, caps=(True, True))


def thigh_pocket(sk, body, rig, mat=MAT_UNIFORM):
    m = body.m
    for s, sg in (("l", 1), ("r", -1)):
        hp, kn = rig.j["hip_" + s], rig.j["knee_" + s]
        p = hp.lerp(kn, 0.55)
        sk.on(chain=("leg", s))
        sk.group = mat
        sk.rbox(p + Vector((0, sg * m(0.08), 0)), (m(0.13), m(0.03), m(0.16)), r=0.3)


# ------------------------------------------------------------------------------------------- weapons
class Gun:
    """A weapon built in its own frame (metres); place() makes the matrix to the gun bone."""

    def __init__(self, sk, rig, grip_to_muzzle, cap=1.3):
        self.sk, self.rig = sk, rig
        md = rig.muzzle_dist()
        self.k = min(md / grip_to_muzzle, rig.S * cap)
        self.short = md - grip_to_muzzle * self.k     # game units the muzzle falls short of MUZZLE01
        self.len = grip_to_muzzle
        self.M = rig.gun_frame() @ Matrix.Scale(self.k, 4)
        sk.on(bone="gun", xf=self.M)

    def muzzle(self):
        """Our muzzle in model space (for the flash)."""
        return self.M @ Vector((self.len, 0, 0))


def _gbox(sk, x0, x1, y, z0, z1, mat, r=0.25):
    sk.group = mat
    sk.rbox(Vector(((x0 + x1) / 2, 0, (z0 + z1) / 2)), (x1 - x0, y, z1 - z0), r=r)


def _gcyl(sk, x0, x1, r, z=0.0, mat=MAT_METAL, seg=8, r1=None):
    sk.group = mat
    sk.cyl(Vector((x0, 0, z)), Vector((x1, 0, z)), r, r1, seg=seg)


def _slant(sk, x, z, w, d, h, ang, mat):
    """A grip / magazine: a box hanging down from (x, z), leaning back by ang degrees."""
    sk.group = mat
    a = math.radians(ang)
    R = Matrix.Rotation(-a, 3, "Y")
    c = Vector((x, 0, z)) + R @ Vector((0, 0, -h / 2))
    sk.rbox(c, (d, w, h), r=0.35, rot=R)


def rifle_xm7(sk, rig):
    """XM7 (SIG MCX Spear, the US Army's Next Generation Squad Weapon): coyote, 13" barrel with the suppressor,
    XM157 fire control optic, vertical grip, folding stock. Grip to muzzle (suppressor end) about 0.72 m."""
    g = Gun(sk, rig, 0.72)
    F, B, M = MAT_FURN, MAT_BLACK, MAT_METAL
    _gbox(sk, -0.07, 0.17, 0.040, -0.02, 0.055, F)              # upper + lower receiver
    _gbox(sk, 0.15, 0.44, 0.046, -0.015, 0.050, F, r=0.45)      # handguard (M-LOK)
    _gbox(sk, -0.07, 0.44, 0.022, 0.050, 0.066, B, r=0.0)       # top rail
    _gcyl(sk, 0.44, 0.50, 0.010, z=0.02, mat=M)                  # barrel stub
    _gcyl(sk, 0.50, 0.72, 0.022, z=0.02, mat=B, seg=10)          # suppressor
    _gbox(sk, -0.30, -0.07, 0.030, -0.035, 0.045, F)            # stock
    _gbox(sk, -0.32, -0.28, 0.034, -0.06, 0.05, B)              # butt pad
    _slant(sk, -0.005, -0.015, 0.028, 0.034, 0.10, 18, B)       # pistol grip
    _slant(sk, 0.085, -0.015, 0.024, 0.060, 0.13, 8, F)         # magazine (20 rd 6.8 mm)
    _slant(sk, 0.30, -0.015, 0.024, 0.026, 0.075, -5, B)        # vertical grip
    _gbox(sk, 0.0, 0.11, 0.040, 0.066, 0.115, B, r=0.4)         # XM157
    sk.group = MAT_OPTIC
    sk.cyl(Vector((0.11, 0, 0.09)), Vector((0.115, 0, 0.09)), 0.018, seg=8)
    _gbox(sk, 0.33, 0.40, 0.020, 0.050, 0.070, B)               # PEQ / light
    return g


def rifle_qbz191(sk, rig, bayonet=True):
    """QBZ-191: conventional layout 5.8 mm rifle with a top rail and a red-dot/prism sight; the Red Guard keeps its
    bayonet. Grip to muzzle about 0.58 m (flash hider)."""
    g = Gun(sk, rig, 0.60)
    F, B, M = MAT_FURN, MAT_BLACK, MAT_METAL
    _gbox(sk, -0.06, 0.18, 0.042, -0.025, 0.060, F)             # receiver
    _gbox(sk, 0.16, 0.42, 0.050, -0.020, 0.055, F, r=0.5)       # handguard
    _gbox(sk, -0.06, 0.42, 0.022, 0.058, 0.072, B, r=0.0)       # rail
    _gcyl(sk, 0.42, 0.55, 0.009, z=0.018, mat=M)                 # barrel
    _gcyl(sk, 0.55, 0.60, 0.014, z=0.018, mat=B)                 # flash hider
    _gbox(sk, -0.30, -0.06, 0.032, -0.045, 0.045, F)            # telescopic stock
    _gbox(sk, -0.32, -0.29, 0.036, -0.075, 0.050, B)
    _slant(sk, 0.0, -0.02, 0.028, 0.034, 0.10, 18, B)           # grip
    _slant(sk, 0.09, -0.02, 0.026, 0.060, 0.15, 14, B)          # curved magazine (as a leaning box)
    _gbox(sk, 0.0, 0.10, 0.036, 0.072, 0.115, B, r=0.4)         # optic
    sk.group = MAT_OPTIC
    sk.cyl(Vector((0.10, 0, 0.094)), Vector((0.104, 0, 0.094)), 0.015, seg=8)
    if bayonet:
        sk.group = M
        sk.poly([Vector((0.52, -0.003, -0.012)), Vector((0.78, 0.0, -0.018)), Vector((0.52, 0.003, -0.030))])
        sk.poly([Vector((0.52, 0.003, -0.012)), Vector((0.52, -0.003, -0.030)), Vector((0.78, 0.0, -0.018))])
        _gbox(sk, 0.48, 0.53, 0.016, -0.032, -0.006, B)
    return g


def muzzle_flash(rig, gun, size=1.0):
    """The muzzle flash: crossed additive quads at our muzzle, on MUZZLEFX01 (or MUZZLE01), hidden by the game
    until the weapon fires (EA's texture by name)."""
    bone = "MUZZLEFX01" if rig.find("MUZZLEFX01") is not None else "MUZZLE01"
    p = gun.muzzle()
    fwd = (gun.M.to_3x3() @ Vector((1, 0, 0))).normalized()
    up = (gun.M.to_3x3() @ Vector((0, 0, 1))).normalized()
    left = up.cross(fwd)
    L, W = 0.45 * rig.S * size, 0.16 * rig.S * size
    verts, uvs, tris, nrm = [], [], [], []
    for a in (up, left):
        b = len(verts)
        for (t, s), uv in zip(((0, -1), (1, -1), (1, 1), (0, 1)), ((0, 1), (1, 1), (1, 0), (0, 0))):
            q = p + fwd * (t * L) + a * (s * W)
            verts.append(tuple(q))
            uvs.append(uv)
            nrm.append(tuple(a.cross(fwd)))
        tris += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    return dict(name="MUZZLEFX01", bone=bone, kind="fx", texture="MuzzFlsh_side.tga", verts=verts, normals=nrm,
                uvs=uvs, tris=tris)


# ------------------------------------------------------------------------------------------- the flag (building capture)
def flag_parts(rig, flag_texture, pole_texture):
    """The flag-raising models (_F_SKN): a weighted base, a three-piece telescopic pole and a three-piece flag on
    EA's flag bones (BOX01, BIGPOLE02/03/01, FLAG01AN/BN/CN), which the capture animations move. Our own shapes,
    at the originals' places and sizes; the textures are EA's flag (by name)."""
    P = lambda n: Vector(rig.bind[rig.find(n)][0])
    parts = []

    def cyl(name, z0, z1, r, seg=8, tex=pole_texture):
        base = P(name)
        verts, nrm, uvs, tris = [], [], [], []
        for k, z in enumerate((z0, z1)):
            for i in range(seg + 1):
                a = 2 * math.pi * i / seg
                verts.append((base.x + r * math.cos(a), base.y + r * math.sin(a), z))
                nrm.append((math.cos(a), math.sin(a), 0.0))
                uvs.append((i / seg, k * 1.0))
        n = seg + 1
        for i in range(seg):
            tris += [(i, i + 1, n + i + 1), (i, n + i + 1, n + i)]
        parts.append(dict(name=name, bone=name, kind="body", texture=tex, verts=verts, normals=nrm, uvs=uvs, tris=tris))

    cyl("BIGPOLE02", 1.47, 9.46, 0.34)
    cyl("BIGPOLE03", 9.01, 14.80, 0.27)
    cyl("BIGPOLE01", 14.71, 25.74, 0.19)
    # base: a sandbag-weighted tripod foot (a low box)
    b = P("BOX01")
    hx, hy, z0, z1 = 1.6, 1.5, 0.29, 1.30
    corners = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    verts, nrm, uvs, tris = [], [], [], []
    for i in range(4):
        (x0, y0), (x1, y1) = corners[i], corners[(i + 1) % 4]
        n = Vector((y1 - y0, -(x1 - x0), 0)).normalized()
        k = len(verts)
        for (x, y, z), uv in zip(((x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)), ((0, 1), (1, 1), (1, 0), (0, 0))):
            verts.append((b.x + x, b.y + y, z))
            nrm.append(tuple(n))
            uvs.append(uv)
        tris += [(k, k + 2, k + 1), (k, k + 3, k + 2)]
    k = len(verts)
    for (x, y), uv in zip(corners, ((0, 0), (1, 0), (1, 1), (0, 1))):
        verts.append((b.x + x * 0.8, b.y + y * 0.8, z1 + 0.2))
        nrm.append((0, 0, 1))
        uvs.append(uv)
    tris += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    parts.append(dict(name="BOX01", bone="BOX01", kind="body", texture="ATCemWall01.tga", verts=verts, normals=nrm, uvs=uvs, tris=tris))
    # the flag: three strips from bone to bone (top edge), 4.7 units deep, two-sided
    names = ["FLAG01AN", "FLAG01BN", "FLAG01CN"]
    pts = [P(n) for n in names]
    pts.append(pts[-1] + (pts[-1] - pts[-2]) * 0.8)
    pts[0] = pts[0] + Vector((0.0, 0, 0))
    depth = 4.7
    for i, n in enumerate(names):
        a, c = pts[i], pts[i + 1]
        u0, u1 = i / 3, (i + 1) / 3
        verts = [tuple(a), tuple(c), tuple(c - Vector((0, 0, depth))), tuple(a - Vector((0, 0, depth)))]
        uv = [(u0, 0), (u1, 0), (u1, 1), (u0, 1)]
        side = (c - a).cross(Vector((0, 0, 1))).normalized()
        vv = verts + verts
        nn = [tuple(side)] * 4 + [tuple(-side)] * 4
        tris = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6)]
        parts.append(dict(name=n, bone=n, kind="body", texture=flag_texture, verts=vv, normals=nn, uvs=uv + uv, tris=tris))
    return parts


# ------------------------------------------------------------------------------------------- headgear, hair
def cap(sk, info, mat=MAT_UNIFORM, band=None, style="patrol"):
    """patrol: a soft patrol cap with a short peak (PLA / US); ball: a ball cap (special forces); boonie: a
    boonie hat with a brim all round (snipers). band: team-coloured band round the crown."""
    H = info["H"]
    c = info["head_c"] + Vector((-0.004 * H, 0, 0.045 * H))
    sk.on(bone="head")
    sk.group = mat
    if style == "boonie":
        sk.ellipsoid(c, 0.124 * H, 0.114 * H, 0.105 * H, seg=12, rings=4, z0=-0.15, z1=1.0, squash_top=0.75)
        brim = [[c + Vector((r * math.cos(2 * math.pi * i / 14), r * 0.94 * math.sin(2 * math.pi * i / 14), dz * H))
                 for i in range(14)] for r, dz in ((0.118 * H, -0.010), (0.205 * H, -0.045))]
        sk.loft(brim, cap_start=False, cap_end=False)
        sk.loft(list(reversed([[p + Vector((0, 0, -0.012 * H)) for p in r] for r in brim])), cap_start=False, cap_end=False)
    else:
        sk.ellipsoid(c, 0.122 * H, 0.112 * H, 0.10 * H, seg=12, rings=4, z0=-0.15, z1=1.0,
                     squash_top=0.85 if style == "patrol" else 0.95)
        # the peak
        f = c + Vector((0.105 * H, 0, -0.012 * H))
        w = 0.085 * H
        L = 0.085 * H if style == "ball" else 0.060 * H
        sk.poly([f + Vector((0, -w, 0)), f + Vector((0, w, 0)), f + Vector((L, w * 0.7, -0.03 * H)), f + Vector((L, -w * 0.7, -0.03 * H))])
        sk.poly([f + Vector((L, -w * 0.7, -0.036 * H)), f + Vector((L, w * 0.7, -0.036 * H)), f + Vector((0, w, -0.006 * H)), f + Vector((0, -w, -0.006 * H))])
    if band is not None:
        sk.group = band
        rx, ry = 0.126 * H, 0.116 * H
        bands = [[c + Vector((rx * k * math.cos(2 * math.pi * i / 14), ry * k * math.sin(2 * math.pi * i / 14), dz * H))
                  for i in range(14)] for dz, k in ((-0.012, 1.0), (0.030, 0.97))]
        sk.loft(bands, cap_start=False, cap_end=False)


def flight_helmet(sk, info, mat=MAT_HELMET, visor=MAT_TEAM2):
    """HGU-55/P style flight helmet: a smooth shell over the ears, a visor housing (team colour) and the oxygen
    mask bayonet fittings."""
    H = info["H"]
    c = info["head_c"] + Vector((-0.006 * H, 0, 0.022 * H))
    sk.on(bone="head")
    sk.group = mat
    sk.ellipsoid(c, 0.138 * H, 0.126 * H, 0.136 * H, seg=14, rings=6, z0=-0.55, z1=1.0, squash_top=0.95)
    sk.group = visor
    hous = [[c + Vector((0.140 * H * math.cos(a), 0.128 * H * math.sin(a), dz * H)) for a in
             [math.radians(v) for v in range(-80, 81, 20)]] for dz in (0.03, 0.11)]
    sk.loft([[p + (p - c).normalized() * 0.012 * H for p in r] for r in hous], cap_start=True, cap_end=True, closed=False)
    sk.group = MAT_BLACK
    for s in (1, -1):
        sk.rbox(c + Vector((0.07 * H, s * 0.118 * H, -0.06 * H)), (0.03 * H, 0.014 * H, 0.024 * H), r=0.3)


def hair(sk, info, style="ponytail", mat=MAT_HAIR):
    """Hair under / without headgear: ponytail (tied back, Black Lotus), short (a crew cut cap of hair), beard."""
    H = info["H"]
    hc = info["head_c"]
    sk.on(bone="head")
    sk.group = mat
    if style in ("ponytail", "short", "bun"):
        sk.ellipsoid(hc + Vector((-0.012 * H, 0, 0.028 * H)), 0.108 * H, 0.088 * H, 0.112 * H, seg=12, rings=5,
                     z0=-0.1, z1=1.0, front=-0.25)
        sk.ellipsoid(hc + Vector((-0.040 * H, 0, -0.010 * H)), 0.080 * H, 0.084 * H, 0.090 * H, seg=10, rings=4,
                     z0=-0.9, z1=0.3)
    if style == "ponytail":
        root = hc + Vector((-0.100 * H, 0, 0.040 * H))
        sk.sweep([root, root + Vector((-0.06 * H, 0, -0.06 * H)), root + Vector((-0.08 * H, 0, -0.20 * H)),
                  root + Vector((-0.07 * H, 0, -0.30 * H))], [0.030 * H, 0.036 * H, 0.028 * H, 0.010 * H], seg=6,
                 up=Vector((0, 1, 0)), caps=(True, True))
    if style == "bun":
        sk.ellipsoid(hc + Vector((-0.115 * H, 0, 0.035 * H)), 0.040 * H, 0.045 * H, 0.040 * H, seg=8, rings=4)
    if style == "beard":
        sk.ellipsoid(hc + Vector((0.040 * H, 0, -0.080 * H)), 0.070 * H, 0.076 * H, 0.058 * H, seg=10, rings=4,
                     z0=-1.0, z1=0.5, front=0.1)


def ghillie_veil(sk, body, info, mat=MAT_CLOTH):
    """A sniper's ghillie veil: burlap strips over the shoulders and the upper back (chest bone)."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    sh = info["sh_z"]
    sk.on(bone="chest")
    sk.group = mat
    for k in range(9):
        a = math.radians(-70 + k * 17.5)
        for row, (dz, L) in enumerate(((0.03, 0.20), (-0.06, 0.18))):
            z = sh + m(dz)
            hw, hd, _ = at(min(z, sh - m(0.02)))
            x0 = info["cx"](z) - (hd + m(0.03)) * math.cos(a)
            y0 = (hw + m(0.02)) * math.sin(a) * 0.95
            o = Vector((-math.cos(a), math.sin(a), 0)) * m(0.04)
            t = Vector((-math.sin(a), -math.cos(a), 0)) * m(0.045)
            p = Vector((x0, y0, z)) + o * row
            sk.poly([p - t, p + t, p + t * 0.6 + o + Vector((0, 0, -m(L))), p - t * 0.6 + o + Vector((0, 0, -m(L)))])


def ammo_backpack(sk, body, info, mat=MAT_GEAR, size=1.0):
    """The microgun's ammunition backpack (a box magazine pack, chest bone)."""
    m = body.m
    ring, at = so.torso_ring_fn(info)
    z = info["chest_z"] - m(0.06)
    hw, hd, _ = at(z)
    x = info["cx"](z) - hd - m(0.10 * size)
    sk.on(bone="chest")
    sk.group = mat
    sk.rbox(Vector((x, 0, z)), (m(0.18 * size), m(0.34 * size), m(0.42 * size)), r=0.2)
    sk.group = MAT_BLACK
    sk.rbox(Vector((x + m(0.02), m(0.20 * size), z + m(0.08))), (m(0.06), m(0.06), m(0.10)), r=0.3)   # chute outlet


# ------------------------------------------------------------------------------------------- weapons
def launcher_javelin(sk, rig):
    """FGM-148 Javelin: the launch tube (1.2 m, wider end caps) with the Command Launch Unit on its left side.
    The gunner's shoulder sits about a third along; grip to the tube's front ~0.78 m."""
    g = Gun(sk, rig, 0.78, cap=1.25)
    T, B, F = MAT_TUBE, MAT_BLACK, MAT_FURN
    _gcyl(sk, -0.40, 0.70, 0.068, z=0.05, mat=T, seg=10)                   # tube
    _gcyl(sk, 0.66, 0.78, 0.086, z=0.05, mat=T, seg=10)                    # front end cap
    _gcyl(sk, -0.46, -0.34, 0.090, z=0.05, mat=T, seg=10)                  # rear end cap (BCU end)
    _gcyl(sk, -0.33, -0.20, 0.050, z=-0.06, mat=B, seg=8)                  # battery coolant unit
    for x in (-0.05, 0.45):                                                  # carry strap rings
        _gcyl(sk, x, x + 0.03, 0.074, z=0.05, mat=MAT_STRAP, seg=10)
    # Command Launch Unit on the left: body, sight head, the two handles
    sk.group = F
    sk.rbox(Vector((0.02, 0.13, 0.05)), (0.30, 0.13, 0.17), r=0.3)
    sk.rbox(Vector((0.17, 0.13, 0.08)), (0.06, 0.12, 0.13), r=0.3)
    sk.group = MAT_OPTIC
    sk.rbox(Vector((0.205, 0.13, 0.08)), (0.012, 0.09, 0.08), r=0.2)
    sk.group = B
    sk.rbox(Vector((-0.15, 0.13, 0.07)), (0.04, 0.07, 0.05), r=0.3)        # eyepiece
    for y in (0.21, 0.05):
        _slant(sk, 0.05, -0.01, 0.025, 0.03, 0.10, 8, B)
    return g


def launcher_pf98(sk, rig):
    """PF-98 (Type 98 120 mm): a long olive launch tube with the fire control sight on the left, a pistol grip
    and a shoulder rest. Grip to muzzle ~0.80 m."""
    g = Gun(sk, rig, 0.80, cap=1.25)
    T, B = MAT_TUBE, MAT_BLACK
    _gcyl(sk, -0.42, 0.74, 0.070, z=0.06, mat=T, seg=10)
    _gcyl(sk, 0.72, 0.80, 0.082, z=0.06, mat=B, seg=10)                    # muzzle ring
    _gcyl(sk, -0.48, -0.40, 0.080, z=0.06, mat=B, seg=10)                  # breech ring
    _slant(sk, 0.0, -0.01, 0.028, 0.034, 0.11, 15, B)                       # grip
    _slant(sk, -0.20, 0.0, 0.03, 0.05, 0.08, -10, B)                       # shoulder rest
    sk.group = MAT_FURN
    sk.rbox(Vector((0.06, 0.11, 0.10)), (0.20, 0.08, 0.10), r=0.3)         # fire control unit
    sk.group = MAT_OPTIC
    sk.rbox(Vector((0.165, 0.11, 0.11)), (0.012, 0.06, 0.06), r=0.2)
    return g


def rifle_mk22(sk, rig):
    """Mk22 MRAD (the US Army's Precision Sniper Rifle): long suppressed barrel, a big scope, folding stock with a
    cheek riser, bipod folded under the fore-end. Grip to suppressor end ~0.95 m (shortened a little)."""
    g = Gun(sk, rig, 0.90)
    F, B, M = MAT_FURN, MAT_BLACK, MAT_METAL
    _gbox(sk, -0.05, 0.22, 0.044, -0.03, 0.055, F)          # receiver / chassis
    _gbox(sk, 0.20, 0.52, 0.050, -0.03, 0.050, F, r=0.45)    # fore-end
    _gcyl(sk, 0.50, 0.70, 0.011, z=0.02, mat=M)              # barrel
    _gcyl(sk, 0.68, 0.90, 0.020, z=0.02, mat=B)              # suppressor
    _gbox(sk, -0.38, -0.06, 0.036, -0.06, 0.045, F)          # stock
    _gbox(sk, -0.30, -0.10, 0.030, 0.045, 0.075, B)          # cheek riser
    _slant(sk, 0.0, -0.02, 0.028, 0.034, 0.10, 18, B)       # grip
    _gbox(sk, 0.07, 0.13, 0.034, -0.10, -0.02, B)           # magazine
    _gcyl(sk, -0.02, 0.28, 0.022, z=0.11, mat=B, seg=10)     # scope tube
    _gcyl(sk, 0.20, 0.30, 0.030, z=0.11, mat=B, seg=10)      # objective bell
    _gcyl(sk, -0.05, 0.03, 0.026, z=0.11, mat=B, seg=10)     # eyepiece
    sk.group = MAT_OPTIC
    sk.cyl(Vector((0.30, 0, 0.11)), Vector((0.302, 0, 0.11)), 0.027, seg=10)
    _gbox(sk, 0.40, 0.50, 0.040, -0.07, -0.03, B)            # folded bipod
    return g


def carbine_m4(sk, rig):
    """M4A1 with the SOPMOD kit: suppressor, long rail handguard, an optic with magnifier, a weapon light / laser.
    Grip to suppressor end ~0.62 m."""
    g = Gun(sk, rig, 0.62)
    F, B, M = MAT_FURN, MAT_BLACK, MAT_METAL
    _gbox(sk, -0.05, 0.16, 0.036, -0.03, 0.050, B)           # receiver
    _gbox(sk, 0.15, 0.42, 0.044, -0.025, 0.052, F, r=0.4)    # rail handguard
    _gcyl(sk, 0.42, 0.62, 0.019, z=0.015, mat=B)             # suppressor
    _gbox(sk, -0.30, -0.06, 0.034, -0.045, 0.035, F)         # stock
    _slant(sk, 0.0, -0.02, 0.028, 0.034, 0.10, 18, B)       # grip
    _slant(sk, 0.08, -0.02, 0.026, 0.055, 0.13, 8, B)       # magazine
    _gbox(sk, 0.0, 0.08, 0.034, 0.055, 0.105, B, r=0.4)      # optic
    _gbox(sk, 0.09, 0.15, 0.030, 0.060, 0.100, B, r=0.4)     # magnifier
    _gbox(sk, 0.26, 0.36, 0.034, 0.055, 0.085, MAT_FURN)     # laser / illuminator
    _slant(sk, 0.32, -0.025, 0.024, 0.024, 0.07, 0, B)      # vertical grip
    return g


def microgun(sk, rig):
    """A man-portable six-barrel 5.8 mm microgun (XM556 class): the barrel cluster, motor housing, top carry
    handle with the trigger, the feed chute's end. Grip to muzzle ~0.70 m."""
    g = Gun(sk, rig, 0.70, cap=1.3)
    B, M = MAT_BLACK, MAT_METAL
    _gcyl(sk, -0.12, 0.18, 0.060, z=0.0, mat=B, seg=10)        # motor / housing
    for i in range(6):
        a = 2 * math.pi * i / 6
        y, z = 0.032 * math.cos(a), 0.032 * math.sin(a)
        sk.group = M
        sk.cyl(Vector((0.16, y, z)), Vector((0.70, y, z)), 0.009, seg=5)
    _gcyl(sk, 0.40, 0.44, 0.048, z=0.0, mat=B, seg=10)          # barrel clamp
    _gcyl(sk, 0.66, 0.70, 0.046, z=0.0, mat=B, seg=10)          # muzzle clamp
    _gbox(sk, -0.10, 0.12, 0.030, 0.07, 0.10, B, r=0.3)         # top handle
    _slant(sk, -0.06, -0.05, 0.028, 0.034, 0.10, 12, B)        # rear grip
    sk.group = MAT_GEAR
    sk.rbox(Vector((0.0, 0.085, -0.02)), (0.10, 0.06, 0.08), r=0.3)    # feed chute end
    return g


# ------------------------------------------------------------------------------------------- props on EA's bones
def on_prop(sk, rig, bone, k=1.0):
    """Build in a prop bone's own frame (game units, as EA's prop sat there): sk.on(...) with that matrix."""
    sk.on(bone=bone, xf=rig.frame(bone) @ Matrix.Scale(k, 4))


def prop_box(sk, rig, bone, lo, hi, mat, r=0.3, grow=1.0):
    """A rounded box filling EA's prop box (lo, hi: in the bone's frame), grown by 'grow'."""
    on_prop(sk, rig, bone)
    c = (Vector(lo) + Vector(hi)) / 2
    sz = (Vector(hi) - Vector(lo)) * grow
    sk.group = mat
    sk.rbox(c, (max(sz.x, 0.05), max(sz.y, 0.05), max(sz.z, 0.05)), r=r)


def rugged_laptop(sk, rig, case_bone, lid_bone, lo, hi, lid_lo, lid_hi, mat=MAT_GEAR, screen=MAT_LIGHT):
    """A rugged field laptop / terminal in a case: the base on case_bone, the lid (screen inside) on lid_bone.
    Boxes as EA's (bone frames, game units); the lid lies in its x-y plane, opening about its x axis."""
    on_prop(sk, rig, case_bone)
    c = (Vector(lo) + Vector(hi)) / 2
    sz = Vector(hi) - Vector(lo)
    sk.group = mat
    sk.rbox(c, (sz.x * 0.92, sz.y * 0.92, sz.z), r=0.15)
    sk.group = MAT_BLACK                            # keyboard deck
    sk.rbox(c + Vector((0, 0, sz.z / 2)), (sz.x * 0.78, sz.y * 0.70, 0.06), r=0.1)
    for s in (1, -1):                               # carry handles / bumpers
        sk.rbox(c + Vector((s * sz.x * 0.47, 0, 0)), (0.18, sz.y * 0.95, sz.z * 1.05), r=0.3)
    on_prop(sk, rig, lid_bone)
    lc = (Vector(lid_lo) + Vector(lid_hi)) / 2
    lsz = Vector(lid_hi) - Vector(lid_lo)
    sk.group = mat
    sk.rbox(lc + Vector((0, 0, -0.12)), (lsz.x * 0.92, lsz.y * 0.95, 0.22), r=0.15)
    sk.group = screen                               # the screen faces the lid's -z (towards the user when open)
    sk.poly([lc + Vector((-lsz.x * 0.38, -lsz.y * 0.38, -0.24)), lc + Vector((-lsz.x * 0.38, lsz.y * 0.38, -0.24)),
             lc + Vector((lsz.x * 0.38, lsz.y * 0.38, -0.24)), lc + Vector((lsz.x * 0.38, -lsz.y * 0.38, -0.24))])
    sk.poly([lc + Vector((lsz.x * 0.38, -lsz.y * 0.38, 0.0)), lc + Vector((lsz.x * 0.38, lsz.y * 0.38, 0.0)),
             lc + Vector((-lsz.x * 0.38, lsz.y * 0.38, 0.0)), lc + Vector((-lsz.x * 0.38, -lsz.y * 0.38, 0.0))])


def flat_panel_antenna(sk, rig, bone, lo, hi, mast_axis="z", mat=MAT_GEAR):
    """A satcom terminal: a flat panel antenna (in the box's two longest axes) on a short mast, bone frame."""
    on_prop(sk, rig, bone)
    lo, hi = Vector(lo), Vector(hi)
    c = (lo + hi) / 2
    sz = hi - lo
    sk.group = mat
    sk.rbox(c, (max(sz.x, 0.25), max(sz.y, 0.25), max(sz.z, 0.25)), r=0.15)
    sk.group = MAT_LIGHT if False else MAT_BLACK
    thin = min(range(3), key=lambda i: sz[i])
    off = Vector((0, 0, 0))
    off[thin] = max(sz[thin], 0.25) / 2 + 0.02
    face = [Vector(c) + off for _ in range(4)]
    axes = [i for i in range(3) if i != thin]
    for n, (sa, sb) in enumerate(((-1, -1), (-1, 1), (1, 1), (1, -1))):
        face[n][axes[0]] += sa * sz[axes[0]] * 0.40
        face[n][axes[1]] += sb * sz[axes[1]] * 0.40
    sk.poly(face)


def dish_on_mast(sk, rig, bone, lo, hi, mat=MAT_GEAR):
    """A small satcom dish on a telescopic mast standing along the bone's +z (Black Lotus' uplink)."""
    on_prop(sk, rig, bone)
    lo, hi = Vector(lo), Vector(hi)
    sk.group = MAT_METAL
    sk.cyl(Vector((0.2, 0, lo.z)), Vector((0.2, 0, hi.z - 1.0)), 0.12, seg=6)
    sk.group = mat
    top = Vector((0.25, 0, hi.z - 1.0))
    r = (hi.y - lo.y) / 2
    sk.cyl(top + Vector((-0.05, 0, 0)), top + Vector((0.45, 0, 0)), r * 0.35, r, seg=12)
    sk.group = MAT_BLACK
    sk.cyl(top + Vector((0.45, 0, 0)), top + Vector((1.1, 0, 0)), 0.06, seg=5)


def whip_antenna(sk, rig, bot, top, length=3.3):
    """A telescopic antenna in two sections along each bone's +z (the hacker's mast)."""
    for b, r in ((bot, 0.12), (top, 0.07)):
        on_prop(sk, rig, b)
        sk.group = MAT_BLACK
        sk.cyl(Vector((0, 0, 0)), Vector((0, 0, length)), r, r * 0.8, seg=5)


def handheld_radio(sk, rig, bone, lo, hi):
    """A survival radio (CSEL / PRC-112) with its antenna, filling EA's radio box."""
    on_prop(sk, rig, bone)
    lo, hi = Vector(lo), Vector(hi)
    c = (lo + hi) / 2
    sz = hi - lo
    sk.group = MAT_FURN
    sk.rbox(c + Vector((0, 0, -sz.z * 0.15)), (max(sz.x, 0.6), max(sz.y, 0.4), sz.z * 0.7), r=0.3)
    sk.group = MAT_BLACK
    sk.cyl(c + Vector((0, 0, sz.z * 0.2)), c + Vector((0, 0, sz.z * 0.2 + 1.6)), 0.09, 0.05, seg=5)


def knife(sk, rig, bone, lo, hi):
    """A combat knife along the bone's x (blade forward), shorter than EA's."""
    on_prop(sk, rig, bone)
    lo, hi = Vector(lo), Vector(hi)
    zc = (lo.z + hi.z) / 2
    sk.group = MAT_BLACK
    sk.rbox(Vector((-1.4, 0, zc)), (1.2, 0.30, 0.35), r=0.4)           # handle
    sk.rbox(Vector((-0.75, 0, zc)), (0.12, 0.30, 0.6), r=0.2)          # guard
    sk.group = MAT_METAL
    sk.poly([Vector((-0.7, -0.03, zc + 0.16)), Vector((1.4, 0, zc + 0.12)), Vector((1.6, 0, zc)), Vector((-0.7, 0.0, zc - 0.16))])
    sk.poly([Vector((-0.7, 0.0, zc - 0.16)), Vector((1.6, 0, zc)), Vector((1.4, 0, zc + 0.12)), Vector((-0.7, 0.03, zc + 0.16))])
