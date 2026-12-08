# Zero Hour Online - generates our explosion sound layers (our own work, GPL; see mod/fx/README.md)
#
#   .\mod\fx\make-sounds.ps1 [-Out <dir>]     (default: <repo>\build\fx-sounds)
#
# Writes Data\Audio\Sounds\zho_*.wav (22050 Hz, mono, 16-bit: 3D-positioned like EA's world sounds), three
# variants each. Everything is synthesized from seeded noise, so the output is the same on every run and no
# outside recordings are needed. The events that play them are in Data\INI\SoundEffects\ZHO_Explosions.ini.
param([string]$Out = '')
$ErrorActionPreference = 'Stop'
if (-not $Out) { $Out = Join-Path (Split-Path (Split-Path $PSScriptRoot)) 'build\fx-sounds' }
$dir = Join-Path $Out 'Data\Audio\Sounds'
New-Item -ItemType Directory -Force $dir | Out-Null

Add-Type -TypeDefinition @'
using System;
using System.IO;

public static class ZhoSound
{
    const int RATE = 22050;

    class Rng {
        uint s;
        public Rng(int seed) { s = (uint)seed * 2654435761u + 12345u; if (s == 0) s = 1; }
        public double Next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (s & 0xFFFFFF) / 16777216.0; }
        public double Noise() { return Next() * 2.0 - 1.0; }
        public double Range(double a, double b) { return a + (b - a) * Next(); }
    }

    // RBJ biquad
    class Biquad {
        double b0, b1, b2, a1, a2, x1, x2, y1, y2;
        public static Biquad LowPass(double f, double q) { var b = new Biquad(); b.SetLP(f, q); return b; }
        public static Biquad BandPass(double f, double q) { var b = new Biquad(); b.SetBP(f, q); return b; }
        public static Biquad HighPass(double f, double q) { var b = new Biquad(); b.SetHP(f, q); return b; }
        public void SetLP(double f, double q) {
            double w = 2 * Math.PI * Math.Min(f, RATE * 0.45) / RATE, al = Math.Sin(w) / (2 * q), c = Math.Cos(w), a0 = 1 + al;
            b0 = (1 - c) / 2 / a0; b1 = (1 - c) / a0; b2 = b0; a1 = -2 * c / a0; a2 = (1 - al) / a0;
        }
        public void SetBP(double f, double q) {
            double w = 2 * Math.PI * Math.Min(f, RATE * 0.45) / RATE, al = Math.Sin(w) / (2 * q), c = Math.Cos(w), a0 = 1 + al;
            b0 = al / a0; b1 = 0; b2 = -al / a0; a1 = -2 * c / a0; a2 = (1 - al) / a0;
        }
        public void SetHP(double f, double q) {
            double w = 2 * Math.PI * Math.Min(f, RATE * 0.45) / RATE, al = Math.Sin(w) / (2 * q), c = Math.Cos(w), a0 = 1 + al;
            b0 = (1 + c) / 2 / a0; b1 = -(1 + c) / a0; b2 = b0; a1 = -2 * c / a0; a2 = (1 - al) / a0;
        }
        public double Run(double x) {
            double y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2;
            x2 = x1; x1 = x; y2 = y1; y1 = y; return y;
        }
    }

    // small Schroeder reverb: the open-field "roll" of a blast
    static double[] Reverb(double[] x, double mix, double size, int seed) {
        int[] combs = { 1557, 1617, 1491, 1422 }, aps = { 225, 556 };
        var rng = new Rng(seed);
        var y = new double[x.Length];
        for (int c = 0; c < combs.Length; c++) {
            int d = (int)(combs[c] * size * rng.Range(0.95, 1.05));
            var buf = new double[d]; int i = 0; double lp = 0;
            for (int n = 0; n < x.Length; n++) {
                double o = buf[i]; lp = o * 0.6 + lp * 0.4;
                buf[i] = x[n] + lp * 0.84; i = (i + 1) % d; y[n] += o * 0.25;
            }
        }
        foreach (int a in aps) {
            int d = (int)(a * size); var buf = new double[d]; int i = 0;
            for (int n = 0; n < y.Length; n++) {
                double b = buf[i], o = -y[n] + b; buf[i] = y[n] + b * 0.5; i = (i + 1) % d; y[n] = o;
            }
        }
        var r = new double[x.Length];
        for (int n = 0; n < x.Length; n++) r[n] = x[n] * (1 - mix) + y[n] * mix;
        return r;
    }

    // low boom: rumbling noise whose bright part dies first, a sub "thump", and a slowly rolling tail
    public static double[] Boom(double dur, double sub, double bright, double tail, int seed) {
        var rng = new Rng(seed);
        int n = (int)(dur * RATE); var x = new double[n];
        var lp = Biquad.LowPass(bright, 0.7); var lp2 = Biquad.LowPass(bright, 0.7);
        double roll = 0, rollT = 0, phase = 0;
        for (int i = 0; i < n; i++) {
            double t = (double)i / RATE;
            if (i % 64 == 0) {
                double f = 90 + (bright - 90) * Math.Exp(-t / (0.12 * tail));
                lp.SetLP(f, 0.7); lp2.SetLP(f, 0.7);
            }
            if (t >= rollT) { roll = rng.Range(0.55, 1.0); rollT = t + rng.Range(0.05, 0.16); }
            double env = Math.Min(1, t / 0.004) * (0.55 * Math.Exp(-t / (0.09 * tail)) + 0.45 * Math.Exp(-t / (0.9 * tail)));
            double rumble = lp2.Run(lp.Run(rng.Noise())) * 2.4;
            double fsub = sub * (1.0 + 0.9 * Math.Exp(-t / 0.08));
            phase += 2 * Math.PI * fsub / RATE;
            double thump = Math.Sin(phase) * Math.Exp(-t / (0.22 * tail)) * Math.Min(1, t / 0.006);
            x[i] = env * rumble * (0.75 + 0.25 * roll) + thump * 0.9;
        }
        return Fade(Reverb(x, 0.35, 1.0 + 0.3 * tail, seed + 7), 0.4);
    }

    // a distant echo of the blast off hills and buildings: dull, late, in a few reflections
    public static double[] Echo(int seed) {
        var rng = new Rng(seed);
        var dry = Boom(2.6, 38, 520, 1.3, seed + 100);
        int n = (int)(3.6 * RATE); var x = new double[n];
        double[] taps = { 0.0, rng.Range(0.30, 0.45), rng.Range(0.75, 1.0) };
        double[] gains = { 1.0, 0.55, 0.3 };
        for (int k = 0; k < taps.Length; k++) {
            int off = (int)(taps[k] * RATE); var lp = Biquad.LowPass(700 - 180 * k, 0.7);
            for (int i = 0; i < dry.Length && i + off < n; i++) x[i + off] += lp.Run(dry[i]) * gains[k];
        }
        return Fade(x, 0.5);
    }

    // debris: grains of falling pieces, dense at first and thinning out
    public static double[] Debris(double dur, double fLo, double fHi, double q, double grainMs, int count, double bed, int seed) {
        var rng = new Rng(seed);
        int n = (int)(dur * RATE); var x = new double[n];
        for (int g = 0; g < count; g++) {
            double t0 = Math.Pow(rng.Next(), 1.8) * (dur - 0.25) + 0.02;
            double amp = rng.Range(0.25, 1.0) * (1.0 - 0.6 * t0 / dur);
            double len = grainMs / 1000.0 * rng.Range(0.6, 1.6);
            var bp1 = Biquad.BandPass(rng.Range(fLo, fHi), q); var bp2 = Biquad.BandPass(rng.Range(fLo, fHi) * 1.7, q);
            int s = (int)(t0 * RATE), e = Math.Min(n, s + (int)(len * 4 * RATE));
            for (int i = s; i < e; i++) {
                double t = (double)(i - s) / RATE;
                double v = rng.Noise() * Math.Exp(-t / len) * Math.Min(1, t / 0.0015);
                x[i] += (bp1.Run(v) + 0.5 * bp2.Run(v)) * amp * 3.0;
            }
        }
        if (bed > 0) {
            var lp = Biquad.LowPass(fHi * 0.6, 0.7);
            for (int i = 0; i < n; i++) {
                double t = (double)i / RATE;
                x[i] += lp.Run(rng.Noise()) * bed * Math.Min(1, t / 0.1) * Math.Exp(-t / (dur * 0.35));
            }
        }
        return Fade(Reverb(x, 0.25, 0.8, seed + 3), 0.3);
    }

    // fire: a deep whoosh as the fuel catches, with crackle
    public static double[] Whoosh(int seed) {
        var rng = new Rng(seed);
        double dur = 2.2; int n = (int)(dur * RATE); var x = new double[n];
        var bp = Biquad.BandPass(300, 0.9); var lp = Biquad.LowPass(160, 0.7);
        for (int i = 0; i < n; i++) {
            double t = (double)i / RATE;
            if (i % 64 == 0) bp.SetBP(260 + 900 * Math.Exp(-Math.Pow((t - 0.25) / 0.3, 2)), 0.9);
            double env = Math.Min(1, t / 0.12) * Math.Exp(-t / 0.7);
            double v = rng.Noise();
            x[i] = (bp.Run(v) * 1.6 + lp.Run(v) * 1.2) * env;
            if (rng.Next() < 0.0025 * Math.Exp(-t / 0.9)) x[i] += rng.Range(-0.9, 0.9);
        }
        return Fade(Reverb(x, 0.3, 1.1, seed + 5), 0.4);
    }

    // chemical: pressurised hiss of the gas cloud
    public static double[] Hiss(int seed) {
        var rng = new Rng(seed);
        double dur = 2.4; int n = (int)(dur * RATE); var x = new double[n];
        var hp = Biquad.HighPass(1800, 0.7); var bp = Biquad.BandPass(3200, 1.2);
        for (int i = 0; i < n; i++) {
            double t = (double)i / RATE;
            double env = Math.Min(1, t / 0.05) * Math.Exp(-t / 0.8) * (0.85 + 0.15 * Math.Sin(t * 37));
            double v = rng.Noise();
            x[i] = (hp.Run(v) * 0.7 + bp.Run(v) * 0.9) * env;
        }
        return Fade(Reverb(x, 0.25, 0.9, seed + 9), 0.4);
    }

    static double[] Fade(double[] x, double sec) {
        int f = Math.Min(x.Length, (int)(sec * RATE));
        for (int i = 0; i < f; i++) x[x.Length - 1 - i] *= (double)i / f;
        return x;
    }

    public static void Write(string path, double[] x, double peakDb) {
        double m = 1e-9; foreach (double v in x) m = Math.Max(m, Math.Abs(v));
        double g = Math.Pow(10, peakDb / 20) / m;
        using (var w = new BinaryWriter(File.Create(path))) {
            int bytes = x.Length * 2;
            w.Write(new[] { 'R', 'I', 'F', 'F' }); w.Write(36 + bytes); w.Write(new[] { 'W', 'A', 'V', 'E' });
            w.Write(new[] { 'f', 'm', 't', ' ' }); w.Write(16); w.Write((short)1); w.Write((short)1);
            w.Write(RATE); w.Write(RATE * 2); w.Write((short)2); w.Write((short)16);
            w.Write(new[] { 'd', 'a', 't', 'a' }); w.Write(bytes);
            foreach (double v in x) w.Write((short)Math.Max(-32767, Math.Min(32767, Math.Round(v * g * 32767))));
        }
    }
}
'@

