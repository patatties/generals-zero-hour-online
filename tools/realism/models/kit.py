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
        sk.on(chain=("leg", s))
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
