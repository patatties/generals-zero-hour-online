"""ZBL-08 (Type 08) 8x8 wheeled armoured personnel carrier for the realism mod: replaces the look of the China Troop
crawler (model NVTCrawler in Zero Hour) and of the Infantry general's Assault troop crawler (NVTClrI, "ZBL-08
Assault").

    blender -b --factory-startup --python troopcrawler.py -- --orig <dir with nvtcrawler*.w3d, nvtclri*.w3d>
            --out <dir> [--size 2048] [--samples 48]

Writes <out>/Art/W3D/nvtcrawler.w3d, nvtcrawler_d.w3d (REALLYDAMAGED and RUBBLE), nvtcrawler_d1.w3d (the hulk
ChinaVehicleTroopCrawlerDeadHull), nvtcrawler_d2..d5.w3d (four loose wheels: plain meshes without bones, as EA's;
OCL_ChinaVehicleTroopCrawlerDie and the Listening outpost's death OCL throw them), nvtclri.w3d, nvtclri_d.w3d and
nvtclri_d1.w3d (the Assault crawler and its hulk), textures <out>/Art/Textures/RM_Zbl08*.dds (troop crawler) and
RM_Zbl08A*.dds (Assault: its own bake, so the add-on kit's shadows stay off the plain crawler), the report
<out>/build-report-troopcrawler.txt and previews (texture PNGs, bake npz, troopcrawler.blend) in
<out>/preview-troopcrawler. The W3D files keep the original names and bones (read from --orig at build time and
written back unchanged). Visual only: no INI changes.

What the INI does with the model (ChinaVehicleTroopCrawler, Nuke_, Tank_, Infa_ = NVTClrI; the ...Empty and CINE_
copies draw NVTCrawler with W3DTankDraw): W3DTruckDraw, the eight wheel bones WHEEL01-08 spin (front to rear: left
01, 02, 04, 03, right 08, 07, 06, 05; the front two pairs also steer and all bob with the suspension), so each wheel
is its own mesh WHEELnn on its bone (EA's names). No sub-object is shown or hidden and there is no animation. The
transport exits are EXITSTART/EXITEND01 (rear door) and 02/03 (both sides, half way along), IRFX01 is where the
sonar (stealth detection) pulse starts, FLAG, TREADFX01-04 (dust), SMOKE01-05 (_D, _D1). Team colour: one mesh
HOUSECOLOR on bone HOUSECOLOR (no number). NVTClrI has the same layout with the hull bone "GENERALS MOD" (a space in
the name) instead of BOX01, IRFX01 low on the left side and FIREPOINT01-11 (where the riders' shots start: the
Assault crawler lets its passengers fire). Both hulks (_D1) have BOX01 sunk 3.26 units and rolled, and four wheels
(02, 04, 06, 08) knocked askew; our hulk parts follow those bones.

Built in metres, x forward, y left, z up, origin on the ground at the model origin (world = S * metres), after the
ZBL-08: hull 8.0 m long, 3.04 m wide, roof 2.18 m, the long shallow upper glacis with the folded trim vane (it
swims), driver front left, engine front right (roof grille, exhaust on the right side), a big rear door between two
water-jet housings, roof hatches over the troop compartment; here with a 12.7 mm remote weapon station on the roof
(the APC fit; the crawler has no weapon, so no 30 mm turret) and an IR / laser-warning sensor mast at IRFX01.
The Assault version adds bolted add-on armour on the sides, armoured parapets with firing slits round the rear roof
(where the riders fire from), bar armour on the nose and a four-horn loudspeaker array (its propaganda aura).

S = 4.6 game units per metre. The scale rule S = 4.57 * (D / 7) ^ -0.3 gives 4.39 for the 8.0 m hull; 4.6 (+5 %,
inside the +-10 % band) because the wheel bones are fixed: EA's wheel centres are 3.12 units up (so the tyres are
0.68 m in radius: 1.36 m, chunky; the real ones about 1.25 m) and the axles 7.23 / 11.37 / 7.23 units apart, so the
wheelbase is 5.61 m (at 4.39 it would be 5.88 m; the real ZBL-08's is about 5.3 m: a little stretched). The hull is
36.8 units long (EA's 44.4) and 14 wide (EA's 17). The wheel bones are not on the tyres' centre line (EA's left
bones are at the tyres' outer faces, the right ones at their inner faces, y +8.2 / -5.5); the tyres are drawn at
the ZBL-08's track (centres 1.24 m out) on those bones, so they spin about the right axis; when the front wheels
steer they swing about the bone, a little off centre (EA's do the same).
"""
import argparse, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
sys.path.insert(0, HERE)
import rmlib  # noqa: E402
import troopcrawler_paint as tp  # noqa: E402
import w3dwrite  # noqa: E402
import dds  # noqa: E402
from rmlib import (Builder, outline, PAINT_BODY, PAINT_RUBBER, PAINT_METAL, PAINT_GLASS, PAINT_BLACK,  # noqa: E402
                   PAINT_GRILLE, PAINT_TARP, PAINT_LIGHT)
import w3d  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--orig", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--size", type=int, default=2048)
ap.add_argument("--samples", type=int, default=48)
args = ap.parse_args(argv)

S = 4.6                     # game units per metre (see the docstring)
M = Matrix.Scale(S, 4)

