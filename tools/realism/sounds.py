"""Real-units sounds: one A-10C GAU-8/A Avenger salvo, synthesized from scratch (numpy only, seeded noise).

    python sounds.py <out> [a10gau8 ...] [--demo <dir>]

Writes <out>\\Data\\Audio\\Sounds\\rm_a10gau8_a/_b/_c.wav (44100 Hz, mono, 16-bit PCM: the format of EA's gun sound
vspewe1a-c; mono so the game places it in 3D), the event <out>\\Data\\INI\\SoundEffects\\RM_RealUnitSounds.ini and the
weapon map <out>\\Data\\ZHO\\RealUnitSounds.txt (engine: WeaponStore::applyRealUnitSounds); with --demo <dir> also
a10gau8-demo.wav (the three salvos in a row). No recording is used: every sound below is computed from sine waves and
seeded random noise, so the output is the same on every run. build.ps1 runs it with Blender's Python (it has numpy)
for the units whose entry has `Sounds` and packs the result into the realism pak (Real-units only).

What one salvo is made of, as heard near the target, the jet some hundred metres away. The rounds fly faster than
sound, so the impacts come first and the gun's BRRRRT arrives after them (Peter, after a real strafe):
  * the impacts (1.0-1.5 s): 30 mm HEI rounds bursting on the ground at the firing rate, scattered in time: each a
    sharp crack, a low thump (55-95 Hz) and a spray of dirt; a low rumble that builds; a short diffuse "room" of air
    and ground, softer and duller than the gun (about -7 dB).
  * a gap of 0.35-0.75 s, then the gun, as long as the salvo, louder: 30 mm rounds at 65-70 per second (the GAU-8's 3,900-4,200 rounds a minute; the barrels spin up over the
    first 0.15 s). Each round is a short crack, a noisy mid "slap" and a low thump (damped sines near 70-230 Hz);
    at 14-15 ms apart they fuse into the deep tearing buzz, "BRRRRT", whose pitch is the firing rate. A noise layer
    gated by the round pulses gives the tearing grain, a soft saturation the snarl, and a low-pass the distance.
  * the report: the burst comes back from the landscape late and dull: a few discrete echoes 0.3-1.2 s behind the
    gun and a diffuse rolling tail (noise impulse response, about 2 s), so the burst rolls on after the gun stops.
The first version's casing pings are gone: heard from the target area they don't fit (and the GAU-8 keeps its cases).
"""
import os
import struct
import sys

import numpy as np

SR = 44100


def fft_filter(x, lo=None, hi=None, order=2):
    """zero-phase Butterworth-shaped band filter in the frequency domain (offline, any length)"""
    n = 1 << int(np.ceil(np.log2(len(x) + 1)))
    X = np.fft.rfft(x, n)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    h = np.ones_like(f)
    if hi:
        h /= np.sqrt(1.0 + (f / hi) ** (2 * order))
    if lo:
        with np.errstate(divide='ignore'):
            h /= np.sqrt(1.0 + (lo / np.maximum(f, 1e-6)) ** (2 * order))
    return np.fft.irfft(X * h, n)[:len(x)]


def low_shelf(x, fc, gain):
    """scale everything below fc by gain (smooth, zero-phase)"""
    n = 1 << int(np.ceil(np.log2(len(x) + 1)))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    lowness = 1.0 / np.sqrt(1.0 + (f / fc) ** 4)
    return np.fft.irfft(np.fft.rfft(x, n) * (1.0 - (1.0 - gain) * lowness), n)[:len(x)]


def convolve(x, ir):
    n = 1 << int(np.ceil(np.log2(len(x) + len(ir))))
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n), n)[:len(x) + len(ir) - 1]


def env_decay(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))


