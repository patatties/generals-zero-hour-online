"""Shared palettes and the run wrapper of the infantry scripts (realism mod, Real-units on)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from soldier import *  # noqa: E402,F401,F403


def us_palette(skin=(0.70, 0.52, 0.40), uniform="ocp", **over):
    """US Army: OCP, coyote gear and boots."""
    p = {
        MAT_SKIN: dict(col=skin, tint=0.1, lift=0.45),
        MAT_UNIFORM: dict(camo=uniform) if isinstance(uniform, str) else dict(col=uniform, tint=0.08),
        MAT_CLOTH: dict(col=(0.55, 0.50, 0.38), tint=0.2),
        MAT_TEAM: dict(team=True),
        MAT_TEAM2: dict(team=True),
        MAT_GEAR: dict(col=(0.50, 0.43, 0.30), tint=0.12),
        MAT_STRAP: dict(col=(0.40, 0.34, 0.24)),
        MAT_HELMET: dict(col=(0.52, 0.45, 0.32), tint=0.1),
        MAT_PAD: dict(col=(0.36, 0.31, 0.22)),
        MAT_GLOVE: dict(col=(0.40, 0.35, 0.26)),
        MAT_BOOT: dict(col=(0.50, 0.41, 0.28)),
        MAT_SOLE: dict(col=(0.20, 0.17, 0.13)),
        MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
        MAT_METAL: dict(col=(0.24, 0.24, 0.25), gloss=0.4),
        MAT_FURN: dict(col=(0.50, 0.42, 0.29), tint=0.05),
        MAT_OPTIC: dict(col=(0.15, 0.30, 0.45), gloss=0.8),
        MAT_GLASS: dict(col=(0.10, 0.10, 0.12), gloss=0.9),
        MAT_HAIR: dict(col=(0.20, 0.14, 0.09)),
        MAT_TUBE: dict(col=(0.36, 0.38, 0.25), tint=0.06),
        MAT_LIGHT: dict(col=(0.35, 0.75, 0.95), gloss=0.6),
    }
    for k, v in over.items():
        p[globals()[k]] = v
    return p


def pla_palette(skin=(0.80, 0.62, 0.46), uniform="type07", **over):
    """PLA Ground Force: Type 07 woodland digital, olive webbing, black boots, dark polymer weapons."""
    p = {
        MAT_SKIN: dict(col=skin, tint=0.1, lift=0.45),
        MAT_UNIFORM: dict(camo=uniform) if isinstance(uniform, str) else dict(col=uniform, tint=0.08),
        MAT_CLOTH: dict(col=(0.38, 0.43, 0.28)),
        MAT_TEAM: dict(team=True),
        MAT_TEAM2: dict(team=True),
        MAT_GEAR: dict(col=(0.34, 0.39, 0.25), tint=0.12),
        MAT_STRAP: dict(col=(0.26, 0.30, 0.19)),
        MAT_HELMET: dict(camo="type07"),
        MAT_PAD: dict(col=(0.22, 0.25, 0.17)),
        MAT_GLOVE: dict(col=(0.24, 0.27, 0.19)),
        MAT_BOOT: dict(col=(0.20, 0.18, 0.15)),
        MAT_SOLE: dict(col=(0.12, 0.11, 0.10)),
        MAT_BLACK: dict(col=(0.10, 0.10, 0.10), gloss=0.15),
        MAT_METAL: dict(col=(0.32, 0.32, 0.33), gloss=0.5),
        MAT_FURN: dict(col=(0.17, 0.18, 0.16), tint=0.05),
        MAT_OPTIC: dict(col=(0.45, 0.12, 0.10), gloss=0.8),
        MAT_GLASS: dict(col=(0.10, 0.10, 0.12), gloss=0.9),
        MAT_HAIR: dict(col=(0.06, 0.05, 0.05), gloss=0.2),
        MAT_TUBE: dict(col=(0.30, 0.34, 0.22), tint=0.06),
        MAT_LIGHT: dict(col=(0.35, 0.75, 0.95), gloss=0.6),
    }
    for k, v in over.items():
        p[globals()[k]] = v
    return p