NAMES = ("NVTCRAWLER", "NVTCRAWLER_D", "NVTCRAWLER_D1", "NVTCRAWLER_D2", "NVTCRAWLER_D3", "NVTCRAWLER_D4",
         "NVTCRAWLER_D5", "NVTCLRI", "NVTCLRI_D", "NVTCLRI_D1")
orig = {n: w3d.W3D(os.path.join(args.orig, f"{n.lower()}.w3d")) for n in NAMES}
PIV = {n: {p["name"]: p for p in orig[n].pivots} for n in NAMES}
piv = PIV["NVTCRAWLER"]
apiv = PIV["NVTCLRI"]


def wvec(p):
    return Vector(p["wt"])


def wmat(p):
    x, y, z, w = p["wq"]
    return Matrix.Translation(Vector(p["wt"])) @ Quaternion((w, x, y, z)).to_matrix().to_4x4()


def bone_m(table, name):
    return wvec(table[name]) / S


# ============================================================================================ dimensions (m)
LEFT_WHEELS = ("WHEEL01", "WHEEL02", "WHEEL04", "WHEEL03")       # front to rear
RIGHT_WHEELS = ("WHEEL08", "WHEEL07", "WHEEL06", "WHEEL05")
WX = [bone_m(piv, n).x for n in LEFT_WHEELS]                     # axle positions, front to rear
WZ = bone_m(piv, "WHEEL01").z                                    # wheel centre height = tyre radius
WHEEL_R = WZ
WHEEL_Y, WHEEL_W = 1.24, 0.50                                    # tyre centre (|y|) and width
RIM_R = 0.40
ARCH_R = 0.74                                                    # wheel arch radius in the side skirts

BELLY = 0.42
LW = 0.92                   # lower hull half width (between the wheels)
SPON = 1.44                 # underside of the upper hull (over the tyres; tyre tops at 1.36)
HW = 1.52                   # upper hull half width (vertical sides)
SIDE_TOP = 1.92             # top of the vertical side; the shoulder slopes in from here
ROOF = 2.18
ROOF_HW = 1.32
X_REAR = -4.28
X_ROOF_F = 1.50             # front edge of the flat roof; the upper glacis runs down from here
GLACIS_LOW = (3.56, 1.30)
X_NOSE = 3.74
SKIRT_Y0, SKIRT_Y1, SKIRT_Z = 1.46, 1.52, 0.86
SLOPE = math.atan2(ROOF - GLACIS_LOW[1], GLACIS_LOW[0] - X_ROOF_F)
LEAN = (HW - ROOF_HW) / (ROOF - SIDE_TOP)                        # shoulder: metres inwards per metre up

RWS = (-0.05, -0.22)        # remote weapon station ring centre (x, y)
IRFX = bone_m(piv, "IRFX01")                                     # sensor mast head
AIRFX = bone_m(apiv, "IRFX01")                                   # the Assault crawler's (low on the left side)
FP = {k: bone_m(apiv, f"FIREPOINT{k:02d}") for k in range(1, 12)}

# face groups (variants drop some)
G_SKIRT_L, G_SKIRT_R, G_VANE, G_LIGHT_L, G_LIGHT_R, G_SMOKE_L, G_SMOKE_R = 1, 2, 3, 4, 5, 6, 7
G_STEP_L, G_STEP_R, G_ANT, G_IR, G_BARREL, G_BOX_L, G_BOX_R, G_HOLE = 8, 9, 10, 11, 12, 13, 14, 15
G_APP_L, G_APP_R = (20, 21, 22, 23, 24), (25, 26, 27, 28, 29)   # Assault: add-on armour panels, front to rear
G_HORN = (30, 31, 32, 33)
G_CAGE, G_PARA_L, G_PARA_R, G_PARA_B, G_SPK = 34, 35, 36, 37, 38
G_TYRE, G_RIM, G_HUB = 40, 41, 42
APP_X = [(1.95, 2.95), (0.30, 1.85), (-1.25, 0.20), (-2.75, -1.35), (-4.15, -2.85)]   # add-on armour panels


def glacis_z(x):
    return ROOF - (x - X_ROOF_F) * math.tan(SLOPE)


# ============================================================================================ hull
def ring(x, zt, zb=SPON):
    """Upper hull cross-section at x with the roof (or glacis) at zt: vertical sides, sloped shoulders."""
    zs = min(SIDE_TOP, zt - 0.04)
    f = (zt - zs) / (ROOF - SIDE_TOP)
    rw = HW - (HW - ROOF_HW) * f
    return [(x, HW, zb), (x, HW, zs), (x, rw, zt), (x, -rw, zt), (x, -HW, zs), (x, -HW, zb)]


def low(x, zb):
    return [(x, LW, SPON), (x, LW, zb + 0.25), (x, 0.42, zb), (x, -0.42, zb), (x, -LW, zb + 0.25), (x, -LW, SPON)]


def arch_z(x):
    """Bottom edge of the side skirt at x: SKIRT_Z, cut up round each wheel (arch radius ARCH_R)."""
    z = SKIRT_Z
    for wx in WX:
        d = abs(x - wx)
        if d < ARCH_R:
            z = max(z, WZ + math.sqrt(ARCH_R * ARCH_R - d * d))
    return min(z, SPON - 0.015)


