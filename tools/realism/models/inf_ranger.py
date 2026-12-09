"""USA Ranger -> a US Army rifleman as of the late 2020s (realism mod, Real-units on).

    blender -b --factory-startup --python inf_ranger.py -- --orig <dir> --out <dir> [--size 2048] [--samples 48]

OCP uniform (Army Combat Uniform in Scorpion W2), Enhanced Combat Helmet in coyote with NVG shroud, ballistic
glasses and a comms headset, a plate carrier with three rifle magazine pouches, an admin pouch and a radio, a
battle belt, knee pads, coyote gloves and boots; the XM7 rifle (Next Generation Squad Weapon) with its suppressor
and XM157 optic. Team colour: the plate carrier (as the original's vest) and the left shoulder patch.

Models (EA's skeletons, read for their bind pose): AIRNGR_SKN on AIRNGR_SKL (every Ranger, the generals' copies,
the Chinese 'Agent' of the campaign), AIRNGR_F_SKN on AIRNGR_F_SKL (raising the flag on a captured building).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry  # noqa: E402
import kit  # noqa: E402
import soldier as so  # noqa: E402
from soldier import *  # noqa: E402,F401,F403

SKIN_TONE = (0.70, 0.52, 0.40)


def build(sk, rig):
    body = so.Body(rig, bulk=1.12)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.helmet(sk, info, "ach", mat=MAT_HELMET)
    kit.headset(sk, info)
    kit.eyepro(sk, info)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_GEAR, front_mags=3, radio=True)
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR)
    kit.assault_pack(sk, body, info, mat=MAT_GEAR, size=0.85)
    kit.knee_pads(sk, body, rig, mat=MAT_PAD)
    kit.shoulder_patch(sk, body, rig, "l", mat=MAT_TEAM2)
    info["gun"] = kit.rifle_xm7(sk, rig)
    return info


PALETTE = {
    MAT_SKIN: dict(col=SKIN_TONE, tint=0.1, lift=0.45),
    MAT_UNIFORM: dict(camo="ocp"),
    MAT_CLOTH: dict(col=(0.55, 0.50, 0.38)),
    MAT_TEAM: dict(team=True),
    MAT_TEAM2: dict(team=True),
    MAT_GEAR: dict(col=(0.50, 0.43, 0.30), tint=0.12),          # coyote brown
    MAT_STRAP: dict(col=(0.40, 0.34, 0.24)),
    MAT_HELMET: dict(col=(0.52, 0.45, 0.32), tint=0.1),
    MAT_PAD: dict(col=(0.36, 0.31, 0.22)),
    MAT_GLOVE: dict(col=(0.40, 0.35, 0.26)),
    MAT_BOOT: dict(col=(0.50, 0.41, 0.28)),                     # coyote boots
    MAT_SOLE: dict(col=(0.20, 0.17, 0.13)),
    MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
    MAT_METAL: dict(col=(0.22, 0.22, 0.23), gloss=0.35),
    MAT_FURN: dict(col=(0.50, 0.42, 0.29), tint=0.05),          # the XM7 is coyote
    MAT_OPTIC: dict(col=(0.15, 0.30, 0.45), gloss=0.8),
    MAT_GLASS: dict(col=(0.10, 0.10, 0.12), gloss=0.9),
}

SPEC = dict(
    unit="ranger",
    texture="ZHCA_RM_Ranger.tga",
    attack="AIRNGR_ATA",
    build=build,
    palette=PALETTE,
    models=[
        dict(skn="AIRNGR_SKN", skl="AIRNGR_SKL", mesh="AIRNGR-SKN"),
        dict(skn="AIRNGR_F_SKN", skl="AIRNGR_F_SKL", mesh="AIRNGR-SKN", flag="ATFlag01.tga"),
    ],
)

if __name__ == "__main__":
    infantry.run(SPEC)
