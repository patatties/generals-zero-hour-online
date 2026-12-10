"""GLA Jarmen Kell -> the GLA's sniper hero, 2003 (realism mod, Real-units on).

    blender -b --factory-startup --python inf_jarmenkell.py -- --orig <dir> --out <dir> [--size 2048] [--samples 48]

A long dark-brown duster riding EA's cloth bones (BONE_CLOTH_01..09), a dark shirt and trousers, boots, short hair
and a trimmed beard, sunglasses; a team-coloured scarf and ammunition bandolier; the SVD Dragunov with its PSO-1
scope.

Models: UIHERO_SKN / UIHERO_SKN2 on UIHERO_SKL.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry  # noqa: E402
import kit  # noqa: E402
import kit_gla as gla  # noqa: E402
import soldier as so  # noqa: E402
from soldier import *  # noqa: E402,F401,F403

SKIN_TONE = (0.66, 0.48, 0.34)
MAT_COAT = MAT_HELMET


def build(sk, rig):
    body = so.Body(rig, bulk=0.97)
    info = so.build_body(sk, body, mat_shirt=MAT_COAT, mat_pants=MAT_UNIFORM, sleeves="full", gloves=True, boot_h=0.24)
    kit.hair(sk, info, style="short")
    kit.hair(sk, info, style="beard")
    gla.sunglasses(sk, info)
    gla.shemagh(sk, info, mat=MAT_TEAM2, style="scarf")
    gla.bandolier(sk, body, info, mat=MAT_TEAM, side=1)
    gla.long_coat(sk, body, rig, info, mat=MAT_COAT, length=0.42)
    gla.scarf_tail(sk, body, rig, info, mat=MAT_TEAM2)
    info["gun"] = gla.svd(sk, rig)
    return info


PALETTE = {
    MAT_SKIN: dict(col=SKIN_TONE, tint=0.1, lift=0.45),
    MAT_COAT: dict(col=(0.22, 0.16, 0.11), tint=0.05, gloss=0.2),     # dark brown duster
    MAT_UNIFORM: dict(col=(0.18, 0.18, 0.17), tint=0.04),
    MAT_HAIR: dict(col=(0.07, 0.06, 0.05)),
    MAT_TEAM: dict(team=True),
    MAT_TEAM2: dict(team=True),
    MAT_GLOVE: dict(col=(0.12, 0.10, 0.08)),
    MAT_BOOT: dict(col=(0.14, 0.11, 0.08)),
    MAT_SOLE: dict(col=(0.08, 0.08, 0.07)),
    MAT_STRAP: dict(col=(0.20, 0.16, 0.12)),
    MAT_GEAR: dict(col=(0.30, 0.26, 0.20)),
    MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
    MAT_METAL: dict(col=(0.18, 0.18, 0.19), gloss=0.5),
    MAT_FURN: dict(col=(0.42, 0.22, 0.10), tint=0.05, gloss=0.3),
    MAT_OPTIC: dict(col=(0.20, 0.30, 0.45), gloss=0.8),
    MAT_GLASS: dict(col=(0.06, 0.06, 0.08), gloss=0.9),
}

SPEC = dict(
    unit="jarmenkell",
    texture="ZHCA_RM_JarmenKell.tga",
    attack="UIHERO_ATA",
    build=build,
    skip_unused=True,
    skip=("fore_l",),         # EA's animations do not keep the forearm at the hand: stretch it
    palette=PALETTE,
    stubble=0.9,
    models=[
        dict(skn="UIHERO_SKN", skl="UIHERO_SKL", mesh="UIHERO_SKIN"),
        dict(skn="UIHERO_SKN2", skl="UIHERO_SKL", mesh="UIHERO_SKIN"),
    ],
)

if __name__ == "__main__":
    infantry.run(SPEC)