def skirt_xs():
    xs = {X_REAR + 0.02, 3.12}
    for wx in WX:
        for k in range(-7, 8):
            xs.add(wx + ARCH_R * math.sin(k / 7 * math.pi / 2) * 1.0)
    for x in np.arange(X_REAR + 0.02, 3.12, 0.45):
        xs.add(float(x))
    return sorted(x for x in xs if X_REAR + 0.02 <= x <= 3.12)


def hull(b, assault=False):
    # upper hull: vertical sides over the wheels, sloped shoulders, the flat roof, the long upper glacis
    b.loft([ring(X_REAR, ROOF - 0.07), ring(X_REAR + 0.07, ROOF), ring(X_ROOF_F, ROOF),
            ring(2.109, glacis_z(2.109)), ring(3.12, glacis_z(3.12))])
    # lower hull between the wheels: the V belly, swept up at both ends
    b.loft([low(-4.20, 0.80), low(-3.90, BELLY), low(2.75, BELLY), low(3.14, 0.80)])
    # nose: the full-width bow block under the glacis (headlights, tow hooks, the lower trim-vane hinge)
    b.prism_y([(3.12, 0.78), (3.60, 0.78), (X_NOSE, 0.94), (X_NOSE, 1.20), (3.60, 1.28), (3.12, glacis_z(3.12))],
              -HW, HW)
    # rear fenders behind the last wheels (close the wheel wells)
    b.prism_y([(X_REAR, 0.86), (-3.96, 0.86), (-3.96, SPON + 0.01), (X_REAR, SPON + 0.01)], -(SKIRT_Y0 + 0.01),
              SKIRT_Y0 + 0.01)
    # side skirts with the wheel arches (one strip per side, its bottom edge following the arches)
    for s in (1, -1):
        b.group = G_SKIRT_L if s > 0 else G_SKIRT_R
        ya, yb = s * SKIRT_Y0, s * SKIRT_Y1
        rings = []
        for x in skirt_xs():
            zb = arch_z(x)
            rings.append([(x, ya, zb), (x, yb, zb), (x, yb, SPON + 0.005), (x, ya, SPON + 0.005)])
        b.loft(rings)
        b.group = 0
    a = SLOPE
    gz = glacis_z
    # driver's hatch (front left) with three periscopes facing forward
    b.cyl((1.95, 0.62, gz(1.95) - 0.02), (1.95, 0.62, gz(1.95) + 0.10), 0.34, seg=14)
    b.cyl((1.95, 0.62, gz(1.95) + 0.10), (1.95, 0.62, gz(1.95) + 0.15), 0.27, seg=12)
    for dy in (-0.17, 0.0, 0.17):
        b.box((2.34, 0.62 + dy, gz(2.34) + 0.07), (0.08, 0.14, 0.10), PAINT_GLASS, rot_z=dy * 1.2)
    # engine (front right): the big air grille on the glacis, an access plate behind it, the exhaust on the right side
    b.box((2.30, -0.80, gz(2.30) + 0.02), (0.95, 0.86, 0.04), PAINT_GRILLE, rot_y=a)
    b.box((1.20, -0.75, ROOF + 0.012), (0.50, 0.80, 0.025))
    b.box((2.05, -(HW + 0.07), 1.68), (0.62, 0.14, 0.30))
    b.box((2.05, -(HW + 0.145), 1.68), (0.52, 0.012, 0.22), PAINT_GRILLE)
    # folded trim vane on the lower glacis, with its hinge arms
    b.group = G_VANE
    b.box((3.20, 0.0, gz(3.20) + 0.05), (0.70, 2.70, 0.07), rot_y=a)
    for s in (1, -1):
        b.box((2.86, s * 1.18, gz(2.86) + 0.08), (0.16, 0.10, 0.10), PAINT_METAL, rot_y=a)
    b.group = 0
    for s in (1, -1):
        # headlights in brush guards on the bow corners
        b.group = G_LIGHT_L if s > 0 else G_LIGHT_R
        b.box((X_NOSE + 0.04, s * 1.18, 1.08), (0.10, 0.34, 0.18))
        b.box((X_NOSE + 0.095, s * 1.18, 1.08), (0.012, 0.28, 0.12), PAINT_LIGHT)
        for dz in (-0.12, 0.12):
            b.box((X_NOSE + 0.17, s * 1.18, 1.08 + dz), (0.03, 0.40, 0.03), PAINT_METAL)
        for dy in (-0.19, 0.19):
            b.box((X_NOSE + 0.11, s * 1.18 + dy, 1.08), (0.15, 0.03, 0.27), PAINT_METAL)
        b.group = 0
        # tow hooks front and rear
        b.box((X_NOSE + 0.06, s * 0.55, 0.88), (0.16, 0.12, 0.14), PAINT_METAL)
        b.box((X_REAR - 0.06, s * 0.70, 0.98), (0.16, 0.12, 0.14), PAINT_METAL)
        # smoke grenade launchers on the front shoulders, four tubes each
        b.group = G_SMOKE_L if s > 0 else G_SMOKE_R
        b.box((1.35, s * 1.32, ROOF + 0.06), (0.40, 0.28, 0.12), rot_z=s * 0.45)
        for k in range(4):
            px, py = 1.24 + 0.075 * k, s * (1.24 + 0.05 * k)
            b.cyl((px, py, ROOF + 0.10), (px + 0.16, py + s * 0.10, ROOF + 0.26), 0.05, seg=6, paint=PAINT_METAL)
        b.group = 0
        # side step under the side exit (EXITSTART02/03, half way along) and grab handles above it
        b.group = G_STEP_L if s > 0 else G_STEP_R
        ya, yb = sorted((s * (SKIRT_Y0 - 0.02), s * (SKIRT_Y1 + 0.08)))
        b.prism_y([(-0.80, 0.52), (-0.02, 0.52), (-0.02, 0.62), (-0.80, 0.62)], ya, yb, PAINT_METAL)
        b.box((-0.41, s * (SKIRT_Y1 + 0.03), 0.74), (0.04, 0.06, 0.24), PAINT_METAL)
        b.group = 0
        b.box((-0.75, s * (HW + 0.04), 1.80), (0.04, 0.06, 0.20), PAINT_METAL)
        b.box((-0.07, s * (HW + 0.04), 1.80), (0.04, 0.06, 0.20), PAINT_METAL)
        b.box((-0.41, s * (HW + 0.07), 1.80), (0.72, 0.03, 0.03), PAINT_METAL)
        # vision blocks along the troop compartment sides
        for x in (-1.40, -2.35, -3.30):
            b.box((x, s * (HW + 0.01), 1.80), (0.20, 0.03, 0.09), PAINT_GLASS)
        # stowage boxes on the rear fenders
        b.group = G_BOX_L if s > 0 else G_BOX_R
        b.box((-4.12, s * 1.20, SPON + 0.16), (0.28, 0.56, 0.30))
        b.group = 0
        # tail lights, water-jet housings either side of the door
        b.box((X_REAR - 0.02, s * 1.30, 2.00), (0.05, 0.16, 0.10), PAINT_LIGHT)
        b.box((X_REAR - 0.12, s * 0.80, 0.98), (0.22, 0.46, 0.40))
        b.cyl((X_REAR - 0.23, s * 0.80, 0.98), (X_REAR - 0.25, s * 0.80, 0.98), 0.15, seg=12, paint=PAINT_BLACK)
        # roof: the two troop hatches over the rear compartment, side by side
        for hx in (-2.05, -3.30):
            b.box((hx, s * 0.52, ROOF + 0.03), (0.82, 0.70, 0.06))
            b.box((hx, s * 0.52, ROOF + 0.07), (0.10, 0.56, 0.03), PAINT_METAL)
        # lifting eyes on the roof corners
        for lx in (1.30, -4.05):
            b.box((lx, s * 1.12, ROOF + 0.04), (0.10, 0.04, 0.08), PAINT_METAL)
        # whip antenna stubs (rear corners)
        b.group = G_ANT
        b.cyl((-3.85, s * 1.02, ROOF), (-3.85, s * 1.02, ROOF + 0.16), 0.05, seg=6, paint=PAINT_METAL)
        b.cyl((-3.85, s * 1.02, ROOF + 0.16), (-3.62, s * 1.02, ROOF + 1.10), 0.012, seg=4, paint=PAINT_BLACK)
        b.group = 0
    # commander's hatch (left, behind the driver) with a ring of periscopes
    b.cyl((0.80, 0.55, ROOF - 0.01), (0.80, 0.55, ROOF + 0.12), 0.34, seg=14)
    b.cyl((0.80, 0.55, ROOF + 0.12), (0.80, 0.55, ROOF + 0.19), 0.27, seg=12)
    for ang in (-1.0, -0.35, 0.35, 1.0, 1.6):
        b.box((0.80 + 0.38 * math.cos(ang), 0.55 + 0.38 * math.sin(ang), ROOF + 0.07), (0.09, 0.15, 0.10),
              PAINT_GLASS, rot_z=ang)
    # rear door with a vision block, its handle and hinges; the tow pintle
    b.box((X_REAR - 0.03, 0.0, 1.38), (0.06, 1.04, 1.22))
    b.box((X_REAR - 0.065, 0.0, 1.70), (0.015, 0.20, 0.10), PAINT_GLASS)
    b.box((X_REAR - 0.08, -0.36, 1.30), (0.04, 0.06, 0.24), PAINT_METAL)
    for z in (0.95, 1.80):
        b.box((X_REAR - 0.07, 0.48, z), (0.05, 0.10, 0.16), PAINT_METAL)
    b.box((X_REAR - 0.10, 0.0, 0.72), (0.16, 0.22, 0.14), PAINT_METAL)
    # IR / laser-warning sensor mast on the left roof edge, its head at IRFX01 (the sonar pulse starts there)
    if not assault:
        b.group = G_IR
        b.box((IRFX.x, IRFX.y - 0.06, ROOF + 0.03), (0.24, 0.20, 0.06), PAINT_METAL)
        b.cyl((IRFX.x, IRFX.y - 0.06, ROOF + 0.04), (IRFX.x, IRFX.y - 0.06, IRFX.z - 0.10), 0.045, seg=8,
              paint=PAINT_METAL)
        b.cyl((IRFX.x, IRFX.y - 0.06, IRFX.z - 0.12), (IRFX.x, IRFX.y - 0.06, IRFX.z - 0.06), 0.13, seg=10)
        b.cyl((IRFX.x, IRFX.y - 0.06, IRFX.z - 0.06), (IRFX.x, IRFX.y - 0.06, IRFX.z + 0.05), 0.11, 0.06, seg=10,
              paint=PAINT_GLASS)
        b.group = 0


