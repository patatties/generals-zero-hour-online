"""USA Pathfinder -> a US Army sniper (realism mod, Real-units on).

OCP with a boonie hat and a ghillie veil over the shoulders, a sniper's chest rig (team colour) and a team-coloured
shoulder patch, the Mk22 MRAD with scope and suppressor. EA's DUM_CAMO bones (its camouflage net) get no geometry.
Model: AIPFDR_SKN on AIPFDR_SKL (Zero Hour's version; the Pathfinder and the generals' copies).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry, kit  # noqa: E402
import soldier as so  # noqa: E402
from inf_common import *  # noqa: E402,F401,F403


def build(sk, rig):
    body = so.Body(rig, bulk=1.08)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.cap(sk, info, mat=MAT_UNIFORM, style="boonie")
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_GEAR, front_mags=2, radio=True, kind="vest")
    kit.ghillie_veil(sk, body, info, mat=MAT_CLOTH)
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR)
    kit.knee_pads(sk, body, rig, mat=MAT_PAD)
    kit.shoulder_patch(sk, body, rig, "l", mat=MAT_TEAM2)
    info["gun"] = kit.rifle_mk22(sk, rig)
    return info


SPEC = dict(unit="pathfinder", texture="ZHCA_RM_Pathfndr.tga", attack="AIPFDR_ATA", build=build,
            palette=us_palette(skin=(0.74, 0.56, 0.43), MAT_CLOTH=dict(col=(0.50, 0.46, 0.32), tint=0.35)),
            models=[dict(skn="AIPFDR_SKN", skl="AIPFDR_SKL", mesh="AIPFDR_SKIN")])

if __name__ == "__main__":
    infantry.run(SPEC)
