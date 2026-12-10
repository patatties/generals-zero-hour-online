# Real-units: scale

All real vehicles are roughly to scale with each other, but compressed: the bigger the real thing, the more it is
shrunk (owner: "hoe groter (en dus ongepaster) hoe harder we het moeten inperken"). One curve per class, S = game
units per metre:

    ground vehicles (D = real hull length in m, without gun overhang):
        S = 4.57 * (D / 7.0) ** -0.3          game length = 32 * (D / 7) ** 0.7
    aircraft and helicopters (D = max(real length, real span / rotor diameter) in m):
        S = 2.80 * (D / 15.0) ** -0.4         game size = 42 * (D / 15) ** 0.6   (anchored on the released F-16)

Every unit stays within +-10 % of its curve value, except two that the owner wants as big as the EA models they
replace (decision of 9 Dec): the Mi-17 (Helix, S 4.27: main rotor 91.0 units, EA's ~91; it replaced the Z-8, which had S 4.80 for the same rotor) and the H-6K (carpet bomber,
S 3.90: span 130.6, EA's 130.3). They follow EA's size, not the curve (2.36 / 2.00). Where the original's bones force something else (wheel bones,
rotor hub, ramp hinge) it gets as close as the bones allow, inside +-10 % if at all possible, with a note. Bones never
move: the mesh is scaled around them, weapon parts are lengthened or shortened to reach their bones, wheels stay
centred on TIRE bones. Collision footprints stay the original's. Released units that are inside the band (Abrams,
Leopard 2, F-16) are left as they are.

### Exceptions (owner decisions)