def rws(b):
    """12.7 mm remote weapon station on the roof: a low armoured base on a ring, the cradle with the heavy machine
    gun, its ammunition box (left) and the sight box (right)."""
    x0, y0 = RWS
    b.cyl((x0, y0, ROOF - 0.01), (x0, y0, ROOF + 0.07), 0.50, seg=16, paint=PAINT_METAL)
    lo = outline([(0.42, 0.0), (0.42, 0.24), (0.28, 0.38), (-0.40, 0.38), (-0.48, 0.26), (-0.48, 0.0)])
    hi = outline([(0.36, 0.0), (0.36, 0.20), (0.24, 0.33), (-0.36, 0.33), (-0.44, 0.22), (-0.44, 0.0)])
    zb, zt = ROOF + 0.07, ROOF + 0.30
    b.plan_z([(x0 + x, y0 + y) for x, y in lo], zb, [(x0 + x, y0 + y) for x, y in hi], zt)
    # cradle and the gun's receiver
    gz = zt + 0.16
    b.box((x0 + 0.02, y0, zt + 0.08), (0.36, 0.20, 0.16), PAINT_METAL)
    b.box((x0 + 0.05, y0, gz), (0.70, 0.17, 0.17))
    b.group = G_BARREL
    b.cyl((x0 + 0.40, y0, gz), (x0 + 0.62, y0, gz), 0.055, seg=8, paint=PAINT_METAL)
    b.cyl((x0 + 0.62, y0, gz), (x0 + 1.42, y0, gz), 0.032, seg=8, paint=PAINT_METAL)
    b.cyl((x0 + 1.42, y0, gz), (x0 + 1.62, y0, gz), 0.055, seg=8)                  # flash hider (red, painted)
    b.cyl((x0 + 1.62, y0, gz), (x0 + 1.625, y0, gz), 0.030, seg=8, paint=PAINT_BLACK)
    b.group = 0
    b.box((x0 - 0.02, y0 + 0.21, gz - 0.02), (0.36, 0.20, 0.24))                   # ammunition box
    b.box((x0 + 0.06, y0 - 0.24, gz + 0.04), (0.34, 0.22, 0.26))                   # sight
    b.box((x0 + 0.235, y0 - 0.20, gz + 0.06), (0.012, 0.10, 0.10), PAINT_GLASS)
    b.box((x0 + 0.235, y0 - 0.30, gz + 0.06), (0.012, 0.06, 0.06), PAINT_GLASS)
    b.box((x0 + 0.12, y0 - 0.24, gz + 0.19), (0.20, 0.24, 0.025))                  # sun shade


