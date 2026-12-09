"""CH-47F Chinook for the realism mod: replaces the look of the USA Chinook (supply / transport helicopter) and the
Airforce general's Combat Chinook.

    blender -b --factory-startup --python ch47.py -- --orig <dir with avchinook*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avchinook.w3d (AmericaVehicleChinook, AFG_, CINE_, Lazr_, SupW_), avchinook_d.w3d
(REALLYDAMAGED and RUBBLE), avchinook_d1.w3d (the hulk ChinookRubbleHull), avchinookag.w3d and avchinookag_d.w3d
(AirF_AmericaVehicleChinook, the Combat Chinook), <out>/Art/Textures/RM_CH47*.dds, <out>/build-report-ch47.txt and
previews in <out>/preview-ch47. Bones are the originals' (read from --orig, written back unchanged). Visual only.

What the game does with these files (INI): W3DModelDraw, Animation = <model>.<model> LOOP: a 20-frame animation
inside each model file that spins PROPELLER01 (front rotor hub) and PROPELLER02 (rear) about their own z axes in
opposite directions; the blades are the sub-objects PROPS01/PROPS02 on child bones (RUBBLE SPECIAL_DAMAGED hides
them, the death spiral throws ComancheBlades from Propeller01). We write our own animation of the same name (no EA
data copied): one turn per 20 frames at 30 fps, counter-rotating like the real tandem rotors. ExtraPublicBone
RopeStart/RopeEnd (fast ropes), EXIT*, EXHAUST01/02, SMOKE01/02 and WEAPONA01/03 are bones only. HOUSECOLOR01 is
the team colour mesh. The Combat Chinook (AG) is EA's model 1.2 times larger, with a BUNKER01 mesh (the original's
tan bunker on the cabin): here a bolted armour fighting compartment with firing ports on both cabin sides.

The sling load (AVChinook_A = net with crates while CARRYING; AVChinook_A1MSH skinned net on the skeleton
AVChinook_A1SK, animation AVChinook_A1 while DOCKING) is not the helicopter: it hangs from the model origin, uses
EA's supply crate texture (the same crates as the supply piles) and a skinned mesh our writer does not do. It stays
EA's and keeps working (its own files, its own skeleton). AVChinook_A2* and AVChinook_d2..d5 are not used by any INI.

Built in metres: x forward with 0 at the front rotor hub, y left, z up from the ground. S = 2.12 game units per metre
(the aircraft curve for D = 30.1 m, the length with the rotors turning). The hub bones are fixed (29.8 units apart, at
x = 11.13 and -18.67): at S = 2.12 that is 14.06 m, the real spacing is 11.94 m. The shapes are drawn at the real
spacing and stretch() lengthens the constant cabin between the pylons (x -1.0 .. -8.3 m becomes 1.29 times longer,
the aft part moves 2.14 m back unchanged), so the fuselage is 18.5 m (39 units; EA's 41) instead of the real 15.9 m.
The hub bones are also high for this scale (6.44 m and 7.38 m; real about 4.9 and 5.6 m): the pylons stand 1.37 and
1.27 times taller above the cabin roof and the masts are about 1.2 m long with a fairing. The gear stands on z = 0 as
the original's. Rotor diameter 18.3 m (38.8 units; EA's 41); length with rotors 68.6 units (curve: 63.8; the
stretched hub spacing adds the 7.5%). The EXHAUST bones put the engines 1.55 m out from the centre line (struts to the
pylon) and 4.86 m up.
AG: the same model at S_AG = 1.2 S = 2.54 (EA's Combat Chinook skeleton is the Chinook's 1.2 times larger: hubs 35.9
units apart and 16.5 / 18.9 units up; at 2.12 the cabin and masts would have to grow another 2.8 m and 1.3 m), rotors
on its own hub bones.
"""
import argparse, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector, Quaternion  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import ch47_paint  # noqa: E402
from rmlib import Builder, PAINT_BODY, PAINT_METAL, PAINT_GLASS, PAINT_BLACK, PAINT_RUBBER, PAINT_LIGHT, PAINT_GRILLE  # noqa: E402
import w3d  # noqa: E402
import w3dwrite  # noqa: E402
import dds  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--orig", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--size", type=int, default=2048)
ap.add_argument("--samples", type=int, default=48)
args = ap.parse_args(argv)

NAMES = ("AVCHINOOK", "AVCHINOOK_D", "AVCHINOOK_D1", "AVCHINOOKAG", "AVCHINOOKAG_D")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}


def bone(model, name):
    for p in orig[model].pivots:
        if p["name"].upper() == name:
            return Vector(p["wt"])
    raise KeyError(name)


