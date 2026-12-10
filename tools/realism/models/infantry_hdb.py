"""HD proposal B: EA's infantry design rebuilt at the 2003 set's detail (realism mod, alternative proposal):

    blender -b --factory-startup --python infantry_hdb.py -- --unit <ranger|...> --orig <dir> --out <dir>
            [--size 2048] [--samples 48]

Where infantry_hd.py keeps EA's own low-poly skin and texture, this builds each soldier anew with the 2003 set's
body and kit (hands, face, vest, pouches, straps, boots; infantry.py), but dressed as EA dressed him: EA's colours,
EA's headgear and EA's team-colour places, with the same real weapon as the 2003 set. EA's models, skeletons,
attack animation and PICKBOX as in the unit's 2003 script (inf_<unit>.py); texture ZHCA_HB_<Unit>.tga.
"""
import importlib, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import infantry  # noqa: E402
import infantry_paint as ip  # noqa: E402
import kit  # noqa: E402
import kit_gla as gla  # noqa: E402
import soldier as so  # noqa: E402
from inf_common import us_palette, pla_palette  # noqa: E402
from soldier import *  # noqa: E402,F401,F403


def _band(P):
    return (np.floor(P[..., 2] / 0.14) % 4).astype(int)


def camo_eastripes(P):
    """The RPG trooper's suit: EA's bands round the body, yellow, black, team colour, black."""
    cols = np.array([(0.80, 0.66, 0.10), (0.09, 0.08, 0.07), (0.80, 0.20, 0.15), (0.09, 0.08, 0.07)], np.float32)
    return cols[_band(P)]


def team_eastripes(P):
    return _band(P) == 2


ip.CAMO["eastripes"] = camo_eastripes

SILVER = dict(col=(0.70, 0.72, 0.76), gloss=0.55)
VISOR = dict(col=(0.10, 0.42, 0.48), gloss=0.9)


# ------------------------------------------------------------------------------------------- USA
def ranger(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.helmet(sk, info, "ach", mat=MAT_HELMET, nvg=False)
    kit.eyepro(sk, info, mat=MAT_OPTIC)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_TEAM, front_mags=2, radio=False, kind="vest")
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR)
    kit.elbow_pads(sk, body, rig, mat=MAT_PAD)
    info["gun"] = kit.rifle_m16a2(sk, rig)
    return info


RANGER = us_palette(skin=(0.70, 0.52, 0.40),
                    uniform=(0.15, 0.42, 0.52),            # EA's blue-green
                    MAT_HELMET=SILVER, MAT_OPTIC=VISOR,
                    MAT_GLOVE=dict(col=(0.80, 0.52, 0.22)),   # EA's tan gloves
                    MAT_BOOT=dict(col=(0.34, 0.19, 0.13)),
                    MAT_GEAR=dict(col=(0.46, 0.30, 0.17), tint=0.1),   # brown pouches
                    MAT_STRAP=dict(col=(0.30, 0.20, 0.13)),
                    MAT_PAD=dict(col=(0.62, 0.63, 0.66)))


def missiledefender(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.helmet(sk, info, "ach", mat=MAT_HELMET, nvg=False)
    kit.eyepro(sk, info, mat=MAT_OPTIC)
    kit.knee_pads(sk, body, rig, mat=MAT_TEAM)
    kit.shoulder_patch(sk, body, rig, "l", mat=MAT_TEAM2)
    kit.shoulder_patch(sk, body, rig, "r", mat=MAT_TEAM2)
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR)
    kit.prop_box(sk, rig, "BONE_PACK", (0.1, -1.3, -1.0), (0.9, 1.1, 0.9), MAT_GEAR, grow=1.35)
    kit.prop_box(sk, rig, "BONE_SIDEBAG", (-0.4, -1.0, -1.2), (0.6, 1.0, 1.1), MAT_GEAR, grow=1.1)
    info["gun"] = kit.launcher_javelin_2003(sk, rig)
    return info


MISSILEDEFENDER = us_palette(skin=(0.62, 0.45, 0.34),
                             uniform=(0.27, 0.45, 0.19),   # EA's green suit
                             MAT_HELMET=SILVER, MAT_OPTIC=VISOR,
                             MAT_GLOVE=dict(col=(0.22, 0.30, 0.15)),
                             MAT_BOOT=dict(col=(0.30, 0.24, 0.14)),
                             MAT_GEAR=dict(col=(0.40, 0.29, 0.18), tint=0.1),
                             MAT_STRAP=dict(col=(0.18, 0.20, 0.12)))


