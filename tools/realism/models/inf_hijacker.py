"""GLA Hijacker -> a GLA car thief of 2003 (realism mod, Real-units on).

    blender -b --factory-startup --python inf_hijacker.py -- --orig <dir> --out <dir> [--size 2048] [--samples 48]

Civilian, built to blend in: a brown leather jacket, jeans, trainers, sunglasses, a ball cap and a scarf in the team
colour and a team-coloured satchel (his tools). No weapon.

Models: UIHJCK_SKN on UIHJCK_SKL.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry  # noqa: E402
import kit  # noqa: E402
import kit_gla as gla  # noqa: E402
import soldier as so  # noqa: E402
from soldier import *  # noqa: E402,F401,F403

SKIN_TONE = (0.72, 0.53, 0.38)
MAT_PANTS = MAT_HELMET


def build(sk, rig):
    body = so.Body(rig, bulk=0.94)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_PANTS, sleeves="full", gloves=True, boot_h=0.10)
    kit.cap(sk, info, mat=MAT_TEAM2, style="ball")
    gla.sunglasses(sk, info)
    gla.shemagh(sk, info, mat=MAT_TEAM, style="scarf")
    gla.satchel(sk, body, info, mat=MAT_TEAM, side=-1, size=1.2)
    return info


PALETTE = {
    MAT_SKIN: dict(col=SKIN_TONE, tint=0.1, lift=0.45),
    MAT_UNIFORM: dict(col=(0.24, 0.15, 0.09), tint=0.05, gloss=0.35),   # brown leather jacket
    MAT_PANTS: dict(camo="denim"),
    MAT_HAIR: dict(col=(0.08, 0.07, 0.06)),
    MAT_TEAM: dict(team=True),
    MAT_TEAM2: dict(team=True),
    MAT_GLOVE: dict(col=(0.10, 0.09, 0.08)),
    MAT_BOOT: dict(col=(0.20, 0.20, 0.22)),
    MAT_SOLE: dict(col=(0.70, 0.68, 0.64)),
    MAT_STRAP: dict(col=(0.20, 0.18, 0.15)),
    MAT_GEAR: dict(col=(0.30, 0.28, 0.22)),
    MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
    MAT_GLASS: dict(col=(0.06, 0.06, 0.08), gloss=0.9),
}

SPEC = dict(
    unit="hijacker",
    texture="ZHCA_RM_Hijacker.tga",
    attack=None,
    build=build,
    skip_unused=True,
    skip=("fore_l",),         # EA's animations do not keep the forearm at the hand: stretch it
    palette=PALETTE,
    stubble=0.6,
    models=[dict(skn="UIHJCK_SKN", skl="UIHJCK_SKL", mesh="UIHJCK_SKIN")],
)

if __name__ == "__main__":
    infantry.run(SPEC)