S = 2.12
S_AG = S * 1.2          # EA's Combat Chinook skeleton is the Chinook's 1.2 times larger
HUB_F = bone("AVCHINOOK", "PROPELLER01")
HUB_A = bone("AVCHINOOK", "PROPELLER02")
X0, Y0 = HUB_F.x, HUB_F.y
M = Matrix.Translation((X0, Y0, 0.0)) @ Matrix.Scale(S, 4)
HF = Vector(((HUB_F.x - X0) / S, 0.0, HUB_F.z / S))          # hub centres in metres
HA = Vector(((HUB_A.x - X0) / S, 0.0, HUB_A.z / S))

# The shapes below are drawn at the real hub spacing (aft hub at x = -11.92 m). At S = 2.12 the hub bones are 14.06 m
# apart, so the cabin is stretched between the pylons: x in (XB, XA) is stretched, everything aft of XB moves back
# by DX (rigid: ramp, aft pylon, engines, rear gear keep their real sizes and their place under the aft rotor).
X_AFT_REAL = -11.92
XA, XB = -1.0, -8.3
DX = HA.x - X_AFT_REAL
F_STRETCH = (XA - XB - DX) / (XA - XB)


def sx(x):
    """Design x (real hub spacing) -> built x (stretched to the hub bones)."""
    if x >= XA:
        return x
    if x >= XB:
        return XA + (x - XA) * F_STRETCH
    return x + DX


def stretch(b):
    for v in b.bm.verts:
        v.co.x = sx(v.co.x)


# The hub bones are also higher than the real hubs at this scale (6.44 m and 7.38 m over the ground; real about
# 4.9 m and 5.6 m): the pylons are drawn taller above the cabin roof (z = 3.42) and the masts longer.
ROOF = 3.42
K_FPYL, K_APYL = 1.37, 1.27


def pyl_z(z, k):
    return z if z <= ROOF else ROOF + (z - ROOF) * k

# face groups
G_SPON_L, G_SPON_R, G_SPON_RA, G_GEAR_FL, G_GEAR_FR, G_GEAR_RL, G_GEAR_RR = 1, 2, 3, 4, 5, 6, 7
G_ENG_L, G_ENG_R, G_ANT, G_RAMP, G_PROBE, G_HOIST = 8, 9, 10, 11, 12, 13
G_BLADE = 20            # + rotor * 3 + blade
G_HC_PYL, G_HC_SIDE, G_HC_ROOF, G_HC_FPYL = 40, 41, 42, 43


# ============================================================================================ shapes
def se_point(a, W, zb, zt, e=5.0, yc=0.0):
    """Point on a superellipse section (half-width W, bottom zb, top zt) at parameter angle a (0 = left side
    middle, pi/2 = top)."""
    ca, sa = math.cos(a), math.sin(a)
    zc, H = (zt + zb) / 2, (zt - zb) / 2
    return (yc + W * math.copysign(abs(ca) ** (2 / e), ca), zc + H * math.copysign(abs(sa) ** (2 / e), sa))


def se_ring(x, W, zb, zt, n=28, e=5.0, yc=0.0):
    pts = []
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        y, z = se_point(a, W, zb, zt, e, yc)
        pts.append((x, y, z))
    return pts


def a_of_z(z, zb, zt, e=5.0):
    """Parameter angle on the left half where the section is at height z."""
    zc, H = (zt + zb) / 2, (zt - zb) / 2
    t = max(-1.0, min(1.0, (z - zc) / H))
    return math.asin(math.copysign(abs(t) ** (e / 2), t))


def shell(b, sections, a0, a1, off=0.012, t=0.018, k=10, e=5.0, paint=PAINT_BODY):
    """A thin solid lying on a section surface: for each (x, W, zb, zt) the arc from angle a0 to a1 (left side
    a in (-pi/2, pi/2); over the top to the right side: a1 up to pi - a0), standing off..off+t proud."""
    rings = []
    for x, W, zb, zt in sections:
        out, inn = [], []
        for i in range(k + 1):
            a = a0 + (a1 - a0) * i / k
            ca, sa = math.cos(a), math.sin(a)
            y, z = se_point(a, W, zb, zt, e)
            # outward normal of the superellipse (approximate: from the parameter direction)
            ny, nz = math.copysign(abs(ca) ** (2 / e - 1) if ca else 0, ca) / max(W, 1e-3), \
                math.copysign(abs(sa) ** (2 / e - 1) if sa else 0, sa) / max((zt - zb) / 2, 1e-3)
            ln = math.hypot(ny, nz) or 1.0
            ny, nz = ny / ln, nz / ln
            inn.append((x, y + ny * off, z + nz * off))
            out.append((x, y + ny * (off + t), z + nz * (off + t)))
        rings.append(out + inn[::-1])
    b.loft(rings, paint)


