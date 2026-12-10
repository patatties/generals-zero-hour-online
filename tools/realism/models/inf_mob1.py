"""GLA Angry Mob member 1 (see inf_mob.py)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import infantry  # noqa: E402
import inf_mob  # noqa: E402

if __name__ == "__main__":
    infantry.run(inf_mob.spec(1))
