"""M-SHORAD Increment 1 (Stryker A1 with the RIwP turret) for the realism mod: replaces the look of the USA Avenger
(models AVAvnger* in Zero Hour's W3DZH.big; AmericaTankAvenger and the AirF_, Boss_, Lazr_ and SupW_ copies).

    blender -b --factory-startup --python mshorad.py -- --orig <dir with avavnger*.w3d> --out <dir>
            [--size 2048] [--samples 48]

Writes <out>/Art/W3D/avavnger.w3d (the vehicle), avavnger_d.w3d (damaged), avavnger_d1.w3d (hulk), avavnger_g.w3d
and avavnger_gd.w3d (the weapon turret, intact and damaged), <out>/Art/Textures/RM_MShorad*.dds and
<out>/build-report-mshorad.txt; previews in <out>/preview-mshorad. The W3D files keep the original names and bones
(read from --orig at build time and written back unchanged). Visual only: no INI changes.

How the Avenger is put together (INI): the vehicle (W3DOverlordTruckDraw, wheel bones TIRE01-04 that spin and steer)
carries a separate object, AmericaTankAvengerLaserTurret (AVAvnger_G / _GD, W3DDependencyModelDraw), attached at the
vehicle's FIREPOINT01 bone. That object is the Avenger's real weapon turret: it turns (TURRET01) and elevates
(TURRETEL01, natural pitch 45 degrees) on its own, and its anti-air weapons (AvengerAirLaserOne/Two) fire from
TURRETFX01 / TURRETFX02, the fronts of its two launcher pods. So the RIwP goes there: Stinger pod on the left
(TURRETFX01), Longbow Hellfire launcher on the right (TURRETFX02), the XM914 30 mm and its coax in the middle, the
sight on top. The vehicle itself only paints targets (AvengerTargetDesignator, beam from TURRETFX03 at the front of
the roof: a compact mast-mounted EO / laser sensor head here) and shoots down missiles (point-defence lasers from
LAZERSPOT01/02 on the roof sides: the two front RPS-42 radar panels stand on short masts there, the two rear ones
on the rear corners). The vehicle model also has a hidden TURRET01 mesh: a fixed copy of the RIwP (elevated 45
degrees like the real one at rest), which the INI shows only when a bomb truck disguises itself as an Avenger.

Built in metres (x forward, y left, z up, origin on the ground under the model origin) and scaled by S = 4.6 game
units per metre. The four wheel bones (TIRE01-04, 19.45 units apart, wheel centres 2.9 units up) take the Stryker's
first and fourth axles, which spin and (the front pair) steer; axles 2 and 3 are fixed wheels on the chassis, 1.25 m
behind / ahead of them (the real 1.22 m), so the long middle gap is 1.73 m instead of about 2.0 m. The tyres are
1.20 m (the real 12.00R20 about 1.12 m) so they reach the ground from the bones' height. The original Avenger has no
TREADS meshes (it is a wheeled vehicle in the engine, only drawn with track covers), so there is no scrolling
track to keep.
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import mshorad_paint  # noqa: E402
from rmlib import (Builder, outline, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
                   PAINT_GRILLE, PAINT_TARP, PAINT_LIGHT)
import w3d  # noqa: E402
import dds  # noqa: E402
import w3dwrite  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--orig", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--size", type=int, default=2048)
ap.add_argument("--samples", type=int, default=48)
args = ap.parse_args(argv)

S = 4.6                     # game units per metre
M = Matrix.Scale(S, 4)      # metres -> game units (origin on the ground under the model origin)

FILES = ("AVAVNGER", "AVAVNGER_D", "AVAVNGER_D1", "AVAVNGER_G", "AVAVNGER_GD")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in FILES}
piv = {p["name"]: p for p in orig["AVAVNGER"].pivots}
gpiv = {p["name"]: p for p in orig["AVAVNGER_G"].pivots}
hpiv = {p["name"]: p for p in orig["AVAVNGER_D1"].pivots}


def wvec(p):
    return Vector(p["wt"])


def wmat(p):
    x, y, z, w = p["wq"]
    return Matrix.Translation(Vector(p["wt"])) @ Quaternion((w, x, y, z)).to_matrix().to_4x4()


FIREPOINT = wvec(piv["FIREPOINT01"])            # where the turret object is attached (game units)
T0 = FIREPOINT / S                              # turret ring centre (m)
EL = T0 + wvec(gpiv["TURRETEL01"]) / S          # elevation axis (m)
FX01 = T0 + wvec(gpiv["TURRETFX01"]) / S        # left pod front: Stinger
FX02 = T0 + wvec(gpiv["TURRETFX02"]) / S        # right pod front: Hellfire
FX03 = wvec(piv["TURRETFX03"]) / S              # target designator: sensor head
LZ = [wvec(piv["LAZERSPOT01"]) / S, wvec(piv["LAZERSPOT02"]) / S]   # point-defence lasers: front radars

# ============================================================================================ dimensions (m)
ROOF = 2.00                 # hull roof
SPON = 1.28                 # underside of the upper hull (over the tyres)
HW = 1.30                   # upper hull half width (armour tiles on top of it: 1.37)
LW = 0.98                   # lower hull half width (between the wheels)
X_REAR, X_NOSE = -3.34, 3.61
GLACIS = (2.55, ROOF, X_NOSE, 1.66)     # from the roof's front edge down to the nose top
WHEEL_R, WHEEL_W = 0.60, 0.38
WHEEL_Z = wvec(piv["TIRE01"]).z / S
WHEEL_Y = wvec(piv["TIRE01"]).y / S
AX1, AX4 = wvec(piv["TIRE01"]).x / S, wvec(piv["TIRE03"]).x / S
AXLES = [AX1, AX1 - 1.25, AX4 + 1.25, AX4]
TILE_X = [-3.28, -2.30, -1.32, -0.34, 0.64, 1.62, 2.58, 3.30]   # side armour tile edges
HC_Z = (1.60, 1.83)         # the team-colour stripe on the side armour tiles
REAR_RADAR = (-3.08, 1.06)


def glacis_z(x):
    x0, z0, x1, z1 = GLACIS
    return z0 if x <= x0 else z0 + (z1 - z0) * (x - x0) / (x1 - x0)


# ============================================================================================ hull
def hull_section(x, zb, zt, w, ch=0.16):
    ch = min(ch, (zt - zb) * 0.45)
    return [(x, w, zb), (x, w, zt - ch), (x, w - ch, zt), (x, -(w - ch), zt), (x, -w, zt - ch), (x, -w, zb)]


def lower_section(x, zv):
    zs = min(SPON - 0.03, zv + 0.26)
    return [(x, LW, SPON), (x, LW, zs), (x, 0.36, zv), (x, -0.36, zv), (x, -LW, zs), (x, -LW, SPON)]


def hull(b):
    # upper hull: chamfered box from the rear ramp to the nose, the glacis sloping down to the nose plate
    b.loft([hull_section(X_REAR, SPON, ROOF - 0.06, HW), hull_section(X_REAR + 0.05, SPON, ROOF, HW),
            hull_section(GLACIS[0], SPON, ROOF, HW), hull_section(3.32, SPON, glacis_z(3.32), HW),
            hull_section(X_NOSE, 1.40, glacis_z(X_NOSE), HW - 0.02)])
    # lower hull between the wheels: the double-V belly, raised at the rear and swept up to the nose
    b.loft([lower_section(-3.30, 0.80), lower_section(-2.95, 0.45), lower_section(2.70, 0.45),
            lower_section(3.32, 1.12)])
    # driver's hatch (front left) with its periscopes facing forward
    b.cyl((2.22, 0.62, ROOF - 0.01), (2.22, 0.62, ROOF + 0.12), 0.34, seg=14)
    b.cyl((2.22, 0.62, ROOF + 0.12), (2.22, 0.62, ROOF + 0.18), 0.27, seg=12)
    for dy in (-0.19, 0.0, 0.19):
        b.box((2.53, 0.62 + dy, ROOF + 0.08), (0.08, 0.15, 0.09), PAINT_GLASS, rot_z=dy * 1.2)
    # vehicle commander's hatch (left, behind the driver) with a ring of periscopes
    b.cyl((1.02, 0.50, ROOF - 0.01), (1.02, 0.50, ROOF + 0.13), 0.33, seg=14)
    b.cyl((1.02, 0.50, ROOF + 0.13), (1.02, 0.50, ROOF + 0.19), 0.26, seg=12)
    for a in (-0.9, -0.3, 0.3, 0.9, 1.5):
        b.box((1.02 + 0.37 * math.cos(a), 0.50 + 0.37 * math.sin(a), ROOF + 0.08), (0.09, 0.14, 0.09), PAINT_GLASS,
              rot_z=a)
    # engine (front right): air intake grille on the roof, access plate on the glacis, exhaust on the right side
    b.box((2.02, -0.66, ROOF + 0.015), (0.70, 0.90, 0.03), PAINT_GRILLE)
    b.box((1.40, -0.66, ROOF + 0.010), (0.40, 0.90, 0.02))
    b.box((2.15, -(HW + 0.12), 1.66), (0.56, 0.12, 0.26), PAINT_BODY)
    b.box((2.15, -(HW + 0.185), 1.64), (0.46, 0.01, 0.18), PAINT_GRILLE)
    # rear roof hatch (the troop hatch behind the turret)
    b.box((-2.82, 0.0, ROOF + 0.02), (0.78, 1.12, 0.05))
    b.box((-2.82, 0.0, ROOF + 0.05), (0.10, 1.00, 0.03), PAINT_METAL)
    # nose: headlight groups and their brush guards, tow eyes, the front armour plate's lifting eyes
    for s in (1, -1):
        b.box((X_NOSE + 0.02, s * 1.02, 1.54), (0.08, 0.30, 0.14), PAINT_LIGHT)
        b.box((X_NOSE + 0.07, s * 1.02, 1.54), (0.03, 0.36, 0.20), PAINT_METAL)
        b.box((X_NOSE - 0.02, s * 0.58, 1.33), (0.12, 0.12, 0.14), PAINT_METAL)
        # smoke grenade dischargers on the front corners of the roof (4 tubes each)
        b.box((2.62, s * 1.10, ROOF + 0.07), (0.36, 0.24, 0.14), PAINT_BODY, rot_z=s * 0.5)
        for k in range(4):
            px, py = 2.54 + 0.075 * k, s * (1.02 + 0.045 * k)
            b.cyl((px, py, ROOF + 0.12), (px + 0.14, py + s * 0.09, ROOF + 0.25), 0.045, seg=6, paint=PAINT_METAL)
    # rear: tail lights, jerrycan racks either side of the ramp, the tow pintle, the ramp's hinge
    for s in (1, -1):
        b.box((X_REAR - 0.02, s * 1.14, 1.82), (0.05, 0.16, 0.10), PAINT_LIGHT)
        b.box((X_REAR - 0.10, s * 0.98, 1.48), (0.18, 0.36, 0.42), PAINT_BODY)
        b.box((X_REAR - 0.20, s * 0.98, 1.48), (0.02, 0.38, 0.06), PAINT_METAL)
    b.box((X_REAR - 0.06, 0.0, 0.98), (0.14, 0.24, 0.16), PAINT_METAL)
    b.cyl((X_REAR - 0.03, -0.62, 1.31), (X_REAR - 0.03, 0.62, 1.31), 0.05, seg=8, paint=PAINT_METAL)
    # roof stowage racks along both sides behind the radars (their bags and tarps are team coloured)
    for s in (1, -1):
        ya, yb = s * 0.98, s * 1.24
        for z in (ROOF + 0.08, ROOF + 0.22):
            b.tube([(-2.70, ya, z), (-0.30, ya, z)], 0.018)
            b.tube([(-2.70, yb, z), (-0.30, yb, z)], 0.018)
        for x in (-2.70, -1.90, -1.10, -0.30):
            for y in (ya, yb):
                b.cyl((x, y, ROOF - 0.01), (x, y, ROOF + 0.22), 0.018, seg=5, paint=PAINT_METAL)
    # whip antenna bases at the front corners (antennas tied down: short stubs)
    for s in (1, -1):
        b.cyl((3.02, s * 1.16, glacis_z(3.02) - 0.01), (3.02, s * 1.16, glacis_z(3.02) + 0.14), 0.04, seg=6,
              paint=PAINT_METAL)
        b.cyl((3.02, s * 1.16, glacis_z(3.02) + 0.14), (2.70, s * 1.16, glacis_z(3.02) + 0.95), 0.010, seg=4,
              paint=PAINT_BLACK)


def armour_tiles(b):
    """Bolt-on ceramic armour tiles on the upper hull sides (groups 10.. left, 20.. right)."""
    for s in (1, -1):
        for k in range(len(TILE_X) - 1):
            b.group = (10 if s > 0 else 20) + k
            x0, x1 = TILE_X[k] + 0.015, TILE_X[k + 1] - 0.015
            zt = 1.86 if x1 <= GLACIS[0] + 0.05 else 1.62
            zb = SPON + 0.02
            ya, yb = sorted((s * HW, s * (HW + 0.07)))
            if zt < 1.8:   # front tile: its top follows the glacis
                b.prism_y([(x0, zb), (x1, zb), (x1, glacis_z(x1) - 0.14), (x0, min(zt, glacis_z(x0) - 0.14))], ya, yb)
            else:
                b.prism_y([(x0, zb), (x1, zb), (x1, zt), (x0, zt)], ya, yb)
        b.group = 0


def wheel(b, x, side, hub_only=False):
    """One wheel in metres: the tyre (an annulus), the steel rim, the central tyre-inflation hub."""
    yc = side * WHEEL_Y
    yo = yc + side * WHEEL_W / 2
    yi = yc - side * WHEEL_W / 2
    ya, yb = sorted((yi, yo))
    b.ring_tube((x, WHEEL_Z), 0.37, WHEEL_R, ya, yb, seg=16, paint=PAINT_RUBBER)
    # rim disc, recessed a little into the tyre, and the hub with its inflation valve housing
    ra, rb = sorted((yo - side * 0.05, yo - side * 0.015))
    b.cyl((x, ra, WHEEL_Z), (x, rb, WHEEL_Z), 0.37, seg=12)
    ha, hb = sorted((yo - side * 0.02, yo + side * 0.035))
    b.cyl((x, ha, WHEEL_Z), (x, hb, WHEEL_Z), 0.15, seg=8, paint=PAINT_METAL)
    b.box((x + 0.10, yo + side * 0.02, WHEEL_Z + 0.10), (0.06, 0.04, 0.06), PAINT_METAL)


def suspension(b):
    """Stub axles and suspension arms from the lower hull to each wheel (fixed: part of the chassis)."""
    for x in AXLES:
        for s in (1, -1):
            ya, yb = sorted((s * (LW - 0.02), s * (WHEEL_Y - WHEEL_W / 2 + 0.02)))
            b.cyl((x, ya, WHEEL_Z), (x, yb, WHEEL_Z), 0.11, seg=8, paint=PAINT_METAL)
            b.box((x - 0.20, s * (LW + 0.03), WHEEL_Z + 0.16), (0.50, 0.08, 0.10), PAINT_METAL)


def fixed_wheels(b):
    """Axles 2 and 3: wheels on the chassis (the engine spins only the four wheel bones)."""
    for i, x in ((1, AXLES[1]), (2, AXLES[2])):
        for s in (1, -1):
            b.group = 30 + 2 * i + (0 if s > 0 else 1)
            wheel(b, x, s)
    b.group = 0


def radar(b, cx, cy, face, top):
    """RADA RPS-42 hemispheric radar panel on a short post: frame, flat array face, the cap at the top (the
    point-defence beam starts there on the front pair)."""
    a = math.radians(face)
    nx, ny = math.cos(a), math.sin(a)
    zc = top - 0.21
    b.cyl((cx - nx * 0.04, cy - ny * 0.04, ROOF - 0.01), (cx - nx * 0.04, cy - ny * 0.04, zc - 0.12), 0.05, seg=6,
          paint=PAINT_METAL)
    b.box((cx - nx * 0.06, cy - ny * 0.06, zc - 0.15), (0.16, 0.16, 0.05), PAINT_METAL, rot_z=a)
    b.box((cx, cy, zc), (0.11, 0.44, 0.40), PAINT_BODY, rot_z=a)
    b.box((cx + nx * 0.058, cy + ny * 0.058, zc), (0.014, 0.36, 0.33), PAINT_BODY, rot_z=a)
    b.box((cx - nx * 0.01, cy - ny * 0.01, top - 0.02), (0.08, 0.14, 0.04), PAINT_METAL, rot_z=a)


def radars(b):
    for k, s in enumerate((1, -1)):
        b.group = 50 + k
        radar(b, LZ[k].x - 0.02, LZ[k].y, s * 55.0, LZ[k].z)
        b.group = 52 + k
        radar(b, REAR_RADAR[0], s * REAR_RADAR[1], s * 130.0, LZ[k].z)
    b.group = 0


def sensor_head(b):
    """Compact stabilised EO / laser sensor on a mast at the front of the roof (TURRETFX03: the designator's beam
    leaves from its window)."""
    x, y, z = FX03.x - 0.10, FX03.y, FX03.z
    b.box((x, y, ROOF + 0.02), (0.30, 0.30, 0.04), PAINT_METAL)
    b.cyl((x, y, ROOF + 0.03), (x, y, z - 0.20), 0.055, seg=8, paint=PAINT_METAL)
    b.box((x, y, z - 0.18), (0.12, 0.34, 0.06), PAINT_METAL)                  # yoke base
    for s in (1, -1):
        b.box((x, y + s * 0.155, z - 0.08), (0.10, 0.03, 0.20), PAINT_METAL)  # yoke arms
    b.cyl((x, y - 0.14, z), (x, y + 0.14, z), 0.14, seg=12)                    # the ball (drum)
    b.box((FX03.x - 0.005, y + 0.045, z), (0.04, 0.12, 0.11), PAINT_GLASS)      # EO / IR window
    b.box((FX03.x - 0.005, y - 0.07, z), (0.04, 0.07, 0.07), PAINT_BLACK)      # laser aperture


# ============================================================================================ RIwP turret
def tl(x, y, z):
    """Turret-local metres (from the turret ring centre) -> model metres."""
    return (T0.x + x, T0.y + y, T0.z + z)


def el(x, y, z):
    """Metres from the elevation axis -> model metres."""
    return (EL.x + x, EL.y + y, EL.z + z)


BASE_TOP = 0.42


def turret_base(b):
    """The turning part: armoured base (ammunition and drives inside), the yoke cheeks up to the trunnions."""
    lo = outline([(0.62, 0.0), (0.62, 0.40), (0.42, 0.62), (-0.56, 0.62), (-0.74, 0.44), (-0.74, 0.0)])
    hi = outline([(0.54, 0.0), (0.54, 0.36), (0.38, 0.55), (-0.52, 0.55), (-0.68, 0.40), (-0.68, 0.0)])
    b.plan_z([(T0.x + x, T0.y + y) for x, y in lo], T0.z - 0.09, [(T0.x + x, T0.y + y) for x, y in hi],
             T0.z + BASE_TOP)
    # yoke cheeks either side of the cradle
    ex = EL.x - T0.x
    for s in (1, -1):
        ya, yb = sorted((T0.y + s * 0.34, T0.y + s * 0.44))
        prof = [(ex - 0.32, BASE_TOP), (ex + 0.36, BASE_TOP), (ex + 0.16, EL.z - T0.z + 0.10),
                (ex - 0.20, EL.z - T0.z + 0.10)]
        b.prism_y([(T0.x + x, T0.z + z) for x, z in prof], ya, yb)
    # rear: the electronics box and the base's lifting eyes; a slip-ring cover on the ring
    b.box(tl(-0.58, 0.0, BASE_TOP + 0.08), (0.18, 0.56, 0.16))
    for s in (1, -1):
        b.box(tl(0.20, s * 0.48, BASE_TOP + 0.03), (0.08, 0.04, 0.06), PAINT_METAL)
        b.box(tl(-0.40, s * 0.50, BASE_TOP + 0.03), (0.08, 0.04, 0.06), PAINT_METAL)
    b.cyl(tl(0, 0, -0.09), tl(0, 0, 0.02), 0.70, seg=16)


def cradle(b):
    """The elevating centre: gun housing with the XM914 30 mm chain gun and the M240 coax, the sight on top, the
    trunnion shaft that carries the launchers."""
    prof = [(-0.30, -0.24), (0.42, -0.24), (0.56, -0.08), (0.56, 0.12), (0.38, 0.25), (-0.40, 0.25), (-0.40, -0.10)]
    b.prism_y([(EL.x + x, EL.z + z) for x, z in prof], EL.y - 0.28, EL.y + 0.28)
    gz = -0.03
    # XM914: barrel sleeve, the barrel, the muzzle device; dark bore
    b.cyl(el(0.56, 0, gz), el(1.00, 0, gz), 0.10, seg=10)
    b.cyl(el(1.00, 0, gz), el(1.05, 0, gz), 0.11, seg=10, paint=PAINT_METAL)
    b.cyl(el(1.05, 0, gz), el(2.02, 0, gz), 0.055, seg=10, paint=PAINT_METAL)
    b.cyl(el(2.205, 0, gz), el(2.226, 0, gz), 0.032, seg=8, paint=PAINT_BLACK)
    # M240 coax on the right, through the housing front
    b.cyl(el(0.50, -0.19, 0.03), el(0.92, -0.19, 0.03), 0.026, seg=6, paint=PAINT_METAL)
    b.cyl(el(0.92, -0.19, 0.03), el(1.00, -0.19, 0.03), 0.036, seg=6, paint=PAINT_METAL)
    # ammunition feed chute on the left of the housing
    b.box(el(-0.05, 0.30, -0.02), (0.36, 0.06, 0.24), PAINT_METAL)
    # sight: armoured box on the housing roof, two windows facing forward
    b.box(el(0.14, 0.08, 0.40), (0.50, 0.36, 0.30))
    b.box(el(0.395, 0.14, 0.42), (0.02, 0.13, 0.13), PAINT_GLASS)
    b.box(el(0.395, 0.00, 0.42), (0.02, 0.09, 0.09), PAINT_GLASS)
    b.box(el(0.32, 0.08, 0.57), (0.20, 0.36, 0.03))          # sun shade over the windows
    # trunnion shaft through the yoke to the launcher arms
    b.cyl(el(0, -0.74, 0), el(0, 0.74, 0), 0.07, seg=10, paint=PAINT_METAL)


POD_W = 0.46
MIS_R = 0.11                # Hellfire body radius (real 0.089: a little chunkier)


def fin(b, c, length, span, ang, t=0.012):
    """A thin plate across a missile body (both fins of a pair): length along x, span across, turned ang about x."""
    rot = Matrix.Rotation(ang, 3, "X")
    c = Vector(c)
    ring = lambda off: [tuple(c + rot @ Vector((px, off, pz))) for px, pz in
                        ((-length / 2, -span / 2), (length / 2, -span / 2), (length / 2, span / 2), (-length / 2, span / 2))]
    b.loft([ring(-t / 2), ring(t / 2)], PAINT_BODY)


def launchers(b):
    """The two launchers on the trunnion ends: the four-round Stinger pod on the left (its front at TURRETFX01) and the
    two-rail Longbow Hellfire launcher on the right (the noses at TURRETFX02). Groups: 40 / 41 the Hellfires."""
    # ---- Stinger pod (left)
    yc, zc, xf = FX01.y, FX01.z, FX01.x
    xr = xf - 1.78
    b.box(((xf - 0.02 + xr) / 2, yc, zc), (xf - 0.02 - xr, POD_W, POD_W))
    # front frame and the four tube openings
    b.box((xf - 0.035, yc, zc), (0.03, POD_W + 0.03, POD_W + 0.03))
    for dy in (-0.112, 0.112):
        for dz in (-0.112, 0.112):
            b.cyl((xf - 0.03, yc + dy, zc + dz), (xf, yc + dy, zc + dz), 0.080, seg=10, paint=PAINT_BODY)
            b.cyl((xf - 0.004, yc + dy, zc + dz), (xf + 0.002, yc + dy, zc + dz), 0.064, seg=10, paint=PAINT_BLACK)
    # rear electronics box and the arm from the trunnion
    b.box((xr - 0.13, yc - 0.03, zc - 0.02), (0.26, 0.32, 0.32))
    b.box((EL.x + 0.18, (EL.y + 0.48 + yc - POD_W / 2) / 2, EL.z - 0.01),
          (0.66, yc - POD_W / 2 - EL.y - 0.48 + 0.02, 0.26))
    b.cyl((EL.x, EL.y + 0.46, EL.z), (EL.x, EL.y + 0.74, EL.z), 0.12, seg=10, paint=PAINT_METAL)
    # ---- Hellfire launcher (right)
    yc, zc, xf = FX02.y, FX02.z, FX02.x
    sp = -0.76                                       # inboard face of the missiles' rails (y)
    b.box((EL.x + 0.52, EL.y + sp + 0.04, zc), (1.55, 0.08, 0.70))          # spine
    b.box((EL.x + 0.18, (EL.y - 0.48 + EL.y + sp + 0.06) / 2, EL.z - 0.01),
          (0.66, abs(sp + 0.06 + 0.48), 0.26))                                # arm
    b.cyl((EL.x, EL.y - 0.74, EL.z), (EL.x, EL.y - 0.46, EL.z), 0.12, seg=10, paint=PAINT_METAL)
    rail_y0, rail_y1 = EL.y + sp, yc - 0.09
    for rz in (0.29, 0.0):
        b.box((EL.x + 0.50, (rail_y0 + rail_y1) / 2, zc + rz), (1.40, rail_y0 - rail_y1, 0.05), PAINT_METAL)
    b.box((EL.x + 0.50, (rail_y0 + rail_y1 - 0.02) / 2, zc + 0.33), (1.46, rail_y0 - rail_y1 + 0.06, 0.04))
    for k, dz in enumerate((0.155, -0.155)):
        b.group = 40 + k
        z, xn = zc + dz, xf
        xt = xn - 1.63
        b.cyl((xt, yc, z), (xn - 0.24, yc, z), MIS_R, seg=12)
        b.cyl((xn - 0.24, yc, z), (xn - 0.07, yc, z), MIS_R, MIS_R * 0.68, seg=12)
        b.cyl((xn - 0.07, yc, z), (xn, yc, z), MIS_R * 0.68, 0.025, seg=12)
        # tail fins and the canards behind the seeker
        for ang in (0.785, 2.356):
            for xx, ll, hh in ((xt + 0.13, 0.24, 0.38), (xn - 0.44, 0.12, 0.30)):
                fin(b, (xx, yc, z), ll, hh, ang)
        # hanger lugs to the rail above
        for xx in (xt + 0.45, xt + 1.05):
            b.box((xx, yc, z + 0.13), (0.07, 0.06, 0.05), PAINT_METAL)
    b.group = 0


# ============================================================================================ team colour
def housecolor_parts():
    """Team colour (meshes named HOUSECOLOR*), big solid areas where Generals puts them: a stripe along the side
    armour (one piece per tile, same face group as its tile, so a lost tile takes its piece along), a band across the
    rear and the glacis (HOUSECOLOR01); a stripe across the roof, the VS-17 air recognition panel and the bags and
    tarps in the roof racks (HOUSECOLOR02); the Stinger pod's front sleeve and top stripe and the Hellfire launcher's
    top cover (HOUSECOLOR04, elevating); the 30 mm barrel's muzzle end, a sleeve band and the gun housing's side boards
    (HOUSECOLOR03, elevating)."""
    hc01 = Builder("HOUSECOLOR01")
    for s in (1, -1):
        for k in range(len(TILE_X) - 2):
            hc01.group = (10 if s > 0 else 20) + k
            x0, x1 = TILE_X[k] + 0.03, TILE_X[k + 1] - 0.03
            ya, yb = sorted((s * (HW + 0.07), s * (HW + 0.085)))
            hc01.prism_y([(x0, HC_Z[0]), (x1, HC_Z[0]), (x1, HC_Z[1]), (x0, HC_Z[1])], ya, yb, PAINT_BODY)
    hc01.group = 0
    hc01.box((X_REAR - 0.008, 0.0, 1.73), (0.016, 1.56, 0.22), PAINT_BODY)
    gz = glacis_z
    hc01.prism_y([(3.12, gz(3.12) - 0.005), (3.36, gz(3.36) - 0.005), (3.36, gz(3.36) + 0.014),
                  (3.12, gz(3.12) + 0.014)], -1.10, 1.10, PAINT_BODY)
    hc02 = Builder("HOUSECOLOR02")
    hc02.box((0.13, 0.0, ROOF + 0.008), (0.36, 2.22, 0.016), PAINT_BODY)            # roof stripe
    hc02.box((1.63, 0.38, ROOF + 0.008), (0.48, 0.92, 0.016), PAINT_TARP)         # VS-17 panel
    for s in (1, -1):
        yc = s * 1.11
        bot = [(x, yc + y) for x, y in outline([(-0.40, 0.0), (-0.40, 0.10), (-1.25, 0.10), (-1.25, 0.0)])]
        top = [(x, yc + y) for x, y in outline([(-0.44, 0.0), (-0.44, 0.08), (-1.21, 0.08), (-1.21, 0.0)])]
        hc02.plan_z(bot, ROOF + 0.005, top, ROOF + 0.19, PAINT_TARP)
        hc02.cyl((-1.55, yc - 0.10, ROOF + 0.10), (-1.55, yc + 0.10, ROOF + 0.10), 0.09, seg=8, paint=PAINT_TARP)
        hc02.cyl((-2.45, yc - 0.10, ROOF + 0.10), (-2.45, yc + 0.10, ROOF + 0.10), 0.09, seg=8, paint=PAINT_TARP)
        hc02.box((-2.00, yc, ROOF + 0.08), (0.42, 0.20, 0.15), PAINT_TARP)
    hc04 = Builder("HOUSECOLOR04")
    xf, yc, zc = FX01
    hc04.box((xf - 0.335, yc, zc), (0.57, POD_W + 0.024, POD_W + 0.024), PAINT_BODY)            # front sleeve
    hc04.box((xf - 1.16, yc, zc + POD_W / 2 + 0.008), (1.08, 0.18, 0.016), PAINT_BODY)          # top stripe
    rail_y0, rail_y1 = EL.y - 0.76, FX02.y - 0.09
    hc04.box((EL.x + 0.50, (rail_y0 + rail_y1 - 0.02) / 2, FX02.z + 0.358), (1.40, rail_y0 - rail_y1 + 0.02, 0.016),
             PAINT_BODY)
    hc03 = Builder("HOUSECOLOR03")
    hc03.cyl(el(0.72, 0, -0.03), el(0.86, 0, -0.03), 0.106, seg=10)
    hc03.cyl(el(1.62, 0, -0.03), el(2.02, 0, -0.03), 0.068, seg=10)          # the barrel's last 0.6 m
    hc03.cyl(el(2.02, 0, -0.03), el(2.22, 0, -0.03), 0.085, seg=10)
    hc03.cyl(el(2.22, 0, -0.03), el(2.225, 0, -0.03), 0.06, seg=10)
    ya, yb = EL.y - 0.292, EL.y - 0.28
    hc03.prism_y([(EL.x - 0.30, EL.z - 0.14), (EL.x + 0.30, EL.z - 0.14), (EL.x + 0.30, EL.z + 0.16),
                  (EL.x - 0.30, EL.z + 0.16)], ya, yb)
    ya, yb = EL.y + 0.33, EL.y + 0.342
    hc03.prism_y([(EL.x - 0.21, EL.z - 0.13), (EL.x + 0.11, EL.z - 0.13), (EL.x + 0.11, EL.z + 0.08),
                  (EL.x - 0.21, EL.z + 0.08)], ya, yb)
    return hc01, hc02, hc03, hc04


# ============================================================================================ export helpers
def merged(objs_tr, name, bone, kind, texture):
    """One mesh from several objects (each with an extra transform), as w3dwrite takes it."""
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for o, tr in objs_tr:
        d = rmlib.mesh_data(o, tr)
        base = len(md["verts"])
        for k in ("verts", "normals", "uvs"):
            md[k] += d[k]
        md["tris"] += [(a + base, b + base, c + base) for a, b, c in d["tris"]]
    md.update(name=name, bone=bone, kind=kind, texture=texture)
    return md


def write(path, name, pivots, parts):
    """parts: (name, bone, kind, texture, [(object, transform or None), ...])."""
    meshes = [merged(objs, n, bone, kind, tex) for n, bone, kind, tex, objs in parts]
    return w3dwrite.write(path, name, pivots, meshes)


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-mshorad")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    ch = Builder("CHASSIS")
    hull(ch)
    armour_tiles(ch)
    suspension(ch)
    fixed_wheels(ch)
    radars(ch)
    sensor_head(ch)
    tires = []
    for i, (ax, s) in enumerate(((AXLES[0], 1), (AXLES[0], -1), (AXLES[3], 1), (AXLES[3], -1))):
        t = Builder(f"TIRE0{i + 1}")
        wheel(t, ax, s)
        tires.append(t)
    tb = Builder("TURRET")
    turret_base(tb)
    cr = Builder("CRADLE")
    cradle(cr)
    la = Builder("LAUNCHERS")
    launchers(la)
    hc01, hc02, hc03, hc04 = housecolor_parts()
    # bake order = mshorad_paint's OBJ_* ids
    body = [b.to_object(M, cleanup=False) for b in [ch] + tires + [tb, cr, la, hc01, hc02, hc03, hc04]]

    rmlib.atlas_unwrap(body)
    maps = rmlib.bake(body, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=16.0)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=0.0, roof=ROOF, spon=SPON, hw=HW, lw=LW, x_rear=X_REAR, x_nose=X_NOSE,
               glacis=list(GLACIS), wheel_r=WHEEL_R, wheel_w=WHEEL_W, wheel_z=WHEEL_Z, wheel_y=WHEEL_Y, axles=AXLES,
               tile_x=TILE_X, hc_z=list(HC_Z), t0=list(T0), el=list(EL), fx01=list(FX01),
               fx02=list(FX02), fx03=list(FX03), lz=[list(v) for v in LZ], rear_radar=list(REAR_RADAR),
               pod_w=POD_W, base_top=BASE_TOP)
    np.savez_compressed(os.path.join(out_prev, "bake.npz"), geo=json.dumps(geo), **maps)
    tex = {
        "RM_MShorad": mshorad_paint.paint(maps, geo, "new")[0],
        "RM_MShorad_D": mshorad_paint.paint(maps, geo, "damaged")[0],
        "RM_MShorad_D1": mshorad_paint.paint(maps, geo, "hulk")[0],
        "RM_MShoradHC": mshorad_paint.paint(maps, geo, "hc")[0],
        "RM_MShoradHC_D": mshorad_paint.paint(maps, geo, "hc_damaged")[0],
    }
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)
    for k in ("ao", "aoshort", "light", "mask", "noise"):
        rmlib.save_png(os.path.join(out_prev, "bake_" + k + ".png"), np.clip(maps[k], 0, 1))

    rmlib.smooth_by_angle(body, 35.0)
    by = {o.name: o for o in body}
    turret_objs = [by["TURRET"], by["CRADLE"], by["LAUNCHERS"], by["HOUSECOLOR03"], by["HOUSECOLOR04"]]
    elev = {"CRADLE", "LAUNCHERS", "HOUSECOLOR03", "HOUSECOLOR04"}
    ELg = EL * S

    def pitch(deg):
        """Elevating parts turned about the trunnion axis (front up for deg > 0), in game units."""
        return Matrix.Translation(ELg) @ Matrix.Rotation(math.radians(-deg), 4, "Y") @ Matrix.Translation(-ELg)

    report = []

    # ---- the vehicle (intact, damaged): hull, the four wheels on their bones, team colour; the hidden RIwP copy
    def vehicle(path, name, pivots, chassis, hc01, chassis_bone, texture, hc_texture):
        rest = pitch(45.0)
        parts = [("CHASSIS" if chassis_bone == "CHASSIS" else "CHASSIS01", chassis_bone, "body", texture,
                  [(chassis, None)])]
        for i in range(4):
            parts.append((f"TIRE0{i + 1}", f"TIRE0{i + 1}", "body", texture, [(by[f"TIRE0{i + 1}"], None)]))
        parts.append(("HOUSECOLOR01", "HOUSECOLOR01", "housecolor", hc_texture, [(hc01, None)]))
        parts.append(("HOUSECOLOR02", "HOUSECOLOR02", "housecolor", hc_texture, [(by["HOUSECOLOR02"], None)]))
        parts.append(("TURRET01", "FIREPOINT01", "body", texture,
                      [(o, rest if o.name in elev else None) for o in turret_objs]))
        return write(path, name, pivots, parts)

    n = vehicle(os.path.join(out_w3d, "avavnger.w3d"), "AVAVNGER", orig["AVAVNGER"].pivots, by["CHASSIS"],
                by["HOUSECOLOR01"], "CHASSIS01", "RM_MShorad.tga", "RM_MShoradHC.tga")
    report.append(("avavnger", n))
    ch_d = rmlib.copy_object(by["CHASSIS"], "CHASSIS_D")
    rmlib.drop_groups(ch_d, {13, 22, 52})          # two armour tiles and the left rear radar gone
    hc_d = rmlib.copy_object(by["HOUSECOLOR01"], "HOUSECOLOR01_D")
    rmlib.drop_groups(hc_d, {13, 22})
    n = vehicle(os.path.join(out_w3d, "avavnger_d.w3d"), "AVAVNGER_D", orig["AVAVNGER_D"].pivots, ch_d, hc_d, "CHASSIS",
                "RM_MShorad_D.tga", "RM_MShoradHC_D.tga")
    report.append(("avavnger_d", n))

    # ---- the weapon turret object: model origin = the vehicle's FIREPOINT01
    to_g = Matrix.Translation(-FIREPOINT)

    def turret_model(path, name, pivots, launch_obj, barrel_bone, hc4_bone, texture, hc_texture):
        parts = [("TURRET01", "TURRET01", "body", texture, [(by["TURRET"], to_g)]),
                 ("TURRETEL01", "TURRETEL01", "body", texture, [(by["CRADLE"], to_g)]),
                 (barrel_bone, barrel_bone, "body", texture, [(launch_obj, to_g)]),
                 (hc4_bone, hc4_bone, "housecolor", hc_texture, [(by["HOUSECOLOR04"], to_g)]),
                 ("HOUSECOLOR03", "HOUSECOLOR03", "housecolor", hc_texture, [(by["HOUSECOLOR03"], to_g)])]
        return write(path, name, pivots, parts)

    n = turret_model(os.path.join(out_w3d, "avavnger_g.w3d"), "AVAVNGER_G", orig["AVAVNGER_G"].pivots,
                     by["LAUNCHERS"], "BARREL01", "HOUSECOLOR04", "RM_MShorad.tga", "RM_MShoradHC.tga")
    report.append(("avavnger_g", n))
    la_d = rmlib.copy_object(by["LAUNCHERS"], "LAUNCHERS_D")
    rmlib.drop_groups(la_d, {41})                  # the lower Hellfire is gone
    n = turret_model(os.path.join(out_w3d, "avavnger_gd.w3d"), "AVAVNGER_GD", orig["AVAVNGER_GD"].pivots,
                     la_d, "BARREL", "HOUSECOLOR02", "RM_MShorad_D.tga", "RM_MShoradHC_D.tga")
    report.append(("avavnger_gd", n))

    # ---- hulk (DeadAvengerHulk): the hull on the original's tilted CHASSIS01, three wheels on its wheel bones (the
    # front left one is gone), the burnt turret on TURRET12 with its launchers drooping; no team colour
    tex_h = "RM_MShorad_D1.tga"
    ch_h = rmlib.copy_object(by["CHASSIS"], "CHASSIS_H")
    hulk_drop = {11, 12, 15, 21, 23, 24, 32, 50, 53}
    rmlib.drop_groups(ch_h, hulk_drop)
    hc_h = rmlib.copy_object(by["HOUSECOLOR01"], "HOUSECOLOR01_H")
    rmlib.drop_groups(hc_h, hulk_drop)
    hulk_ch = wmat(hpiv["CHASSIS01"]) @ wmat(piv["CHASSIS01"]).inverted()
    hulk_tu = wmat(hpiv["TURRET12"]) @ Matrix.Translation(FIREPOINT).inverted()
    la_h = rmlib.copy_object(by["LAUNCHERS"], "LAUNCHERS_H")
    rmlib.drop_groups(la_h, {40, 41})
    droop = pitch(-8.0)
    parts = [("CHASSIS01", "CHASSIS01", "body", tex_h,
              [(ch_h, hulk_ch), (hc_h, hulk_ch), (by["HOUSECOLOR02"], hulk_ch)])]
    for bone, tire in (("02", "TIRE02"), ("03", "TIRE03"), ("04", "TIRE04")):
        parts.append((bone, bone, "body", tex_h, [(by[tire], wmat(hpiv[bone]) @ wmat(piv[tire]).inverted())]))
    parts.append(("TURRET12", "TURRET12", "body", tex_h,
                  [(by["TURRET"], hulk_tu), (by["CRADLE"], hulk_tu @ droop), (la_h, hulk_tu @ droop),
                   (by["HOUSECOLOR03"], hulk_tu @ droop), (by["HOUSECOLOR04"], hulk_tu @ droop)]))
    n = write(os.path.join(out_w3d, "avavnger_d1.w3d"), "AVAVNGER_D1", orig["AVAVNGER_D1"].pivots, parts)
    report.append(("avavnger_d1", n))

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-mshorad.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "mshorad.blend"))


main()