# fuselage sections: x, half-width, bottom, top
FUSE = [(2.62, 0.30, 1.32, 1.86), (2.52, 0.70, 1.04, 2.32), (2.32, 1.00, 0.87, 2.72), (1.98, 1.20, 0.77, 3.03),
        (1.45, 1.31, 0.71, 3.29), (0.85, 1.36, 0.70, 3.40), (0.20, 1.36, 0.70, 3.42), (-9.60, 1.36, 0.70, 3.42),
        (-10.30, 1.36, 0.86, 3.42), (-11.30, 1.35, 1.42, 3.42), (-12.30, 1.33, 2.00, 3.42), (-13.02, 1.30, 2.42, 3.40),
        (-13.18, 1.18, 2.56, 3.34)]
CAB = (1.36, 0.70, 3.42)
FPYL = [(1.85, 0.42, 3.0, 3.30), (1.40, 0.58, 3.0, 4.15), (0.80, 0.64, 3.0, 4.70), (-0.70, 0.64, 3.0, 4.78),
        (-1.40, 0.56, 3.0, 4.35), (-2.00, 0.40, 3.0, 3.48)]
APYL = [(-7.40, 0.40, 3.0, 3.48), (-8.30, 0.66, 3.0, 4.35), (-9.30, 0.80, 3.0, 5.10), (-10.40, 0.84, 3.0, 5.52),
        (-12.30, 0.84, 3.0, 5.62), (-13.05, 0.78, 3.0, 5.45), (-13.45, 0.60, 3.0, 5.05), (-13.60, 0.42, 3.10, 4.55)]
FPYL = [(x, W, zb, pyl_z(zt, K_FPYL)) for x, W, zb, zt in FPYL]
APYL = [(x, W, zb, pyl_z(zt, K_APYL)) for x, W, zb, zt in APYL]
SPON = (1.63, 0.36, 0.74, 1.86)        # sponson centre y, half-width, bottom, top
GEAR_F, GEAR_R = -0.55, -8.95
WR = 0.42


