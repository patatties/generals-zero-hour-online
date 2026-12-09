"""China Tank Hunter -> a PLA anti-tank gunner with the PF-98 (realism mod, Real-units on).

Type 07 woodland digital, QGF-03 helmet with team band, load-bearing vest (team colour), a pack for the rounds,
the PF-98 120 mm launcher with its fire control sight. EA's BONE_WARHEAD (the visible RPG round) gets no geometry:
the PF-98's round sits in the tube. Model: NIMSST_SKN on NIMSST_SKL.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry, kit  # noqa: E402
import soldier as so  # noqa: E402
from inf_common import *  # noqa: E402,F401,F403


def build(sk, rig):
    body = so.Body(rig, bulk=1.06)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.helmet(sk, info, "qgf", mat=MAT_HELMET, band=MAT_TEAM2, nvg=False)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_GEAR, front_mags=2, radio=False, kind="vest")
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, ifak=False)
    kit.assault_pack(sk, body, info, mat=MAT_GEAR, size=1.0)
    kit.knee_pads(sk, body, rig, mat=MAT_PAD)
    info["gun"] = kit.launcher_pf98(sk, rig)
    return info


SPEC = dict(unit="tankhunter", texture="ZHCA_RM_TankHntr.tga", attack="NIMSST_ATA", build=build,
            palette=pla_palette(), flash=1.6,
            models=[dict(skn="NIMSST_SKN", skl="NIMSST_SKL", mesh="AIMSSL_SKIN")])

if __name__ == "__main__":
    infantry.run(SPEC)
