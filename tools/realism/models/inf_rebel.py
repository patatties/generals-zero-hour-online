"""GLA Rebel -> a GLA militia rifleman of 2003 (realism mod, Real-units on).

    blender -b --factory-startup --python inf_rebel.py -- --orig <dir> --out <dir> [--size 2048] [--samples 48]

A red-checked shemagh wound round the head and over the face, a six-colour desert ('chocolate chip') shirt from US
surplus, olive work trousers, worn brown boots; the Chinese-pattern chest rig in the team colour; the AK-47 with
its wooden furniture. Team colour: the chest rig and its straps.

Models (EA's skeletons): UIRGRD_SKN on UIRGRD_SKL (every Rebel and the generals' copies), UIRGRD_F_SKN on
UIRGRD_F_SKL (raising the flag), and the Toxin general's UIRGRDTOX_SKN / UIRGRDTOXF_SKN, which keep EA's toxin
tanks (HOUSECOLOR01, OBJECT01 / TANKS) as they are.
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
MAT_PANTS = MAT_HELMET          # no helmet: its paint slot carries the trousers


def build(sk, rig):
    body = so.Body(rig, bulk=0.96)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_PANTS, sleeves="full", gloves=False, boot_h=0.18)
    gla.shemagh(sk, info, mat=MAT_CLOTH, style="wrap")
    gla.chest_rig(sk, body, info, mat=MAT_TEAM, pouches=3, straps=MAT_TEAM2)
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR, ifak=False)
    info["gun"] = gla.ak47(sk, rig)
    return info


PALETTE = {
    MAT_SKIN: dict(col=SKIN_TONE, tint=0.1, lift=0.45),
    MAT_UNIFORM: dict(camo="dcu6"),
    MAT_PANTS: dict(col=(0.36, 0.36, 0.26), tint=0.08),
    MAT_CLOTH: dict(camo="shemagh_red"),
    MAT_TEAM: dict(team=True),
    MAT_TEAM2: dict(team=True),
    MAT_GEAR: dict(col=(0.42, 0.40, 0.28), tint=0.1),
    MAT_STRAP: dict(col=(0.30, 0.26, 0.18)),
    MAT_BOOT: dict(col=(0.30, 0.22, 0.14)),
    MAT_SOLE: dict(col=(0.12, 0.11, 0.10)),
    MAT_GLOVE: dict(col=SKIN_TONE),
    MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
    MAT_METAL: dict(col=(0.20, 0.20, 0.21), gloss=0.5),
    MAT_FURN: dict(col=(0.45, 0.24, 0.11), tint=0.05, gloss=0.3),     # the AK's laminated wood
    MAT_OPTIC: dict(col=(0.45, 0.12, 0.10), gloss=0.8),
    MAT_GLASS: dict(col=(0.10, 0.10, 0.12), gloss=0.9),
}

SPEC = dict(
    unit="rebel",
    texture="ZHCA_RM_Rebel.tga",
    attack="UIRGRD_ATA",
    build=build,
    skip_unused=True,
    skip=("fore_l",),         # EA's animations do not keep the forearm at the hand: stretch it
    palette=PALETTE,
    stubble=0.95,
    models=[
        dict(skn="UIRGRD_SKN", skl="UIRGRD_SKL", mesh="REPGRD_SKN"),
        dict(skn="UIRGRD_F_SKN", skl="UIRGRD_F_SKL", mesh="REPGRD_SKN", flag="ZHCA_PMNFlag2.tga"),
        dict(skn="UIRGRDTOX_SKN", skl="UIRGRD_SKL", mesh="REPGRD_SKN", keep=("HOUSECOLOR01", "OBJECT01")),
        dict(skn="UIRGRDTOXF_SKN", skl="UIRGRD_F_SKL", mesh="REPGRD_SKN", flag="ZHCA_PMNFlag2.tga",
             keep=("HOUSECOLOR01", "TANKS")),
    ],
)

if __name__ == "__main__":
    infantry.run(SPEC)