def tyre_ring(b):
    """The tyre: a chunky annulus with rounded shoulders, its axis along y, at WHEEL01's place (left front)."""
    seg = 16
    y0, y1 = WHEEL_Y - WHEEL_W / 2, WHEEL_Y + WHEEL_W / 2
    prof = [(WHEEL_R - 0.07, y0), (WHEEL_R, y0 + 0.07), (WHEEL_R, y1 - 0.07), (WHEEL_R - 0.07, y1),
            (RIM_R, y1 - 0.02), (RIM_R, y0 + 0.02)]
    cx, cz = WX[0], WZ
    rings = []
    for r, y in prof + prof[:1]:
        rings.append([(cx + r * math.cos(2 * math.pi * i / seg), y, cz + r * math.sin(2 * math.pi * i / seg))
                      for i in range(seg)])
    b.loft(rings, PAINT_RUBBER, cap_start=False, cap_end=False)


def wheel(b):
    """One wheel at WHEEL01's place (left front; outer face +y): tyre, steel disc rim recessed into it, the
    central tyre-inflation hub. Copies go on the other wheel bones (the right ones turned 180 degrees)."""
    cx, cz = WX[0], WZ
    yo = WHEEL_Y + WHEEL_W / 2
    b.group = G_TYRE
    tyre_ring(b)
    b.group = G_RIM
    b.cyl((cx, yo - 0.10, cz), (cx, yo - 0.05, cz), RIM_R, seg=12)
    b.cyl((cx, yo - 0.05, cz), (cx, yo - 0.01, cz), 0.26, 0.24, seg=12)
    b.group = G_HUB
    b.cyl((cx, yo - 0.01, cz), (cx, yo + 0.06, cz), 0.16, 0.13, seg=10, paint=PAINT_METAL)
    b.box((cx + 0.12, yo + 0.03, cz + 0.11), (0.07, 0.05, 0.07), PAINT_METAL)
    b.group = 0