def fuselage(b):
    b.loft([se_ring(x, W, zb, zt, 32) for x, W, zb, zt in FUSE])
    b.loft([se_ring(x, W, zb, zt, 20, 4.0) for x, W, zb, zt in FPYL])
    b.loft([se_ring(x, W, zb, zt, 20, 4.0) for x, W, zb, zt in APYL])
    # sponsons (fuel pods) along the lower cabin sides
    yc, hw, zb, zt = SPON
    prof = [(0.35, 0.25), (0.05, 0.75), (-0.55, 0.97), (-1.0, 1.0), (-8.4, 1.0), (-9.1, 0.88), (-9.6, 0.55),
            (-9.85, 0.2)]
    for s, g in ((1, G_SPON_L), (-1, G_SPON_R)):
        b.group = g
        rings = []
        for x, k in prof[:6]:
            rings.append(se_ring(x, hw * k, zb + (zt - zb) * (1 - k) * 0.35, zt - (zt - zb) * (1 - k) * 0.5, 16,
                                 3.0, s * (yc - hw * (1 - k) * 0.9)))
        b.loft(rings)
        b.group = G_SPON_RA if s < 0 else g
        rings = []
        for x, k in prof[5:]:
            rings.append(se_ring(x, hw * k, zb + (zt - zb) * (1 - k) * 0.35, zt - (zt - zb) * (1 - k) * 0.5, 16,
                                 3.0, s * (yc - hw * (1 - k) * 0.9)))
        b.loft(rings)
    b.group = 0
    # ramp: hinge fairing and the ramp's side rails; rear cargo hook bar
    b.cyl((-10.35, 1.25, 0.84), (-10.35, -1.25, 0.84), 0.10, seg=8, paint=PAINT_METAL)
    b.group = G_RAMP
    for s in (1, -1):
        b.prism_y([(-10.4, 0.80), (-13.05, 2.38), (-13.1, 2.52), (-10.4, 0.98)], *sorted((s * 1.30, s * 1.38)))
    b.group = 0
    # cargo hooks under the belly (centre one bigger)
    for x, w in ((-3.6, 0.22), (-5.2, 0.36), (-6.8, 0.22)):
        b.box((x, 0, 0.62), (w, w * 0.7, 0.14), PAINT_METAL)
    # engines on the aft pylon: nacelles with dark intakes and exhausts at the EXHAUST bones
    ex = [bone("AVCHINOOK", "EXHAUST01"), bone("AVCHINOOK", "EXHAUST02")]
    for s, g, e in ((1, G_ENG_L, ex[0]), (-1, G_ENG_R, ex[1])):
        b.group = g
        y, z = (e.y - Y0) / S, e.z / S
        xe = (e.x - X0) / S - DX            # design x (stretch() moves it back onto the bone)
        o = xe + 12.735                     # the nacelle was drawn for a nozzle at x = -12.735
        prof = [(-9.35 + o, 0.36), (-9.5 + o, 0.46), (-10.2 + o, 0.54), (-11.4 + o, 0.54), (-12.2 + o, 0.50),
                (xe + 0.15, 0.42), (xe, 0.38)]
        rings = [[(x, y + r * math.cos(2 * math.pi * i / 16), z + r * math.sin(2 * math.pi * i / 16))
                  for i in range(16)] for x, r in prof]
        b.loft(rings)
        b.cyl((-9.30 + o, y, z), (-9.40 + o, y, z), 0.30, seg=16, paint=PAINT_BLACK, caps=(True, False))
        b.cyl((xe + 0.02, y, z), (xe - 0.01, y, z), 0.31, seg=16, paint=PAINT_BLACK, caps=(False, True))
        b.cyl((-9.33 + o, y, z), (-9.05 + o, y, z), 0.07, 0.02, seg=8, paint=PAINT_METAL)  # intake bullet
        # pylon struts to the pylon side (the EXHAUST bones put the nacelles 1.55 m out, the pylon is 0.84 wide)
        b.box((-10.0 + o, y - s * 0.45, z), (0.6, 0.62, 0.16))
        b.box((-11.9 + o, y - s * 0.45, z), (0.6, 0.62, 0.16))
        # IR exhaust deflector lip on top of the nozzle
        b.box((xe - 0.05, y, z + 0.34), (0.35, 0.40, 0.06), PAINT_METAL)
    b.group = 0
    # aft pylon rear: anti-collision beacon, fin-like trailing rib
    zt = sec_at(APYL, -13.0)[2]
    b.cyl((-13.0, 0, zt - 0.03), (-13.0, 0, zt + 0.13), 0.09, seg=8, paint=PAINT_LIGHT)
    # forward pylon: beacon
    zt = sec_at(FPYL, -0.9)[2]
    b.cyl((-0.9, 0, zt - 0.03), (-0.9, 0, zt + 0.09), 0.08, seg=8, paint=PAINT_LIGHT)
    # antennas and probes
    b.group = G_ANT
    b.box((-4.0, 0, 3.55), (0.35, 0.04, 0.26), PAINT_METAL)
    b.box((-6.6, 0, 3.52), (0.25, 0.04, 0.20), PAINT_METAL)
    b.box((-3.0, 0.4, 0.62), (0.22, 0.03, 0.16), PAINT_METAL)
    b.group = G_PROBE
    for s in (1, -1):
        b.cyl((2.05, s * 0.95, 2.62), (2.75, s * 0.95, 2.62), 0.025, 0.012, seg=6, paint=PAINT_METAL)
    b.group = 0
    # rescue hoist over the front right door, door step
    b.group = G_HOIST
    b.box((0.10, -1.42, 3.22), (0.55, 0.28, 0.26))
    b.cyl((0.10, -1.42, 3.06), (0.10, -1.62, 3.06), 0.07, seg=8, paint=PAINT_METAL)
    b.group = 0
    # chin bubble frames / sensor turret under the nose
    b.cyl((1.95, 0.0, 0.80), (1.95, 0.0, 0.60), 0.22, 0.18, seg=12, paint=PAINT_BODY)
    b.cyl((1.95, 0.0, 0.60), (1.95, 0.0, 0.52), 0.18, 0.10, seg=12, paint=PAINT_GLASS)
    # cockpit door steps, lights
    for s in (1, -1):
        b.box((1.15, s * 1.30, 1.05), (0.3, 0.12, 0.05), PAINT_METAL)
        b.box((-2.4, s * 1.38, 3.30), (0.12, 0.06, 0.06), PAINT_LIGHT)   # formation light
    # landing gear
    for s in (1, -1):
        b.group = G_GEAR_FL if s > 0 else G_GEAR_FR
        y = s * 1.63
        b.cyl((GEAR_F, y, 0.78), (GEAR_F + 0.12, y, WR), 0.075, seg=8, paint=PAINT_METAL)       # oleo
        b.cyl((GEAR_F + 0.12, y - 0.28, WR), (GEAR_F + 0.12, y + 0.28, WR), 0.05, seg=8, paint=PAINT_METAL)
        for dy in (-0.17, 0.17):
            wheel(b, GEAR_F + 0.12, y + dy, 0.18)
        b.group = G_GEAR_RL if s > 0 else G_GEAR_RR
        y = s * 1.72
        b.cyl((GEAR_R, y - s * 0.05, 0.86), (GEAR_R, y - s * 0.05, WR + 0.08), 0.08, seg=8, paint=PAINT_METAL)
        b.box((GEAR_R + 0.25, y - s * 0.05, 0.62), (0.6, 0.12, 0.10), PAINT_METAL)            # swing arm
        b.cyl((GEAR_R, y - s * 0.18, WR), (GEAR_R, y + s * 0.15, WR), 0.05, seg=8, paint=PAINT_METAL)
        wheel(b, GEAR_R, y + s * 0.04, 0.22)
    b.group = 0


