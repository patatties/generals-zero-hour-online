"""GLA Angry Mob -> five rioting civilians of 2003 (realism mod, Real-units on). The members: inf_mob1..5.py.

    blender -b --factory-startup --python inf_mob3.py -- --orig <dir> --out <dir> [--size 2048] [--samples 48]

Five different civilians, each with a piece or two in the team colour (a shirt, a beanie and scarf, a
waistcoat, a track jacket, a headband and scarf): EA's mob reads as a crowd of colours, ours as a crowd of people in one side's colour. Their
weapons (PISTOL_01, AK47, FIREBOMB_01, ROCK_01) and EA's flashes are EA's own sub-objects, kept as they are: the
animations show and hide them by name.

Models: UIMOB01_SKN .. UIMob05_SKN, each on its own skeleton UIMOB0n_SKL.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infantry  # noqa: E402
import kit  # noqa: E402
import kit_gla as gla  # noqa: E402
import soldier as so  # noqa: E402
from soldier import *  # noqa: E402,F401,F403

MAT_PANTS = MAT_HELMET
TONES = [(0.70, 0.52, 0.37), (0.62, 0.45, 0.31), (0.74, 0.56, 0.41), (0.66, 0.48, 0.34), (0.58, 0.42, 0.29)]

# n: (mesh, props, shirt, pants, sleeves, footwear height, look)
MOB = {
    1: ("UIMOB01_SKN", ("PISTOL_01", "AK47", "FIREBOMB_01", "MUZZLEFX01", "MUZZLEAKFX01"),
        dict(team=True), dict(camo="denim"), "rolled", 0.10, "teamshirt"),
    2: ("UIMOB02_SKN", ("FIREBOMB_01", "AK47", "ROCK_01", "MUZZLEAKFX01"),
        dict(col=(0.52, 0.46, 0.34), tint=0.08), dict(col=(0.20, 0.20, 0.22)), "full", 0.10, "scarf"),
    3: ("UIMOB03_SKIN", ("PISTOL_01", "AK47", "FIREBOMB_01", "MUZZLEFX01", "MUZZLEAKFX01"),
        dict(col=(0.84, 0.82, 0.76)), dict(col=(0.30, 0.28, 0.24)), "rolled", 0.12, "waistcoat"),
    4: ("UIMOB04_SKIN", ("ROCK_01", "PISTOL_01", "AK47", "FIREBOMB_01", "MUZZLEFX01", "MUZZLEAKFX01"),
        dict(team=True), dict(col=(0.14, 0.14, 0.16)), "full", 0.10, "tracksuit"),
    5: ("UIMOB05_SKIN", ("PISTOL_01", "AK47", "FIREBOMB_01", "MUZZLEFX01", "MUZZLEAKFX01"),
        dict(camo="dcu6"), dict(col=(0.40, 0.38, 0.30)), "full", 0.18, "headband"),
}


def spec(n):
    mesh, props, shirt, pants, sleeves, boot_h, look = MOB[n]
    tone = TONES[n - 1]
    shirt_mat = MAT_TEAM if look in ("teamshirt", "tracksuit") else MAT_UNIFORM

    def build(sk, rig):
        body = so.Body(rig, bulk=0.95 + 0.02 * (n % 3))
        info = so.build_body(sk, body, mat_shirt=shirt_mat, mat_pants=MAT_PANTS, sleeves=sleeves, gloves=False,
                             boot_h=boot_h)
        kit.hair(sk, info, style="short")
        if n in (1, 3, 5):
            kit.hair(sk, info, style="beard")
        if look == "teamshirt":
            gla.kufi(sk, info, mat=MAT_CLOTH)
        elif look == "scarf":
            gla.beanie(sk, info, mat=MAT_TEAM)
            gla.shemagh(sk, info, mat=MAT_TEAM2, style="scarf")
        elif look == "waistcoat":
            gla.kufi(sk, info, mat=MAT_LIGHT)
            gla.waistcoat(sk, body, info, mat=MAT_TEAM, open_front=True)
        elif look == "tracksuit":
            gla.track_stripes(sk, body, rig, info, mat=MAT_LIGHT)
        elif look == "headband":
            gla.headband(sk, info, mat=MAT_TEAM2)
            gla.shemagh(sk, info, mat=MAT_TEAM, style="scarf")
            gla.satchel(sk, body, info, mat=MAT_GEAR, side=-1, size=0.9)
        return info

    palette = {
        MAT_SKIN: dict(col=tone, tint=0.1, lift=0.45),
        MAT_UNIFORM: shirt,
        MAT_PANTS: pants,
        MAT_CLOTH: dict(camo="shemagh_red") if look == "headband" else dict(col=(0.78, 0.76, 0.70) if n == 1 else (0.14, 0.14, 0.15)),
        MAT_HAIR: dict(col=(0.08, 0.07, 0.06)),
        MAT_LIGHT: dict(col=(0.86, 0.85, 0.80)),
        MAT_TEAM: dict(team=True),
        MAT_TEAM2: dict(team=True),
        MAT_GLOVE: dict(col=tone),
        MAT_BOOT: dict(col=(0.30, 0.24, 0.18) if n % 2 else (0.68, 0.66, 0.62)),     # sandals-brown / trainers
        MAT_SOLE: dict(col=(0.12, 0.11, 0.10)),
        MAT_STRAP: dict(col=(0.20, 0.18, 0.15)),
        MAT_GEAR: dict(col=(0.30, 0.28, 0.22)),
        MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
    }
    skn = "UIMob05_SKN" if n == 5 else "UIMOB0%d_SKN" % n
    skl = "UIMob05_SKL" if n == 5 else "UIMOB0%d_SKL" % n
    return dict(unit="mob%d" % n, texture="ZHCA_RM_Mob%d.tga" % n, attack=None, build=build, palette=palette, skip_unused=True, skip=("fore_l",),
                stubble=0.9, models=[dict(skn=skn, skl=skl, mesh=mesh, keep=props)])


if __name__ == "__main__":
    infantry.run(spec(int(os.environ.get("MOB", "1"))))
