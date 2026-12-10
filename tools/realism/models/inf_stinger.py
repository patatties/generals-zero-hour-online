"""GLA Stinger Soldier -> a GLA militia air-defence gunner of 2003 with the SA-7 (realism mod, Real-units on).

    blender -b --factory-startup --python inf_stinger.py -- --orig <dir> --out <dir> [--size 2048] [--samples 48]

A ball cap in the team colour, a black-and-white shemagh loose round the neck, a six-colour desert jacket over
olive trousers, boots; the team-coloured chest rig; the 9K32 Strela-2 (SA-7) launcher. EA's back-blast flash
(MUZZLEFX02 on MUZZLE02) is kept; the muzzle flash is ours.

Models: UISMSD_SKN on UISMSD_SKL.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry  # noqa: E402
import kit  # noqa: E402
import kit_gla as gla  # noqa: E402
import soldier as so  # noqa: E402
from soldier import *  # noqa: E402,F401,F403

SKIN_TONE = (0.72, 0.54, 0.40)
MAT_PANTS = MAT_HELMET


def build(sk, rig):
    body = so.Body(rig, bulk=0.98)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_PANTS, sleeves="full", gloves=False, boot_h=0.20)
    kit.cap(sk, info, mat=MAT_TEAM2, style="ball")
    gla.shemagh(sk, info, mat=MAT_CLOTH, style="scarf")
    kit.hair(sk, info, style="beard")
    gla.chest_rig(sk, body, info, mat=MAT_TEAM, pouches=2, straps=MAT_TEAM)
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR, ifak=False)
    info["gun"] = gla.sa7(sk, rig)
    return info


PALETTE = {
    MAT_SKIN: dict(col=SKIN_TONE, tint=0.1, lift=0.45),
    MAT_UNIFORM: dict(camo="dcu6"),
    MAT_PANTS: dict(col=(0.34, 0.36, 0.25), tint=0.08),
    MAT_CLOTH: dict(camo="shemagh_black"),
    MAT_HAIR: dict(col=(0.10, 0.08, 0.07)),
    MAT_TEAM: dict(team=True),
    MAT_TEAM2: dict(team=True),
    MAT_GEAR: dict(col=(0.42, 0.40, 0.28), tint=0.1),
    MAT_STRAP: dict(col=(0.28, 0.24, 0.17)),
    MAT_BOOT: dict(col=(0.26, 0.20, 0.13)),
    MAT_SOLE: dict(col=(0.10, 0.10, 0.09)),
    MAT_GLOVE: dict(col=SKIN_TONE),
    MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
    MAT_METAL: dict(col=(0.20, 0.20, 0.21), gloss=0.5),
    MAT_TUBE: dict(col=(0.30, 0.34, 0.22), gloss=0.3),         # olive launch tube
    MAT_FURN: dict(col=(0.30, 0.34, 0.22)),
    MAT_OPTIC: dict(col=(0.20, 0.30, 0.45), gloss=0.8),
    MAT_GLASS: dict(col=(0.10, 0.10, 0.12), gloss=0.9),
}

SPEC = dict(
    unit="stinger",
    texture="ZHCA_RM_Stinger.tga",
    attack="UISMSD_ATA",
    build=build,
    skip_unused=True,
    skip=("fore_l",),         # EA's animations do not keep the forearm at the hand: stretch it
    palette=PALETTE,
    stubble=0.9,
    flash=1.3,
    models=[
        dict(skn="UISMSD_SKN", skl="UISMSD_SKL", mesh="UISMSD_SKN", keep=("MUZZLEFX02",)),
    ],
)

if __name__ == "__main__":
    infantry.run(SPEC)