def wheel(b, x, y, w):
    b.ring_tube((x, WR), 0.17, WR, y - w / 2, y + w / 2, seg=16, paint=PAINT_RUBBER)
    b.cyl((x, y - w * 0.42, WR), (x, y + w * 0.42, WR), 0.18, seg=12, paint=PAINT_METAL)


def sec_at(secs, x):
    for (xa, Wa, ba, ta), (xb, Wb, bb, tb) in zip(secs, secs[1:]):
        if xb <= x <= xa:
            t = (xa - x) / (xa - xb)
            return Wa + (Wb - Wa) * t, ba + (bb - ba) * t, ta + (tb - ta) * t
    return secs[-1][1:]


def housecolour(b):
    """Team colour (HOUSECOLOR01): a broad stripe along each cabin side above the windows, a band over the roof, the
    upper aft pylon (sides and top) and the top of the forward pylon."""
    W, zb, zt = CAB
    b.group = G_HC_SIDE
    for s in (1, -1):
        a0, a1 = a_of_z(2.52, zb, zt), a_of_z(2.98, zb, zt)
        if s < 0:
            a0, a1 = math.pi - a1, math.pi - a0
        shell(b, [(0.55, W, zb, zt), (-9.4, W, zb, zt)], a0, a1, k=4)
    b.group = G_HC_ROOF
    shell(b, [(-4.25, W, zb, zt), (-5.05, W, zb, zt)], a_of_z(2.98, zb, zt), math.pi - a_of_z(2.98, zb, zt), k=16)
    b.group = G_HC_PYL
    zs = pyl_z(4.72, K_APYL)
    secs = [(x, Wp, zbp, ztp) for x, Wp, zbp, ztp in APYL if ztp > zs + 0.25]
    a0 = [a_of_z(zs, zbp, ztp, 4.0) for _, _, zbp, ztp in secs]
    shell_var(b, secs, zs, e=4.0, k=14)
    b.group = G_HC_FPYL
    zs = pyl_z(4.38, K_FPYL)
    secs = [(x, Wp, zbp, ztp) for x, Wp, zbp, ztp in FPYL if ztp > zs + 0.25]
    shell_var(b, secs, zs, e=4.0, k=14)
    b.group = 0
    return a0


def shell_var(b, secs, zs, e, k, off=0.012, t=0.02):
    """shell() over sections of different heights: each section's arc from height zs on the left over the top to zs
    on the right."""
    rings = []
    for x, W, zb, zt in secs:
        a0 = a_of_z(zs, zb, zt, e)
        out, inn = [], []
        for i in range(k + 1):
            a = a0 + (math.pi - 2 * a0) * i / k
            ca, sa = math.cos(a), math.sin(a)
            y, z = se_point(a, W, zb, zt, e)
            ny = math.copysign(abs(ca) ** (2 / e - 1), ca) / W if abs(ca) > 1e-6 else 0.0
            nz = math.copysign(abs(sa) ** (2 / e - 1), sa) / ((zt - zb) / 2) if abs(sa) > 1e-6 else 0.0
            ln = math.hypot(ny, nz) or 1.0
            ny, nz = ny / ln, nz / ln
            inn.append((x, y + ny * off, z + nz * off))
            out.append((x, y + ny * (off + t), z + nz * (off + t)))
        rings.append(out + inn[::-1])
    # pad the ends a little beyond the first/last section so the cap covers the pylon's slope
    b.loft(rings)


def bunker(b):
    """Combat Chinook (BUNKER01): bolted armour fighting compartments on both cabin sides above the sponsons, three
    firing ports each, and an armour plate with a ring mount on the cabin roof."""
    W = CAB[0]
    for s in (1, -1):
        y0, y1 = s * (W - 0.02), s * (W + 0.42)
        ya, yb = sorted((y0, y1))
        b.prism_y([(-2.9, 1.84), (-7.9, 1.84), (-8.15, 2.30), (-7.9, 2.95), (-2.9, 2.95), (-2.65, 2.30)], ya, yb)
        # sloped top plate
        ym = s * (W + 0.20)
        b.loft([[(-2.8, y0, 2.95), (-8.0, y0, 2.95), (-8.0, y0, 3.18), (-2.8, y0, 3.18)],
                [(-2.8, ym, 2.95), (-8.0, ym, 2.95), (-8.0, ym, 3.05), (-2.8, ym, 3.05)]])
        for xc in (-3.7, -5.4, -7.1):
            b.box((xc, s * (W + 0.43), 2.48), (0.55, 0.04, 0.16), PAINT_BLACK)        # firing slit
            b.box((xc, s * (W + 0.46), 2.62), (0.70, 0.09, 0.05), PAINT_METAL)       # slit visor
            b.cyl((xc + 0.12, s * (W + 0.42), 2.48), (xc + 0.12, s * (W + 0.80), 2.48), 0.035, seg=6,
                  paint=PAINT_BLACK)                                                  # gun barrel
        # skirt plate over the sponson top
        b.box((-5.4, s * (W + 0.30), 1.90), (5.2, 0.36, 0.08))
    # roof plate
    b.box((-5.4, 0, 3.50), (3.6, 1.9, 0.10))


