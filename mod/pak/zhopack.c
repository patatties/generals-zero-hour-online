/* zhopack - writes and reads zho paks (mod/pak/zhopak.h). Used by mod/release scripts.
 *
 *   zhopack pack <out> <list.txt> [--stub <launcher.exe>] [--version <x.y.z>] [--extract-all]
 *       list.txt: one file per line, "<flags>\t<source path>\t<name in pak>" (flags: decimal, see zhopak.h)
 *       every pak also gets ZHO_PAK_MANIFEST: "<sha256>\t<size>\t<name>" per file (incremental updates)
 *   zhopack ls <pak>
 *   zhopack get <pak> <name> <out file>
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <bcrypt.h>
#include "zhopak.h"
#ifdef _MSC_VER
#pragma comment(lib, "bcrypt.lib")
#endif

static void die(const char *fmt, ...)
{
    va_list ap; va_start(ap, fmt);
    fputs("zhopack: ", stderr); vfprintf(stderr, fmt, ap); fputc('\n', stderr);
    va_end(ap);
    exit(1);
}

#define BUF (4u << 20)
static unsigned char *g_buf;

static void put(HANDLE out, const void *p, DWORD n, uint64_t *pos)
{
    DWORD w = 0;
    if (!WriteFile(out, p, n, &w, NULL) || w != n) die("write failed (error %lu)", GetLastError());
    *pos += n;
}

static uint64_t copy_file(HANDLE out, const char *src, uint64_t *pos, char hex[65])
{
    BCRYPT_ALG_HANDLE alg = NULL; BCRYPT_HASH_HANDLE h = NULL;
    if (hex && (BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, NULL, 0) || BCryptCreateHash(alg, &h, NULL, 0, NULL, 0, 0)))
        die("no SHA-256");
    HANDLE in = CreateFileA(src, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_FLAG_SEQUENTIAL_SCAN, NULL);
    if (in == INVALID_HANDLE_VALUE) die("cannot open %s (error %lu)", src, GetLastError());
    uint64_t total = 0;
    for (;;) {
        DWORD got = 0;
        if (!ReadFile(in, g_buf, BUF, &got, NULL)) die("cannot read %s (error %lu)", src, GetLastError());
        if (!got) break;
        put(out, g_buf, got, pos);
        if (h) BCryptHashData(h, g_buf, got, 0);
        total += got;
    }
    CloseHandle(in);
    if (h) {
        unsigned char d[32]; BCryptFinishHash(h, d, 32, 0); BCryptDestroyHash(h); BCryptCloseAlgorithmProvider(alg, 0);
        for (int i = 0; i < 32; i++) sprintf(hex + i * 2, "%02x", d[i]);
    }
    return total;
}

typedef struct { uint32_t flags; char *src, *name; } item;

static int pack(int argc, char **argv)
{
    if (argc < 4) die("usage: zhopack pack <out> <list.txt> [--stub exe] [--version v] [--extract-all]");
    const char *outp = argv[2], *listp = argv[3], *stub = NULL, *version = "0.0.0";
    uint32_t fflags = 0;
    for (int i = 4; i < argc; i++) {
        if (!strcmp(argv[i], "--stub") && i + 1 < argc) stub = argv[++i];
        else if (!strcmp(argv[i], "--version") && i + 1 < argc) version = argv[++i];
        else if (!strcmp(argv[i], "--extract-all")) fflags |= ZHO_PAK_EXTRACT_ALL;
        else die("unknown option %s", argv[i]);
    }
    if (strlen(version) >= sizeof(((zho_pak_footer *)0)->version)) die("version too long");

    FILE *lf = fopen(listp, "rb");
    if (!lf) die("cannot open %s", listp);
    item *items = NULL; uint32_t n = 0, cap = 0;
    char line[2048];
    while (fgets(line, sizeof line, lf)) {
        line[strcspn(line, "\r\n")] = 0;
        if (!line[0] || line[0] == '#') continue;
        char *t1 = strchr(line, '\t'), *t2 = t1 ? strchr(t1 + 1, '\t') : NULL;
        if (!t2) die("bad list line: %s", line);
        *t1 = *t2 = 0;
        if (n == cap) { cap = cap ? cap * 2 : 256; items = realloc(items, cap * sizeof *items); }
        items[n].flags = (uint32_t)strtoul(line, NULL, 10);
        items[n].src = _strdup(t1 + 1);
        items[n].name = _strdup(t2 + 1);
        for (char *c = items[n].name; *c; c++) if (*c == '/') *c = '\\';
        for (uint32_t k = 0; k < n; k++) if (!_stricmp(items[k].name, items[n].name)) die("duplicate name %s", items[n].name);
        n++;
    }
    fclose(lf);

    char tmp[MAX_PATH + 8]; snprintf(tmp, sizeof tmp, "%s.tmp", outp);
    HANDLE out = CreateFileA(tmp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (out == INVALID_HANDLE_VALUE) die("cannot write %s (error %lu)", tmp, GetLastError());
    uint64_t pos = 0, stub_size = 0;
    if (stub) stub_size = copy_file(out, stub, &pos, NULL);

    zho_pak_entry *ent = calloc(n + 1, sizeof *ent);
    size_t mcap = (size_t)n * (64 + 24 + MAX_PATH) + 1, mlen = 0;
    char *man = malloc(mcap);
    for (uint32_t i = 0; i < n; i++) {
        char hex[65];
        ent[i].data_off = pos;
        ent[i].size = copy_file(out, items[i].src, &pos, hex);
        ent[i].flags = items[i].flags;
        mlen += snprintf(man + mlen, mcap - mlen, "%s\t%llu\t%s\n", hex, (unsigned long long)ent[i].size, items[i].name);
    }
    /* the manifest: what a launcher compares to fetch only the files that changed */
    items = realloc(items, (n + 1) * sizeof *items);
    items[n].name = _strdup(ZHO_PAK_MANIFEST);
    ent[n].data_off = pos; ent[n].size = mlen; ent[n].flags = ZHO_PAK_MOD;
    if (mlen) put(out, man, (DWORD)mlen, &pos);
    free(man);
    n++;
    for (uint32_t i = 0; i < n; i++) {
        ent[i].name_off = pos;
        ent[i].name_len = (uint32_t)strlen(items[i].name);
        put(out, items[i].name, ent[i].name_len, &pos);
    }
    zho_pak_footer ft; memset(&ft, 0, sizeof ft);
    memcpy(ft.magic, ZHO_PAK_MAGIC, 8);
    ft.entries = pos;
    ft.count = n;
    ft.flags = fflags;
    ft.stub_size = stub_size;
    strcpy(ft.version, version);
    if (n) put(out, ent, n * (DWORD)sizeof *ent, &pos);
    put(out, &ft, sizeof ft, &pos);
    if (!FlushFileBuffers(out)) die("flush failed");
    CloseHandle(out);
    if (!MoveFileExA(tmp, outp, MOVEFILE_REPLACE_EXISTING)) die("cannot replace %s (error %lu)", outp, GetLastError());
    printf("%s: %u files, %.1f MB, version %s%s\n", outp, n, pos / 1048576.0, version,
           (fflags & ZHO_PAK_EXTRACT_ALL) ? ", extract-all" : "");
    return 0;
}