def round_shot(rng):
    """one 30 mm round as heard from a distance: crack + slap + thump (about 60 ms)"""
    n = int(0.06 * SR)
    t = np.arange(n) / SR
    crack = fft_filter(rng.standard_normal(n), lo=1500, hi=4000) * env_decay(n, 0.0009) * 1.1
    slap = fft_filter(rng.standard_normal(n), lo=300, hi=2200) * env_decay(n, 0.0045) * 1.5
    thump = np.zeros(n)
    for f, a, tau in ((rng.uniform(62, 78), 0.5, 0.018), (rng.uniform(125, 150), 0.8, 0.012),
                      (rng.uniform(200, 240), 0.7, 0.008), (rng.uniform(320, 400), 0.5, 0.005),
                      (rng.uniform(520, 640), 0.3, 0.003)):
        thump += a * np.sin(2 * np.pi * f * t + rng.uniform(0, 2 * np.pi)) * np.exp(-t / tau)
    att = np.minimum(1.0, t / 0.0008)        # no click at the very start
    return (crack + slap + 0.9 * thump) * att


def gun(rng, burst, rate):
    """the burst itself: round times (spin-up, jitter), the rounds, a gated noise layer, saturation"""
    total = burst + 0.15
    times, tt, k = [], 0.0, 0
    while tt < burst:
        times.append(tt)
        r = rate * (0.72 + 0.28 * min(1.0, tt / 0.15))      # barrels spinning up
        tt += (1.0 / r) * (1.0 + rng.normal(0, 0.012))
        k += 1
    n = int(total * SR)
    out = np.zeros(n)
    pulses = np.zeros(n)
    shots = [round_shot(rng) for _ in range(12)]
    for i, t0 in enumerate(times):
        s = shots[rng.integers(len(shots))] * rng.uniform(0.8, 1.15)
        a = int(t0 * SR)
        m = min(len(s), n - a)
        out[a:a + m] += s[:m]
        pulses[a] = 1.0
    # tearing grain: band noise opened by each round (smoothed pulse train)
    gate = convolve(pulses, env_decay(int(0.012 * SR), 0.004))[:n]
    grain = fft_filter(rng.standard_normal(n), lo=300, hi=3200) * gate * 0.8
    # weight: the pulse train itself, low-passed (the "R" in BRRRT)
    body = fft_filter(convolve(pulses, env_decay(int(0.02 * SR), 0.006))[:n], lo=40, hi=260, order=3)
    body /= max(1e-9, np.abs(body).max())
    x = out + grain + 0.25 * body * np.abs(out).max()
    x /= np.abs(x).max()
    x = np.tanh(2.2 * x) / np.tanh(2.2)                    # snarl
    x = fft_filter(x, lo=45, hi=4500, order=2)              # a few hundred metres away
    x = low_shelf(x, 140, 0.5)                              # small speakers: the buzz lives in its harmonics
    return x, times


def report(rng, dry, tail):
    """the landscape's answer: discrete late echoes and a rolling diffuse tail, dull"""
    src = fft_filter(dry, hi=1400, order=2)
    n_ir = int(tail * SR)
    ir = np.zeros(n_ir)
    for d, g in ((0.30, 0.50), (0.47, 0.38), (0.72, 0.30), (0.98, 0.20), (1.25, 0.13)):
        d *= rng.uniform(0.92, 1.08)
        smear = fft_filter(rng.standard_normal(int(0.07 * SR)), hi=900) * env_decay(int(0.07 * SR), 0.018)
        smear /= np.abs(smear).sum() / 6.0
        a = int(d * SR)
        ir[a:a + len(smear)] += g * smear[:max(0, n_ir - a)]
    t = np.arange(n_ir) / SR
    diffuse = fft_filter(rng.standard_normal(n_ir), lo=40, hi=700, order=2)
    roll = 1.0 + 0.5 * np.sin(2 * np.pi * rng.uniform(1.3, 2.1) * t + rng.uniform(0, 6))   # slow rolling
    onset = np.clip((t - 0.22) / 0.25, 0, 1)
    diffuse *= onset * np.exp(-(t - 0.22).clip(0) / 0.55) * roll
    ir += 0.012 * diffuse / max(1e-9, np.abs(diffuse).max()) * 6
    return convolve(src, ir)