def bunker_ring(b):
    """The ring mount on the bunker's roof plate, built after stretch() (it stays round)."""
    x = sx(-5.4)
    b.cyl((x, 0, 3.55), (x, 0, 3.75), 0.55, seg=16)
    b.cyl((x, 0, 3.75), (x, 0, 3.80), 0.48, seg=16, paint=PAINT_BLACK)


# ============================================================================================ rotors
R_BLADE, CHORD = 9.14, 1.10


def hub(b, flip, gap=0.65):
    """Rotor head around (0, 0, 0) = the PROPELLER bone: mast down to the pylon top 'gap' below, hub, three blade
    grips with pitch links, swashplate; a mast fairing over the pylon top when the mast is long."""
    b.cyl((0, 0, -gap - 0.15), (0, 0, 0.05), 0.19, seg=12, paint=PAINT_METAL)          # mast
    b.cyl((0, 0, -0.75), (0, 0, -0.55), 0.42, 0.38, seg=14, paint=PAINT_METAL)        # swashplate
    if gap > 0.9:
        b.cyl((0, 0, -gap - 0.10), (0, 0, -0.80), 0.34, 0.23, seg=14)                 # mast fairing
    b.cyl((0, 0, -0.05), (0, 0, 0.20), 0.36, 0.30, seg=14)                            # hub
    b.cyl((0, 0, 0.20), (0, 0, 0.30), 0.18, 0.10, seg=10)                             # cap
    for k in range(3):
        a = math.radians(k * 120 + flip)
        d = Vector((math.cos(a), math.sin(a), 0))
        p = Vector((-math.sin(a), math.cos(a), 0))
        b.cyl(tuple(d * 0.25 + Vector((0, 0, 0.10))), tuple(d * 0.85 + Vector((0, 0, 0.12))), 0.12, 0.10, seg=8)
        q = d * 0.55 + p * 0.20
        b.cyl((q.x, q.y, -0.58), (q.x, q.y, 0.05), 0.03, seg=5, paint=PAINT_METAL)   # pitch link


def blades(b, flip, base_group, length=R_BLADE, bent=None):
    """Three blades (PROPS bone, 0.13 m over the hub), chunky NACA-ish section, a little twist; 'bent': broken
    stubs for the hulk (list of (length, droop))."""
    for k in range(3):
        a = math.radians(k * 120 + flip)
        b.group = base_group + k
        L, droop = (length, 0.0) if bent is None else bent[k]
        rings = []
        for r, tw in ((0.70, 8.0), (1.2, 7.0), (L * 0.5, 4.0), (L - 0.35, 1.0), (L, 0.0)):
            c = CHORD * (0.75 if r < 1.0 else 1.0)
            t = 0.17 if r < 1.5 else 0.13
            th = math.radians(tw)
            sec = []
            for u, v in ((0.5, 0.0), (0.2, 0.55), (-0.25, 0.45), (-0.5, 0.0), (-0.25, -0.35), (0.2, -0.40)):
                cu, cv = u * c, v * t
                cu, cv = cu * math.cos(th) - cv * math.sin(th), cu * math.sin(th) + cv * math.cos(th)
                z = cv - droop * (r / max(L, 1e-3)) ** 2
                # blade frame: span along (cos a, sin a), chord along the perpendicular (leading edge ahead)
                sec.append((r * math.cos(a) - cu * math.sin(a), r * math.sin(a) + cu * math.cos(a), z))
            rings.append(sec)
        b.loft(rings)
    b.group = 0


# ============================================================================================ animation
def rotor_anim(name, pivots, frames=20, rate=30):
    """Our own looping AVCHINOOK*.AVCHINOOK* animation: PROPELLER01 turns +z, PROPELLER02 -z about their own axes,
    one turn per 'frames' frames (the INI plays it LOOP). Quaternion channels, keys 0..frames-1, relative to the
    bones' base rotation."""
    idx = {p["name"].upper(): i for i, p in enumerate(pivots)}
    body = w3dwrite._chunk(0x201, struct.pack("<I", 0x40001) + w3dwrite._name(name, 16) + w3dwrite._name(name, 16)
                           + struct.pack("<II", frames, rate))
    for bn, sign in (("PROPELLER02", -1), ("PROPELLER01", 1)):
        qs = []
        for f in range(frames):
            h = sign * math.pi * f / frames            # half of 2 pi f / frames
            qs.append((0.0, 0.0, math.sin(h), math.cos(h)))
        data = struct.pack("<6H", 0, frames - 1, 4, 6, idx[bn], 0) + b"".join(struct.pack("<4f", *q) for q in qs)
        body += w3dwrite._chunk(0x202, data)
    return w3dwrite._chunk(0x200, body, True)


