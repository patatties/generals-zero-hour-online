"""USA Pilot -> a USAF aircrew member after ejection (realism mod, Real-units on).

Sage-green flight suit, HGU-55/P flight helmet with a team-coloured visor housing, a survival vest (team colour),
flight gloves, black boots, the survival radio on EA's BONE_RDO. No weapon (as EA's pilot).
Model: AIRPLT_SKN on AIRPLT_SKL.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry, kit  # noqa: E402
import soldier as so  # noqa: E402
from inf_common import *  # noqa: E402,F401,F403


def build(sk, rig):
    body = so.Body(rig, bulk=0.97)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.flight_helmet(sk, info, mat=MAT_HELMET, visor=MAT_TEAM2)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_TEAM, front_mags=2, radio=False, kind="vest")
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, ifak=False)
    kit.handheld_radio(sk, rig, "BONE_RDO", (-0.5, -0.2, -1.1), (0.5, 0.4, 1.5))
    return info


SPEC = dict(unit="pilot", texture="ZHCA_RM_Pilot.tga", attack=None, build=build,
            palette=us_palette(skin=(0.76, 0.58, 0.45), uniform=(0.45, 0.47, 0.36),
                               MAT_HELMET=dict(col=(0.56, 0.57, 0.51), gloss=0.3),
                               MAT_GEAR=dict(col=(0.36, 0.38, 0.27), tint=0.1),
                               MAT_GLOVE=dict(col=(0.55, 0.47, 0.33)),
                               MAT_BOOT=dict(col=(0.14, 0.13, 0.12))),
            models=[dict(skn="AIRPLT_SKN", skl="AIRPLT_SKL", mesh="RPILOT_SKN")])

if __name__ == "__main__":
    infantry.run(SPEC)
