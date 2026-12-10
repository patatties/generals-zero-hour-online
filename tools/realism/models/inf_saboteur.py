"""GLA Saboteur -> a GLA infiltrator of 2003 (realism mod, Real-units on).

    blender -b --factory-startup --python inf_saboteur.py -- --orig <dir> --out <dir> [--size 2048] [--samples 48]

All black: a knitted balaclava, a black jacket and trousers, gloves, soft boots; the team-coloured chest rig
and a demolition satchel on the hip. No weapon.

Models: UISabotr_SKN on EA's worker skeleton UIWRKR_SKL.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry  # noqa: E402
import kit  # noqa: E402
import kit_gla as gla  # noqa: E402
import soldier as so  # noqa: E402
from soldier import *  # noqa: E402,F401,F403

SKIN_TONE = (0.70, 0.52, 0.38)


def build(sk, rig):
    body = so.Body(rig, bulk=0.95)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_UNIFORM, sleeves="full", gloves=True, boot_h=0.16)
    gla.balaclava(sk, info, mat=MAT_CLOTH)
    gla.chest_rig(sk, body, info, mat=MAT_TEAM, pouches=3, straps=MAT_TEAM2)
    gla.satchel(sk, body, info, mat=MAT_GEAR, side=1, size=1.1)
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR, ifak=False)
    return info


PALETTE = {
    MAT_SKIN: dict(col=SKIN_TONE, tint=0.1, lift=0.45),
    MAT_UNIFORM: dict(col=(0.11, 0.11, 0.12), tint=0.04),
    MAT_CLOTH: dict(col=(0.08, 0.08, 0.09)),
    MAT_TEAM: dict(team=True),
    MAT_TEAM2: dict(team=True),
    MAT_GEAR: dict(col=(0.20, 0.19, 0.16)),
    MAT_STRAP: dict(col=(0.10, 0.10, 0.10)),
    MAT_GLOVE: dict(col=(0.07, 0.07, 0.07)),
    MAT_BOOT: dict(col=(0.09, 0.09, 0.09)),
    MAT_SOLE: dict(col=(0.06, 0.06, 0.06)),
    MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
    MAT_METAL: dict(col=(0.25, 0.25, 0.26), gloss=0.5),
}

SPEC = dict(
    unit="saboteur",
    texture="ZHCA_RM_Saboteur.tga",
    attack=None,
    build=build,
    skip_unused=True,
    skip=("fore_l",),         # EA's animations do not keep the forearm at the hand: stretch it
    palette=PALETTE,
    stubble=0.0,
    models=[dict(skn="UISabotr_SKN", skl="UIWRKR_SKL", mesh="UISABOTEUR")],
)

if __name__ == "__main__":
    infantry.run(SPEC)