# ============================================================================================ main
def mesh(o, name, bone_, kind, texture, transform=None):
    md = rmlib.mesh_data(o, transform)
    md.update(name=name, bone=bone_, kind=kind, texture=texture)
    return md


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-ch47")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    fuselage(ch)
    stretch(ch)
    # masts down to the pylon tops under the hub bones
    gap_f = HF.z - sec_at(FPYL, 0.0)[2]
    gap_a = HA.z - sec_at(APYL, X_AFT_REAL)[2]
    h1, h2 = Builder("PROPELLER01"), Builder("PROPELLER02")
    hub(h1, 0.0, gap_f)
    hub(h2, 60.0, gap_a)
    p1, p2 = Builder("PROPS01"), Builder("PROPS02")
    blades(p1, 0.0, G_BLADE)
    blades(p2, 60.0, G_BLADE + 3)
    hc = Builder("HOUSECOLOR01")
    housecolour(hc)
    stretch(hc)
    bu = Builder("BUNKER01")
    bunker(bu)
    stretch(bu)
    bunker_ring(bu)
    q1, q2 = Builder("PROPS01H"), Builder("PROPS02H")
    blades(q1, 25.0, G_BLADE, bent=[(3.1, 0.5), (1.6, 0.2), (5.2, 1.6)])
    blades(q2, 80.0, G_BLADE + 3, bent=[(2.2, 0.3), (4.4, 1.4), (1.3, 0.1)])

    hub_m = {"PROPELLER01": HUB_F, "PROPELLER02": HUB_A}
    zoff = 0.13 * S
    rot_tf = {"PROPELLER01": Matrix.Translation(HUB_F) @ Matrix.Scale(S, 4),
              "PROPELLER02": Matrix.Translation(HUB_A) @ Matrix.Scale(S, 4),
              "PROPS01": Matrix.Translation(HUB_F + Vector((0, 0, zoff))) @ Matrix.Scale(S, 4),
              "PROPS02": Matrix.Translation(HUB_A + Vector((0, 0, zoff))) @ Matrix.Scale(S, 4)}
    rot_tf["PROPS01H"], rot_tf["PROPS02H"] = rot_tf["PROPS01"], rot_tf["PROPS02"]
    # bake order = ch47_paint's OBJ_* ids
    builders = [ch, h1, h2, p1, p2, hc, bu, q1, q2]
    objs = [bd.to_object(rot_tf.get(bd.name, M), cleanup=False) for bd in builders]
    by = {o.name: o for o in objs}

    rmlib.atlas_unwrap(objs)
    away = {"PROPELLER01": (0, 80, 0), "PROPELLER02": (0, 100, 0), "PROPS01": (0, 140, 0), "PROPS02": (0, 200, 0),
            "BUNKER01": (0, -60, 0), "PROPS01H": (0, -120, 0), "PROPS02H": (0, -180, 0)}
    for n, off in away.items():
        by[n].location = off
    bpy.context.view_layer.update()
    maps = rmlib.bake(objs, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=16.0)
    for n in away:
        by[n].location = (0, 0, 0)
    bpy.context.view_layer.update()
    geo = dict(S=S, pivot=[X0, Y0, 0.0], G=0.0, hub_f=list(HF), hub_a=list(HA), cab=list(CAB), spon=list(SPON),
               gear=[GEAR_F, GEAR_R], r_blade=R_BLADE, fuse=FUSE, apyl=APYL, fpyl=FPYL,
               stretch=[XA, XB, DX], k_pyl=[K_FPYL, K_APYL])
    # where the damaged and hulk textures burn (style.damage): the parts shot away or hit, the engines
    geo["hits"] = dict(damaged=[G_SPON_RA, G_ENG_R], hulk=[G_ENG_L, G_ENG_R, G_SPON_RA, G_RAMP])
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {"RM_CH47": "new", "RM_CH47_D": "damaged", "RM_CH47_D1": "hulk", "RM_CH47HC": "hc",
           "RM_CH47HC_D": "hc_damaged"}
    for name, var in tex.items():
        img = ch47_paint.paint(maps, geo, var)[0]
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)
    for k in ("ao", "aoshort", "light"):
        rmlib.save_png(os.path.join(out_prev, "bake_" + k + ".png"), np.clip(maps[k], 0, 1))

    rmlib.smooth_by_angle(objs, 35.0)

    def dropped(n, drop, tag):
        if not drop:
            return by[n]
        o = rmlib.copy_object(by[n], f"{n}_{tag}")
        rmlib.drop_groups(o, drop)
        return o

    def model(fname, tex_, hc_tex, drop=frozenset(), ag=False):
        pv = orig[fname].pivots
        t = tex_ + ".tga"
        if ag:
            # the whole model 1.2 times larger; rotor parts onto the AG file's own hub bones
            tf = Matrix.Translation((bone(fname, "PROPELLER01").x, bone(fname, "PROPELLER01").y, 0.0)) \
                @ Matrix.Scale(S_AG, 4)
            tf = Matrix.Translation((0, 0, bone(fname, "PROPELLER01").z - (tf @ HF).z)) @ tf
            body_tf = tf @ M.inverted()
            rtf = {}
            for n, src in (("PROPELLER01", HUB_F), ("PROPELLER02", HUB_A)):
                dst = bone(fname, n)
                rtf[n] = Matrix.Translation(dst) @ Matrix.Scale(S_AG / S, 4) @ Matrix.Translation(-src)
            rtf["PROPS01"], rtf["PROPS02"] = rtf["PROPELLER01"], rtf["PROPELLER02"]
        else:
            body_tf, rtf = None, {}
        m = [mesh(dropped("CHASSIS", drop, fname), "CHASSIS", "CHASSIS", "body", t, body_tf),
             mesh(dropped("HOUSECOLOR01", drop, fname), "HOUSECOLOR01", "HOUSECOLOR01", "housecolor",
                  hc_tex + ".tga", body_tf)]
        for n in ("PROPELLER01", "PROPELLER02", "PROPS01", "PROPS02"):
            m.append(mesh(dropped(n, drop, fname), n, n, "body", t, rtf.get(n)))
        if ag:
            m.append(mesh(dropped("BUNKER01", drop, fname), "BUNKER01", "BUNKER01", "body", t, body_tf))
        path = os.path.join(out_w3d, fname.lower() + ".w3d")
        n = w3dwrite.write(path, fname, pv, m)
        with open(path, "ab") as f:
            f.write(rotor_anim(fname, pv))
        return n

    report = []
    report.append(("avchinook", model("AVCHINOOK", "RM_CH47", "RM_CH47HC")))
    # damaged: scorched, the right sponson's rear fairing and the antennas gone, one rear blade broken off
    dmg = {G_SPON_RA, G_ANT, G_PROBE, G_BLADE + 4}
    report.append(("avchinook_d", model("AVCHINOOK_D", "RM_CH47_D", "RM_CH47HC_D", dmg)))
    report.append(("avchinookag", model("AVCHINOOKAG", "RM_CH47", "RM_CH47HC", ag=True)))
    report.append(("avchinookag_d", model("AVCHINOOKAG_D", "RM_CH47_D", "RM_CH47HC_D", dmg, ag=True)))

    # hulk (ChinookRubbleHull): burnt out, rolled onto its left side and nose-down a little, right gear and the
    # windows gone, rotors broken to stubs; the team-colour parts burnt with the body (D1 has no HOUSECOLOR01 bone)
    hulk_drop = {G_SPON_RA, G_ANT, G_PROBE, G_HOIST, G_GEAR_FR, G_GEAR_RR, G_RAMP}
    cen = Vector((sx(-5.3) * S + X0, Y0, 2.0 * S))
    R = (Matrix.Rotation(math.radians(-22), 4, "X") @ Matrix.Rotation(math.radians(4), 4, "Y")
         @ Matrix.Rotation(math.radians(-6), 4, "Z"))
    H = Matrix.Translation(cen) @ R @ Matrix.Translation(-cen)
    objs_h = {"CHASSIS": dropped("CHASSIS", hulk_drop, "H"), "HOUSECOLOR01": dropped("HOUSECOLOR01", set(), "H2"),
              "PROPELLER01": by["PROPELLER01"], "PROPELLER02": by["PROPELLER02"],
              "PROPS01": by["PROPS01H"], "PROPS02": by["PROPS02H"]}
    zmin = min((H @ o.matrix_world @ v.co).z for o in objs_h.values() for v in o.data.vertices)
    H = Matrix.Translation((0, 0, -zmin - 0.35 * S)) @ H        # settled into the ground
    t = "RM_CH47_D1.tga"
    hm = [mesh(objs_h["CHASSIS"], "CHASSIS", "CHASSIS", "body", t, H),
          mesh(objs_h["HOUSECOLOR01"], "MARKINGS", "CHASSIS", "body", t, H)]
    for n in ("PROPELLER01", "PROPELLER02", "PROPS01", "PROPS02"):
        hm.append(mesh(objs_h[n], n, n, "body", t, H))
    report.append(("avchinook_d1", w3dwrite.write(os.path.join(out_w3d, "avchinook_d1.w3d"), "AVCHINOOK_D1",
                                                  orig["AVCHINOOK_D1"].pivots, hm)))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-ch47.txt"), "w") as f:
        f.write(f"CH-47F for the Chinook: {S} game units per metre (Combat Chinook {S_AG:.3f}); cabin stretched "
                f"{-DX:.2f} m to the hub bones\n")
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "ch47.blend"))


main()
