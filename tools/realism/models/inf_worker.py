"""GLA Worker -> a GLA labourer of 2003 (realism mod, Real-units on).

    blender -b --factory-startup --python inf_worker.py -- --orig <dir> --out <dir> [--size 2048] [--samples 48]

A hard hat and an open work vest in the team colour (with reflective bands), a khaki shirt with rolled sleeves,
worn jeans, work boots, a moustache. EA's crate (BOX) and the mine-clearing kit (MINED_SKIN), which the game shows
and hides, are kept as they are.

Models: UIWRKR_SKN on UIWRKR_SKL.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry  # noqa: E402
import kit  # noqa: E402
import kit_gla as gla  # noqa: E402
import soldier as so  # noqa: E402
from soldier import *  # noqa: E402,F401,F403

SKIN_TONE = (0.66, 0.47, 0.32)
MAT_PANTS = MAT_HELMET


def build(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_PANTS, sleeves="rolled", gloves=True, boot_h=0.20)
    gla.hard_hat(sk, info, mat=MAT_TEAM2)
    gla.waistcoat(sk, body, info, mat=MAT_TEAM, open_front=True)
    gla.reflective_stripes(sk, body, info, mat=MAT_LIGHT)
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR, ifak=False)
    return info


PALETTE = {
    MAT_SKIN: dict(col=SKIN_TONE, tint=0.1, lift=0.45),
    MAT_UNIFORM: dict(col=(0.66, 0.58, 0.42), tint=0.08),     # khaki shirt
    MAT_PANTS: dict(camo="denim"),
    MAT_HAIR: dict(col=(0.08, 0.07, 0.06)),
    MAT_LIGHT: dict(col=(0.80, 0.80, 0.74), gloss=0.4),
    MAT_TEAM: dict(team=True),
    MAT_TEAM2: dict(team=True),
    MAT_GLOVE: dict(col=(0.50, 0.40, 0.26)),                  # leather work gloves
    MAT_BOOT: dict(col=(0.32, 0.22, 0.13)),
    MAT_SOLE: dict(col=(0.10, 0.10, 0.09)),
    MAT_STRAP: dict(col=(0.22, 0.17, 0.12)),
    MAT_GEAR: dict(col=(0.34, 0.30, 0.22)),
    MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
}

SPEC = dict(
    unit="worker",
    texture="ZHCA_RM_Worker.tga",
    attack=None,
    build=build,
    skip_unused=True,
    skip=("fore_l",),         # EA's animations do not keep the forearm at the hand: stretch it
    palette=PALETTE,
    stubble=0.9,
    models=[dict(skn="UIWRKR_SKN", skl="UIWRKR_SKL", mesh="WORKER", keep=("BOX", "MINED_SKIN"))],
)

if __name__ == "__main__":
    infantry.run(SPEC)
