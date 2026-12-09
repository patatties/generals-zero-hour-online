"""China Black Lotus -> a PLA special operations intelligence officer (realism mod, Real-units on).

A dark grey-black tactical suit, hair tied back in a ponytail, a comms headset, a slim plate carrier (team colour),
gloves; on EA's prop bones her hacking case (case and lid) and the uplink dish on its mast. No weapon (as EA's).
Model: NIHERO_SKN on NIHERO_SKL (EA's separate CASE / CASELID / SATCOM meshes are part of ours).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry, kit  # noqa: E402
import soldier as so  # noqa: E402
from inf_common import *  # noqa: E402,F401,F403


def build(sk, rig):
    body = so.Body(rig, bulk=0.95, head=1.06, hands=1.1, boots=1.05)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    kit.hair(sk, info, "ponytail")
    kit.headset(sk, info)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_GEAR, front_mags=2, radio=True)
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, holster=True, ifak=False)
    kit.rugged_laptop(sk, rig, "BONE_CASE", "BONE_CASELID", (-2.9, -1.6, -0.7), (2.9, 1.6, 0.4),
                      (-3.1, 0.0, 0.0), (2.8, 3.2, 0.0), mat=MAT_BLACK)
    kit.dish_on_mast(sk, rig, "BONE_COMSAT", (-0.2, -1.5, -0.2), (0.7, 1.5, 5.5))
    return info


SPEC = dict(unit="blacklotus", texture="ZHCA_RM_BlkLotus.tga", attack=None, build=build,
            palette=pla_palette(skin=(0.86, 0.68, 0.53), uniform=(0.16, 0.17, 0.19),
                                MAT_GEAR=dict(col=(0.12, 0.12, 0.13), tint=0.1),
                                MAT_STRAP=dict(col=(0.10, 0.10, 0.11)),
                                MAT_GLOVE=dict(col=(0.10, 0.10, 0.10)),
                                MAT_BOOT=dict(col=(0.11, 0.11, 0.11)),
                                MAT_PAD=dict(col=(0.14, 0.14, 0.15))),
            stubble=1.0,
            models=[dict(skn="NIHERO_SKN", skl="NIHERO_SKL", mesh="NIHERO_SKIN")])

if __name__ == "__main__":
    infantry.run(SPEC)