$made = 0
function Save($name, $data, $db) { [ZhoSound]::Write((Join-Path $dir "$name.wav"), $data, $db); $script:made++ }
$v = 'a', 'b', 'c'
for ($i = 0; $i -lt 3; $i++) {
    $s = 1000 * ($i + 1)
    Save "zho_boomm_$($v[$i])"   ([ZhoSound]::Boom(3.0, 46, 2600, 1.0, $s + 1)) -1
    Save "zho_booml_$($v[$i])"   ([ZhoSound]::Boom(5.0, 38, 2200, 1.7, $s + 2)) -1
    Save "zho_boomh_$($v[$i])"   ([ZhoSound]::Boom(7.0, 32, 1900, 2.5, $s + 3)) -1
    Save "zho_echo_$($v[$i])"    ([ZhoSound]::Echo($s + 4)) -2
    Save "zho_metal_$($v[$i])"   ([ZhoSound]::Debris(2.6, 1400, 4800, 6.0, 25, 26, 0.0, $s + 5)) -3
    Save "zho_rubble_$($v[$i])"  ([ZhoSound]::Debris(3.4, 180, 1300, 2.5, 45, 70, 0.35, $s + 6)) -2
    Save "zho_dirt_$($v[$i])"    ([ZhoSound]::Debris(1.2, 250, 1600, 2.0, 22, 24, 0.2, $s + 7)) -4
    Save "zho_whoosh_$($v[$i])"  ([ZhoSound]::Whoosh($s + 8)) -2
    Save "zho_hiss_$($v[$i])"    ([ZhoSound]::Hiss($s + 9)) -4
    Save "zho_tank_$($v[$i])"    ([ZhoSound]::Boom(1.8, 55, 3200, 0.45, $s + 10)) -1
    Save "zho_tanks_$($v[$i])"   ([ZhoSound]::Boom(1.3, 65, 3500, 0.35, $s + 11)) -2
}
"wrote $made sounds to $dir"
