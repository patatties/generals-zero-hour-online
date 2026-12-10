"""GLA RPG Trooper (GLAInfantryTunnelDefender) -> a GLA militia RPG gunner of 2003 (realism mod, Real-units on).

    blender -b --factory-startup --python inf_rpgtrooper.py -- --orig <dir> --out <dir> [--size 2048] [--samples 48]

A black-and-white shemagh wound as a turban with its tail down the neck, an olive field jacket, khaki trousers,
boots; the team-coloured chest rig and a back carrier with two spare rockets; the RPG-7 with its wooden heat guard
and PGO-7 sight. The loaded rocket is EA's WARHEAD (the game hides it after the shot), kept on BONE_WARHEAD.

Models: UITUNF_SKN / UITUNF_SKN2 on UITUNF_SKL, and the Toxin general's UITUNFTOX_SKN (EA's toxin tanks kept).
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
MAT_PANTS = MAT_HELMET


def build(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, mat_shirt=MAT_UNIFORM, mat_pants=MAT_PANTS, sleeves="full", gloves=False, boot_h=0.22)
    gla.shemagh(sk, info, mat=MAT_CLOTH, style="turban")
    kit.hair(sk, info, style="beard")
    gla.chest_rig(sk, body, info, mat=MAT_TEAM, pouches=2, straps=MAT_TEAM2)
    gla.rocket_bag(sk, body, info, mat=MAT_GEAR, n=2)
    kit.belt(sk, body, info, mat=MAT_STRAP, pouches=MAT_GEAR, ifak=False)
    info["gun"] = gla.rpg7(sk, rig)
    return info


PALETTE = {
    MAT_SKIN: dict(col=SKIN_TONE, tint=0.1, lift=0.45),
    MAT_UNIFORM: dict(col=(0.36, 0.38, 0.24), tint=0.1),        # olive field jacket
    MAT_PANTS: dict(col=(0.60, 0.53, 0.38), tint=0.08),         # khaki
    MAT_CLOTH: dict(camo="shemagh_black"),
    MAT_HAIR: dict(col=(0.10, 0.08, 0.07)),
    MAT_TEAM: dict(team=True),
    MAT_TEAM2: dict(team=True),
    MAT_GEAR: dict(col=(0.46, 0.42, 0.30), tint=0.1),
    MAT_STRAP: dict(col=(0.28, 0.24, 0.17)),
    MAT_BOOT: dict(col=(0.16, 0.14, 0.12)),
    MAT_SOLE: dict(col=(0.10, 0.10, 0.09)),
    MAT_GLOVE: dict(col=SKIN_TONE),
    MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
    MAT_METAL: dict(col=(0.20, 0.20, 0.21), gloss=0.5),
    MAT_TUBE: dict(col=(0.22, 0.23, 0.21), gloss=0.35),        # the RPG's blued tube
    MAT_WARHEAD: dict(col=(0.32, 0.36, 0.22), gloss=0.3),      # spare PG-7V rounds, olive
    MAT_FURN: dict(col=(0.45, 0.24, 0.11), tint=0.05, gloss=0.3),
    MAT_OPTIC: dict(col=(0.20, 0.30, 0.45), gloss=0.8),
    MAT_GLASS: dict(col=(0.10, 0.10, 0.12), gloss=0.9),
}

SPEC = dict(
    unit="rpgtrooper",
    texture="ZHCA_RM_RPGTrooper.tga",
    attack="UITUNF_ATA",
    build=build,
    skip_unused=True,
    skip=("fore_l",),         # EA's animations do not keep the forearm at the hand: stretch it
    palette=PALETTE,
    stubble=0.9,
    flash=1.3,
    models=[
        dict(skn="UITUNF_SKN", skl="UITUNF_SKL", mesh="UITUNF_SKN", keep=("WARHEAD",)),
        dict(skn="UITUNF_SKN2", skl="UITUNF_SKL", mesh="UITUNF_SKN", keep=("WARHEAD",)),
        dict(skn="UITUNFTOX_SKN", skl="UITUNF_SKL", mesh="UITUNF_SKN", keep=("WARHEAD", "HOUSECOLOR01", "OBJECT01")),
    ],
)

if __name__ == "__main__":
    infantry.run(SPEC)
