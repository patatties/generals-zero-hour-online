"""USA Pathfinder -> a US Army sniper (realism mod, Real-units on).

A full ghillie suit over DCU: a hood and layered jute tufts over head, shoulders, back, arms and legs; team colour on
the armbands, a marker panel on the back and the rag round the rifle; the Barrett M82A1 (.50 BMG) with scope and
bipod. EA's DUM_CAMO bones (its camouflage net) get no geometry.
Model: AIPFDR_SKN on AIPFDR_SKL (Zero Hour's version; the Pathfinder and the generals' copies).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry, kit  # noqa: E402
import soldier as so  # noqa: E402
from inf_common import *  # noqa: E402,F401,F403


def build(sk, rig):
    body = so.Body(rig, bulk=0.98)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    # a full ghillie suit (hood and jute tufts over head, shoulders, back, arms and legs, on their bones), team
    # colour on armbands, the marker panel on the back and the rag round the rifle; the Barrett M82A1 (.50 BMG)
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR)
    kit.armbands(sk, body, rig, mat=MAT_TEAM2)
    kit.ghillie_suit(sk, body, info, rig, mats=(MAT_CLOTH, MAT_PAD, MAT_HAIR))
    kit.marker_panel(sk, body, info, mat=MAT_TEAM)
    info["gun"] = kit.rifle_m82a1(sk, rig)
    return info


SPEC = dict(unit="pathfinder", texture="ZHCA_RM_Pathfndr.tga", attack="AIPFDR_ATA", build=build,
            palette=us_palette(skin=(0.74, 0.56, 0.43), MAT_CLOTH=dict(col=(0.42, 0.42, 0.26), tint=0.45),
                               MAT_PAD=dict(col=(0.40, 0.33, 0.22), tint=0.45), MAT_HAIR=dict(col=(0.60, 0.54, 0.36), tint=0.4)),
            models=[dict(skn="AIPFDR_SKN", skl="AIPFDR_SKL", mesh="AIPFDR_SKIN")])

if __name__ == "__main__":
    infantry.run(SPEC)
