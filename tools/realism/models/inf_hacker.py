"""China Hacker -> a PLA cyber / electronic warfare operator (realism mod, Real-units on).

Type 07 uniform, a patrol cap with team band, glasses, a load-bearing vest (team colour) and a radio pack; on EA's
prop bones a rugged field terminal (case and lid), the telescopic antenna and the flat-panel satcom terminal,
which EA's animations unfold and hide. No weapon. Model: NIHCKR_SKN on NIHCKR_SKL.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry, kit  # noqa: E402
import soldier as so  # noqa: E402
from inf_common import *  # noqa: E402,F401,F403


def build(sk, rig):
    body = so.Body(rig, bulk=0.94)
    info = so.build_body(sk, body, sleeves="full", gloves=False)
    kit.cap(sk, info, mat=MAT_BLACK, band=MAT_TEAM2, style="ball")
    kit.eyepro(sk, info)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_TEAM, front_mags=2, radio=False, kind="vest")
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, ifak=False)
    kit.assault_pack(sk, body, info, mat=MAT_GEAR, size=0.9)
    kit.rugged_laptop(sk, rig, "BONE_CASE_MAIN", "BONE_CASE_LID", (-2.7, -1.4, -0.5), (2.7, 1.3, 0.4),
                      (-2.8, 0.0, 0.0), (2.7, 2.7, 0.0))
    kit.whip_antenna(sk, rig, "BONE_ANT_BOT", "BONE_ANT_TOP")
    kit.flat_panel_antenna(sk, rig, "BONE_SATCOM", (-0.3, -1.6, -2.7), (0.7, 1.4, 2.9))
    return info


SPEC = dict(unit="hacker", texture="ZHCA_RM_Hacker.tga", attack=None, build=build,
            palette=pla_palette(skin=(0.82, 0.64, 0.48), uniform=(0.20, 0.22, 0.25), MAT_GEAR=dict(col=(0.30, 0.33, 0.24), tint=0.1),
                                MAT_GLASS=dict(col=(0.25, 0.32, 0.36), gloss=0.9)),
            models=[dict(skn="NIHCKR_SKN", skl="NIHCKR_SKL", mesh="HCKR_SKIN")])

if __name__ == "__main__":
    infantry.run(SPEC)
