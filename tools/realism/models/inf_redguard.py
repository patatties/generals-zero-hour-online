"""China Red Guard -> a PLA Ground Force rifleman of the late 2020s (realism mod, Real-units on).

    blender -b --factory-startup --python inf_redguard.py -- --orig <dir> --out <dir> [--size 2048] [--samples 48]

Type 07/19 woodland digital uniform, QGF-03 helmet with a team-coloured cover band, a load-bearing vest (Type 15
style) with magazine pouches all round, belt, gloves, boots; the QBZ-191 rifle with its red-dot sight, still
carrying the bayonet (the Red Guard keeps its bayonet charge). Team colour: the vest (EA's Red Guard wears the
team colour on helmet and sleeves) and the helmet band.

Models (EA's skeletons, read for their bind pose): NICNSC_SKN on NICNSC_SKL (every Red Guard, the generals' copies,
the campaign's), NICNSC_F_SKN on NICNSC_F_SKL (raising the flag). EA's separate BAYONETTE mesh goes: the bayonet is
part of our rifle.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry  # noqa: E402
import kit  # noqa: E402
import soldier as so  # noqa: E402
from soldier import *  # noqa: E402,F401,F403

SKIN_TONE = (0.80, 0.62, 0.46)


def build(sk, rig):
    body = so.Body(rig, bulk=0.97)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.helmet(sk, info, "qgf", mat=MAT_HELMET, band=MAT_TEAM2, nvg=False)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_GEAR, front_mags=4, radio=False, kind="vest")
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, ifak=False)
    kit.knee_pads(sk, body, rig, mat=MAT_PAD)
    info["gun"] = kit.rifle_qbz191(sk, rig, bayonet=True)
    return info


PALETTE = {
    MAT_SKIN: dict(col=SKIN_TONE, tint=0.1, lift=0.45),
    MAT_UNIFORM: dict(camo="type07"),
    MAT_CLOTH: dict(col=(0.38, 0.43, 0.28)),
    MAT_TEAM: dict(team=True),
    MAT_TEAM2: dict(team=True),
    MAT_GEAR: dict(col=(0.34, 0.39, 0.25), tint=0.12),          # olive drab webbing
    MAT_STRAP: dict(col=(0.26, 0.30, 0.19)),
    MAT_HELMET: dict(camo="type07"),                             # cloth cover in the uniform's pattern
    MAT_PAD: dict(col=(0.22, 0.25, 0.17)),
    MAT_GLOVE: dict(col=(0.24, 0.27, 0.19)),
    MAT_BOOT: dict(col=(0.20, 0.18, 0.15)),                     # black-brown boots
    MAT_SOLE: dict(col=(0.12, 0.11, 0.10)),
    MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
    MAT_METAL: dict(col=(0.32, 0.32, 0.33), gloss=0.5),
    MAT_FURN: dict(col=(0.17, 0.18, 0.16), tint=0.05),          # the QBZ-191's dark polymer
    MAT_OPTIC: dict(col=(0.45, 0.12, 0.10), gloss=0.8),
    MAT_GLASS: dict(col=(0.10, 0.10, 0.12), gloss=0.9),
}

SPEC = dict(
    unit="redguard",
    texture="ZHCA_RM_RedGuard.tga",
    attack="NICNSC_ATA",
    build=build,
    palette=PALETTE,
    stubble=0.95,
    models=[
        dict(skn="NICNSC_SKN", skl="NICNSC_SKL", mesh="NICNSC_SKIN"),
        dict(skn="NICNSC_F_SKN", skl="NICNSC_F_SKL", mesh="NICNSC_SKIN", flag="ZHCA_PMNFlag.tga"),
    ],
)

if __name__ == "__main__":
    infantry.run(SPEC)
