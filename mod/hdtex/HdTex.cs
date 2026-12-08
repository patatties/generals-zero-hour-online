// HdTex.cs - the HD texture tool of Zero Hour Online (mod/hdtex/build-hdtex.ps1 compiles and drives it).
//
// It never ships EA data: it reads the textures from the local Zero Hour install and writes the HD versions
// outside the repository (build\hdtex), from where mod/pack.ps1 puts them into the one-file generals.exe.
//
//   HdTex extract <out dir> <list file> <archive.big>...   textures (Art\Textures, Data\<lang>\Art\Textures) out of
//                                                          the archives; the first archive that has a name wins
//   HdTex topng <list file> <src dir> <png dir>             every texture as PNG: <name>.rgb.png (colour, opaque)
//                                                          and <name>.a.png (alpha as grey) + <name>.info
//   HdTex encode <list file> <src dir> <up dir|-> <out dir> [scale] [maxsize]
//                                                          the HD DDS files: colour from <up dir>\<name>.rgb.png
//                                                          (an upscaler's 4x output) or, with "-", a Lanczos upscale
//
// Compiled with the .NET Framework's csc (C# 5): no newer syntax here.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;

class Img
{
    public int W, H;
    public float[] P;   // RGBA, 0..1, row-major, top row first
    public Img(int w, int h) { W = w; H = h; P = new float[w * h * 4]; }
}

static class HdTex
{
    static int Main(string[] args)
    {
        try
        {
            if (args.Length >= 3 && args[0] == "extract") return Extract(args);
            if (args.Length == 4 && args[0] == "topng") return ToPng(args[1], args[2], args[3]);
            if (args.Length >= 5 && args[0] == "encode")
                return Encode(args[1], args[2], args[3], args[4], args.Length > 5 ? int.Parse(args[5]) : 2, args.Length > 6 ? int.Parse(args[6]) : 2048);
            if (args.Length == 3 && args[0] == "decode") { SavePng(Load(args[1]), args[2], true); return 0; }
            Console.Error.WriteLine("usage: HdTex extract|topng|encode|decode ... (see HdTex.cs)");
            return 2;
        }
        catch (Exception e)
        {
            Console.Error.WriteLine("HdTex: " + e);
            return 1;
        }
    }

    // ---------------------------------------------------------------- BIG archives
    static uint BE(byte[] b, int o) { return (uint)(b[o] << 24 | b[o + 1] << 16 | b[o + 2] << 8 | b[o + 3]); }

    static bool IsTexture(string name)
    {
        string n = name.Replace('/', '\\').ToLowerInvariant();
        if (!(n.EndsWith(".dds") || n.EndsWith(".tga"))) return false;
        if (n.StartsWith("art\\textures\\")) return n.IndexOf('\\', 13) < 0;
        // Data\<language>\Art\Textures\x: textures with baked-in text
        if (n.StartsWith("data\\"))
        {
            int s = n.IndexOf('\\', 5);
            return s > 0 && n.Substring(s + 1).StartsWith("art\\textures\\") && n.IndexOf('\\', s + 14) < 0;
        }
        return false;
    }

    static int Extract(string[] args)
    {
        string outDir = args[1], listFile = args[2];
        var seen = new Dictionary<string, bool>(StringComparer.OrdinalIgnoreCase);   // by name without extension
        var list = new List<string>();
        for (int a = 3; a < args.Length; ++a)
        {
            using (var fs = new FileStream(args[a], FileMode.Open, FileAccess.Read))
            {
                var hdr = new byte[16];
                fs.Read(hdr, 0, 16);
                string magic = Encoding.ASCII.GetString(hdr, 0, 4);
                if (magic != "BIGF" && magic != "BIG4") { Console.Error.WriteLine("not a BIG archive: " + args[a]); continue; }
                uint count = BE(hdr, 8), first = BE(hdr, 12);
                var dir = new byte[first - 16];
                fs.Read(dir, 0, dir.Length);
                int p = 0, taken = 0;
                for (uint i = 0; i < count; ++i)
                {
                    uint off = BE(dir, p), size = BE(dir, p + 4);
                    p += 8;
                    int e = Array.IndexOf(dir, (byte)0, p);
                    string name = Encoding.ASCII.GetString(dir, p, e - p);
                    p = e + 1;
                    if (!IsTexture(name)) continue;
                    name = name.Replace('/', '\\');
                    string stem = name.Substring(0, name.Length - 4);
                    if (seen.ContainsKey(stem)) continue;
                    seen[stem] = true;
                    var data = new byte[size];
                    fs.Seek(off, SeekOrigin.Begin);
                    int got = 0;
                    while (got < data.Length) { int n = fs.Read(data, got, data.Length - got); if (n <= 0) break; got += n; }
                    string path = Path.Combine(outDir, name);
                    Directory.CreateDirectory(Path.GetDirectoryName(path));
                    File.WriteAllBytes(path, data);
                    list.Add(name);
                    ++taken;
                }
                Console.WriteLine(Path.GetFileName(args[a]) + ": " + taken + " textures");
            }
        }
        list.Sort(StringComparer.OrdinalIgnoreCase);
        File.WriteAllLines(listFile, list.ToArray());
        return 0;
    }