# ------------------------------------------------------------------------------------------- China
def redguard(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.helmet(sk, info, "qgf", mat=MAT_TEAM, nvg=False)       # EA's team-coloured winter cap
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR, ifak=False)
    kit.assault_pack(sk, body, info, mat=MAT_TEAM2, size=0.7, bedroll=True)
    info["gun"] = kit.rifle_qbz95(sk, rig, bayonet=True)
    return info


REDGUARD = pla_palette(uniform=(0.34, 0.53, 0.20),             # EA's bright green
                       MAT_GLOVE=dict(team=True),              # EA's team-coloured hands
                       MAT_BOOT=dict(col=(0.16, 0.30, 0.48)),   # EA's blue boots
                       MAT_GEAR=dict(col=(0.20, 0.22, 0.16), tint=0.1),
                       MAT_STRAP=dict(col=(0.14, 0.15, 0.12)))


def tankhunter(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, mat_pants=MAT_TEAM, sleeves="full", gloves=True)
    gla.balaclava(sk, info, mat=MAT_TEAM2)                      # EA's team-coloured hood
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR, ifak=False)
    kit.assault_pack(sk, body, info, mat=MAT_GEAR, size=1.2)
    info["gun"] = kit.launcher_pf89(sk, rig)
    return info


TANKHUNTER = pla_palette(uniform=(0.40, 0.56, 0.17),           # EA's green jacket
                         MAT_GLOVE=dict(col=(0.30, 0.22, 0.14)),
                         MAT_BOOT=dict(col=(0.30, 0.40, 0.16)),
                         MAT_GEAR=dict(col=(0.38, 0.27, 0.16), tint=0.1),
                         MAT_STRAP=dict(col=(0.16, 0.16, 0.12)))


# ------------------------------------------------------------------------------------------- GLA
def rebel(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_UNIFORM, sleeves="full", gloves=True,
                         boot_h=0.18)
    gla.balaclava(sk, info, mat=MAT_TEAM)                       # EA's team-coloured hood
    gla.chest_rig(sk, body, info, mat=MAT_CLOTH, pouches=3, straps=MAT_CLOTH)   # EA's yellow
    kit.belt(sk, body, info, mat=MAT_CLOTH, pouches=MAT_GEAR, ifak=False)
    info["gun"] = gla.ak47(sk, rig)
    return info


def _gla(base, **over):
    p = dict(base)
    for k, v in over.items():
        p[globals()[k]] = v
    return p


def rebel_palette():
    base = importlib.import_module("inf_rebel").PALETTE
    return _gla(base, MAT_UNIFORM=dict(col=(0.10, 0.10, 0.11), tint=0.1),   # EA's black suit
                MAT_CLOTH=dict(col=(0.80, 0.68, 0.10), tint=0.08),           # EA's yellow
                MAT_GLOVE=dict(team=True), MAT_BOOT=dict(team=True),
                MAT_GEAR=dict(col=(0.22, 0.20, 0.16)))


def rpgtrooper(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_UNIFORM, sleeves="full", gloves=False,
                         boot_h=0.18)
    gla.shemagh(sk, info, mat=MAT_CLOTH, style="turban")       # EA's cream turban
    kit.hair(sk, info, style="beard")
    gla.chest_rig(sk, body, info, mat=MAT_TEAM2, pouches=2, straps=MAT_TEAM2)
    gla.rocket_bag(sk, body, info, mat=MAT_GEAR, n=2)
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR, ifak=False)
    info["gun"] = gla.rpg7(sk, rig)
    return info


def rpg_palette():
    base = importlib.import_module("inf_rpgtrooper").PALETTE
    return _gla(base, MAT_UNIFORM=dict(camo="eastripes", teamfn=team_eastripes),
                MAT_CLOTH=dict(col=(0.86, 0.80, 0.66), tint=0.1),
                MAT_GEAR=dict(col=(0.30, 0.22, 0.15), tint=0.1),
                MAT_BOOT=dict(col=(0.34, 0.20, 0.13)))


UNITS = {
    "ranger": (ranger, lambda: RANGER),
    "missiledefender": (missiledefender, lambda: MISSILEDEFENDER),
    "redguard": (redguard, lambda: REDGUARD),
    "tankhunter": (tankhunter, lambda: TANKHUNTER),
    "rebel": (rebel, rebel_palette),
    "rpgtrooper": (rpgtrooper, rpg_palette),
}


def main():
    argv = sys.argv
    i = argv.index("--unit")
    unit = argv[i + 1]
    del argv[i:i + 2]
    spec = dict(importlib.import_module("inf_" + unit).SPEC)
    build, pal = UNITS[unit]
    Unit = "".join(w.capitalize() for w in unit.split("_"))[:10]
    spec.update(unit="hb_" + unit, build=build, palette=pal(), texture=f"ZHCA_HB_{Unit}.tga")
    infantry.run(spec)


if __name__ == "__main__":
    main()
