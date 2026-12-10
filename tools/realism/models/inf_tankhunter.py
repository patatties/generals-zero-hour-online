"""China Tank Hunter -> a PLA anti-tank gunner of 2003 with the PF-89 (realism mod, Real-units on).

Type 99 woodland, a patrol cap with team band, load-bearing vest (team colour), a big pack for the rounds, the
PF-89 80 mm launcher with its optical sight. EA's BONE_WARHEAD (the visible RPG round) gets no geometry: the PF-89's
round sits in the tube.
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
    kit.cap(sk, info, mat=MAT_UNIFORM, band=MAT_TEAM2, style="patrol")
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_TEAM, front_mags=2, radio=False, kind="vest")
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, ifak=False)
    kit.assault_pack(sk, body, info, mat=MAT_GEAR, size=1.3)
    info["gun"] = kit.launcher_pf89(sk, rig)
    return info


SPEC = dict(unit="tankhunter", texture="ZHCA_RM_TankHntr.tga", attack="NIMSST_ATA", build=build,
            palette=pla_palette(), flash=1.6,
            models=[dict(skn="NIMSST_SKN", skl="NIMSST_SKL", mesh="AIMSSL_SKIN")])

if __name__ == "__main__":
    infantry.run(SPEC)
