"""USA Missile Defender -> a US Army Javelin gunner (realism mod, Real-units on).

OCP, ECH helmet, plate carrier (team colour) with a shoulder patch (team colour), the FGM-148 Javelin with its
Command Launch Unit; a pack on EA's BONE_PACK and a pouch on BONE_SIDEBAG (both animated by EA's reload).
Model: NITHNT_SKN on NITHNT_SKL (the Missile Defender and the generals' copies).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry, kit  # noqa: E402
import soldier as so  # noqa: E402
from inf_common import *  # noqa: E402,F401,F403


def build(sk, rig):
    body = so.Body(rig, bulk=1.12)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.helmet(sk, info, "ach", mat=MAT_HELMET)
    kit.headset(sk, info)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_GEAR, front_mags=2, radio=False)
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR)
    kit.knee_pads(sk, body, rig, mat=MAT_PAD)
    kit.shoulder_patch(sk, body, rig, "l", mat=MAT_TEAM2)
    kit.prop_box(sk, rig, "BONE_PACK", (0.1, -1.3, -1.0), (0.9, 1.1, 0.9), MAT_GEAR, grow=1.35)
    kit.prop_box(sk, rig, "BONE_SIDEBAG", (-0.4, -1.0, -1.2), (0.6, 1.0, 1.1), MAT_GEAR, grow=1.1)
    info["gun"] = kit.launcher_javelin(sk, rig)
    return info


SPEC = dict(unit="missiledefender", texture="ZHCA_RM_MsslDef.tga", attack="NITHNT_ATA", build=build,
            palette=us_palette(skin=(0.62, 0.45, 0.34)), flash=1.6,
            models=[dict(skn="NITHNT_SKN", skl="NITHNT_SKL", mesh="NITHNT_SKIN")])

if __name__ == "__main__":
    infantry.run(SPEC)
