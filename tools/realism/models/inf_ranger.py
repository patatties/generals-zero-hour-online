"""USA Ranger -> a US Army rifleman of 2003 (realism mod, Real-units on).

    blender -b --factory-startup --python inf_ranger.py -- --orig <dir> --out <dir> [--size 2048] [--samples 48]

DCU (three-colour desert), the PASGT helmet in a DCU cover with a team-coloured scrim band and goggles, the
Interceptor vest with its pouches (team colour), belt, assault pack, desert boots; the M16A2 with its carry handle.

Models (EA's skeletons, read for their bind pose): AIRNGR_SKN on AIRNGR_SKL (every Ranger, the generals' copies,
the Chinese 'Agent' of the campaign), AIRNGR_F_SKN on AIRNGR_F_SKL (raising the flag on a captured building).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry  # noqa: E402
import kit  # noqa: E402
import soldier as so  # noqa: E402
from inf_common import *  # noqa: E402,F401,F403

SKIN_TONE = (0.70, 0.52, 0.40)


def build(sk, rig):
    body = so.Body(rig, bulk=1.0)
    info = so.build_body(sk, body, sleeves="full", gloves=True)
    # 2003: DCU, the PASGT in a DCU cover with a team-coloured scrim band and goggles, the Interceptor vest
    # (team colour) with its pouches, a assault pack, the M16A2
    kit.helmet_pasgt(sk, info, mat=MAT_HELMET, band=MAT_TEAM2)
    kit.plate_carrier(sk, body, info, mat=MAT_TEAM, pouches=MAT_TEAM, front_mags=3, radio=False, kind="vest")
    kit.belt(sk, body, info, mat=MAT_GEAR, pouches=MAT_GEAR)
    kit.assault_pack(sk, body, info, mat=MAT_GEAR, size=0.85)
    kit.shoulder_patch(sk, body, rig, "l", mat=MAT_TEAM2)
    info["gun"] = kit.rifle_m16a2(sk, rig)
    return info


PALETTE = us_palette(skin=SKIN_TONE)

SPEC = dict(
    unit="ranger",
    texture="ZHCA_RM_Ranger.tga",
    attack="AIRNGR_ATA",
    build=build,
    palette=PALETTE,
    models=[
        dict(skn="AIRNGR_SKN", skl="AIRNGR_SKL", mesh="AIRNGR-SKN"),
        dict(skn="AIRNGR_F_SKN", skl="AIRNGR_F_SKL", mesh="AIRNGR-SKN", flag="ATFlag01.tga"),
    ],
)

if __name__ == "__main__":
    infantry.run(SPEC)
