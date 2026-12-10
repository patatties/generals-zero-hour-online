"""GLA Terrorist -> a GLA suicide bomber of 2003 (realism mod, Real-units on).

    blender -b --factory-startup --python inf_terrorist.py -- --orig <dir> --out <dir> [--size 2048] [--samples 48]

Civilian: a dark track jacket with white stripes down the sleeves, jeans, worn trainers, a beard; the
explosive vest (team-coloured cloth, rows of pipe charges, wires and the detonator box) and the team-coloured
headband. No weapon.

Models: UITRST_SKN on UITRST_SKL.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry  # noqa: E402
import kit  # noqa: E402
import kit_gla as gla  # noqa: E402
import soldier as so  # noqa: E402
from soldier import *  # noqa: E402,F401,F403

SKIN_TONE = (0.68, 0.50, 0.36)
MAT_PANTS = MAT_HELMET


def build(sk, rig):
    body = so.Body(rig, bulk=0.95)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_PANTS, sleeves="full", gloves=False, boot_h=0.10)
    kit.hair(sk, info, style="short")
    kit.hair(sk, info, style="beard")
    gla.headband(sk, info, mat=MAT_TEAM2)
    gla.explosive_vest(sk, body, info, mat=MAT_TEAM, charges=MAT_TUBE, wires=MAT_BLACK)
    gla.track_stripes(sk, body, rig, info, mat=MAT_LIGHT)
    return info


PALETTE = {
    MAT_SKIN: dict(col=SKIN_TONE, tint=0.1, lift=0.45),
    MAT_UNIFORM: dict(col=(0.12, 0.13, 0.17), tint=0.05),      # dark navy track jacket
    MAT_PANTS: dict(camo="denim"),
    MAT_HAIR: dict(col=(0.08, 0.07, 0.06)),
    MAT_LIGHT: dict(col=(0.85, 0.85, 0.82)),
    MAT_TEAM: dict(team=True),
    MAT_TEAM2: dict(team=True),
    MAT_TUBE: dict(col=(0.50, 0.46, 0.38), gloss=0.3),         # the pipe charges, taped
    MAT_BOOT: dict(col=(0.70, 0.68, 0.64)),                    # grubby white trainers
    MAT_SOLE: dict(col=(0.30, 0.28, 0.26)),
    MAT_GLOVE: dict(col=SKIN_TONE),
    MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
    MAT_METAL: dict(col=(0.25, 0.25, 0.26), gloss=0.5),
    MAT_STRAP: dict(col=(0.20, 0.18, 0.15)),
    MAT_GEAR: dict(col=(0.30, 0.28, 0.22)),
}

SPEC = dict(
    unit="terrorist",
    texture="ZHCA_RM_Terrorist.tga",
    attack=None,
    build=build,
    skip_unused=True,
    skip=("fore_l",),         # EA's animations do not keep the forearm at the hand: stretch it
    palette=PALETTE,
    stubble=0.95,
    models=[dict(skn="UITRST_SKN", skl="UITRST_SKL", mesh="UITRST_SKIN")],
)

if __name__ == "__main__":
    infantry.run(SPEC)
