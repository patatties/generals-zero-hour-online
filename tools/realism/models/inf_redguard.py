"""China Red Guard -> a PLA rifleman of 2003 (realism mod, Real-units on).

Type 99 woodland uniform, the QGF-02 helmet with a team-coloured cover band, a load-bearing vest with pouches all
round (team colour), belt, gloves, boots; the QBZ-95 bullpup with its bayonet.

Models (EA's skeletons, read for their bind pose): NICNSC_SKN on NICNSC_SKL (every Red Guard, the generals' copies,
the campaign's), NICNSC_F_SKN on NICNSC_F_SKL (raising the flag). EA's separate BAYONETTE mesh goes: the bayonet is
part of our rifle.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry  # noqa: E402
import kit  # noqa: E402
import soldier as so  # noqa: E402
from inf_common import *  # noqa: E402,F401,F403

SKIN_TONE = (0.80, 0.62, 0.46)


def build(sk, rig):
    body = so.Body(rig, bulk=0.97)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.helmet(sk, info, "qgf", mat=MAT_HELMET, band=MAT_TEAM2, nvg=False)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_TEAM, front_mags=4, radio=False, kind="vest")
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, ifak=False)
    info["gun"] = kit.rifle_qbz95(sk, rig, bayonet=True)
    return info


PALETTE = pla_palette(skin=SKIN_TONE)

SPEC = dict(
    unit="redguard",
    texture="ZHCA_RM_RedGuard.tga",
    attack="NICNSC_ATA",
    build=build,
    palette=PALETTE,
    stubble=0.95,
    models=[
        dict(skn="NICNSC_SKN", skl="NICNSC_SKL", mesh="NICNSC_SKIN"),
        dict(skn="NICNSC_F_SKN", skl="NICNSC_F_SKL", mesh="NICNSC_SKIN", flag="ZHCA_PMNFlag.tga"),
    ],
)

if __name__ == "__main__":
    infantry.run(SPEC)
