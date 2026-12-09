"""USA Colonel Burton -> a US Army Special Forces operator (realism mod, Real-units on).

Multicam-style uniform, a ball cap with a comms headset, a full beard, a plate carrier (team colour) and shoulder
patch (team colour), the M4A1 SOPMOD with suppressor; his knife on EA's BONE_KNIFE and the demolition pack (his
timed charges) on BONE_BOMBPACK. Model: AIHERO_SKN on AIHERO_SKL (EA's separate KNIFE mesh is part of ours).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry, kit  # noqa: E402
import soldier as so  # noqa: E402
from inf_common import *  # noqa: E402,F401,F403


def build(sk, rig):
    body = so.Body(rig, bulk=1.05)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.cap(sk, info, mat=MAT_CLOTH, style="ball")
    kit.headset(sk, info)
    kit.hair(sk, info, "beard")
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_TEAM, front_mags=3, radio=True)
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, holster=True)
    kit.shoulder_patch(sk, body, rig, "l", mat=MAT_TEAM2)
    kit.prop_box(sk, rig, "BONE_BOMBPACK", (-0.7, -0.9, 0.0), (0.7, 1.0, 0.9), MAT_GEAR, grow=1.5)
    kit.knife(sk, rig, "BONE_KNIFE", (-3.2, -0.4, 0.1), (2.8, 0.4, 0.3))
    info["gun"] = kit.carbine_m4(sk, rig)
    return info


SPEC = dict(unit="burton", texture="ZHCA_RM_Burton.tga", attack="AIHERO_ATA", build=build,
            palette=us_palette(skin=(0.72, 0.54, 0.41), uniform=(0.34, 0.36, 0.28), MAT_CLOTH=dict(col=(0.30, 0.30, 0.27)),
                               MAT_HAIR=dict(col=(0.24, 0.17, 0.11))),
            models=[dict(skn="AIHERO_SKN", skl="AIHERO_SKL", mesh="AIHERO1_SKIN")])

if __name__ == "__main__":
    infantry.run(SPEC)