    // ---------------------------------------------------------------- loading DDS and TGA
    public enum Kind { Opaque, Cutout, Smooth }

    class Info
    {
        public string Format = "";   // source format, e.g. DXT1, DXT5, A8R8G8B8, TGA32
        public bool Compressed;
        public int Mips;
    }

    static Img Load(string path) { Info i; return Load(path, out i); }

    static Img Load(string path, out Info info)
    {
        byte[] b = File.ReadAllBytes(path);
        info = new Info();
        if (b.Length > 128 && b[0] == 'D' && b[1] == 'D' && b[2] == 'S' && b[3] == ' ') return LoadDds(b, info);
        return LoadTga(b, info);
    }

    static int U32(byte[] b, int o) { return BitConverter.ToInt32(b, o); }

    static Img LoadDds(byte[] b, Info info)
    {
        int h = U32(b, 12), w = U32(b, 16);
        info.Mips = Math.Max(1, U32(b, 28));
        int pfFlags = U32(b, 80);
        string fourcc = Encoding.ASCII.GetString(b, 84, 4);
        var img = new Img(w, h);
        if ((pfFlags & 4) != 0)
        {
            info.Format = fourcc;
            info.Compressed = true;
            int fmt = fourcc == "DXT1" ? 1 : (fourcc == "DXT2" || fourcc == "DXT3") ? 3 : (fourcc == "DXT4" || fourcc == "DXT5") ? 5 : 0;
            if (fmt == 0) throw new Exception("unknown DDS format " + fourcc);
            int bs = fmt == 1 ? 8 : 16, o = 128;
            for (int by = 0; by < (h + 3) / 4; ++by)
                for (int bx = 0; bx < (w + 3) / 4; ++bx, o += bs)
                    DecodeBlock(b, o, fmt, img, bx * 4, by * 4);
            return img;
        }
        int bits = U32(b, 88);
        uint rm = (uint)U32(b, 92), gm = (uint)U32(b, 96), bm = (uint)U32(b, 100), am = (pfFlags & 1) != 0 ? (uint)U32(b, 104) : 0;
        info.Format = "RGB" + bits + (am != 0 ? "A" : "");
        int bpp = bits / 8, q = 128;
        for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x, q += bpp)
            {
                uint v = 0;
                for (int k = 0; k < bpp; ++k) v |= (uint)b[q + k] << (8 * k);
                int i = (y * w + x) * 4;
                img.P[i] = Mask(v, rm); img.P[i + 1] = Mask(v, gm); img.P[i + 2] = Mask(v, bm);
                img.P[i + 3] = am != 0 ? Mask(v, am) : 1f;
            }
        return img;
    }

    static float Mask(uint v, uint m)
    {
        if (m == 0) return 0;
        int s = 0;
        while (((m >> s) & 1) == 0) ++s;
        uint mm = m >> s;
        return ((v & m) >> s) / (float)mm;
    }

    static void Rgb565(int c, float[] o) { o[0] = ((c >> 11) & 31) / 31f; o[1] = ((c >> 5) & 63) / 63f; o[2] = (c & 31) / 31f; }

    static void DecodeBlock(byte[] b, int o, int fmt, Img img, int x0, int y0)
    {
        var alpha = new float[16];
        for (int i = 0; i < 16; ++i) alpha[i] = 1f;
        int co = o;
        if (fmt == 3)
        {
            for (int i = 0; i < 16; ++i) alpha[i] = ((b[o + i / 2] >> (4 * (i & 1))) & 15) / 15f;
            co = o + 8;
        }
        else if (fmt == 5)
        {
            int a0 = b[o], a1 = b[o + 1];
            var pal = new float[8];
            pal[0] = a0 / 255f; pal[1] = a1 / 255f;
            if (a0 > a1) for (int i = 1; i < 7; ++i) pal[i + 1] = ((7 - i) * a0 + i * a1) / 7f / 255f;
            else { for (int i = 1; i < 5; ++i) pal[i + 1] = ((5 - i) * a0 + i * a1) / 5f / 255f; pal[6] = 0; pal[7] = 1; }
            ulong bitsA = 0;
            for (int i = 0; i < 6; ++i) bitsA |= (ulong)b[o + 2 + i] << (8 * i);
            for (int i = 0; i < 16; ++i) alpha[i] = pal[(int)((bitsA >> (3 * i)) & 7)];
            co = o + 8;
        }
        int c0 = b[co] | b[co + 1] << 8, c1 = b[co + 2] | b[co + 3] << 8;
        var col = new float[4][];
        for (int i = 0; i < 4; ++i) col[i] = new float[4];
        Rgb565(c0, col[0]); Rgb565(c1, col[1]);
        col[0][3] = col[1][3] = col[2][3] = col[3][3] = 1;
        bool four = fmt != 1 || c0 > c1;
        for (int k = 0; k < 3; ++k)
        {
            if (four) { col[2][k] = (2 * col[0][k] + col[1][k]) / 3; col[3][k] = (col[0][k] + 2 * col[1][k]) / 3; }
            else { col[2][k] = (col[0][k] + col[1][k]) / 2; col[3][k] = 0; }
        }
        if (!four) col[3][3] = 0;
        uint idx = (uint)(b[co + 4] | b[co + 5] << 8 | b[co + 6] << 16 | b[co + 7] << 24);
        for (int i = 0; i < 16; ++i)
        {
            int x = x0 + (i & 3), y = y0 + (i >> 2);
            if (x >= img.W || y >= img.H) continue;
            float[] c = col[(idx >> (2 * i)) & 3];
            int p = (y * img.W + x) * 4;
            img.P[p] = c[0]; img.P[p + 1] = c[1]; img.P[p + 2] = c[2];
            img.P[p + 3] = fmt == 1 ? c[3] : alpha[i];
        }
    }

    static Img LoadTga(byte[] b, Info info)
    {
        int idLen = b[0], cmapType = b[1], type = b[2];
        int cmapLen = b[5] | b[6] << 8, cmapBits = b[7];
        int w = b[12] | b[13] << 8, h = b[14] | b[15] << 8, bits = b[16], desc = b[17];
        if (cmapType != 0 && type != 1 && type != 9) throw new Exception("unsupported TGA");
        int o = 18 + idLen;
        byte[] cmap = null;
        if (cmapType == 1) { int n = cmapLen * ((cmapBits + 7) / 8); cmap = new byte[n]; Array.Copy(b, o, cmap, 0, n); o += n; }
        bool rle = type >= 9;
        int baseType = rle ? type - 8 : type;
        info.Format = "TGA" + bits;
        int bpp = (bits + 7) / 8;
        var raw = new byte[w * h * bpp];
        if (!rle) Array.Copy(b, o, raw, 0, raw.Length);
        else
        {
            int q = 0;
            while (q < raw.Length)
            {
                int c = b[o++];
                int n = (c & 127) + 1;
                if ((c & 128) != 0) { for (int k = 0; k < n && q < raw.Length; ++k) { Array.Copy(b, o, raw, q, bpp); q += bpp; } o += bpp; }
                else { int len = Math.Min(n * bpp, raw.Length - q); Array.Copy(b, o, raw, q, len); q += len; o += n * bpp; }
            }
        }
        var img = new Img(w, h);
        bool topDown = (desc & 0x20) != 0;
        bool hasAlpha = bits == 32 || (bits == 16 && (desc & 15) != 0);
        for (int y = 0; y < h; ++y)
        {
            int sy = topDown ? y : h - 1 - y;
            for (int x = 0; x < w; ++x)
            {
                int s = (sy * w + x) * bpp, d = (y * w + x) * 4;
                float r, g, bl, a = 1;
                if (baseType == 3) { r = g = bl = raw[s] / 255f; if (bpp == 2) a = raw[s + 1] / 255f; }
                else if (baseType == 1)
                {
                    int e = raw[s] * ((cmapBits + 7) / 8);
                    bl = cmap[e] / 255f; g = cmap[e + 1] / 255f; r = cmap[e + 2] / 255f;
                    if (cmapBits == 32) { a = cmap[e + 3] / 255f; hasAlpha = true; }
                }
                else if (bpp == 2)
                {
                    int v = raw[s] | raw[s + 1] << 8;
                    r = ((v >> 10) & 31) / 31f; g = ((v >> 5) & 31) / 31f; bl = (v & 31) / 31f;
                    if (hasAlpha) a = (v & 0x8000) != 0 ? 1 : 0;
                }
                else { bl = raw[s] / 255f; g = raw[s + 1] / 255f; r = raw[s + 2] / 255f; if (bpp == 4) a = raw[s + 3] / 255f; }
                img.P[d] = r; img.P[d + 1] = g; img.P[d + 2] = bl; img.P[d + 3] = a;
            }
        }
        if (!hasAlpha) for (int i = 3; i < img.P.Length; i += 4) img.P[i] = 1;
        return img;
    }

    // ---------------------------------------------------------------- PNG in and out (System.Drawing)
    static byte B(float v) { int i = (int)(v * 255f + 0.5f); return (byte)(i < 0 ? 0 : i > 255 ? 255 : i); }

    static void SavePng(Img img, string path, bool withAlpha)
    {
        using (var bmp = new Bitmap(img.W, img.H, PixelFormat.Format32bppArgb))
        {
            var data = bmp.LockBits(new Rectangle(0, 0, img.W, img.H), ImageLockMode.WriteOnly, PixelFormat.Format32bppArgb);
            var row = new byte[img.W * 4];
            for (int y = 0; y < img.H; ++y)
            {
                for (int x = 0; x < img.W; ++x)
                {
                    int s = (y * img.W + x) * 4;
                    row[x * 4] = B(img.P[s + 2]); row[x * 4 + 1] = B(img.P[s + 1]); row[x * 4 + 2] = B(img.P[s]);
                    row[x * 4 + 3] = withAlpha ? B(img.P[s + 3]) : (byte)255;
                }
                Marshal.Copy(row, 0, data.Scan0 + y * data.Stride, row.Length);
            }
            bmp.UnlockBits(data);
            bmp.Save(path, ImageFormat.Png);
        }
    }

    static Img LoadPng(string path)
    {
        using (var src = new Bitmap(path))
        using (var bmp = new Bitmap(src.Width, src.Height, PixelFormat.Format32bppArgb))
        {
            using (var g = Graphics.FromImage(bmp)) { g.CompositingMode = System.Drawing.Drawing2D.CompositingMode.SourceCopy; g.DrawImage(src, 0, 0, src.Width, src.Height); }
            var img = new Img(bmp.Width, bmp.Height);
            var data = bmp.LockBits(new Rectangle(0, 0, img.W, img.H), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
            var row = new byte[img.W * 4];
            for (int y = 0; y < img.H; ++y)
            {
                Marshal.Copy(data.Scan0 + y * data.Stride, row, 0, row.Length);
                for (int x = 0; x < img.W; ++x)
                {
                    int d = (y * img.W + x) * 4;
                    img.P[d] = row[x * 4 + 2] / 255f; img.P[d + 1] = row[x * 4 + 1] / 255f; img.P[d + 2] = row[x * 4] / 255f; img.P[d + 3] = row[x * 4 + 3] / 255f;
                }
            }
            bmp.UnlockBits(data);
            return img;
        }
    }

    // ---------------------------------------------------------------- topng: what the upscaler gets
    // The upscaler sees the colour only, with PAD pixels of the texture's other side around it: most textures
    // tile, and without that the network invents a seam at every edge. build-hdtex.ps1 crops the padding off.
    public const int PAD = 8;

    static int ToPng(string listFile, string srcDir, string pngDir)
    {
        string[] names = File.ReadAllLines(listFile);
        Directory.CreateDirectory(pngDir);
        int done = 0;
        Parallel.ForEach(names, delegate (string name)
        {
            try
            {
                Info info;
                Img img = Load(Path.Combine(srcDir, name), out info);
                string stem = Path.Combine(pngDir, Flat(name));
                if (File.Exists(stem + ".rgb.png")) return;
                SavePng(Wrap(img, PAD), stem + ".rgb.png", false);
                System.Threading.Interlocked.Increment(ref done);
            }
            catch (Exception e) { Console.Error.WriteLine(name + ": " + e.Message); }
        });
        Console.WriteLine("topng: " + done + " new of " + names.Length);
        return 0;
    }

    /// a path as one file name (Art\Textures\x.dds -> Art~Textures~x.dds), for the flat upscaler folders
    public static string Flat(string name) { return name.Replace('\\', '~'); }

    static Img Wrap(Img s, int pad)
    {
        var d = new Img(s.W + 2 * pad, s.H + 2 * pad);
        for (int y = 0; y < d.H; ++y)
        {
            int sy = ((y - pad) % s.H + s.H) % s.H;
            for (int x = 0; x < d.W; ++x)
            {
                int sx = ((x - pad) % s.W + s.W) % s.W;
                Array.Copy(s.P, (sy * s.W + sx) * 4, d.P, (y * d.W + x) * 4, 4);
            }
        }
        return d;
    }

    static Img Crop(Img s, int x0, int y0, int w, int h)
    {
        var d = new Img(w, h);
        for (int y = 0; y < h; ++y) Array.Copy(s.P, ((y + y0) * s.W + x0) * 4, d.P, y * w * 4, w * 4);
        return d;
    }

    // ---------------------------------------------------------------- resampling
    static double Sinc(double x) { if (Math.Abs(x) < 1e-8) return 1; x *= Math.PI; return Math.Sin(x) / x; }
    static double Lanczos(double x) { return Math.Abs(x) < 3 ? Sinc(x) * Sinc(x / 3) : 0; }

    /// separable Lanczos-3 resize of the channels [c0, c1), wrapping at the edges (textures tile)
    static Img Resize(Img s, int w, int h)
    {
        Img t = ResizeAxis(s, w, true);
        return ResizeAxis(t, h, false);
    }

    static Img ResizeAxis(Img s, int n, bool horiz)
    {
        int len = horiz ? s.W : s.H;
        var d = horiz ? new Img(n, s.H) : new Img(s.W, n);
        double scale = (double)n / len, support = scale < 1 ? 3 / scale : 3, fs = scale < 1 ? scale : 1;
        var idx = new int[n][]; var wts = new float[n][];
        for (int i = 0; i < n; ++i)
        {
            double c = (i + 0.5) / scale - 0.5;
            int a = (int)Math.Floor(c - support), z = (int)Math.Ceiling(c + support);
            var li = new List<int>(); var lw = new List<double>(); double sum = 0;
            for (int j = a; j <= z; ++j)
            {
                double wt = Lanczos((j - c) * fs);
                if (wt == 0) continue;
                li.Add(((j % len) + len) % len); lw.Add(wt); sum += wt;
            }
            idx[i] = li.ToArray(); wts[i] = new float[lw.Count];
            for (int k = 0; k < lw.Count; ++k) wts[i][k] = (float)(lw[k] / sum);
        }
        int other = horiz ? s.H : s.W;
        Parallel.For(0, other, delegate (int o)
        {
            for (int i = 0; i < n; ++i)
            {
                float r = 0, g = 0, b = 0, al = 0;
                int[] ii = idx[i]; float[] ww = wts[i];
                for (int k = 0; k < ii.Length; ++k)
                {
                    int p = horiz ? (o * s.W + ii[k]) * 4 : (ii[k] * s.W + o) * 4;
                    float wt = ww[k];
                    r += s.P[p] * wt; g += s.P[p + 1] * wt; b += s.P[p + 2] * wt; al += s.P[p + 3] * wt;
                }
                int q = horiz ? (o * n + i) * 4 : (i * d.W + o) * 4;
                d.P[q] = Clamp(r); d.P[q + 1] = Clamp(g); d.P[q + 2] = Clamp(b); d.P[q + 3] = Clamp(al);
            }
        });
        return d;
    }

    static float Clamp(float v) { return v < 0 ? 0 : v > 1 ? 1 : v; }

    /// 2x2 box down (the next mip level)
    static Img Half(Img s)
    {
        int w = Math.Max(1, s.W / 2), h = Math.Max(1, s.H / 2);
        var d = new Img(w, h);
        for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x)
                for (int c = 0; c < 4; ++c)
                {
                    int x0 = Math.Min(2 * x, s.W - 1), x1 = Math.Min(2 * x + 1, s.W - 1), y0 = Math.Min(2 * y, s.H - 1), y1 = Math.Min(2 * y + 1, s.H - 1);
                    d.P[(y * w + x) * 4 + c] = (s.P[(y0 * s.W + x0) * 4 + c] + s.P[(y0 * s.W + x1) * 4 + c] + s.P[(y1 * s.W + x0) * 4 + c] + s.P[(y1 * s.W + x1) * 4 + c]) / 4;
                }
        return d;
    }

    // ---------------------------------------------------------------- encode: the HD DDS files
    static int Encode(string listFile, string srcDir, string upDir, string outDir, int scale, int maxSize)
    {
        string[] names = File.ReadAllLines(listFile);
        int done = 0, skipped = 0, failed = 0;
        var report = new List<string>();
        object lk = new object();
        Parallel.ForEach(names, new ParallelOptions { MaxDegreeOfParallelism = Environment.ProcessorCount }, delegate (string name)
        {
            try
            {
                string src = Path.Combine(srcDir, name);
                string dst = Path.Combine(outDir, Path.ChangeExtension(name, ".dds"));
                Info info;
                Img img = Load(src, out info);
                int w = img.W * scale, h = img.H * scale;
                if (img.W < 16 || img.H < 16 || w > maxSize || h > maxSize || (img.W & 3) != 0 || (img.H & 3) != 0)
                {
                    System.Threading.Interlocked.Increment(ref skipped);
                    return;
                }
                string upPng = upDir == "-" ? null : Path.Combine(upDir, Flat(name) + ".rgb.png");
                if (File.Exists(dst + ".zl") && File.GetLastWriteTimeUtc(dst + ".zl") > File.GetLastWriteTimeUtc(src) && File.GetLastWriteTimeUtc(dst + ".zl") > toolTime
                    && (upPng == null || !File.Exists(upPng) || File.GetLastWriteTimeUtc(dst + ".zl") > File.GetLastWriteTimeUtc(upPng))) { System.Threading.Interlocked.Increment(ref done); return; }
                Kind kind = Classify(img);
                Img big;
                string up = upDir == "-" ? null : Path.Combine(upDir, Flat(name) + ".rgb.png");
                Img alphaUp = Resize(img, w, h);   // alpha (and the fallback colour): Lanczos
                if (up != null && File.Exists(up))
                {
                    Img u = LoadPng(up);   // the upscaler's output of the padded colour: crop, then down to the target
                    int f = u.W / (img.W + 2 * PAD);
                    Img c = Crop(u, PAD * f, PAD * f, img.W * f, img.H * f);
                    big = (c.W == w && c.H == h) ? c : Resize(c, w, h);
                    // a little of the plain upscale back in: the network smooths fine noise (grime, camo, fabric)
                    // into paint, and that noise is a large part of how Zero Hour looks
                    if (blend < 1)
                    {
                        Img plain = Sharpen(alphaUp, 0.35f);
                        for (int i = 0; i < big.P.Length; i += 4)
                            for (int k = 0; k < 3; ++k) big.P[i + k] = blend * big.P[i + k] + (1 - blend) * plain.P[i + k];
                    }
                }
                else
                {
                    if (up != null) lock (lk) report.Add("no upscale for " + name + ", Lanczos");
                    big = Sharpen(alphaUp, 0.35f);
                }
                for (int i = 0; i < big.P.Length; i += 4)
                {
                    float a = alphaUp.P[i + 3];
                    big.P[i + 3] = kind == Kind.Opaque ? 1 : kind == Kind.Cutout ? (a >= 0.5f ? 1 : 0) : a;
                }
                Directory.CreateDirectory(Path.GetDirectoryName(dst));
                WriteDds(big, kind, dst + ".tmp");
                if (keepDds) File.Copy(dst + ".tmp", dst, true);
                WriteZl(dst + ".tmp", dst + ".zl");
                File.Delete(dst + ".tmp");
                System.Threading.Interlocked.Increment(ref done);
            }
            catch (Exception e)
            {
                System.Threading.Interlocked.Increment(ref failed);
                lock (lk) report.Add(name + ": " + e.Message);
            }
        });
        foreach (string r in report) Console.Error.WriteLine(r);
        Console.WriteLine("encode: " + done + " HD, " + skipped + " left as they are (too small/big), " + failed + " failed");
        return failed > names.Length / 20 ? 1 : 0;
    }

    /// build time of this tool: a changed encoder (build-hdtex.ps1 recompiles it when HdTex.cs changes) redoes every texture
    static DateTime toolTime = File.GetLastWriteTimeUtc(System.Reflection.Assembly.GetExecutingAssembly().Location);
    static bool keepDds = Environment.GetEnvironmentVariable("HDTEX_KEEP_DDS") == "1";
    /// share of the AI upscale in the colour (HDTEX_BLEND, 0..1; the rest is Lanczos + sharpen). Default 1: in the
    /// comparison Peter found the pure Real-ESRGAN result the sharpest
    static float blend = Environment.GetEnvironmentVariable("HDTEX_BLEND") != null ? float.Parse(Environment.GetEnvironmentVariable("HDTEX_BLEND"), System.Globalization.CultureInfo.InvariantCulture) : 1f;

    /// packed for the exe: CompressionManager's zlib format, "ZL9\0" + original size (LE) + zlib stream.
    /// The engine (ZhoPak.cpp) unpacks <name>.zl when the game opens <name>.
    static void WriteZl(string src, string dst)
    {
        byte[] data = File.ReadAllBytes(src);
        using (var fs = new FileStream(dst + ".tmp", FileMode.Create))
        {
            fs.Write(Encoding.ASCII.GetBytes("ZL9\0"), 0, 4);
            fs.Write(BitConverter.GetBytes(data.Length), 0, 4);
            fs.WriteByte(0x78); fs.WriteByte(0xDA);
            using (var d = new System.IO.Compression.DeflateStream(fs, System.IO.Compression.CompressionLevel.Optimal, true))
                d.Write(data, 0, data.Length);
            uint a = 1, b = 0;
            foreach (byte x in data) { a = (a + x) % 65521; b = (b + a) % 65521; }
            uint adler = b << 16 | a;
            fs.WriteByte((byte)(adler >> 24)); fs.WriteByte((byte)(adler >> 16)); fs.WriteByte((byte)(adler >> 8)); fs.WriteByte((byte)adler);
        }
        File.Copy(dst + ".tmp", dst, true);
        File.Delete(dst + ".tmp");
    }

    static Kind Classify(Img img)
    {
        bool any = false, smooth = false;
        for (int i = 3; i < img.P.Length; i += 4)
        {
            float a = img.P[i];
            if (a < 0.98f) any = true;
            if (a > 0.04f && a < 0.96f) { smooth = true; break; }
        }
        return !any ? Kind.Opaque : smooth ? Kind.Smooth : Kind.Cutout;
    }

    static Img Sharpen(Img s, float amount)
    {
        var d = new Img(s.W, s.H);
        Array.Copy(s.P, d.P, s.P.Length);
        Parallel.For(0, s.H, delegate (int y)
        {
            int ym = (y - 1 + s.H) % s.H, yp = (y + 1) % s.H;
            for (int x = 0; x < s.W; ++x)
            {
                int xm = (x - 1 + s.W) % s.W, xp = (x + 1) % s.W;
                for (int c = 0; c < 3; ++c)
                {
                    float v = s.P[(y * s.W + x) * 4 + c];
                    float blur = (s.P[(ym * s.W + x) * 4 + c] + s.P[(yp * s.W + x) * 4 + c] + s.P[(y * s.W + xm) * 4 + c] + s.P[(y * s.W + xp) * 4 + c]) / 4;
                    d.P[(y * s.W + x) * 4 + c] = Clamp(v + amount * (v - blur));
                }
            }
        });
        return d;
    }

    // ---------------------------------------------------------------- DDS writing, BC1 / BC3
    static void WriteDds(Img top, Kind kind, string path)
    {
        // Any alpha -> BC3, also cut-outs: BC1's punch-through stores no colour under transparent pixels, and many
        // EA textures carry an alpha the material never uses (rocks, walls: DXT5 with alpha ~0 everywhere). As BC1
        // those came out solid black. BC3 keeps every pixel's colour, like EA's own files.
        bool bc3 = kind != Kind.Opaque;
        var levels = new List<Img>();
        levels.Add(top);
        while (levels[levels.Count - 1].W > 1 || levels[levels.Count - 1].H > 1) levels.Add(Half(levels[levels.Count - 1]));
        using (var fs = new FileStream(path, FileMode.Create))
        using (var w = new BinaryWriter(fs))
        {
            int bs = bc3 ? 16 : 8;
            w.Write(Encoding.ASCII.GetBytes("DDS "));
            w.Write(124);
            w.Write(0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x80000);    // caps, height, width, pixelformat, mipcount, linearsize
            w.Write(top.H); w.Write(top.W);
            w.Write(Math.Max(1, (top.W + 3) / 4) * Math.Max(1, (top.H + 3) / 4) * bs);
            w.Write(0); w.Write(levels.Count);
            for (int i = 0; i < 11; ++i) w.Write(0);
            w.Write(32); w.Write(0x4); w.Write(Encoding.ASCII.GetBytes(bc3 ? "DXT5" : "DXT1"));
            for (int i = 0; i < 5; ++i) w.Write(0);
            w.Write(0x1000 | 0x8 | 0x400000);                        // texture, complex, mipmap
            for (int i = 0; i < 4; ++i) w.Write(0);
            foreach (Img l in levels)
            {
                int bw = Math.Max(1, (l.W + 3) / 4), bh = Math.Max(1, (l.H + 3) / 4);
                var outb = new byte[bw * bh * bs];
                Parallel.For(0, bh, delegate (int by)
                {
                    var blk = new float[64];
                    for (int bx = 0; bx < bw; ++bx)
                    {
                        for (int i = 0; i < 16; ++i)
                        {
                            int x = Math.Min(bx * 4 + (i & 3), l.W - 1), y = Math.Min(by * 4 + (i >> 2), l.H - 1);
                            Array.Copy(l.P, (y * l.W + x) * 4, blk, i * 4, 4);
                        }
                        int o = (by * bw + bx) * bs;
                        if (bc3) { EncodeAlpha(blk, outb, o); EncodeColor(blk, outb, o + 8, false); }
                        else EncodeColor(blk, outb, o, kind == Kind.Cutout);
                    }
                });
                w.Write(outb);
            }
        }
    }

    static int To565(float r, float g, float b)
    {
        int R = (int)(Clamp(r) * 31 + 0.5f), G = (int)(Clamp(g) * 63 + 0.5f), B = (int)(Clamp(b) * 31 + 0.5f);
        return R << 11 | G << 5 | B;
    }

    /// BC1 colour block: endpoints from the principal axis, then two rounds of least-squares refinement
    static void EncodeColor(float[] blk, byte[] o, int at, bool cutout)
    {
        var use = new bool[16];
        int nUse = 0; bool anyClear = false;
        for (int i = 0; i < 16; ++i) { use[i] = !cutout || blk[i * 4 + 3] >= 0.5f; if (use[i]) ++nUse; else anyClear = true; }
        if (nUse == 0)
        {
            o[at] = 0; o[at + 1] = 0; o[at + 2] = 0; o[at + 3] = 0;   // c0 <= c1: 3-colour mode, index 3 = clear
            o[at + 4] = o[at + 5] = o[at + 6] = o[at + 7] = 0xff;
            return;
        }
        double mr = 0, mg = 0, mb = 0;
        for (int i = 0; i < 16; ++i) if (use[i]) { mr += blk[i * 4]; mg += blk[i * 4 + 1]; mb += blk[i * 4 + 2]; }
        mr /= nUse; mg /= nUse; mb /= nUse;
        double[] cov = new double[6];
        for (int i = 0; i < 16; ++i)
        {
            if (!use[i]) continue;
            double r = blk[i * 4] - mr, g = blk[i * 4 + 1] - mg, b = blk[i * 4 + 2] - mb;
            cov[0] += r * r; cov[1] += r * g; cov[2] += r * b; cov[3] += g * g; cov[4] += g * b; cov[5] += b * b;
        }
        double vr = 1, vg = 1, vb = 1;
        for (int it = 0; it < 8; ++it)
        {
            double nr = cov[0] * vr + cov[1] * vg + cov[2] * vb, ng = cov[1] * vr + cov[3] * vg + cov[4] * vb, nb = cov[2] * vr + cov[4] * vg + cov[5] * vb;
            double m = Math.Max(Math.Abs(nr), Math.Max(Math.Abs(ng), Math.Abs(nb)));
            if (m < 1e-12) { vr = vg = vb = 0; break; }
            vr = nr / m; vg = ng / m; vb = nb / m;
        }
        double tmin = 1e9, tmax = -1e9;
        for (int i = 0; i < 16; ++i)
        {
            if (!use[i]) continue;
            double t = (blk[i * 4] - mr) * vr + (blk[i * 4 + 1] - mg) * vg + (blk[i * 4 + 2] - mb) * vb;
            tmin = Math.Min(tmin, t); tmax = Math.Max(tmax, t);
        }
        float[] e0 = { (float)(mr + vr * tmax), (float)(mg + vg * tmax), (float)(mb + vb * tmax) };
        float[] e1 = { (float)(mr + vr * tmin), (float)(mg + vg * tmin), (float)(mb + vb * tmin) };
        bool three = anyClear;
        int c0 = 0, c1 = 0; uint bits = 0;
        for (int round = 0; round < 3; ++round)
        {
            c0 = To565(e0[0], e0[1], e0[2]); c1 = To565(e1[0], e1[1], e1[2]);
            if (three) { if (c0 > c1) { int t = c0; c0 = c1; c1 = t; } }
            else
            {
                if (c0 < c1) { int t = c0; c0 = c1; c1 = t; }
                if (c0 == c1) { if (c1 > 0) --c1; else ++c0; }
            }
            float[] p0 = new float[3], p1 = new float[3];
            Rgb565(c0, p0); Rgb565(c1, p1);
            int nPal = three ? 3 : 4;
            var pal = new float[4][];
            var wt = new float[4];   // weight of c0 for each index
            pal[0] = p0; pal[1] = p1; wt[0] = 1; wt[1] = 0;
            pal[2] = new float[3]; pal[3] = new float[3];
            for (int k = 0; k < 3; ++k)
            {
                if (three) pal[2][k] = (p0[k] + p1[k]) / 2;
                else { pal[2][k] = (2 * p0[k] + p1[k]) / 3; pal[3][k] = (p0[k] + 2 * p1[k]) / 3; }
            }
            wt[2] = three ? 0.5f : 2f / 3; wt[3] = 1f / 3;
            bits = 0;
            // least squares for the endpoints given the chosen indices
            double aa = 0, bb = 0, ab = 0; double[] ax = new double[3], bx = new double[3];
            for (int i = 0; i < 16; ++i)
            {
                int best = 3;
                if (use[i])
                {
                    double bd = 1e9; best = 0;
                    for (int j = 0; j < nPal; ++j)
                    {
                        double dr = blk[i * 4] - pal[j][0], dg = blk[i * 4 + 1] - pal[j][1], db = blk[i * 4 + 2] - pal[j][2];
                        double dd = dr * dr * 0.3 + dg * dg * 0.59 + db * db * 0.11;
                        if (dd < bd) { bd = dd; best = j; }
                    }
                    double a = wt[best], b = 1 - a;
                    aa += a * a; bb += b * b; ab += a * b;
                    for (int k = 0; k < 3; ++k) { ax[k] += a * blk[i * 4 + k]; bx[k] += b * blk[i * 4 + k]; }
                }
                bits |= (uint)best << (2 * i);
            }
            if (round == 2) break;
            double det = aa * bb - ab * ab;
            if (Math.Abs(det) < 1e-9) break;
            for (int k = 0; k < 3; ++k)
            {
                e0[k] = Clamp((float)((ax[k] * bb - bx[k] * ab) / det));
                e1[k] = Clamp((float)((bx[k] * aa - ax[k] * ab) / det));
            }
        }
        o[at] = (byte)c0; o[at + 1] = (byte)(c0 >> 8); o[at + 2] = (byte)c1; o[at + 3] = (byte)(c1 >> 8);
        o[at + 4] = (byte)bits; o[at + 5] = (byte)(bits >> 8); o[at + 6] = (byte)(bits >> 16); o[at + 7] = (byte)(bits >> 24);
    }

    /// BC3 alpha block: 8-value mode between min and max
    static void EncodeAlpha(float[] blk, byte[] o, int at)
    {
        int mn = 255, mx = 0;
        var a = new int[16];
        for (int i = 0; i < 16; ++i) { a[i] = B(blk[i * 4 + 3]); mn = Math.Min(mn, a[i]); mx = Math.Max(mx, a[i]); }
        if (mx == mn) { if (mx < 255) ++mx; else --mn; }
        var pal = new int[8];
        pal[0] = mx; pal[1] = mn;
        for (int i = 1; i < 7; ++i) pal[i + 1] = ((7 - i) * mx + i * mn) / 7;
        ulong bits = 0;
        for (int i = 0; i < 16; ++i)
        {
            int best = 0, bd = 999;
            for (int j = 0; j < 8; ++j) { int d = Math.Abs(a[i] - pal[j]); if (d < bd) { bd = d; best = j; } }
            bits |= (ulong)best << (3 * i);
        }
        o[at] = (byte)mx; o[at + 1] = (byte)mn;
        for (int i = 0; i < 6; ++i) o[at + 2 + i] = (byte)(bits >> (8 * i));
    }
}