# ============================================================================================ Assault kit
def assault_kit(b):
    """The Assault crawler's additions: add-on armour on the sides, armoured parapets with firing slits round the rear
    roof (FIREPOINT02-07 along them), bar armour on the nose, the loudspeaker array, the side sensor at IRFX01."""
    for s in (1, -1):
        for k, (x0, x1) in enumerate(APP_X):
            b.group = (G_APP_L if s > 0 else G_APP_R)[k]
            ya, yb = sorted((s * (HW - 0.01), s * (HW + 0.13)))
            prof = [(x0, SPON + 0.02), (x1, SPON + 0.02), (x1 + 0.05, SPON + 0.10), (x1 + 0.05, SIDE_TOP - 0.10),
                    (x1, SIDE_TOP - 0.03), (x0, SIDE_TOP - 0.03)]
            b.prism_y(prof, ya, yb)
            # firing port covers on the rear panels
            if k >= 2:
                for fx in ((x0 + x1) / 2,):
                    b.box((fx, s * (HW + 0.135), 1.66), (0.22, 0.02, 0.16), PAINT_BLACK)
                    b.box((fx, s * (HW + 0.15), 1.77), (0.28, 0.04, 0.04), PAINT_METAL)
        b.group = 0
        # parapet along the roof edge over the troop compartment, firing slits at FIREPOINT02-04 / 05-07
        b.group = G_PARA_L if s > 0 else G_PARA_R
        ya, yb = sorted((s * 1.08, s * 1.30))
        b.prism_y([(-4.18, ROOF - 0.02), (-1.40, ROOF - 0.02), (-1.30, ROOF + 0.22), (-1.40, ROOF + 0.38),
                   (-4.18, ROOF + 0.38)], ya, yb)
        fps = (2, 3, 4) if s > 0 else (5, 6, 7)
        for k in fps:
            b.box((FP[k].x, s * 1.305, ROOF + 0.22), (0.24, 0.02, 0.07), PAINT_BLACK)
            b.box((FP[k].x, s * 1.32, ROOF + 0.29), (0.30, 0.04, 0.03), PAINT_METAL)
        b.group = 0
    # rear parapet wall with a slit (FIREPOINT08 is behind the door: a port in the door, below)
    b.group = G_PARA_B
    b.box((-4.10, 0.0, ROOF + 0.18), (0.16, 2.16, 0.40))
    b.box((-4.185, -0.10, ROOF + 0.22), (0.02, 0.26, 0.07), PAINT_BLACK)
    b.box((X_REAR - 0.07, FP[8].y, FP[8].z), (0.02, 0.22, 0.10), PAINT_BLACK)
    b.group = 0
    # bar armour on the nose: a frame with horizontal slats in front of the bow and the headlights
    b.group = G_CAGE
    xc = X_NOSE + 0.32
    for s in (1, -1):
        b.box((xc, s * 1.42, 1.04), (0.06, 0.06, 0.62), PAINT_METAL)
        b.box((X_NOSE + 0.16, s * 1.42, 0.78), (0.34, 0.05, 0.05), PAINT_METAL)
        b.box((X_NOSE + 0.16, s * 1.42, 1.30), (0.34, 0.05, 0.05), PAINT_METAL)
    for z in (0.80, 0.96, 1.12, 1.28):
        b.box((xc, 0.0, z), (0.04, 2.90, 0.05))
    b.group = 0
    # loudspeaker array on a mast at the rear of the roof: four horns, an amplifier box at the foot
    b.group = G_SPK
    mx, mz = -2.70, ROOF + 0.85
    b.box((mx, 0.0, ROOF + 0.13), (0.44, 0.40, 0.22))
    b.cyl((mx, 0.0, ROOF + 0.24), (mx, 0.0, mz - 0.05), 0.06, seg=8, paint=PAINT_METAL)
    b.box((mx, 0.0, mz), (0.18, 0.80, 0.10), PAINT_METAL)
    b.group = 0
    for k, (dx, sy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        b.group = G_HORN[k]
        d = Vector((dx * 0.55, sy * 0.83, 0.0)).normalized()
        base = Vector((mx + dx * 0.05, sy * 0.34, mz + 0.02))
        b.box(tuple(base), (0.16, 0.16, 0.16), PAINT_METAL)
        b.cyl(tuple(base + d * 0.06), tuple(base + d * 0.22), 0.07, 0.10, seg=10)
        b.cyl(tuple(base + d * 0.22), tuple(base + d * 0.52), 0.10, 0.24, seg=10)
        b.cyl(tuple(base + d * 0.515), tuple(base + d * 0.52), 0.20, seg=10, paint=PAINT_BLACK)
    b.group = 0
    # the sensor on the left side, its head at IRFX01 (out on a bracket from the add-on armour)
    b.group = G_IR
    p = AIRFX
    b.box((p.x, (HW + 0.13 + p.y - 0.08) / 2, p.z), (0.12, p.y - 0.08 - HW - 0.13, 0.08), PAINT_METAL)
    b.box((p.x, p.y - 0.05, p.z), (0.22, 0.10, 0.18))
    b.box((p.x + 0.115, p.y - 0.05, p.z + 0.02), (0.012, 0.07, 0.07), PAINT_GLASS)
    b.group = 0


# ============================================================================================ team colour
def housecolor(b, assault=False):
    """Team colour (one mesh HOUSECOLOR): boards along both sloped shoulders (the full length of the roof), a band
    across the roof between the weapon station and the hatches, the upper panel of the rear door; the Assault crawler
    adds boards on the parapets' outer faces."""
    z0, z1 = SIDE_TOP + 0.025, ROOF - 0.03
    y0 = HW - LEAN * 0.025
    lean = LEAN
    for s in (1, -1):
        ya = lambda z: s * (y0 - lean * (z - z0))
        pts_in = [(-4.18, ya(z0), z0), (X_ROOF_F - 0.02, ya(z0), z0), (X_ROOF_F - 0.02, ya(z1), z1),
                  (-4.18, ya(z1), z1)]
        n = Vector((0.0, s * 1.0, lean)).normalized() * 0.018
        pts_out = [(p[0], p[1] + n.y, p[2] + n.z) for p in pts_in]
        b.loft([pts_in, pts_out], PAINT_BODY)
    b.box((-0.98, 0.0, ROOF + 0.008), (0.42, 2.50, 0.016), PAINT_BODY)              # roof band
    b.box((X_REAR - 0.068, 0.0, 1.86), (0.016, 0.98, 0.20), PAINT_BODY)             # rear door upper panel
    if assault:
        for s in (1, -1):
            b.group = G_PARA_L if s > 0 else G_PARA_R
            ya, yb = sorted((s * 1.30, s * 1.316))
            b.prism_y([(-4.14, ROOF + 0.06), (-1.46, ROOF + 0.06), (-1.46, ROOF + 0.17), (-4.14, ROOF + 0.17)],
                      ya, yb, PAINT_BODY)
        b.group = 0


# ============================================================================================ export
def merged(objs_tr, name, bone, kind, texture):
    md = dict(verts=[], normals=[], uvs=[], tris=[])
    for o, tr in objs_tr:
        d = rmlib.mesh_data(o, tr)
        base = len(md["verts"])
        for k in ("verts", "normals", "uvs"):
            md[k] += d[k]
        md["tris"] += [(a + base, b + base, c + base) for a, b, c in d["tris"]]
    md.update(name=name, bone=bone, kind=kind, texture=texture)
    return md


def build_set(tag, assault):
    """Builders -> objects (game units) of one texture set; order = troopcrawler_paint's OBJ_* ids."""
    ch = Builder("CHASSIS" + tag)
    hull(ch, assault)
    rws(ch)
    wh = Builder("WHEEL" + tag)
    wheel(wh)
    hc = Builder("HOUSECOLOR" + tag)
    housecolor(hc, assault)
    builders = [ch, wh, hc]
    if assault:
        kit = Builder("KIT" + tag)
        assault_kit(kit)
        builders.append(kit)
    return [b.to_object(M, cleanup=False) for b in builders]


def main():
    rmlib.reset_scene()
    out_w3d = os.path.join(args.out, "Art", "W3D")
    out_tex = os.path.join(args.out, "Art", "Textures")
    out_prev = os.path.join(args.out, "preview-troopcrawler")
    for d in (out_w3d, out_tex, out_prev):
        os.makedirs(d, exist_ok=True)

    set_c = build_set("", False)
    set_a = build_set("_A", True)
    geo = dict(S=S, pivot=[0.0, 0.0, 0.0], G=0.0, wx=WX, wz=WZ, wheel_r=WHEEL_R, wheel_y=WHEEL_Y, wheel_w=WHEEL_W,
               rim_r=RIM_R, lw=LW, spon=SPON, hw=HW, side_top=SIDE_TOP, roof=ROOF, roof_hw=ROOF_HW, x_rear=X_REAR,
               x_roof_f=X_ROOF_F, x_nose=X_NOSE, slope=SLOPE, skirt=[SKIRT_Y0, SKIRT_Y1, SKIRT_Z], rws=list(RWS),
               app_x=APP_X, irfx=list(IRFX), horn_groups=list(G_HORN), g_barrel=G_BARREL, g_vane=G_VANE,
               g_cage=G_CAGE, g_spk=G_SPK)
    tex = {}
    for objs, others, prefix, assault in ((set_c, set_a, "RM_Zbl08", False), (set_a, set_c, "RM_Zbl08A", True)):
        for o in others:
            o.hide_render = True
        for o in objs:
            o.hide_render = False
        rmlib.atlas_unwrap(objs)
        maps = rmlib.bake(objs, args.size, samples=args.samples, scale=S, zmin=0.0, zmax=15.0)
        g = dict(geo, assault=assault)
        np.savez_compressed(os.path.join(out_prev, f"bake{'_a' if assault else ''}.npz"), geo=json.dumps(g), **maps)
        for var, suf in (("new", ""), ("damaged", "_D"), ("hulk", "_D1"), ("hc", "HC"), ("hc_damaged", "HC_D")):
            tex[prefix + suf] = tp.paint(maps, g, var)[0]
    for o in set_c + set_a:
        o.hide_render = False
    for name, img in tex.items():
        dds.save_dxt1(os.path.join(out_tex, name + ".dds"), img)
        rmlib.save_png(os.path.join(out_prev, name + ".png"), img)

    rmlib.smooth_by_angle(set_c + set_a, 35.0)
    by = {o.name: o for o in set_c + set_a}

    def copy(name, newname, drop):
        c = rmlib.copy_object(by[name], newname)
        rmlib.drop_groups(c, drop)
        return c

    c0g = Vector((WX[0], WHEEL_Y, WZ)) * S             # the wheel object's centre (game units)

    def wheel_tr(fname, bone):
        """The wheel object (built at WHEEL01's place) onto a wheel bone of a file: to the tyre centre at the
        ZBL-08's track, turned round for the right side, then moved with the bone as the file has it."""
        left = bone in LEFT_WHEELS
        p0 = wvec(piv[bone])
        d = Vector((0.0, (WHEEL_Y if left else -WHEEL_Y) * S - p0.y, WZ * S - p0.z))
        rot = Matrix() if left else Matrix.Rotation(math.pi, 4, "Z")
        return wmat(PIV[fname][bone]) @ Matrix.Translation(d) @ rot @ Matrix.Translation(-c0g)

    report = []

    def write(fname, parts):
        model = fname.upper()
        meshes = [merged(objs, n, bone, kind, tex_) for n, bone, kind, tex_, objs in parts]
        n = w3dwrite.write(os.path.join(out_w3d, fname + ".w3d"), model, orig[model].pivots, meshes)
        report.append((fname, n))

    def vehicle(fname, hull_bone, hull_name, chassis, hc, wheel_o, texture, hc_texture, wheels, extra=()):
        model = fname.upper()
        tr = wmat(PIV[model][hull_bone]) if hull_bone == "BOX01" else None
        parts = [(hull_name, hull_bone, "body", texture, [(chassis, tr)] + [(o, tr) for o in extra])]
        for wb in wheels:
            parts.append((wb, wb, "body", texture, [(wheel_o, wheel_tr(model, wb))]))
        parts.append(("HOUSECOLOR", "HOUSECOLOR", "housecolor", hc_texture, [(hc, tr)]))
        write(fname, parts)

    all_wheels = LEFT_WHEELS + RIGHT_WHEELS
    hulk_wheels = ("WHEEL02", "WHEEL04", "WHEEL06", "WHEEL08")

    # ---- troop crawler
    vehicle("nvtcrawler", "BOX01", "BOX01", by["CHASSIS"], by["HOUSECOLOR"], by["WHEEL"], "RM_Zbl08.tga",
            "RM_Zbl08HC.tga", all_wheels)
    drop_d = {G_LIGHT_R, G_SMOKE_L, G_STEP_R, G_ANT, G_BOX_L}
    vehicle("nvtcrawler_d", "BOX01", "BOX01", copy("CHASSIS", "CHASSIS_D", drop_d), by["HOUSECOLOR"], by["WHEEL"],
            "RM_Zbl08_D.tga", "RM_Zbl08HC_D.tga", all_wheels)
    drop_h = {G_VANE, G_LIGHT_L, G_LIGHT_R, G_SMOKE_L, G_SMOKE_R, G_STEP_L, G_STEP_R, G_ANT, G_IR, G_BARREL, G_BOX_L,
              G_BOX_R}
    vehicle("nvtcrawler_d1", "BOX01", "BOX01", copy("CHASSIS", "CHASSIS_H", drop_h), by["HOUSECOLOR"], by["WHEEL"],
            "RM_Zbl08_D1.tga", "RM_Zbl08HC_D.tga", hulk_wheels)

    # ---- loose wheels (no bones; origin at the wheel centre, axle along y as EA's)
    to0 = Matrix.Translation(-c0g)
    tilt = Matrix.Rotation(math.radians(8), 4, "X")
    for fname, drop, t in (("nvtcrawler_d2", set(), Matrix()), ("nvtcrawler_d3", {G_HUB}, tilt),
                           ("nvtcrawler_d4", {G_TYRE}, Matrix()), ("nvtcrawler_d5", {G_RIM, G_HUB}, tilt)):
        o = copy("WHEEL", "WHEEL_" + fname, drop) if drop else by["WHEEL"]
        md = merged([(o, t @ to0)], fname.upper(), "", "body", "RM_Zbl08_D1.tga")
        report.append((fname, w3dwrite.write(os.path.join(out_w3d, fname + ".w3d"), fname.upper(), [], [md])))

    # ---- Assault troop crawler (hull bone "GENERALS MOD")
    vehicle("nvtclri", "GENERALS MOD", "GENERALS MOD", by["CHASSIS_A"], by["HOUSECOLOR_A"], by["WHEEL_A"],
            "RM_Zbl08A.tga", "RM_Zbl08AHC.tga", all_wheels, extra=[by["KIT_A"]])
    kit_d = copy("KIT_A", "KIT_AD", {G_APP_L[1], G_APP_R[3], G_HORN[1]})
    vehicle("nvtclri_d", "GENERALS MOD", "GENERALS MOD", copy("CHASSIS_A", "CHASSIS_AD", drop_d), by["HOUSECOLOR_A"],
            by["WHEEL_A"], "RM_Zbl08A_D.tga", "RM_Zbl08AHC_D.tga", all_wheels, extra=[kit_d])
    kit_h = copy("KIT_A", "KIT_AH", {G_APP_L[0], G_APP_L[3], G_APP_R[1], G_APP_R[2], G_HORN[0], G_HORN[1], G_HORN[3],
                                     G_CAGE, G_IR})
    vehicle("nvtclri_d1", "BOX01", "BOX01", copy("CHASSIS_A", "CHASSIS_AH", drop_h), by["HOUSECOLOR_A"],
            by["WHEEL_A"], "RM_Zbl08A_D1.tga", "RM_Zbl08AHC_D.tga", hulk_wheels, extra=[kit_h])

    for name, tris in report:
        print(f"{name}: {tris} triangles")
    with open(os.path.join(args.out, "build-report-troopcrawler.txt"), "w") as f:
        for name, tris in report:
            f.write(f"{name} {tris}\n")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_prev, "troopcrawler.blend"))


main()