* `rq4` (RQ-4 Global Hawk on the Spy Drone): S = 0.4725, a quarter of its curve value 1.89. To the curve it was as
  big as the AC-130 (75 units span), and since the game flies the Spy Drone very low over the map, it looked
  ridiculous (owner, 9 Dec: "I understand it's that big in reality, but because it flies so low it looks
  ridiculous"). Now 6.9 units long with an 18.9 unit span, a bit wider than EA's drone (12.8).

* `himars` (M142 HIMARS on the Tomahawk): built at its full real length, 7.6 m (34.7 units), not pulled in to
  the 7 m Stryker's 32 units as before (owner, 10 Dec: the HIMARS is not to be kept small). S stays 4.57, which is
  +2.5 % on the curve's 4.46 for 7.6 m, so it is inside the band; the exception is only that it is longer than the
  Stryker. To let the whole launcher module tilt on EA's `TURRETEL` pivot (README, the Tomahawk), the truck sits
  2.51 m forward of EA's layout: -8.2 to 26.6 units instead of about -17 to 17.

## Ground vehicles

Real size = length x width x height in metres (the vehicle as modelled; ~ = about). Game L x W = the new model's
measured extent in game units (visible meshes, guns and blades included); EA L = the original model's length.

| unit | real vehicle | real L x W x H (m) | D (m) | S curve | S | off curve | game L x W | EA L | note |
|---|---|---|---|---|---|---|---|---|---|
| `ugv` | robotic combat vehicle (THeMIS-class) | 2.94 (tracks) x 2.49 x 1.40 | ~4.5 | 5.22 | 4.8 | -8 % | 19.1 x 11.8 | 25.3 | the tracks fill EA's track footprint at 4.8; 5.2 would overrun it |
| `hmmwv` | HMMWV M1151 | 4.57 x 2.31 x 1.90 | 4.6 | 5.18 | 5.30 | +2 % | 27.2 x 15.1 | 25.4 | S from the TIRE bones' wheelbase (3.30 m) |
| `m997` | M997 ambulance | 5.2 x 2.16 x 2.6 | 5.2 | 5.00 | 5.30 | +6 % | 29.2 x 16.5 | 27.1 | the HMMWV's wheel bones |
| `t62a` | T-62A | 6.63 (hull, drawn 6.20; 9.0 with gun and drums as modelled, real 9.34) x 3.44 (fender boxes) x 2.41 (cupola) | 6.63 | 4.65 | 4.6 | -1 % | 41.4 x 15.8 | 37.5 | hull drawn 6.5 % short (owner: too long); turret over road wheel 3; gun axis on EA's muzzle bone (1.96 m up); NG version the same |
| `forklift` | Lishi CPCD-70 rough-terrain forklift (China dozer) | 6.2 (forks to counterweight) x 2.45 (tyres) x 3.04 (mast) | 5.0 | 5.05 | 5.0 | -1 % | 31 x 12.3 | 39.7 | shorter than EA's dozer like the real thing; tyres on EA's tread bones |
| `mshorad` | M-SHORAD Stryker | 6.95 x 2.72 x ~3.3 | 7.0 | 4.57 | 4.6 | +1 % | 33.3 x 13.7 | 27.3 | |
| `leonidas` | Stryker Leonidas HPM | 6.95 x 2.72 x 2.15 (roof) | 7.0 | 4.57 | 4.2 | -8 % | 29.9 x 12.0 | 28.7 | array top on EA's beam bone |
| `himars` | M142 HIMARS | 7.6 x 2.4 x 3.2 | 7.6 | 4.46 | 4.57 | +2.5 % | ~35 x ~14 | 26.2 | **owner: full real length** (see Exceptions); was 7.0 m / 32 units, before that 3.5 (24.5 units) |
| `dragon` | ZBD-04A with a flame projector | 7.25 x 3.3 x 1.85 (roof; ~3.9 projector top) | 7.25 | 4.52 | 4.5 | 0 % | 33.0 x 15.2 | 25.3 | narrower than EA's (21.8 wide): tread meshes on EA's bones drawn at the real track centres; nozzle on WEAPONA01, 0.6 m behind the bow |
| `ecm` | ZBD-04 EW | 7.25 x 3.3 x 1.85 (roof; ~4.1 mast top) | 7.25 | 4.52 | 4.5 | 0 % | 33.0 x 15.2 | 27.5 | the Dragon's hull, 0.30 m further back; array face on WEAPONA01 |
| `overlord` | Type 99A (comic twin-gun) | 7.3 (hull; 10.8 with guns) x 3.5 x 2.84 (turret roof) | 7.3 | 4.51 | 4.95 | +9.8 % | 53.4 x 19.6 | 56.0 | EA's gun and add-on bones are high (gun axis 2.54 m, add-on mount 3.03 m); guns on EA's barrel axes 1.47 m off centre |
| `emperor` | Type 99A Command (twin-gun) | 7.3 (hull; 11.0 with guns) x 3.5 x 6.9 (beacon) | 7.3 | 4.51 | 4.95 | +9.8 % | 54.2 x 24.5 | 54.9 | the Overlord's hull; gun pods on EA's muzzle axes, beacon on EA's bone |
| `gattlingtank` | PGZ-09 SPAAG | 7.3 x 3.3 x 3.32 (turret roof) | 7.3 | 4.51 | 4.5 | 0 % | 34.1 x 15.1 | 29.9 | twin 35 mm as a rotary twin on EA's one BARREL01 |
| `inferno` | PLZ-05 | 7.3 (hull; 11.4 with gun) x 3.4 x 3.15 | 7.3 | 4.51 | 4.5 | 0 % | 51.4 x 17.7 | 49.1 | real-length L/52 gun on EA's muzzle bone |
| `leopard2` | Leopard 2A6 (released) | 7.7 (hull; 11.0 with gun) x 3.75 x 3.0 | 7.7 | 4.44 | 4.15 | -7 % | 45.9 x 15.7 | 44.4 | muzzle on EA's bone |
| `supplytruck` | Shaanxi SX2190-style 6x6 | 7.8 x 2.5 x 2.95 (cab roof) | 7.8 | 4.42 | 4.4 | -1 % | 35.1 x 14.7 | 34.5 | EA's tyre bones fit (wheelbase 3.71 + 1.38 m); tyres 0.27 m inboard of the bones; 11.6 wide over the body |
| `abrams` | M1A2 Abrams, desert (released; version 4) | 7.93 (hull; 9.77 with gun) x 3.66 x 2.64 (turret roof) | 7.9 | 4.41 | 4.8 | +9 % | 52.3 x 20.9 | 48.4 | |
| `troopcrawler` | ZBL-08 8x8 | 8.0 x 3.04 x 2.18 (roof) | 8.0 | 4.39 | 4.6 | +5 % | 38.9 x 15.1 | 44.4 | S from the WHEEL bones (1.36 m tyres, wheelbase 5.61 m, real ~5.3); Assault 39.7 x 17.4 (EA's 47.1) |
| `listeningoutpost` | ZBL-08 radar reconnaissance | 8.2 x 3.04 x 2.75 (module roof; ~5.7 radar up) | 8.0 | 4.39 | 4.39 | 0 % | 38.8 x 14.4 | 38.4 | axles 1 and 4 on the TIRE bones, wheelbase stretched 9 % (5.34 m); deployed mast module 25.3 wide over the outriggers |
| `dozer` | armoured D9-class dozer | 8.1 x 4.26 (blade) x 3.96 | 8.1 | 4.37 | 4.0 | -8 % | 32.4 x 17.0 | 40.9 | blade 17.0 units (EA 17.3) |
| `nukecannon` | 2S7 Pion (PLA paint) | 10.5 x 3.38 x 2.45 (cab roof) | 10.5 | 4.05 | 4.05 | 0 % | 47.6 x 14.0 | 61.1 | much smaller than EA's; tube 15 % short (8.62 m from the trunnions, between EA's muzzle bones), trunnions 0.5 m high |

## Aircraft

Real size = length x span (rotor diameter for helicopters) in metres. Game L x span = the new airframe in game units
(rotor tip to tail rotor tip for helicopters); EA L x span = the original's. The original aircraft are not to any
common scale (the Spectre is drawn bigger than the cargo plane, the Spy drone smaller than a fighter); the curve
puts them in order, so the big ones shrink against EA's and the small ones grow.

| unit | real aircraft | real L x span (m) | D (m) | S curve | S | off curve | game L x span | EA L x span | note |
|---|---|---|---|---|---|---|---|---|---|
| `f16` | F-16C Block 50/52 | 15.0 x 9.96 | 15.0 | 2.80 | 2.8 | 0 % | 42 x 27.9 | 41.2 x 33.4 | not built since the jet swap (was the Aurora; its scripts are fitted to the Stealth fighter, 38.9 x 24.8) |
| `f35` | F-35A Lightning II | 15.67 x 10.7 | 15.7 | 2.75 | 2.75 | 0 % | 43.1 x 29.4 | 41.2 x 33.4 | Aurora and Alpha Aurora since the jet swap (was the Stealth fighter at 2.5, which is EA's again); nose on the Aurora's nose |
| `a10` | A-10C Thunderbolt II | 16.26 x 17.53 | 17.5 | 2.63 | 2.5 | -5 % | 40.7 x 43.8 | 45.3 x 44.2 | wingtips on the contrail bones, muzzle on MUZZLE01 |
| `apache` | AH-64E Apache | 17.7 (rotors turning) x 14.6 | 17.7 | 2.62 | 2.62 | 0 % | 44.8 x 38.4 | 51.9 x 51.5 | was 3.3; nose and boom stretched 1.2x / 1.4x to reach the gun and tail rotor bones, wing 6.2 m (real 5.2) for the outer stores |
| `f22` | F-22A Raptor | 18.92 x 13.56 | 18.9 | 2.55 | 2.55 | 0 % | 48.2 x 34.6 | 35.6 x 26.3 | was 1.9; scaled about the nozzles (BURNERFX bones), the contrail bones now 1.6 m inboard of the tips |
| `ch47` | CH-47F Chinook | 30.1 (rotors turning) x 18.3 | 30.1 | 2.12 | 2.12 | 0 % | 68.6 x 38.8 | 71.2 x 41.4 | was 2.5; the hub bones are 14.1 m apart here (real 11.9): the cabin is stretched 1.29x and the pylons are taller. Combat Chinook (AG): 2.54 (+20 %), its skeleton is EA's Chinook x 1.2 |
| `ac130` | AC-130J Ghostrider | 29.8 x 40.4 | 40.4 | 1.89 | 1.89 | 0 % | 56.3 x 76.2 | 87.5 x 51 (79 wings swung) | was 2.4; the 30 mm on a blister out to EA's pivot, the 105 flash spans EA's two muzzle bones |
| `rq4` | RQ-4 Global Hawk | 14.5 x 39.9 | 39.9 | 1.89 | 0.4725 | -75 % (exception) | 6.9 x 18.9 | 9.6 x 12.8 | owner exception (see below): a quarter of the curve; was 1.89 (28.1 x 75.4); orbit circle widened 1.5x (radius 11.1) |
| `c17` | C-17A Globemaster III | 53.0 x 51.75 | 53.0 | 1.69 | 1.69 | 0 % | 82 (89 with the stabiliser tips) x 90.4 | 91.3 x 111.7 | was 2.0; the ramp hinge at its real station on DOOR01, the contrail bones carried in to the winglet tips |
| `mig` | J-10C (China MiG, Nuke MiG) | 16.9 x 9.75 | 16.9 | 2.67 | 2.67 | 0 % | 45.1 x 26.0 | 33.0 x 23.2 | scaled about the single nozzle on the BURNERFX bones (nose at x 28.3); contrail bones 0.5 m inboard of the delta tips |
| `helix` | Mi-17 (Mi-8MTV / Mi-171) | 25.3 (rotors turning) x 21.3 | 25.3 | 2.27 | **4.27** | EA size (owner) | 108 overall (fuselage 81), rotor 91.0 | body ~73, rotor ~91 | **exception: EA's size, not the curve** (main rotor as wide as EA's). Our animation carries PROPELLER01 onto the Mi-17 mast (3.75 ahead of, 3.1 below EA's lower hub) and PROPELLER02 to the tail rotor on the left of the pylon; cockpit stretched 1.08x so the nose reaches EA's gun bones |
| `h6k` | H-6K (carpet bomber) | 34.8 x 33.0 | 34.8 | 2.00 | **3.90** | EA size (owner) | 137.7 x 130.6 | 121 x 130 | **exception: EA's size, not the curve** (span = EA's; contrail bones now at our tips' span, 1.6 m ahead of the tip). Bomb bay under the Y-20 ramp (EA's bay door, Y-20 unchanged), hinge at station 20.7; healthy engine trails still start at EA's off-airframe bones (no animation in that state) |
| `y20` | Y-20A Kunpeng (China cargo plane) | 47.0 x 45.0 | 47.0 | 1.77 | 1.77 | 0 % | 84 x 79.7 | 96 x 110 | ramp hinge at its real station on DOOR01, ramp +-2.95 wide so it also fits under the H-6K; fan faces and effect bones carried by its animation |