def impact(rng):
    """one 30 mm HEI round bursting on the ground, heard from the jet's side of the field: a sharp crack, a low
    thump and a spray of dirt (about 120 ms)"""
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    crack = fft_filter(rng.standard_normal(n), lo=700, hi=7000) * env_decay(n, 0.0009) * 1.8
    f = rng.uniform(55, 95)
    thump = np.sin(2 * np.pi * f * t + rng.uniform(0, 6.3)) * np.exp(-t / rng.uniform(0.02, 0.035)) * 0.8
    thump += np.sin(2 * np.pi * 2.1 * f * t) * np.exp(-t / 0.012) * 0.3
    d = int(rng.uniform(0.004, 0.025) * SR)
    dirt = np.zeros(n)
    dirt[d:] = (fft_filter(rng.standard_normal(n - d), lo=200, hi=2500) * env_decay(n - d, rng.uniform(0.03, 0.05)) *
                rng.uniform(0.25, 0.5))
    return (crack + thump + dirt) * np.minimum(1.0, t / 0.0004)


def impacts(rng, burst, rate):
    """the salvo landing: a ripple of bursts at the firing rate, scattered in time (the rounds land along a line),
    a low rumble that builds, all a little diffuse (a short room of air and ground) and dull"""
    n = int((burst + 0.6) * SR)
    out = np.zeros(n)
    t = 0.0
    while t < burst:
        s = impact(rng) * rng.uniform(0.3, 1.0) ** 1.5
        a = int(t * SR)
        m = min(len(s), n - a)
        out[a:a + m] += s[:m]
        t += (1.0 / rate) * rng.uniform(0.75, 1.25)
    tt = np.arange(n) / SR
    rumble = fft_filter(rng.standard_normal(n), lo=25, hi=140, order=3)
    rumble *= np.clip(tt / burst, 0, 1) ** 0.7 * np.exp(-(tt - burst).clip(0) / 0.25)
    out += 0.35 * rumble / max(1e-9, np.abs(rumble).max()) * np.abs(out).max()
    room = fft_filter(rng.standard_normal(int(0.25 * SR)), hi=3000) * env_decay(int(0.25 * SR), 0.045)
    room[0] = 0
    wet = convolve(out, room)[:n]
    out = out + 0.22 * wet * np.abs(out).max() / max(1e-9, np.abs(wet).max())
    out = np.tanh(1.2 * out / np.abs(out).max()) / np.tanh(1.2)
    fade = int(0.15 * SR)
    out[-fade:] *= np.linspace(1, 0, fade) ** 2              # the rumble's end, no click
    return fft_filter(out, lo=35, hi=6000)


def burst_sound(seed, burst, rate, gap=0.5, tail=2.4):
    """one salvo as heard from the target area: first the rounds landing (they fly faster than sound), then, after
    the gap, the gun's BRRRRT arriving from the far-away jet, louder, with the landscape's rolling answer"""
    rng = np.random.default_rng(seed)
    hit = impacts(rng, burst, rate)
    dry, _ = gun(rng, burst, rate)
    g0 = int((burst + gap) * SR)
    n = g0 + int((burst + tail) * SR)
    x = np.zeros(n)
    x[:len(hit)] += 0.6 * hit
    x[g0:g0 + len(dry)] += dry[:n - g0]
    rep = report(rng, dry, tail)
    x[g0:] += 0.8 * rep[:n - g0] / max(1e-9, np.abs(rep).max())
    # fade the very end
    fade = int(0.3 * SR)
    x[-fade:] *= np.linspace(1, 0, fade) ** 2
    # level: the BRRRT about as loud as EA's gun samples (RMS 0.25; theirs 0.18-0.2, but the game stacks up to
    # three of theirs), peaks softly limited under -0.5 dBFS
    x *= 0.25 / np.sqrt(np.mean(x[g0:g0 + int(burst * SR)] ** 2))
    over = np.abs(x) > 0.8
    x[over] = np.sign(x[over]) * (0.8 + 0.14 * np.tanh((np.abs(x[over]) - 0.8) / 0.14))
    return x


def write_wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype('<i2').tobytes()
    with open(path, 'wb') as f:
        f.write(b'RIFF' + struct.pack('<I', 36 + len(pcm)) + b'WAVE')
        f.write(b'fmt ' + struct.pack('<IHHIIHH', 16, 1, 1, SR, SR * 2, 2, 16))
        f.write(b'data' + struct.pack('<I', len(pcm)) + pcm)