static HANDLE g_in;
static int read_at(uint64_t off, void *b, DWORD n)
{
    OVERLAPPED ov = { 0 }; ov.Offset = (DWORD)off; ov.OffsetHigh = (DWORD)(off >> 32);
    DWORD got = 0;
    return ReadFile(g_in, b, n, &got, &ov) && got == n;
}

static zho_pak_entry *open_pak(const char *p, zho_pak_footer *ft, char ***names)
{
    g_in = CreateFileA(p, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_DELETE, NULL, OPEN_EXISTING, 0, NULL);
    if (g_in == INVALID_HANDLE_VALUE) die("cannot open %s", p);
    LARGE_INTEGER sz; GetFileSizeEx(g_in, &sz);
    if ((uint64_t)sz.QuadPart < sizeof *ft || !read_at(sz.QuadPart - sizeof *ft, ft, sizeof *ft) || memcmp(ft->magic, ZHO_PAK_MAGIC, 8))
        die("%s is not a zho pak", p);
    zho_pak_entry *e = calloc(ft->count ? ft->count : 1, sizeof *e);
    if (ft->count && !read_at(ft->entries, e, ft->count * (DWORD)sizeof *e)) die("damaged entry table");
    *names = calloc(ft->count ? ft->count : 1, sizeof **names);
    for (uint32_t i = 0; i < ft->count; i++) {
        (*names)[i] = calloc(1, e[i].name_len + 1);
        if (!read_at(e[i].name_off, (*names)[i], e[i].name_len)) die("damaged names");
    }
    return e;
}

static int ls(const char *p)
{
    zho_pak_footer ft; char **names; zho_pak_entry *e = open_pak(p, &ft, &names);
    printf("version %s, %u files, stub %llu bytes, flags %u\n", ft.version, ft.count, (unsigned long long)ft.stub_size, ft.flags);
    for (uint32_t i = 0; i < ft.count; i++)
        printf("%c%c%c %12llu  %s\n", (e[i].flags & ZHO_PAK_EXTRACT) ? 'x' : '-', (e[i].flags & ZHO_PAK_MOD) ? 'm' : '-',
               (e[i].flags & ZHO_PAK_LAUNCHER) ? 'l' : '-', (unsigned long long)e[i].size, names[i]);
    return 0;
}

static int get(const char *p, const char *name, const char *outp)
{
    zho_pak_footer ft; char **names; zho_pak_entry *e = open_pak(p, &ft, &names);
    for (uint32_t i = 0; i < ft.count; i++) {
        if (_stricmp(names[i], name)) continue;
        HANDLE out = CreateFileA(outp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
        if (out == INVALID_HANDLE_VALUE) die("cannot write %s", outp);
        uint64_t off = e[i].data_off, left = e[i].size, pos = 0;
        while (left) {
            DWORD k = left > BUF ? BUF : (DWORD)left;
            if (!read_at(off, g_buf, k)) die("read failed");
            put(out, g_buf, k, &pos);
            off += k; left -= k;
        }
        CloseHandle(out);
        return 0;
    }
    die("%s not in %s", name, p);
    return 1;
}

int main(int argc, char **argv)
{
    g_buf = malloc(BUF);
    if (argc >= 2 && !strcmp(argv[1], "pack")) return pack(argc, argv);
    if (argc == 3 && !strcmp(argv[1], "ls")) return ls(argv[2]);
    if (argc == 5 && !strcmp(argv[1], "get")) return get(argv[2], argv[3], argv[4]);
    fprintf(stderr, "usage: zhopack pack|ls|get ... (see zhopack.c)\n");
    return 2;
}
