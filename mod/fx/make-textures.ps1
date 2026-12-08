# Makes the particle textures of our explosion effects (mod/fx). They are generated here from noise and simple
# shapes, so they are entirely our own (GPL) and go into the update pak too; no EA art is used or changed.
#
#   .\mod\fx\make-textures.ps1 [-Out <dir>]      (default <repo>\build\fx-art; writes Art\Textures\ZHOfx_*.tga)
#
# The textures are 32-bit TGA. ADDITIVE ones are drawn on black (black = nothing); ALPHA ones carry their shape in
# the alpha channel and are white/grey so the particle colours of the INI tint them.
param([string]$Out = '')
$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
if (-not $Out) { $Out = Join-Path $repo 'build\fx-art' }
$dir = Join-Path $Out 'Art\Textures'
New-Item -ItemType Directory -Force $dir | Out-Null

if (-not ('ZhoFxTex' -as [type])) {
Add-Type -TypeDefinition @'
using System;
using System.IO;

public static class ZhoFxTex
{
    // ---- value noise with a fixed seed: the same textures on every machine
    static float[] perm = MakePerm();
    static float[] MakePerm()
    {
        var r = new Random(20271207);
        var p = new float[256 * 256];
        for (int i = 0; i < p.Length; i++) p[i] = (float)r.NextDouble();
        return p;
    }
    static float Lattice(int x, int y, int seed)
    {
        x = (x + seed * 37) & 255; y = (y + seed * 91) & 255;
        return perm[y * 256 + x];
    }
    static float Smooth(float t) { return t * t * (3 - 2 * t); }
    // tileable value noise over a period (so rotated/scaled particles show no seams inside the shape)
    public static float Noise(float x, float y, int period, int seed)
    {
        int xi = (int)Math.Floor(x), yi = (int)Math.Floor(y);
        float fx = Smooth(x - xi), fy = Smooth(y - yi);
        int x0 = ((xi % period) + period) % period, y0 = ((yi % period) + period) % period;
        int x1 = (x0 + 1) % period, y1 = (y0 + 1) % period;
        float a = Lattice(x0, y0, seed), b = Lattice(x1, y0, seed), c = Lattice(x0, y1, seed), d = Lattice(x1, y1, seed);
        return (a + (b - a) * fx) + ((c + (d - c) * fx) - (a + (b - a) * fx)) * fy;
    }
    public static float Fbm(float u, float v, int baseFreq, int octaves, int seed)
    {
        float sum = 0, amp = 0.5f, norm = 0; int f = baseFreq;
        for (int o = 0; o < octaves; o++)
        {
            sum += amp * Noise(u * f, v * f, f, seed + o);
            norm += amp; amp *= 0.5f; f *= 2;
        }
        return sum / norm;
    }
    static float Clamp01(float x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }
    static float SmoothStep(float a, float b, float x) { float t = Clamp01((x - a) / (b - a)); return t * t * (3 - 2 * t); }

    // ---- TGA writer: 32-bit, uncompressed, origin top-left
    static void Write(string path, int n, float[] r, float[] g, float[] b, float[] a)
    {
        using (var fs = new FileStream(path, FileMode.Create))
        using (var w = new BinaryWriter(fs))
        {
            w.Write((byte)0); w.Write((byte)0); w.Write((byte)2);
            w.Write((short)0); w.Write((short)0); w.Write((byte)0);
            w.Write((short)0); w.Write((short)0); w.Write((short)n); w.Write((short)n);
            w.Write((byte)32); w.Write((byte)0x28);
            for (int i = 0; i < n * n; i++)
            {
                w.Write((byte)(Clamp01(b[i]) * 255 + 0.5f));
                w.Write((byte)(Clamp01(g[i]) * 255 + 0.5f));
                w.Write((byte)(Clamp01(r[i]) * 255 + 0.5f));
                w.Write((byte)(Clamp01(a[i]) * 255 + 0.5f));
            }
        }
    }

    delegate void Px(float u, float v, float d, float ang, out float r, out float g, out float b, out float a);
    static void Make(string path, int n, Px px)
    {
        var R = new float[n * n]; var G = new float[n * n]; var B = new float[n * n]; var A = new float[n * n];
        for (int y = 0; y < n; y++)
            for (int x = 0; x < n; x++)
            {
                float u = (x + 0.5f) / n, v = (y + 0.5f) / n;
                float dx = u * 2 - 1, dy = v * 2 - 1;
                float d = (float)Math.Sqrt(dx * dx + dy * dy);
                float ang = (float)Math.Atan2(dy, dx);
                int i = y * n + x;
                px(u, v, d, ang, out R[i], out G[i], out B[i], out A[i]);
            }
        Write(path, n, R, G, B, A);
    }

    public static void MakeAll(string dir)
    {
        // hot core glow (ADDITIVE): the first frames of a blast, the light that lights up the smoke
        Make(Path.Combine(dir, "ZHOfx_Glow.tga"), 128, (float u, float v, float d, float ang, out float r, out float g, out float b, out float a) =>
        {
            float core = (float)Math.Exp(-d * d * 18), halo = (float)Math.Exp(-d * d * 4.5) * 0.55f;
            float e = Clamp01(core + halo) * (1 - SmoothStep(0.85f, 1.0f, d));
            r = e; g = e * (0.78f + 0.22f * core); b = e * (0.45f + 0.55f * core); a = e;
        });

        // ground shockwave ring (ADDITIVE, ground aligned): a soft, slightly broken ring
        Make(Path.Combine(dir, "ZHOfx_ShockRing.tga"), 256, (float u, float v, float d, float ang, out float r, out float g, out float b, out float a) =>
        {
            float t = (ang / (2 * (float)Math.PI) + 1) % 1;
            float wob = (Fbm(t, 0.5f, 6, 3, 11) - 0.5f) * 0.06f;
            float ring = (float)Math.Exp(-Math.Pow((d - 0.80f - wob) / 0.075f, 2));
            float inner = (float)Math.Exp(-Math.Pow((d - 0.68f - wob) / 0.18f, 2)) * 0.25f;
            float brk = 0.65f + 0.35f * Fbm(t, 0.25f, 10, 3, 17);
            float e = Clamp01((ring + inner) * brk) * (1 - SmoothStep(0.95f, 1.0f, d));
            r = e; g = e * 0.92f; b = e * 0.8f; a = e;
        });

        // fireball puff (ADDITIVE): turbulent flame, hottest in the middle
        Make(Path.Combine(dir, "ZHOfx_Fireball.tga"), 256, (float u, float v, float d, float ang, out float r, out float g, out float b, out float a) =>
        {
            float n1 = Fbm(u, v, 4, 5, 23);
            float shape = 1 - SmoothStep(0.35f + 0.45f * n1, 0.95f, d);
            float n2 = Fbm(u + 0.21f, v + 0.63f, 8, 4, 29);
            float heat = Clamp01(shape * (0.35f + 1.5f * (n1 - 0.4f) + 0.5f * (n2 - 0.5f)) + (1 - SmoothStep(0.0f, 0.45f, d)) * 0.35f * shape);
            r = Clamp01(heat * 1.25f); g = Clamp01((float)Math.Pow(heat, 1.7) * 0.85f); b = Clamp01((float)Math.Pow(heat, 3.5) * 0.7f); a = heat;
        });

        // billowing smoke (ALPHA): white, the INI colours make it grey/black; lit rim from the noise
        Make(Path.Combine(dir, "ZHOfx_Smoke.tga"), 256, (float u, float v, float d, float ang, out float r, out float g, out float b, out float a) =>
        {
            float n1 = Fbm(u, v, 3, 5, 31), n2 = Fbm(u + 0.37f, v + 0.11f, 6, 4, 47);
            float shape = 1 - SmoothStep(0.30f + 0.50f * n1, 1.0f, d);
            float dens = Clamp01(shape * (0.55f + 0.8f * (n2 - 0.4f)));
            float shade = 0.72f + 0.28f * Clamp01((n1 - 0.3f) * 2.0f);
            r = g = b = shade; a = dens * 0.92f;
        });

        // dust (ALPHA): softer and wider than smoke, for the ground ring kicked up by a blast
        Make(Path.Combine(dir, "ZHOfx_Dust.tga"), 128, (float u, float v, float d, float ang, out float r, out float g, out float b, out float a) =>
        {
            float n1 = Fbm(u, v, 3, 4, 59);
            float dens = Clamp01((1 - SmoothStep(0.15f + 0.4f * n1, 1.0f, d)) * (0.5f + 0.7f * n1));
            r = 0.86f; g = 0.80f; b = 0.70f; a = dens * 0.8f;
        });

        // embers / sparks (ADDITIVE): a small hot dot with a short glow
        Make(Path.Combine(dir, "ZHOfx_Spark.tga"), 64, (float u, float v, float d, float ang, out float r, out float g, out float b, out float a) =>
        {
            float e = Clamp01((float)Math.Exp(-d * d * 30) * 1.2f + (float)Math.Exp(-d * d * 7) * 0.3f) * (1 - SmoothStep(0.9f, 1.0f, d));
            r = e; g = e * 0.75f; b = e * 0.4f; a = e;
        });

        // smoke ribbon (ALPHA, for Type = STREAK trails): the streak renderer maps U across the ribbon and keeps V
        // at 0, so only the profile across matters: dense in the middle, soft feathered edges with a few strands,
        // so a trail reads as one continuous band of smoke instead of a row of puffs. The same in every row.
        Make(Path.Combine(dir, "ZHOfx_Trail.tga"), 64, (float u, float v, float d, float ang, out float r, out float g, out float b, out float a) =>
        {
            float x = Math.Abs(u - 0.5f) * 2;   // 0 in the middle, 1 at the edges
            float body = 1 - SmoothStep(0.10f, 0.95f, x);
            float strands = 0.82f + 0.18f * Fbm(u, 0.5f, 8, 3, 97);
            r = g = b = 0.80f + 0.20f * (1 - x); a = Clamp01(body * body * (3 - 2 * body) * strands);
        });

        // debris chunk (ALPHA): an irregular dark fragment with a lit edge
        Make(Path.Combine(dir, "ZHOfx_Debris.tga"), 64, (float u, float v, float d, float ang, out float r, out float g, out float b, out float a) =>
        {
            float t = (ang / (2 * (float)Math.PI) + 1) % 1;
            float edge = 0.30f + 0.55f * Fbm(t, 0.5f, 9, 3, 71);
            float inside = 1 - SmoothStep(edge - 0.06f, edge, d);
            float grain = Fbm(u, v, 8, 3, 83);
            float lit = 0.18f + 0.35f * grain + 0.3f * Clamp01(-(u - 0.5f) - (v - 0.5f));
            r = lit; g = lit * 0.95f; b = lit * 0.88f; a = inside;
        });
    }
}
'@
}
[ZhoFxTex]::MakeAll($dir)
Get-ChildItem $dir -Filter 'ZHOfx_*.tga' | ForEach-Object { "$($_.Name) $($_.Length)" }