# Each sound: the weapon whose fire sound it becomes (Real-units only), its AudioEvent and the wav variants
# (name suffix, seed, salvo seconds, rounds per second, gap seconds from the impacts' end to the gun). The event
# is played once per shot by the game (FiringTracker, fire-and-forget; the A-10 fires every 2 logic frames for
# 3-4 s of a strafe run), so one wav is a whole salvo: Limit = 1 without interrupt lets the first shot play it
# and drops the requests that come while it plays; the next salvo starts with the first shot after it ended.
SOUNDS = {
    'a10gau8': {
        'weapon': 'A10ThunderboltVulcan',          # AmericaJetA10Thunderbolt and its AirF_/Lazr_/SupW_ copies only
        'event': 'RM_A10Gau8',
        'variants': (('a', 101, 1.2, 69.0, 0.5), ('b', 202, 1.5, 66.0, 0.35), ('c', 303, 1.0, 70.0, 0.75)),
        'make': burst_sound,
        'ini': """; A-10C Thunderbolt II (Real-units): one GAU-8/A salvo: the rounds landing, then the gun's burst and its rolling report
; (tools/realism/sounds.py).
; EA's A10ThunderboltVulcan plays SpectreGunshipGattlingWeapon (shared with the AC-130's gattling) every shot;
; Data\ZHO\RealUnitSounds.txt makes it play this one instead. One wav is a whole burst, so Limit 1 without
; interrupt: the first shot plays it, the shots during it are dropped.
AudioEvent RM_A10Gau8
  Sounds     = rm_a10gau8_a rm_a10gau8_b rm_a10gau8_c
  Control    = random
  Volume     = 80
  PitchShift = -4 4
  MinRange   = 175
  Limit      = 1
  Priority   = high
  Type       = world shrouded everyone
End
""",
    },
}


def main(argv):
    """sounds.py <out> <name> [<name> ...] [--demo <dir>]"""
    demo = None
    if '--demo' in argv:
        k = argv.index('--demo')
        demo = argv[k + 1]
        argv = argv[:k] + argv[k + 2:]
    out, names = argv[0], argv[1:] or list(SOUNDS)
    wavs = os.path.join(out, 'Data', 'Audio', 'Sounds')
    ini = os.path.join(out, 'Data', 'INI', 'SoundEffects')
    zho = os.path.join(out, 'Data', 'ZHO')
    for d in (wavs, ini, zho):
        os.makedirs(d, exist_ok=True)
    events, remap = [], ['# Real-units weapon fire sounds (tools/realism/sounds.py; engine: WeaponStore::applyRealUnitSounds)',
                         '# WeaponName = AudioEventName']
    for name in names:
        snd = SOUNDS[name]
        played = []
        for suffix, seed, burst, rate, gap in snd['variants']:
            x = snd['make'](seed, burst, rate, gap)
            p = os.path.join(wavs, 'rm_%s_%s.wav' % (name, suffix))
            write_wav(p, x)
            g0 = int((burst + gap) * SR)
            loud = np.sqrt(np.mean(x[g0:g0 + int(burst * SR)] ** 2))
            hits = np.sqrt(np.mean(x[:int(burst * SR)] ** 2))
            print('%s: %.2f s, salvo %.1f s at %d rounds/s, gun %.2f s later, peak %.2f, RMS impacts %.3f, gun %.3f' %
                  (p, len(x) / SR, burst, rate, burst + gap, np.abs(x).max(), hits, loud))
            played.append(x)
        events.append(snd['ini'])
        remap.append('%s = %s' % (snd['weapon'], snd['event']))
        if demo:
            os.makedirs(demo, exist_ok=True)
            gap = np.zeros(int(0.8 * SR))
            p = os.path.join(demo, '%s-demo.wav' % name)
            write_wav(p, np.concatenate([np.concatenate([x, gap]) for x in played]))
            print(p)
    with open(os.path.join(ini, 'RM_RealUnitSounds.ini'), 'w', newline='\r\n') as f:
        f.write('\n'.join(events))
    with open(os.path.join(zho, 'RealUnitSounds.txt'), 'w', newline='\r\n') as f:
        f.write('\n'.join(remap) + '\n')


if __name__ == '__main__':
    main(sys.argv[1:])
