"""China Mini-gunner (Infantry General) -> a PLA heavy gunner with a six-barrel microgun (realism mod, Real-units on).

As the Red Guard (Type 07, QGF-03 with team band, vest in team colour) with a microgun and its ammunition backpack.
Models: NICNSCI_SKN on NICNSC_SKL (Zero Hour), and NICNSC_F_SKN is the Red Guard's (the flag-raising model both
share) -- built by inf_redguard.py, not here.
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
    kit.helmet(sk, info, "qgf", mat=MAT_HELMET, band=MAT_TEAM2, nvg=False)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_GEAR, front_mags=2, radio=False, kind="vest")
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR, ifak=False)
    kit.ammo_backpack(sk, body, info, mat=MAT_GEAR)
    kit.knee_pads(sk, body, rig, mat=MAT_PAD)
    info["gun"] = kit.microgun(sk, rig)
    return info


SPEC = dict(unit="minigunner", texture="ZHCA_RM_MiniGnr.tga", attack="NICNSC_ATA", build=build,
            palette=pla_palette(), flash=1.3,
            models=[dict(skn="NICNSCI_SKN", skl="NICNSC_SKL", mesh="NICNSC_SKIN")])

if __name__ == "__main__":
    infantry.run(SPEC)
