# Real-units: scale

All real vehicles are roughly to scale with each other, but compressed: the bigger the real thing, the more it is
shrunk (owner: "hoe groter (en dus ongepaster) hoe harder we het moeten inperken"). One curve per class, S = game
units per metre:

    ground vehicles (D = real hull length in m, without gun overhang):
        S = 4.57 * (D / 7.0) ** -0.3          game length = 32 * (D / 7) ** 0.7
    aircraft and helicopters (D = max(real length, real span / rotor diameter) in m):
        S = 2.80 * (D / 15.0) ** -0.4         game size = 42 * (D / 15) ** 0.6   (anchored on the released F-16)

Every unit stays within +-10 % of its curve value. Where the original's bones force something else (wheel bones,
rotor hub, ramp hinge) it gets as close as the bones allow, inside +-10 % if at all possible, with a note. Bones never
move: the mesh is scaled around them, weapon parts are lengthened or shortened to reach their bones, wheels stay
centred on TIRE bones. Collision footprints stay the original's. Released units that are inside the band (Abrams,
Leopard 2, F-16) are left as they are.

## Ground vehicles

Real size = length x width x height in metres (the vehicle as modelled; ~ = about). Game L x W = the new model's
measured extent in game units (visible meshes, guns and blades included); EA L = the original model's length.

| unit | real vehicle | real L x W x H (m) | D (m) | S curve | S | off curve | game L x W | EA L | note |
|---|---|---|---|---|---|---|---|---|---|
| `ugv` | robotic combat vehicle (THeMIS-class) | 2.94 (tracks) x 2.49 x 1.40 | ~4.5 | 5.22 | 4.8 | -8 % | 19.1 x 11.8 | 25.3 | the tracks fill EA's track footprint at 4.8; 5.2 would overrun it |
| `hmmwv` | HMMWV M1151 | 4.57 x 2.31 x 1.90 | 4.6 | 5.18 | 5.30 | +2 % | 27.2 x 15.1 | 25.4 | S from the TIRE bones' wheelbase (3.30 m) |
| `m997` | M997 ambulance | 5.2 x 2.16 x 2.6 | 5.2 | 5.00 | 5.30 | +6 % | 29.2 x 16.5 | 27.1 | the HMMWV's wheel bones |
| `mshorad` | M-SHORAD Stryker | 6.95 x 2.72 x ~3.3 | 7.0 | 4.57 | 4.6 | +1 % | 33.3 x 13.7 | 27.3 | |
| `leonidas` | Stryker Leonidas HPM | 6.95 x 2.72 x 2.15 (roof) | 7.0 | 4.57 | 4.2 | -8 % | 29.9 x 12.0 | 28.7 | array top on EA's beam bone |
| `himars` | M142 HIMARS | 7.0 x 2.4 x 3.2 | 7.0 | 4.57 | 4.57 | 0 % | 32.2 x 15.6 | 26.2 | was 3.5 (24.5 units) |
| `leopard2` | Leopard 2A6 (released) | 7.7 (hull; 11.0 with gun) x 3.75 x 3.0 | 7.7 | 4.44 | 4.15 | -7 % | 45.9 x 15.7 | 44.4 | muzzle on EA's bone |
| `abrams` | M1A2 SEPv3 Abrams (released) | 7.93 (hull; 9.77 with gun) x 3.66 x 2.44 | 7.9 | 4.41 | 4.8 | +9 % | 52.3 x 20.9 | 48.4 | |
| `dozer` | armoured D9-class dozer | 8.1 x 4.26 (blade) x 3.96 | 8.1 | 4.37 | 4.0 | -8 % | 32.4 x 17.0 | 40.9 | blade 17.0 units (EA 17.3) |

## Aircraft

(filled in by the aircraft batch)

| unit | real aircraft | real length x span (m) | D (m) | S curve | S | off curve | game L x span | EA L | note |
|---|---|---|---|---|---|---|---|---|---|
| `f16` | F-16C Block 50/52 (released) | 15.0 x 9.96 | 15.0 | 2.80 | 2.8 | 0 % | | | |
