/* generals.exe - Command & Conquer Generals: Zero Hour (with the Zero Hour Online mod) in one file.
 *
 * The game is appended to this exe as a zho pak (mod/pak/zhopak.h). The launcher writes only the programs
 * (entries flagged ZHO_PAK_EXTRACT: generalszh.exe, DLLs, Miles plugins) to the run folder <profile>\run, starts
 * generalszh.exe there and removes the folder when the game has exited. The game reads every other file
 * (the .big archives, maps, movies, ...) straight from this exe (engine: Win32Device/Common/ZhoPak.cpp),
 * told where by the environment (the original Generals' archives, which Zero Hour needs too, are in ZH_Generals\
 * as in Steam's install; the engine finds them by its recursive *.big search):
 *   ZHO_PAK          this exe
 *   ZHO_PAK_OVERLAY  a newer mod version kept in the update folder (its files go over the exe's own)
 *   ZHO_PAK_EXTRA    content paks kept in <profile>\content (HD textures; see "content paks" below)
 *   ZHO_USERDATA     <profile> = Documents\My Games\Command and Conquer Generals Zero Hour\ (options, saves,
 *                    replays, custom maps, logs)
 * Nothing is written anywhere but <profile> (user's rule, 2026-12-07): no registry, no %TEMP%, no files next
 * to the exe except the exe itself on a self-update (below). Logs: <profile>\launcher.log and the game's own.
 * A pak packed with --extract-all (for a game exe that cannot read the pak yet) is written out completely,
 * once, to <profile>\game instead, and kept there.
 *
 * Self-update (rule: exes kept in public repos update themselves at start): the launcher asks GitHub for
 * the releases of the public repo patatties/generals-zero-hour-online (pre-releases included). A newer
 * zh-online-<version>.pak there (our GPL files only, never EA's: mod/release-full.ps1 publishes it) is
 * downloaded, checked (GitHub's SHA-256 digest, the pak's footer and version) and kept in <profile>\update. The newest kept version above our own is used at
 * once (ZHO_PAK_OVERLAY, its programs over the run folder's), and while the game runs this exe is rewritten
 * with it in the background (generals.exe.zho-new, swapped in by renaming; a running exe can be renamed), so
 * a copy of generals.exe taken elsewhere is that version too. EA's files are copied as they are.
 * GitHub gets 4 s to answer; offline the game starts as it is. Off: ZHO_NOUPDATE=1, a file "no-update" in the
 * profile folder, or test mode (ZHO_TEST=1) unless ZHO_UPDATE_URL points at a test server.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winhttp.h>
#include <bcrypt.h>
#include <shlobj.h>
#include <tlhelp32.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include "../pak/zhopak.h"

#define STR2(x) #x
#define STR(x) STR2(x)
#ifndef ZHO_VERSION_RAW
#define ZHO_VERSION_RAW 0.0.0
#endif
#define LAUNCHER_VERSION STR(ZHO_VERSION_RAW)

#define GAME_TITLE   "Zero Hour Online"
#define PROFILE_LEAF "Command and Conquer Generals Zero Hour"
#define GAME_EXE     "generalszh.exe"
#define REPO_API     "https://api.github.com/repos/patatties/generals-zero-hour-online/releases?per_page=20"
#define ASSET_PREFIX "zh-online-"
#define MAX_UPDATE   (256u << 20)   /* an update pak is a few MB; refuse anything absurd */

/* ------------------------------------------------------------------------------------------- basics */

static char g_self[MAX_PATH], g_saves[MAX_PATH], g_run[MAX_PATH], g_upd_root[MAX_PATH];
static FILE *g_log;
static BOOL g_background;   /* -background (test runs): no windows, no dialogs, other runs beside it */
static BOOL g_update_only;  /* --update-only (TwoFly's UPDATE button): update, then exit; never the game, never a dialog */

static void logf_(const char *fmt, ...)
{
    if (!g_log) return;
    SYSTEMTIME t; GetLocalTime(&t);
    fprintf(g_log, "%02d:%02d:%02d ", t.wHour, t.wMinute, t.wSecond);
    if (g_background) fprintf(g_log, "[%lu] ", GetCurrentProcessId());   /* several runs share the log */
    va_list ap; va_start(ap, fmt); vfprintf(g_log, fmt, ap); va_end(ap);
    fputc('\n', g_log); fflush(g_log);
}

static void die(const char *fmt, ...)
{
    char msg[1024]; va_list ap; va_start(ap, fmt); vsnprintf(msg, sizeof msg, fmt, ap); va_end(ap);
    logf_("error: %s", msg);
    if (!g_background && !g_update_only) MessageBoxA(NULL, msg, GAME_TITLE, MB_ICONERROR | MB_OK);
    ExitProcess(1);
}

static BOOL env_is(const char *name, const char *val)
{
    char v[16]; DWORD n = GetEnvironmentVariableA(name, v, sizeof v);
    return n && n < sizeof v && !strcmp(v, val);
}

static BOOL file_exists(const char *p) { return GetFileAttributesA(p) != INVALID_FILE_ATTRIBUTES; }

static void mkdirs(const char *path)            /* creates the parent folders of path */
{
    char p[MAX_PATH]; snprintf(p, sizeof p, "%s", path);
    for (char *s = p + 3; *s; s++) if (*s == '\\') { *s = 0; CreateDirectoryA(p, NULL); *s = '\\'; }
}

static void delete_tree(const char *dir)
{
    char pat[MAX_PATH]; snprintf(pat, sizeof pat, "%s\\*", dir);
    WIN32_FIND_DATAA fd; HANDLE h = FindFirstFileA(pat, &fd);
    if (h != INVALID_HANDLE_VALUE) {
        do {
            if (!strcmp(fd.cFileName, ".") || !strcmp(fd.cFileName, "..")) continue;
            char p[MAX_PATH]; snprintf(p, sizeof p, "%s\\%s", dir, fd.cFileName);
            if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) delete_tree(p);
            else { SetFileAttributesA(p, FILE_ATTRIBUTE_NORMAL); DeleteFileA(p); }
        } while (FindNextFileA(h, &fd));
        FindClose(h);
    }
    RemoveDirectoryA(dir);
}

/* "1.2.10" > "1.2.9"; FALSE for anything that is not digits and dots */
static BOOL version_ok(const char *v)
{
    if (!*v || *v == '.') return FALSE;
    for (; *v; v++) if (!((*v >= '0' && *v <= '9') || *v == '.')) return FALSE;
    return TRUE;
}

static int version_cmp(const char *a, const char *b)
{
    while (*a || *b) {
        unsigned long x = strtoul(a, (char **)&a, 10), y = strtoul(b, (char **)&b, 10);
        if (x != y) return x < y ? -1 : 1;
        if (*a == '.') a++;
        if (*b == '.') b++;
    }
    return 0;
}

/* ------------------------------------------------------------------------------------------- paks */

typedef struct pak {
    HANDLE f;
    char path[MAX_PATH];
    uint64_t size;
    zho_pak_footer ft;
    zho_pak_entry *ent;
    char **name;
} pak;

static BOOL pak_read(const pak *p, uint64_t off, void *buf, DWORD n)
{
    OVERLAPPED ov = { 0 }; ov.Offset = (DWORD)off; ov.OffsetHigh = (DWORD)(off >> 32);
    DWORD got = 0;
    return ReadFile(p->f, buf, n, &got, &ov) && got == n;
}

static void pak_close(pak *p)
{
    if (p->f && p->f != INVALID_HANDLE_VALUE) CloseHandle(p->f);
    if (p->name) for (uint32_t i = 0; i < p->ft.count; i++) free(p->name[i]);
    free(p->name); free(p->ent);
    memset(p, 0, sizeof *p);
}

/* FALSE: not a (valid) pak; the reason is logged */
static BOOL pak_open(pak *p, const char *path)
{
    memset(p, 0, sizeof *p);
    snprintf(p->path, sizeof p->path, "%s", path);
    p->f = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_DELETE, NULL, OPEN_EXISTING, 0, NULL);
    if (p->f == INVALID_HANDLE_VALUE) { logf_("pak: cannot open %s (error %lu)", path, GetLastError()); p->f = NULL; return FALSE; }
    LARGE_INTEGER sz; GetFileSizeEx(p->f, &sz); p->size = (uint64_t)sz.QuadPart;
    if (p->size < sizeof p->ft || !pak_read(p, p->size - sizeof p->ft, &p->ft, sizeof p->ft) || memcmp(p->ft.magic, ZHO_PAK_MAGIC, 8)) {
        logf_("pak: %s has no zho pak", path); pak_close(p); return FALSE;
    }
    p->ft.version[sizeof p->ft.version - 1] = 0;
    uint64_t table = (uint64_t)p->ft.count * sizeof *p->ent;
    if (p->ft.count > 100000 || p->ft.entries + table + sizeof p->ft != p->size) { logf_("pak: %s: bad entry table", path); pak_close(p); return FALSE; }
    p->ent = calloc(p->ft.count ? p->ft.count : 1, sizeof *p->ent);
    p->name = calloc(p->ft.count ? p->ft.count : 1, sizeof *p->name);
    if (!p->ent || !p->name || (p->ft.count && !pak_read(p, p->ft.entries, p->ent, (DWORD)table))) { logf_("pak: %s: cannot read the table", path); pak_close(p); return FALSE; }
    for (uint32_t i = 0; i < p->ft.count; i++) {
        zho_pak_entry *e = &p->ent[i];
        if (e->name_len == 0 || e->name_len >= MAX_PATH || e->data_off + e->size > p->ft.entries || e->name_off + e->name_len > p->ft.entries) {
            logf_("pak: %s: bad entry %u", path, i); pak_close(p); return FALSE;
        }
        p->name[i] = calloc(1, e->name_len + 1);
        if (!p->name[i] || !pak_read(p, e->name_off, p->name[i], e->name_len)) { logf_("pak: %s: cannot read names", path); pak_close(p); return FALSE; }
    }
    return TRUE;
}

static int pak_find(const pak *p, const char *name)
{
    for (uint32_t i = 0; i < p->ft.count; i++) if (!_stricmp(p->name[i], name)) return (int)i;
    return -1;
}

/* copies entry i of p into file `to`; also used for the rewrite */
#define COPYBUF (1u << 20)
static BOOL copy_range(const pak *p, uint64_t off, uint64_t n, HANDLE out)
{
    static uint8_t *buf;
    if (!buf && !(buf = malloc(COPYBUF))) return FALSE;
    while (n) {
        DWORD k = n > COPYBUF ? COPYBUF : (DWORD)n, w = 0;
        if (!pak_read(p, off, buf, k) || !WriteFile(out, buf, k, &w, NULL) || w != k) return FALSE;
        off += k; n -= k;
    }
    return TRUE;
}

static BOOL extract(const pak *p, uint32_t i, const char *to)
{
    mkdirs(to);
    HANDLE f = CreateFileA(to, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (f == INVALID_HANDLE_VALUE) return FALSE;
    BOOL ok = copy_range(p, p->ent[i].data_off, p->ent[i].size, f);
    CloseHandle(f);
    if (!ok) DeleteFileA(to);
    return ok;
}

static pak g_self_pak, g_upd_pak;   /* g_upd_pak.f == NULL: no update in use */

/* --------------------------------------------------------------------------------- progress window */

static HWND g_wnd;
static void status_window(const char *fmt, ...)
{
    if (g_background) return;
    char text[160]; va_list ap; va_start(ap, fmt); vsnprintf(text, sizeof text, fmt, ap); va_end(ap);
    if (!g_wnd) {
        int w = 380, h = 70;
        g_wnd = CreateWindowExA(WS_EX_TOOLWINDOW | WS_EX_TOPMOST | WS_EX_NOACTIVATE, "STATIC", text,
                                WS_POPUP | WS_BORDER | SS_CENTER | SS_CENTERIMAGE,
                                (GetSystemMetrics(SM_CXSCREEN) - w) / 2, (GetSystemMetrics(SM_CYSCREEN) - h) / 2, w, h,
                                NULL, NULL, NULL, NULL);
        if (!g_wnd) return;
        SendMessageA(g_wnd, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), FALSE);
        ShowWindow(g_wnd, SW_SHOWNOACTIVATE);
    } else SetWindowTextA(g_wnd, text);
    UpdateWindow(g_wnd);
    MSG m; while (PeekMessageA(&m, NULL, 0, 0, PM_REMOVE)) DispatchMessageA(&m);
}

static void status_close(void) { if (g_wnd) { DestroyWindow(g_wnd); g_wnd = NULL; } }

/* ------------------------------------------------------------------------------------------- http */

static BOOL g_allow_http;   /* test servers (ZHO_UPDATE_URL in test mode) may be plain http */
static uint64_t g_range_total;   /* the last 206 answer's whole-file size (Content-Range), 0: none */

typedef struct { uint8_t *data; size_t len, cap; size_t limit; HANDLE file; BCRYPT_HASH_HANDLE hash; } sink;

static volatile LONG64 g_dl_bytes;   /* bytes received, for the settings window's progress */

static BOOL sink_put(sink *s, const void *p, DWORD n)
{
    InterlockedExchangeAdd64(&g_dl_bytes, n);
    if (s->len + n > s->limit) return FALSE;
    if (s->hash && BCryptHashData(s->hash, (PUCHAR)p, n, 0)) return FALSE;
    if (s->file) {
        DWORD w = 0;
        if (!WriteFile(s->file, p, n, &w, NULL) || w != n) return FALSE;
    } else {
        if (s->len + n + 1 > s->cap) {
            size_t c = s->cap ? s->cap * 2 : 65536;
            while (c < s->len + n + 1) c *= 2;
            uint8_t *d = realloc(s->data, c); if (!d) return FALSE;
            s->data = d; s->cap = c;
        }
        memcpy(s->data + s->len, p, n);
        s->data[s->len + n] = 0;
    }
    s->len += n;
    return TRUE;
}

/* GET url into s; FALSE on any failure (logged). timeout_ms: for each of resolve/connect/send/receive.
 * range: NULL, or a Range value ("bytes=10-99"; no suffix ranges: GitHub's CDN refuses them); then only 206 counts
 * (a server without ranges: FALSE) and g_range_total is the file's size */
static BOOL http_req(const char *url, sink *s, int timeout_ms, const char *range)
{
    wchar_t wurl[2048];
    if (!MultiByteToWideChar(CP_UTF8, 0, url, -1, wurl, 2048)) return FALSE;
    URL_COMPONENTSW uc; memset(&uc, 0, sizeof uc); uc.dwStructSize = sizeof uc;
    wchar_t host[256], path[1800];
    uc.lpszHostName = host; uc.dwHostNameLength = 256; uc.lpszUrlPath = path; uc.dwUrlPathLength = 1800;
    uc.dwSchemeLength = (DWORD)-1;
    if (!WinHttpCrackUrl(wurl, 0, 0, &uc)) { logf_("http: bad url %s", url); return FALSE; }
    BOOL https = uc.nScheme == INTERNET_SCHEME_HTTPS;
    if (!https && !g_allow_http) { logf_("http: refusing plain http %s", url); return FALSE; }
    HINTERNET ses = WinHttpOpen(L"zh-online-launcher/" STR(ZHO_VERSION_RAW), WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY,
                                WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!ses) ses = WinHttpOpen(L"zh-online-launcher", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY, WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!ses) return FALSE;
    WinHttpSetTimeouts(ses, timeout_ms, timeout_ms, timeout_ms, timeout_ms);
    BOOL ok = FALSE;
    HINTERNET con = WinHttpConnect(ses, host, uc.nPort, 0);
    HINTERNET req = con ? WinHttpOpenRequest(con, L"GET", path, NULL, WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES,
                                             https ? WINHTTP_FLAG_SECURE : 0) : NULL;
    wchar_t hdr[256];
    if (range) swprintf(hdr, 256, L"Accept: application/octet-stream\r\nRange: %hs\r\n", range);
    else wcscpy(hdr, L"Accept: application/vnd.github+json, application/octet-stream\r\n");
    if (req && WinHttpSendRequest(req, hdr, (DWORD)-1, NULL, 0, 0, 0)
        && WinHttpReceiveResponse(req, NULL)) {
        DWORD code = 0, cl = sizeof code;
        WinHttpQueryHeaders(req, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, NULL, &code, &cl, NULL);
        if (code == (range ? 206u : 200u)) {
            ok = TRUE;
            if (range) {   /* "Content-Range: bytes 0-0/<size>": the whole file's size */
                wchar_t cr[128]; DWORD crl = sizeof cr;
                g_range_total = 0;
                if (WinHttpQueryHeaders(req, WINHTTP_QUERY_CUSTOM, L"Content-Range", cr, &crl, NULL)) {
                    const wchar_t *sl = wcschr(cr, L'/');
                    if (sl) g_range_total = _wcstoui64(sl + 1, NULL, 10);
                }
            }
            uint8_t buf[16384];
            for (;;) {
                DWORD got = 0;
                if (!WinHttpReadData(req, buf, sizeof buf, &got)) { ok = FALSE; break; }
                if (!got) break;
                if (!sink_put(s, buf, got)) { ok = FALSE; break; }
            }
        } else logf_("http: %s answered %lu", url, code);
    } else logf_("http: %s failed (error %lu)", url, GetLastError());
    if (req) WinHttpCloseHandle(req);
    if (con) WinHttpCloseHandle(con);
    WinHttpCloseHandle(ses);
    return ok;
}

static BOOL http_get(const char *url, sink *s, int timeout_ms) { return http_req(url, s, timeout_ms, NULL); }

/* POST body to url; the HTTP status (0: no answer). For the feedback button (prelaunch.c). */
static DWORD http_post(const char *url, const char *ctype, const void *body, DWORD len, int timeout_ms)
{
    wchar_t wurl[2048];
    if (!MultiByteToWideChar(CP_UTF8, 0, url, -1, wurl, 2048)) return 0;
    URL_COMPONENTSW uc; memset(&uc, 0, sizeof uc); uc.dwStructSize = sizeof uc;
    wchar_t host[256], path[1800], hdr[300];
    uc.lpszHostName = host; uc.dwHostNameLength = 256; uc.lpszUrlPath = path; uc.dwUrlPathLength = 1800;
    uc.dwSchemeLength = (DWORD)-1;
    if (!WinHttpCrackUrl(wurl, 0, 0, &uc)) return 0;
    BOOL https = uc.nScheme == INTERNET_SCHEME_HTTPS;
    if (!https && !g_allow_http) { logf_("http: refusing plain http"); return 0; }
    HINTERNET ses = WinHttpOpen(L"zh-online-launcher/" STR(ZHO_VERSION_RAW), WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY,
                                WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!ses) ses = WinHttpOpen(L"zh-online-launcher", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY, WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!ses) return 0;
    WinHttpSetTimeouts(ses, timeout_ms, timeout_ms, timeout_ms, timeout_ms);
    DWORD code = 0;
    HINTERNET con = WinHttpConnect(ses, host, uc.nPort, 0);
    HINTERNET req = con ? WinHttpOpenRequest(con, L"POST", path, NULL, WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES,
                                             https ? WINHTTP_FLAG_SECURE : 0) : NULL;
    swprintf(hdr, 300, L"Content-Type: %hs\r\n", ctype);
    if (req && WinHttpSendRequest(req, hdr, (DWORD)-1, (LPVOID)body, len, len, 0) && WinHttpReceiveResponse(req, NULL)) {
        DWORD cl = sizeof code;
        WinHttpQueryHeaders(req, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, NULL, &code, &cl, NULL);
        if (code >= 300) {   /* the error text, for launcher.log */
            char buf[512]; DWORD got = 0;
            if (WinHttpReadData(req, buf, sizeof buf - 1, &got)) { buf[got] = 0; logf_("http: POST answered %lu: %s", code, buf); }
        }
    } else logf_("http: POST failed (error %lu)", GetLastError());
    if (req) WinHttpCloseHandle(req);
    if (con) WinHttpCloseHandle(con);
    WinHttpCloseHandle(ses);
    return code;
}

/* ------------------------------------------------------------------------------------- self-update */

static char g_own_ver[32];                    /* the mod version inside this exe */
static char g_upd_status[96] = "On";   /* "Off (...)" when the check is switched off */

typedef struct { char version[32]; char url[1024]; char sha256[65]; } release_asset;

/* the newest zh-online-<version>.pak in GitHub's release list that is above `above` */
static BOOL pick_release(const char *json, const char *above, release_asset *best)
{
    BOOL found = FALSE;
    static const char key[] = "\"browser_download_url\":";
    const char *prev = json;
    for (const char *k = strstr(json, key); k; prev = k, k = strstr(k + 1, key)) {
        const char *q = strchr(k + sizeof key - 1, '"'); if (!q) break;
        const char *e = strchr(q + 1, '"'); if (!e || e - q - 1 >= 1024) continue;
        char url[1024]; memcpy(url, q + 1, e - q - 1); url[e - q - 1] = 0;
        const char *leaf = strrchr(url, '/'); leaf = leaf ? leaf + 1 : url;
        size_t pl = strlen(ASSET_PREFIX), ll = strlen(leaf);
        if (ll <= pl + 4 || _strnicmp(leaf, ASSET_PREFIX, pl) || _stricmp(leaf + ll - 4, ".pak")) continue;
        char ver[32]; size_t vl = ll - pl - 4; if (vl >= sizeof ver) continue;
        memcpy(ver, leaf + pl, vl); ver[vl] = 0;
        if (!version_ok(ver) || version_cmp(ver, above) <= 0) continue;
        if (found && version_cmp(ver, best->version) <= 0) continue;
        /* the asset's digest comes before its download url (GitHub's field order); not past the previous asset */
        char sha[65] = "";
        const char *d = NULL;
        for (const char *t = strstr(prev, "\"digest\":"); t && t < k; t = strstr(t + 1, "\"digest\":")) d = t;
        if (d) {
            const char *h = strstr(d, "sha256:");
            if (h && h < k && strspn(h + 7, "0123456789abcdef") >= 64) { memcpy(sha, h + 7, 64); sha[64] = 0; }
        }
        snprintf(best->version, sizeof best->version, "%s", ver);
        snprintf(best->url, sizeof best->url, "%s", url);
        snprintf(best->sha256, sizeof best->sha256, "%s", sha);
        found = TRUE;
    }
    return found;
}

/* a kept update: <root>\<version>.pak. Returns the newest above `above` in `best` (path) and its version */
static BOOL best_kept(const char *above, char best_path[MAX_PATH], char best_ver[32])
{
    char pat[MAX_PATH]; snprintf(pat, sizeof pat, "%s\\*.pak", g_upd_root);
    WIN32_FIND_DATAA fd; HANDLE h = FindFirstFileA(pat, &fd);
    BOOL found = FALSE;
    if (h == INVALID_HANDLE_VALUE) return FALSE;
    do {
        char v[32]; size_t n = strlen(fd.cFileName);
        if (n <= 4 || n - 4 >= sizeof v) continue;
        memcpy(v, fd.cFileName, n - 4); v[n - 4] = 0;
        if (!version_ok(v) || version_cmp(v, above) <= 0 || (found && version_cmp(v, best_ver) <= 0)) continue;
        snprintf(best_ver, 32, "%s", v);
        snprintf(best_path, MAX_PATH, "%s\\%s", g_upd_root, fd.cFileName);
        found = TRUE;
    } while (FindNextFileA(h, &fd));
    FindClose(h);
    return found;
}

/* kept versions that are not above our own and downloads that were cut off */
static void clean_updates(void)
{
    char pat[MAX_PATH]; snprintf(pat, sizeof pat, "%s\\*", g_upd_root);
    WIN32_FIND_DATAA fd; HANDLE h = FindFirstFileA(pat, &fd);
    if (h == INVALID_HANDLE_VALUE) return;
    do {
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        char p[MAX_PATH]; snprintf(p, sizeof p, "%s\\%s", g_upd_root, fd.cFileName);
        size_t n = strlen(fd.cFileName);
        if (n > 4 && !_stricmp(fd.cFileName + n - 4, ".tmp")) {
            /* <version>.<pid>.tmp: only when that launcher is gone */
            const char *dot = fd.cFileName + n - 4;
            const char *s = dot; while (s > fd.cFileName && s[-1] != '.') s--;
            DWORD pid = strtoul(s, NULL, 10);
            HANDLE ph = pid ? OpenProcess(SYNCHRONIZE, FALSE, pid) : NULL;
            BOOL alive = ph && WaitForSingleObject(ph, 0) == WAIT_TIMEOUT;
            if (ph) CloseHandle(ph);
            if (!alive) DeleteFileA(p);
        } else if (n > 4 && !_stricmp(fd.cFileName + n - 4, ".pak")) {
            char v[32]; if (n - 4 >= sizeof v) continue;
            memcpy(v, fd.cFileName, n - 4); v[n - 4] = 0;
            if (version_ok(v) && version_cmp(v, g_own_ver) <= 0) DeleteFileA(p);
        }
    } while (FindNextFileA(h, &fd));
    FindClose(h);
}

/* an update pak must be one: right version, our game exe inside, no EA files (only ZHO_PAK_MOD entries) */
static BOOL update_pak_ok(const char *path, const char *version)
{
    pak p;
    if (!pak_open(&p, path)) return FALSE;
    BOOL ok = !strcmp(p.ft.version, version) && p.ft.stub_size == 0 && pak_find(&p, GAME_EXE) >= 0;
    for (uint32_t i = 0; ok && i < p.ft.count; i++) if (!(p.ent[i].flags & ZHO_PAK_MOD)) ok = FALSE;
    if (!ok) logf_("update: %s is not a valid zh-online %s pak", path, version);
    pak_close(&p);
    return ok;
}

/* ---------------------------------------------------------------------------- incremental update */

/* Every pak carries ZHO_PAK_MANIFEST (zhopak.h): the SHA-256 of each file. A launcher that has the previous
 * version (this exe, or a kept update) rebuilds the new release's pak byte for byte: the files whose hash did
 * not change are copied from what it has, only the others are fetched (HTTP Range requests on the release
 * asset). The result is checked against GitHub's SHA-256 of the whole asset, as a full download would be. */
typedef struct { char hex[65]; uint64_t size; char *name; } man_line;
typedef struct { man_line *l; uint32_t n; } manifest;

static void man_free(manifest *m)
{
    for (uint32_t i = 0; i < m->n; i++) free(m->l[i].name);
    free(m->l); memset(m, 0, sizeof *m);
}

static BOOL man_parse(const char *txt, size_t len, manifest *m)
{
    memset(m, 0, sizeof *m);
    uint32_t cap = 0;
    const char *p = txt, *end = txt + len;
    while (p < end) {
        const char *eol = memchr(p, '\n', (size_t)(end - p)); if (!eol) eol = end;
        const char *t1 = memchr(p, '\t', (size_t)(eol - p));
        const char *t2 = t1 ? memchr(t1 + 1, '\t', (size_t)(eol - t1 - 1)) : NULL;
        if (t1 && t2 && t1 - p == 64) {
            if (m->n == cap) {
                cap = cap ? cap * 2 : 256;
                man_line *x = realloc(m->l, cap * sizeof *x); if (!x) { man_free(m); return FALSE; }
                m->l = x;
            }
            man_line *L = &m->l[m->n];
            memcpy(L->hex, p, 64); L->hex[64] = 0;
            L->size = _strtoui64(t1 + 1, NULL, 10);
            size_t nl_ = (size_t)(eol - t2 - 1);
            if (!(L->name = malloc(nl_ + 1))) { man_free(m); return FALSE; }
            memcpy(L->name, t2 + 1, nl_); L->name[nl_] = 0;
            m->n++;
        }
        p = eol + 1;
    }
    return m->n > 0;
}

static const man_line *man_find(const manifest *m, const char *name)
{
    for (uint32_t i = 0; i < m->n; i++) if (!_stricmp(m->l[i].name, name)) return &m->l[i];
    return NULL;
}

static BOOL pak_manifest(const pak *p, manifest *m)
{
    int k = pak_find(p, ZHO_PAK_MANIFEST);
    if (k < 0 || p->ent[k].size == 0 || p->ent[k].size > (64u << 20)) return FALSE;
    char *b = malloc((size_t)p->ent[k].size);
    BOOL ok = b && pak_read(p, p->ent[k].data_off, b, (DWORD)p->ent[k].size) && man_parse(b, (size_t)p->ent[k].size, m);
    free(b);
    return ok;
}

static BOOL range_get(const char *url, uint64_t from, uint64_t len, sink *s)
{
    char r[64]; snprintf(r, sizeof r, "bytes=%llu-%llu", (unsigned long long)from, (unsigned long long)(from + len - 1));
    return http_req(url, s, 20000, r) && s->len == len;
}

static BOOL sha256_hex(BCRYPT_HASH_HANDLE h, char hex[65])
{
    uint8_t d[32];
    if (BCryptFinishHash(h, d, 32, 0)) return FALSE;
    for (int i = 0; i < 32; i++) sprintf(hex + i * 2, "%02x", d[i]);
    return TRUE;
}

static BOOL file_sha256(const char *path, char hex[65])
{
    HANDLE f = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_FLAG_SEQUENTIAL_SCAN, NULL);
    if (f == INVALID_HANDLE_VALUE) return FALSE;
    BCRYPT_ALG_HANDLE alg = NULL; BCRYPT_HASH_HANDLE h = NULL;
    uint8_t *buf = malloc(COPYBUF);
    BOOL ok = buf && !BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, NULL, 0) && !BCryptCreateHash(alg, &h, NULL, 0, NULL, 0, 0);
    for (DWORD got = 0; ok; ) {
        if (!ReadFile(f, buf, COPYBUF, &got, NULL)) { ok = FALSE; break; }
        if (!got) break;
        if (BCryptHashData(h, buf, got, 0)) ok = FALSE;
    }
    if (ok) ok = sha256_hex(h, hex);
    if (h) BCryptDestroyHash(h);
    if (alg) BCryptCloseAlgorithmProvider(alg, 0);
    free(buf); CloseHandle(f);
    return ok;
}

/* SHA-256 of a pak entry's bytes (for a file that is not in its manifest: exes rewritten by an older
 * launcher carry only the update's files in their manifest, so the rest has to be hashed again) */
static BOOL pak_sha256(const pak *p, uint64_t off, uint64_t size, char hex[65])
{
    BCRYPT_ALG_HANDLE alg = NULL; BCRYPT_HASH_HANDLE h = NULL;
    uint8_t *buf = malloc(COPYBUF);
    BOOL ok = buf && !BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, NULL, 0)
        && !BCryptCreateHash(alg, &h, NULL, 0, NULL, 0, 0);
    for (uint64_t left = size; ok && left; ) {
        DWORD k = left > COPYBUF ? COPYBUF : (DWORD)left;
        ok = pak_read(p, off, buf, k) && !BCryptHashData(h, buf, k, 0);
        off += k; left -= k;
    }
    if (ok) ok = sha256_hex(h, hex);
    if (h) BCryptDestroyHash(h);
    if (alg) BCryptCloseAlgorithmProvider(alg, 0);
    free(buf);
    return ok;
}

static const zho_pak_entry *g_inc_ent;
static int inc_by_offset(const void *a, const void *b)
{
    uint64_t x = g_inc_ent[*(const uint32_t *)a].data_off, y = g_inc_ent[*(const uint32_t *)b].data_off;
    return x < y ? -1 : x > y;
}

static BOOL buf_sha256(BCRYPT_ALG_HANDLE alg, const void *p, size_t n, char hex[65])
{
    BCRYPT_HASH_HANDLE h = NULL;
    BOOL ok = !BCryptCreateHash(alg, &h, NULL, 0, NULL, 0, 0) && !BCryptHashData(h, (PUCHAR)p, (ULONG)n, 0) && sha256_hex(h, hex);
    if (h) BCryptDestroyHash(h);
    return ok;
}

#define INC_RUN (32u << 20)        /* changed files that lie back to back are fetched in one request, up to this */
static const char *g_inc_what;     /* set: a progress window "Downloading <what>" for large downloads */

/* Rebuilds the pak at url into out_path: files whose SHA-256 is unchanged come from base_path (may be NULL or
 * missing: then all is fetched), the rest with HTTP Range requests, checked file by file against the pak's
 * manifest. version: the footer's version must be this (NULL: any).
 * FALSE: not possible this way (no manifest there, no Range support, odd layout): download it all */
static BOOL fetch_incremental(const char *url, const char *version, const char *base_path, const char *out_path,
                              uint64_t *fetched, uint64_t *total)
{
    BOOL ok = FALSE;
    pak base; memset(&base, 0, sizeof base);
    manifest bm = { 0 }, rm = { 0 };
    sink fs = { 0 }, tb = { 0 }, nm = { 0 }, mf = { 0 };
    uint32_t *order = NULL;
    int *from = NULL;
    uint8_t *buf = NULL;
    HANDLE out = INVALID_HANDLE_VALUE;
    BCRYPT_ALG_HANDLE alg = NULL;
    *fetched = *total = 0;

    if (base_path && file_exists(base_path) && (!pak_open(&base, base_path) || !pak_manifest(&base, &bm))) {
        logf_("update: %s has no manifest, fetching everything", base_path);
        pak_close(&base); man_free(&bm);
    }
    zho_pak_footer ft;
    /* the file's size first (byte 0, its Content-Range), then the footer at its end: GitHub's CDN refuses
     * suffix ranges ("bytes=-64": 501 Unsupported client range), explicit ones it serves */
    sink probe = { 0 }; probe.limit = 1;
    BOOL sized = http_req(url, &probe, 20000, "bytes=0-0") && probe.len == 1 && g_range_total > sizeof ft;
    uint64_t asset_size = g_range_total;
    free(probe.data);
    if (!sized) { logf_("update: the server sends no parts (or no size)"); goto done; }
    fs.limit = sizeof ft;
    char r[64]; snprintf(r, sizeof r, "bytes=%llu-%llu", (unsigned long long)(asset_size - sizeof ft), (unsigned long long)(asset_size - 1));
    if (!http_req(url, &fs, 20000, r) || fs.len != sizeof ft) { logf_("update: the server sends no parts"); goto done; }
    memcpy(&ft, fs.data, sizeof ft);
    ft.version[sizeof ft.version - 1] = 0;
    if (memcmp(ft.magic, ZHO_PAK_MAGIC, 8) || (version && strcmp(ft.version, version)) || ft.stub_size || !ft.count || ft.count > 100000) {
        logf_("update: the release's pak is not what it should be"); goto done;
    }
    uint64_t tsize = (uint64_t)ft.count * sizeof(zho_pak_entry);
    *total = ft.entries + tsize + sizeof ft;
    if (*total != asset_size) { logf_("update: the release's pak has the wrong size"); goto done; }
    tb.limit = (size_t)tsize;
    if (!range_get(url, ft.entries, tsize, &tb)) goto done;
    const zho_pak_entry *ent = (const zho_pak_entry *)tb.data;
    uint64_t names_at = ft.entries;
    for (uint32_t i = 0; i < ft.count; i++) if (ent[i].name_off < names_at) names_at = ent[i].name_off;
    if (ft.entries - names_at > (16u << 20)) goto done;
    nm.limit = (size_t)(ft.entries - names_at);
    if (nm.limit && !range_get(url, names_at, ft.entries - names_at, &nm)) goto done;

    /* the layout zhopack writes: data blocks back to back from 0, then the names */
    if (!(order = malloc(ft.count * sizeof *order))) goto done;
    for (uint32_t i = 0; i < ft.count; i++) {
        order[i] = i;
        if (ent[i].name_len == 0 || ent[i].name_len >= MAX_PATH || ent[i].name_off < names_at || ent[i].name_off + ent[i].name_len > ft.entries) goto done;
    }
    g_inc_ent = ent;
    qsort(order, ft.count, sizeof *order, inc_by_offset);
    uint64_t at = 0;
    for (uint32_t i = 0; i < ft.count; i++) { if (ent[order[i]].data_off != at) goto done; at += ent[order[i]].size; }
    if (at != names_at) goto done;

    int mi = -1;
    for (uint32_t i = 0; i < ft.count; i++) {
        const char *n = (const char *)nm.data + (ent[i].name_off - names_at);
        if (ent[i].name_len == strlen(ZHO_PAK_MANIFEST) && !_strnicmp(n, ZHO_PAK_MANIFEST, ent[i].name_len)) mi = (int)i;
    }
    if (mi < 0 || ent[mi].size == 0 || ent[mi].size > (64u << 20)) { logf_("update: the release has no manifest"); goto done; }
    mf.limit = (size_t)ent[mi].size;
    if (!range_get(url, ent[mi].data_off, ent[mi].size, &mf) || !man_parse((const char *)mf.data, mf.len, &rm)) goto done;
    *fetched = sizeof ft + tsize + nm.len + mf.len;

    out = CreateFileA(out_path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (out == INVALID_HANDLE_VALUE || !(buf = malloc(COPYBUF)) || BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, NULL, 0)) goto done;
    /* per entry (in file order): -3 the manifest, -2 nothing to write, -1 fetch, >= 0 the base's entry to copy */
    if (!(from = malloc(ft.count * sizeof *from))) goto done;
    uint32_t kept = 0, got = 0;
    uint64_t want = 0, have = 0;
    for (uint32_t o = 0; o < ft.count; o++) {
        const zho_pak_entry *e = &ent[order[o]];
        char name[MAX_PATH];
        memcpy(name, (const char *)nm.data + (e->name_off - names_at), e->name_len); name[e->name_len] = 0;
        if ((int)order[o] == mi) { from[o] = -3; continue; }
        if (!e->size) { from[o] = -2; continue; }
        const man_line *rl = man_find(&rm, name), *bl = man_find(&bm, name);
        if (!rl || rl->size != e->size) { logf_("update: %s is not in the release's manifest", name); goto done; }
        int bk = bl ? pak_find(&base, name) : -1;
        if (bk >= 0 && !strcmp(bl->hex, rl->hex) && base.ent[bk].size == e->size) from[o] = bk;
        else { from[o] = -1; want += e->size; }
    }
    BOOL progress = g_inc_what && want > (64u << 20);
    for (uint32_t o = 0; o < ft.count; ) {
        const zho_pak_entry *e = &ent[order[o]];
        DWORD w = 0;
        if (from[o] == -3) { if (!WriteFile(out, mf.data, (DWORD)mf.len, &w, NULL) || w != mf.len) goto done; o++; continue; }
        if (from[o] == -2) { o++; continue; }
        if (from[o] >= 0) {
            for (uint64_t off = base.ent[from[o]].data_off, left = e->size; left; ) {
                DWORD k = left > COPYBUF ? COPYBUF : (DWORD)left;
                if (!pak_read(&base, off, buf, k) || !WriteFile(out, buf, k, &w, NULL) || w != k) goto done;
                off += k; left -= k;
            }
            kept++; o++; continue;
        }
        /* changed files back to back: one request, then each checked against the manifest */
        uint32_t end = o; uint64_t len = 0;
        while (end < ft.count && from[end] == -1 && (len == 0 || len + ent[order[end]].size <= INC_RUN)) len += ent[order[end++]].size;
        sink d = { 0 };
        BOOL fine = FALSE;
        for (int tries = 0; tries < 3 && !fine; tries++) {
            free(d.data); memset(&d, 0, sizeof d); d.limit = (size_t)len;
            if (!(fine = range_get(url, e->data_off, len, &d)))
                logf_("update: part at %llu (%llu bytes) failed%s", (unsigned long long)e->data_off, (unsigned long long)len, tries < 2 ? ", trying again" : "");
        }
        for (uint32_t k = o; fine && k < end; k++) {
            const zho_pak_entry *ek = &ent[order[k]];
            char name[MAX_PATH], hex[65] = "";
            memcpy(name, (const char *)nm.data + (ek->name_off - names_at), ek->name_len); name[ek->name_len] = 0;
            const uint8_t *slice = d.data + (ek->data_off - e->data_off);
            fine = buf_sha256(alg, slice, (size_t)ek->size, hex) && !strcmp(hex, man_find(&rm, name)->hex)
                && WriteFile(out, slice, (DWORD)ek->size, &w, NULL) && w == ek->size;
            if (!fine) logf_("update: %s does not match the manifest", name);
        }
        free(d.data);
        if (!fine) goto done;
        got += end - o; *fetched += len; have += len; o = end;
        if (progress) status_window("Downloading %s ... %d%% (%.0f of %.0f MB)", g_inc_what, (int)(have * 100 / want), have / 1048576.0, want / 1048576.0);
    }
    if (progress) status_close();
    DWORD w = 0;
    ok = (!nm.len || (WriteFile(out, nm.data, (DWORD)nm.len, &w, NULL) && w == nm.len))
      && WriteFile(out, tb.data, (DWORD)tb.len, &w, NULL) && w == tb.len
      && WriteFile(out, fs.data, (DWORD)fs.len, &w, NULL) && w == fs.len
      && FlushFileBuffers(out);
    if (ok) logf_("update: %u files kept, %u fetched", kept, got);
done:
    if (out != INVALID_HANDLE_VALUE) { CloseHandle(out); if (!ok) DeleteFileA(out_path); }
    if (alg) BCryptCloseAlgorithmProvider(alg, 0);
    if (g_inc_what) status_close();
    free(buf); free(order); free(from); free(fs.data); free(tb.data); free(nm.data); free(mf.data);
    man_free(&bm); man_free(&rm); pak_close(&base);
    return ok;
}

static volatile int g_fetch_result;   /* 0 nothing new, 1 got one, -1 failed, -2 no answer */
static release_asset g_rel;
static volatile LONG g_downloading, g_found, g_fetch_done;
static HANDLE g_go_download;   /* set: the settings window holds the download until its Update button (or Play) */
static HANDLE g_fetch;         /* the update thread */

static DWORD fetch_body(void);
static DWORD WINAPI fetch_thread(void *arg)
{
    (void)arg;
    DWORD r = fetch_body();
    InterlockedExchange(&g_fetch_done, 1);
    return r;
}

static DWORD fetch_body(void)
{
    char api[1024] = REPO_API;
    if (g_allow_http) GetEnvironmentVariableA("ZHO_UPDATE_URL", api, sizeof api);
    char have[32], kept_path[MAX_PATH];
    if (!best_kept(g_own_ver, kept_path, have)) snprintf(have, sizeof have, "%s", g_own_ver);
    sink s = { 0 }; s.limit = 8u << 20;
    if (!http_get(api, &s, 4000)) { free(s.data); g_fetch_result = -2; return 0; }
    BOOL newer = s.data && pick_release((const char *)s.data, have, &g_rel);
    free(s.data);
    if (!newer) { logf_("update: nothing newer than %s", have); g_fetch_result = 0; return 0; }
    logf_("update: %s found (%s)", g_rel.version, g_rel.url);
    InterlockedExchange(&g_found, 1);
    if (g_go_download) { WaitForSingleObject(g_go_download, INFINITE); logf_("update: downloading %s", g_rel.version); }
    InterlockedExchange64(&g_dl_bytes, 0);
    InterlockedExchange(&g_downloading, 1);

    char tmp[MAX_PATH], dst[MAX_PATH];
    snprintf(tmp, sizeof tmp, "%s\\%s.%lu.tmp", g_upd_root, g_rel.version, GetCurrentProcessId());
    snprintf(dst, sizeof dst, "%s\\%s.pak", g_upd_root, g_rel.version);
    /* first only what changed (needs a manifest in what we have and in the release, and a digest to check) */
    const char *base = strcmp(have, g_own_ver) ? kept_path : g_self;
    uint64_t fetched = 0, whole = 0;
    if (g_rel.sha256[0] && fetch_incremental(g_rel.url, g_rel.version, base, tmp, &fetched, &whole)) {
        char hex[65] = "";
        if (file_sha256(tmp, hex) && !strcmp(hex, g_rel.sha256) && update_pak_ok(tmp, g_rel.version)
            && MoveFileExA(tmp, dst, MOVEFILE_REPLACE_EXISTING)) {
            logf_("update: kept %s (fetched %.1f of %.1f MB)", dst, fetched / 1048576.0, whole / 1048576.0);
            g_fetch_result = 1;
            return 0;
        }
        logf_("update: the rebuilt pak does not match (SHA-256 %s), downloading it all", hex);
        DeleteFileA(tmp);
    }
    sink f = { 0 }; f.limit = MAX_UPDATE;
    f.file = CreateFileA(tmp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (f.file == INVALID_HANDLE_VALUE) { logf_("update: cannot write %s", tmp); g_fetch_result = -1; return 0; }
    BCRYPT_ALG_HANDLE alg = NULL;
    if (!BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, NULL, 0)) BCryptCreateHash(alg, &f.hash, NULL, 0, NULL, 0, 0);
    BOOL ok = http_get(g_rel.url, &f, 20000);
    CloseHandle(f.file);
    uint8_t digest[32] = { 0 };
    if (f.hash) { BCryptFinishHash(f.hash, digest, 32, 0); BCryptDestroyHash(f.hash); }
    if (alg) BCryptCloseAlgorithmProvider(alg, 0);
    if (ok && g_rel.sha256[0]) {
        char hex[65]; for (int i = 0; i < 32; i++) sprintf(hex + i * 2, "%02x", digest[i]);
        if (strcmp(hex, g_rel.sha256)) { logf_("update: SHA-256 mismatch (got %s, GitHub says %s)", hex, g_rel.sha256); ok = FALSE; }
    } else if (ok) logf_("update: no digest from the server, checking the pak only");
    if (ok) ok = update_pak_ok(tmp, g_rel.version);
    if (ok && !MoveFileExA(tmp, dst, MOVEFILE_REPLACE_EXISTING)) { logf_("update: cannot keep %s (error %lu)", dst, GetLastError()); ok = FALSE; }
    if (!ok) DeleteFileA(tmp);
    else logf_("update: kept %s", dst);
    g_fetch_result = ok ? 1 : -1;
    return 0;
}

/* hold: the settings window is shown; the check runs while it is open and downloads only when told
 * (g_go_download), then update_finish() waits for it. Otherwise this checks, downloads and finishes at once. */
static void update_finish(void);
static void self_update(BOOL hold)
{
    char p[MAX_PATH]; snprintf(p, sizeof p, "%s\\no-update", g_saves);
    BOOL test = env_is("ZHO_TEST", "1");
    clean_updates();
    if (env_is("ZHO_NOUPDATE", "1")) { snprintf(g_upd_status, sizeof g_upd_status, "Off (ZHO_NOUPDATE=1)"); }
    else if (file_exists(p)) { snprintf(g_upd_status, sizeof g_upd_status, "Off (no-update file)"); }
    else if (test && !GetEnvironmentVariableA("ZHO_UPDATE_URL", NULL, 0)) { snprintf(g_upd_status, sizeof g_upd_status, "Off (test mode)"); }
    else {
        g_allow_http = test;
        if (hold) g_go_download = CreateEventA(NULL, TRUE, FALSE, NULL);
        g_fetch = CreateThread(NULL, 0, fetch_thread, NULL, 0, NULL);
    }
    if (!hold) update_finish();
}

static void update_finish(void)
{
    HANDLE t = g_fetch;
    if (g_go_download) SetEvent(g_go_download);   /* Play without pressing Update: it updates anyway (rule: always up to date) */
    {
        if (t) {
            /* GitHub gets 4 s in all to answer; once a download runs, up to 90 s. --update-only starts no game
             * afterwards, so it gives GitHub 15 s and lets a download run to its end (at most an hour). */
            DWORD start = GetTickCount();
            BOOL shown = FALSE;
            for (;;) {
                DWORD limit = g_downloading ? (g_update_only ? 3600000u : 90000u) : (g_update_only ? 15000u : 4000u);
                DWORD spent = GetTickCount() - start;
                if (spent >= limit) break;
                if (g_downloading && !shown) { status_window("Updating " GAME_TITLE " to %s ...", g_rel.version); shown = TRUE; }
                DWORD r = MsgWaitForMultipleObjects(1, &t, FALSE, 100, QS_ALLINPUT);
                if (r == WAIT_OBJECT_0) break;
                MSG m; while (PeekMessageA(&m, NULL, 0, 0, PM_REMOVE)) DispatchMessageA(&m);
            }
            if (WaitForSingleObject(t, 0) == WAIT_TIMEOUT) {
                logf_("update: %s, starting without it", g_downloading ? "download still running after 90 s" : "no answer within 4 s");
                g_fetch_result = g_downloading ? -1 : -2;
                /* the thread goes on (a later start uses what it keeps); it ends with this process */
            } else CloseHandle(t);
            g_fetch = NULL;
            status_close();
        }
    }

    char path[MAX_PATH], ver[32];
    if (best_kept(g_own_ver, path, ver) && update_pak_ok(path, ver) && pak_open(&g_upd_pak, path)) {
        snprintf(g_upd_status, sizeof g_upd_status, "On (updated to %s)", ver);
        logf_("update: using %s (this exe has %s)", ver, g_own_ver);
    } else if (!strncmp(g_upd_status, "Off", 3)) {
    } else if (g_fetch_result == -2) snprintf(g_upd_status, sizeof g_upd_status, "On (no answer)");
    else if (g_fetch_result == -1) snprintf(g_upd_status, sizeof g_upd_status, "On (update failed, see launcher.log)");
    else snprintf(g_upd_status, sizeof g_upd_status, "On (up to date)");
}

/* ------------------------------------------------------------------------------------- the rewrite */

/* Writes generals.exe.zho-new: the update's launcher (or ours), this exe's files with the update's over them
 * (EA's files copied as they are), then swaps it in by renaming. Runs in a thread while the game plays.
 * The manifest is rebuilt over every file of the new exe: an update pak's manifest only covers its own files,
 * so copying that one would drop all the other files from the baseline of the next incremental update. */
static volatile LONG g_rewrite_done;
static DWORD WINAPI rewrite_thread(void *arg)
{
    (void)arg;
    SetThreadPriority(GetCurrentThread(), THREAD_MODE_BACKGROUND_BEGIN);   /* low I/O priority */
    pak *s = &g_self_pak, *u = &g_upd_pak;
    char neu[MAX_PATH + 32], old[MAX_PATH + 32];
    snprintf(neu, sizeof neu, "%s.zho-new", g_self);
    snprintf(old, sizeof old, "%s.%lu.zho-old", g_self, GetCurrentProcessId());
    HANDLE out = CreateFileA(neu, GENERIC_WRITE, 0, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
    if (out == INVALID_HANDLE_VALUE) {
        /* another launcher is writing it (several PCs on one share), or one was cut off: the next start cleans up */
        logf_("rewrite: cannot create %s (error %lu)", neu, GetLastError());
        InterlockedExchange(&g_rewrite_done, 1); return 0;
    }
    uint32_t nmax = s->ft.count + u->ft.count;
    zho_pak_entry *ne = calloc(nmax ? nmax : 1, sizeof *ne);
    const char **nn = calloc(nmax ? nmax : 1, sizeof *nn);
    const pak **ns = calloc(nmax ? nmax : 1, sizeof *ns);   /* where each new entry's bytes come from */
    uint64_t *noff = calloc(nmax ? nmax : 1, sizeof *noff); /* and their offset there (the new exe moves them) */
    uint32_t n = 0;
    uint64_t pos = 0;
    BOOL ok = ne && nn && ns && noff;
    manifest sm = { 0 }, um = { 0 };
    BOOL merged = ok && pak_manifest(s, &sm) && pak_manifest(u, &um);
    char *mtext = NULL;
    #define PUT(p_, n_) do { DWORD w_ = 0; if (ok && !(WriteFile(out, (p_), (DWORD)(n_), &w_, NULL) && w_ == (DWORD)(n_))) ok = FALSE; pos += (n_); } while (0)
    /* the launcher: the update's own, else ours */
    int ul = -1;
    for (uint32_t i = 0; i < u->ft.count; i++) if (u->ent[i].flags & ZHO_PAK_LAUNCHER) ul = (int)i;
    if (ul >= 0) { ok = ok && copy_range(u, u->ent[ul].data_off, u->ent[ul].size, out); pos += u->ent[ul].size; }
    else { ok = ok && copy_range(s, 0, s->ft.stub_size, out); pos += s->ft.stub_size; }
    uint64_t stub = pos;
    /* our files in our order, each replaced by the update's when it has one; mod files it dropped are dropped */
    for (uint32_t i = 0; ok && i < s->ft.count; i++) {
        if (merged && !_stricmp(s->name[i], ZHO_PAK_MANIFEST)) continue;   /* rebuilt over the new exe below */
        int k = pak_find(u, s->name[i]);
        if (k < 0 && (s->ent[i].flags & ZHO_PAK_MOD)) continue;
        const pak *src = k >= 0 ? u : s;
        uint32_t si = (uint32_t)(k >= 0 ? k : (int)i);
        ne[n] = src->ent[si]; ne[n].data_off = pos; nn[n] = src->name[si]; ns[n] = src; noff[n] = src->ent[si].data_off;
        ok = copy_range(src, src->ent[si].data_off, src->ent[si].size, out); pos += src->ent[si].size; n++;
    }
    /* the update's new files */
    for (uint32_t k = 0; ok && k < u->ft.count; k++) {
        if ((int)k == ul || (merged && !_stricmp(u->name[k], ZHO_PAK_MANIFEST)) || pak_find(s, u->name[k]) >= 0) continue;
        ne[n] = u->ent[k]; ne[n].data_off = pos; nn[n] = u->name[k]; ns[n] = u; noff[n] = u->ent[k].data_off;
        ok = copy_range(u, u->ent[k].data_off, u->ent[k].size, out); pos += u->ent[k].size; n++;
    }
    /* the manifest: one line per file of the new exe, hash from the manifest that file came from */
    size_t mlen = 0;
    if (ok && merged) {
        size_t cap = (size_t)n * (64 + 24 + MAX_PATH) + 1;
        mtext = malloc(cap);
        if (!mtext) ok = FALSE;
        uint32_t hashed = 0;
        for (uint32_t i = 0; ok && i < n; i++) {
            const man_line *l = man_find(ns[i] == u ? &um : &sm, nn[i]);
            char hex[65];
            if (l && l->size == ne[i].size) memcpy(hex, l->hex, 65);
            else if (!pak_sha256(ns[i], noff[i], ne[i].size, hex)) { logf_("rewrite: cannot hash %s", nn[i]); ok = FALSE; break; }
            else hashed++;
            mlen += (size_t)snprintf(mtext + mlen, cap - mlen, "%s\t%llu\t%s\n", hex, (unsigned long long)ne[i].size, nn[i]);
        }
        if (ok && hashed) logf_("rewrite: %u files were not in the manifest, hashed them", hashed);
        if (ok) {
            ne[n].data_off = pos; ne[n].size = mlen; ne[n].flags = ZHO_PAK_MOD; nn[n] = ZHO_PAK_MANIFEST; ns[n] = u;
            PUT(mtext, mlen); n++;
        }
        logf_("rewrite: manifest of %u files, %u bytes", n ? n - 1 : 0, (unsigned)mlen);
    }
    for (uint32_t i = 0; ok && i < n; i++) { ne[i].name_off = pos; ne[i].name_len = (uint32_t)strlen(nn[i]); PUT(nn[i], ne[i].name_len); }
    zho_pak_footer ft = s->ft;
    ft.entries = pos; ft.count = n; ft.stub_size = stub;
    memset(ft.version, 0, sizeof ft.version);
    snprintf(ft.version, sizeof ft.version, "%s", u->ft.version);
    if (ok && n) PUT(ne, (uint64_t)n * sizeof *ne);
    if (ok) PUT(&ft, sizeof ft);
    #undef PUT
    if (ok && !FlushFileBuffers(out)) ok = FALSE;
    CloseHandle(out);
    free(ne); free(nn); free(ns); free(noff); free(mtext);
    man_free(&sm); man_free(&um);
    if (ok) {                                   /* read it back */
        pak chk;
        ok = pak_open(&chk, neu) && chk.ft.count == n && !strcmp(chk.ft.version, u->ft.version) && pak_find(&chk, GAME_EXE) >= 0;
        if (ok && merged) { manifest cm = { 0 }; ok = pak_manifest(&chk, &cm) && cm.n == n - 1; man_free(&cm); }
        pak_close(&chk);
    }
    if (!ok) { logf_("rewrite: writing %s failed (error %lu)", neu, GetLastError()); DeleteFileA(neu); }
    else if (!MoveFileExA(g_self, old, 0)) { logf_("rewrite: cannot rename %s (error %lu)", g_self, GetLastError()); DeleteFileA(neu); }
    else if (!MoveFileExA(neu, g_self, 0)) { logf_("rewrite: cannot put the new exe in place (error %lu)", GetLastError()); MoveFileExA(old, g_self, 0); DeleteFileA(neu); }
    else { SetFileAttributesA(old, FILE_ATTRIBUTE_HIDDEN); logf_("rewrite: %s is now version %s", g_self, u->ft.version); }
    InterlockedExchange(&g_rewrite_done, 1);
    return 0;
}

/* generals.exe.<pid>.zho-old left by earlier rewrites, and cut-off .zho-new files */
static void delete_old_exes(void)
{
    char dir[MAX_PATH]; snprintf(dir, sizeof dir, "%s", g_self);
    char *slash = strrchr(dir, '\\'); if (!slash) return; *slash = 0;
    char pat[MAX_PATH + 16]; snprintf(pat, sizeof pat, "%s.*.zho-old", g_self);
    WIN32_FIND_DATAA fd; HANDLE f = FindFirstFileA(pat, &fd);
    if (f != INVALID_HANDLE_VALUE) {
        do {
            char p[MAX_PATH]; snprintf(p, sizeof p, "%s\\%s", dir, fd.cFileName);
            SetFileAttributesA(p, FILE_ATTRIBUTE_NORMAL);
            if (!DeleteFileA(p)) SetFileAttributesA(p, FILE_ATTRIBUTE_HIDDEN);   /* still running: later */
        } while (FindNextFileA(f, &fd));
        FindClose(f);
    }
    char neu[MAX_PATH + 16]; snprintf(neu, sizeof neu, "%s.zho-new", g_self);
    WIN32_FILE_ATTRIBUTE_DATA a;
    if (GetFileAttributesExA(neu, GetFileExInfoStandard, &a)) {
        /* another PC may be writing it right now: only remove one untouched for an hour */
        FILETIME now; GetSystemTimeAsFileTime(&now);
        ULARGE_INTEGER t0 = { { a.ftLastWriteTime.dwLowDateTime, a.ftLastWriteTime.dwHighDateTime } }, t1 = { { now.dwLowDateTime, now.dwHighDateTime } };
        if (t1.QuadPart - t0.QuadPart > 36000000000ULL) DeleteFileA(neu);
    }
}

/* ------------------------------------------------------------------------------------- run folder */

static const char *g_runname = "run";

/* a program still running from `dir`: such a folder must not be cleared and written again */
static DWORD running_from(const char *dir)
{
    char want[MAX_PATH];
    if (!GetLongPathNameA(dir, want, sizeof want)) snprintf(want, sizeof want, "%s", dir);
    size_t n = strlen(want);
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snap == INVALID_HANDLE_VALUE) return 0;
    PROCESSENTRY32 pe; pe.dwSize = sizeof pe;
    DWORD found = 0;
    for (BOOL more = Process32First(snap, &pe); more && !found; more = Process32Next(snap, &pe)) {
        if (pe.th32ProcessID == GetCurrentProcessId()) continue;
        HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pe.th32ProcessID);
        if (!h) continue;
        char img[MAX_PATH]; DWORD len = sizeof img;
        if (QueryFullProcessImageNameA(h, 0, img, &len) && len > n && img[n] == '\\' && !_strnicmp(img, want, n)) found = pe.th32ProcessID;
        CloseHandle(h);
    }
    CloseHandle(snap);
    return found;
}

/* run folders of earlier sessions that were not cleaned up (crash, power loss) */
static void clean_old_runs(const char *temp)
{
    char pat[MAX_PATH]; snprintf(pat, sizeof pat, "%s%s-*", temp, g_runname);
    WIN32_FIND_DATAA fd; HANDLE h = FindFirstFileA(pat, &fd);
    if (h == INVALID_HANDLE_VALUE) return;
    do {
        const char *num = fd.cFileName + strlen(g_runname) + 1;   /* run-<pid> only (not run-test) */
        if (!*num || strspn(num, "0123456789") != strlen(num)) continue;
        DWORD pid = strtoul(num, NULL, 10);
        HANDLE p = pid ? OpenProcess(SYNCHRONIZE, FALSE, pid) : NULL;
        if (p) { BOOL alive = WaitForSingleObject(p, 0) == WAIT_TIMEOUT; CloseHandle(p); if (alive) continue; }
        char d[MAX_PATH]; snprintf(d, sizeof d, "%s%s", temp, fd.cFileName);
        delete_tree(d);
    } while (FindNextFileA(h, &fd));
    FindClose(h);
}

static char g_fill_file[MAX_PATH]; static DWORD g_fill_err;

/* the file `name` comes from the update when it has it, else from this exe */
static BOOL put_file(uint32_t i, const char *dir, BOOL all, uint64_t *done, uint64_t total)
{
    const pak *src = &g_self_pak; int k = (int)i;
    if (g_upd_pak.f) {
        int u = pak_find(&g_upd_pak, g_self_pak.name[i]);
        if (u >= 0) { src = &g_upd_pak; k = u; }
        else if (g_self_pak.ent[i].flags & ZHO_PAK_MOD) return TRUE;   /* the update dropped it */
    }
    char p[MAX_PATH]; snprintf(p, sizeof p, "%s\\%s", dir, src->name[k]);
    if (all && !(src->ent[k].flags & ZHO_PAK_MOD)) {
        /* the persistent cache: EA's files are written once (same size: kept) */
        WIN32_FILE_ATTRIBUTE_DATA a;
        if (GetFileAttributesExA(p, GetFileExInfoStandard, &a) && (((uint64_t)a.nFileSizeHigh << 32) | a.nFileSizeLow) == src->ent[k].size) {
            *done += src->ent[k].size; return TRUE;
        }
    }
    if (total > (64u << 20)) status_window("Preparing " GAME_TITLE " ... %d%%", (int)(*done * 100 / total));
    if (!extract(src, (uint32_t)k, p)) { g_fill_err = GetLastError(); snprintf(g_fill_file, sizeof g_fill_file, "%s", p); return FALSE; }
    *done += src->ent[k].size;
    return TRUE;
}

/* Files Windows itself opens by path, so they must be on disk even when the pak did not flag them EXTRACT:
 * the mouse cursors (LoadCursorFromFile on data\cursors\*.ani). Older generals.exe packs left them in the
 * pak and the game had no mouse cursor. */
static BOOL must_extract(const pak *p, uint32_t i)
{
    return (p->ent[i].flags & ZHO_PAK_EXTRACT) || _strnicmp(p->name[i], "Data\\Cursors\\", 13) == 0;
}

static BOOL fill_run(const char *dir, BOOL all)
{
    if (!all) delete_tree(dir);                 /* leftovers of a session that crashed */
    CreateDirectoryA(dir, NULL);
    uint64_t total = 0, done = 0;
    for (uint32_t i = 0; i < g_self_pak.ft.count; i++) if (all || must_extract(&g_self_pak, i)) total += g_self_pak.ent[i].size;
    for (uint32_t i = 0; i < g_self_pak.ft.count; i++) {
        if (!all && !must_extract(&g_self_pak, i)) {
            /* data stays in the exe; only its folders exist, the game may look into them */
            char p[MAX_PATH]; snprintf(p, sizeof p, "%s\\%s", dir, g_self_pak.name[i]); mkdirs(p);
            continue;
        }
        if (!put_file(i, dir, all, &done, total)) { status_close(); return FALSE; }
    }
    /* files new in the update */
    for (uint32_t k = 0; g_upd_pak.f && k < g_upd_pak.ft.count; k++) {
        if ((g_upd_pak.ent[k].flags & ZHO_PAK_LAUNCHER) || pak_find(&g_self_pak, g_upd_pak.name[k]) >= 0) continue;
        if (!all && !must_extract(&g_upd_pak, k)) continue;
        char p[MAX_PATH]; snprintf(p, sizeof p, "%s\\%s", dir, g_upd_pak.name[k]);
        if (!extract(&g_upd_pak, k, p)) { g_fill_err = GetLastError(); snprintf(g_fill_file, sizeof g_fill_file, "%s", p); status_close(); return FALSE; }
    }
    status_close();
    return TRUE;
}

/* ------------------------------------------------------------------------------------- content paks */

/* Big extras such as the HD textures are not inside generals.exe: Windows does not start an exe of 4 GB or more.
 * Each is a zh-content-<name>.pak (zhopack, no stub), published as an asset of the public repo's release
 * "content" (the user's choice, 2026-12-08: available everywhere) and, where it was delivered, also lying next to
 * generals.exe (W:\..., quicker; it wins). At every start each one is brought into <profile>\content\: only the
 * files whose SHA-256 changed are read from the source (next to the exe, or GitHub with Range requests), the rest
 * is copied from the kept copy. The game reads them from there (ZHO_PAK_EXTRA, ';'-separated). Without a source
 * (offline) the kept copies are used as they are. ZHO_CONTENT_DIR: another source folder (tests).
 * The user only ever handles generals.exe. */
#define CONTENT_PREFIX "zh-content-"
static char g_content[MAX_PATH];   /* <profile>\content */
static char g_extra[4096];         /* ZHO_PAK_EXTRA */

static char *entry_bytes(const pak *p, int k, size_t max, size_t *len)
{
    if (k < 0 || p->ent[k].size == 0 || p->ent[k].size > max) return NULL;
    char *b = malloc((size_t)p->ent[k].size);
    if (b && !pak_read(p, p->ent[k].data_off, b, (DWORD)p->ent[k].size)) { free(b); b = NULL; }
    if (b) *len = (size_t)p->ent[k].size;
    return b;
}

/* n bytes at off of p into out; with alg: checked against hex. done/total: progress window when large */
static BOOL content_copy(const pak *p, uint64_t off, uint64_t n, HANDLE out, BCRYPT_ALG_HANDLE alg, const char *hex,
                         uint64_t *done, uint64_t total, const char *what)
{
    static uint8_t *buf;
    if (!buf && !(buf = malloc(COPYBUF))) return FALSE;
    BCRYPT_HASH_HANDLE h = NULL;
    if (alg && BCryptCreateHash(alg, &h, NULL, 0, NULL, 0, 0)) return FALSE;
    BOOL ok = TRUE;
    while (ok && n) {
        DWORD k = n > COPYBUF ? COPYBUF : (DWORD)n, w = 0;
        ok = pak_read(p, off, buf, k) && WriteFile(out, buf, k, &w, NULL) && w == k && (!h || !BCryptHashData(h, buf, k, 0));
        off += k; n -= k;
        if (done) {
            uint64_t before = *done; *done += k;
            if (total > (64u << 20) && before * 100 / total != *done * 100 / total)
                status_window("Getting %s ... %d%%", what, (int)(*done * 100 / total));
        }
    }
    if (h) {
        char got[65] = "";
        if (ok) ok = sha256_hex(h, got) && !strcmp(got, hex);
        BCryptDestroyHash(h);
    }
    return ok;
}

/* brings src (a content pak next to the exe) to dst (its kept copy); FALSE: dst is left as it was */
static BOOL content_sync(const char *src_path, const char *dst_path, const char *what)
{
    BOOL ok = FALSE, same = FALSE;
    pak src, old; memset(&src, 0, sizeof src); memset(&old, 0, sizeof old);
    char *sm = NULL, *om = NULL; size_t sml = 0, oml = 0;
    manifest rm = { 0 }, bm = { 0 };
    uint32_t *order = NULL;
    HANDLE out = INVALID_HANDLE_VALUE;
    BCRYPT_ALG_HANDLE alg = NULL;
    char tmp[MAX_PATH]; snprintf(tmp, sizeof tmp, "%s.%lu.tmp", dst_path, GetCurrentProcessId());

    if (!pak_open(&src, src_path)) goto done;
    if (!(sm = entry_bytes(&src, pak_find(&src, ZHO_PAK_MANIFEST), 64u << 20, &sml)) || !man_parse(sm, sml, &rm)) {
        logf_("content: %s has no manifest", src_path); goto done;
    }
    if (file_exists(dst_path) && pak_open(&old, dst_path)) {
        om = entry_bytes(&old, pak_find(&old, ZHO_PAK_MANIFEST), 64u << 20, &oml);
        /* the same files (a new release with the same textures differs only in the footer's version) */
        if (om && old.size == src.size && oml == sml && !memcmp(om, sm, sml)) {
            same = TRUE; ok = TRUE; goto done;
        }
        if (om) man_parse(om, oml, &bm);
    }

    /* the layout zhopack writes: data back to back from 0, then names, table, footer */
    if (!(order = malloc((src.ft.count ? src.ft.count : 1) * sizeof *order))) goto done;
    for (uint32_t i = 0; i < src.ft.count; i++) order[i] = i;
    g_inc_ent = src.ent;
    qsort(order, src.ft.count, sizeof *order, inc_by_offset);
    uint64_t at = 0;
    for (uint32_t i = 0; i < src.ft.count; i++) { if (src.ent[order[i]].data_off != at) { logf_("content: %s: odd layout", src_path); goto done; } at += src.ent[order[i]].size; }

    /* what has to come from the source */
    uint64_t total = 0, done_b = 0;
    int mi = pak_find(&src, ZHO_PAK_MANIFEST);
    int *from_old = calloc(src.ft.count ? src.ft.count : 1, sizeof *from_old);
    if (!from_old) goto done;
    uint32_t kept = 0, got = 0;
    for (uint32_t i = 0; i < src.ft.count; i++) {
        from_old[i] = -1;
        if ((int)i == mi || !src.ent[i].size) continue;
        const man_line *rl = man_find(&rm, src.name[i]), *bl = old.f ? man_find(&bm, src.name[i]) : NULL;
        if (!rl || rl->size != src.ent[i].size) { logf_("content: %s is not in the manifest of %s", src.name[i], src_path); free(from_old); goto done; }
        int k = bl ? pak_find(&old, src.name[i]) : -1;
        if (k >= 0 && !strcmp(bl->hex, rl->hex) && old.ent[k].size == src.ent[i].size) { from_old[i] = k; kept++; }
        else { total += src.ent[i].size; got++; }
    }
    logf_("content: %s: %u files kept, %u to copy (%.1f MB)", what, kept, got, total / 1048576.0);

    out = CreateFileA(tmp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (out == INVALID_HANDLE_VALUE || BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, NULL, 0)) { free(from_old); goto done; }
    BOOL fine = TRUE;
    for (uint32_t o = 0; fine && o < src.ft.count; o++) {
        uint32_t i = order[o];
        if (!src.ent[i].size) continue;
        if (from_old[i] >= 0) fine = content_copy(&old, old.ent[from_old[i]].data_off, src.ent[i].size, out, NULL, NULL, NULL, 0, what);
        else if ((int)i == mi) fine = content_copy(&src, src.ent[i].data_off, src.ent[i].size, out, NULL, NULL, NULL, 0, what);
        else {
            fine = content_copy(&src, src.ent[i].data_off, src.ent[i].size, out, alg, man_find(&rm, src.name[i])->hex, &done_b, total, what);
            if (!fine) logf_("content: copying %s failed (or its SHA-256 is wrong)", src.name[i]);
        }
    }
    free(from_old);
    /* names, table and footer as they are */
    ok = fine && content_copy(&src, at, src.size - at, out, NULL, NULL, NULL, 0, what) && FlushFileBuffers(out);

done:
    status_close();
    if (out != INVALID_HANDLE_VALUE) CloseHandle(out);
    if (alg) BCryptCloseAlgorithmProvider(alg, 0);
    free(order); free(sm); free(om); man_free(&rm); man_free(&bm);
    pak_close(&old); pak_close(&src);
    if (same) return TRUE;
    if (ok && !MoveFileExA(tmp, dst_path, MOVEFILE_REPLACE_EXISTING)) { logf_("content: cannot replace %s (error %lu)", dst_path, GetLastError()); ok = FALSE; }
    if (!ok) DeleteFileA(tmp);
    else logf_("content: %s is up to date (%s)", dst_path, src_path);
    return ok;
}

/* "HD textures" for zh-content-hdtex*.pak, else the name between prefix and ".pak" */
static void content_what(const char *leaf, char what[64])
{
    size_t n = strlen(leaf) - strlen(CONTENT_PREFIX) - 4;
    snprintf(what, 64, "%.*s", (int)(n < 64 ? n : 63), leaf + strlen(CONTENT_PREFIX));
    if (!_strnicmp(what, "hdtex", 5)) snprintf(what, 64, "HD textures");
}

/* The content paks on GitHub: the assets zh-content-*.pak of the public repo's release "content" (one release,
 * its assets replaced when they change: mod/release-full.ps1 -Publish). Each is brought into the profile, only the
 * files whose SHA-256 changed (fetch_incremental, base: the kept copy), and checked against GitHub's digest of
 * the whole asset. <kept>.sha256 holds the digest of what is kept, so an unchanged asset costs one API call.
 * A pak of the same name next to the exe wins (no download). Off like the self-update; the HD textures are not
 * downloaded while the pre-launcher's HD switch is off (ZHO_HDTEX=0), the realism models (zh-content-realism.pak)
 * only while Real-units is on (ZHO_REALISM=1; the game mounts that pak only then too). Test server: ZHO_CONTENT_URL (test mode). */
#define CONTENT_API "https://api.github.com/repos/patatties/generals-zero-hour-online/releases/tags/content"

static void content_remote(const char *src_dir)
{
    char p[MAX_PATH]; snprintf(p, sizeof p, "%s\\no-update", g_saves);
    if (env_is("ZHO_NOUPDATE", "1") || file_exists(p)) { logf_("content: downloads off (like the update check)"); return; }
    char api[1024] = CONTENT_API;
    if (env_is("ZHO_TEST", "1")) {
        if (!GetEnvironmentVariableA("ZHO_CONTENT_URL", api, sizeof api) || !api[0]) return;
        g_allow_http = TRUE;
    }
    sink s = { 0 }; s.limit = 4u << 20;
    if (!http_get(api, &s, 4000) || !s.data) { free(s.data); logf_("content: no answer from %s, using what is kept", api); return; }
    const char *json = (const char *)s.data;
    static const char key[] = "\"browser_download_url\":";
    const char *prev = json;
    for (const char *k = strstr(json, key); k; prev = k, k = strstr(k + 1, key)) {
        const char *q = strchr(k + sizeof key - 1, '"'); if (!q) break;
        const char *e = strchr(q + 1, '"'); if (!e || e - q - 1 >= 1024) continue;
        char url[1024]; memcpy(url, q + 1, e - q - 1); url[e - q - 1] = 0;
        const char *leaf = strrchr(url, '/'); leaf = leaf ? leaf + 1 : url;
        size_t pl = strlen(CONTENT_PREFIX), ll = strlen(leaf);
        if (ll <= pl + 4 || ll >= 96 || _strnicmp(leaf, CONTENT_PREFIX, pl) || _stricmp(leaf + ll - 4, ".pak") || strpbrk(leaf, "\\:?%")) continue;
        char sha[65] = "";   /* GitHub: the asset's digest comes before its download url */
        const char *d = NULL;
        for (const char *t = strstr(prev, "\"digest\":"); t && t < k; t = strstr(t + 1, "\"digest\":")) d = t;
        if (d) {
            const char *h = strstr(d, "sha256:");
            if (h && h < k && strspn(h + 7, "0123456789abcdef") >= 64) { memcpy(sha, h + 7, 64); sha[64] = 0; }
        }
        char what[64]; content_what(leaf, what);
        char sp[MAX_PATH], dst[MAX_PATH], side[MAX_PATH], tmp[MAX_PATH];
        snprintf(sp, sizeof sp, "%s\\%s", src_dir, leaf);
        if (src_dir[0] && file_exists(sp)) continue;   /* the one next to the exe is used */
        if (!_strnicmp(leaf + pl, "hdtex", 5) && env_is("ZHO_HDTEX", "0")) { logf_("content: %s: HD textures are off, not downloaded", leaf); continue; }
        if (!_strnicmp(leaf + pl, "realism", 7) && !env_is("ZHO_REALISM", "1")) { logf_("content: %s: Real-units is off, not downloaded", leaf); continue; }
        if (!sha[0]) { logf_("content: %s has no digest on the server, skipped", leaf); continue; }
        snprintf(dst, sizeof dst, "%s\\%s", g_content, leaf);
        snprintf(side, sizeof side, "%s.sha256", dst);
        char kept[65] = "";
        FILE *f = fopen(side, "r");
        if (f) { if (!fgets(kept, sizeof kept, f)) kept[0] = 0; fclose(f); }
        if (!strcmp(kept, sha) && file_exists(dst)) { logf_("content: %s is current", leaf); continue; }

        snprintf(tmp, sizeof tmp, "%s.%lu.tmp", dst, GetCurrentProcessId());
        uint64_t got = 0, whole = 0;
        g_inc_what = what;
        BOOL ok = fetch_incremental(url, NULL, dst, tmp, &got, &whole);
        g_inc_what = NULL;
        char hex[65] = "";
        if (ok) ok = file_sha256(tmp, hex) && !strcmp(hex, sha);
        if (ok) {
            DeleteFileA(side);
            ok = MoveFileExA(tmp, dst, MOVEFILE_REPLACE_EXISTING);
            if (ok && (f = fopen(side, "w")) != NULL) { fputs(sha, f); fclose(f); }
        }
        if (ok) logf_("content: %s downloaded (fetched %.1f of %.1f MB)", leaf, got / 1048576.0, whole / 1048576.0);
        else { DeleteFileA(tmp); logf_("content: %s not downloaded (SHA-256 %s, GitHub says %s), using what is kept", leaf, hex, sha); }
    }
    free(s.data);
}

/* the folder generals.exe was delivered in: where it was started from (also via the local copy) */
static void content_source(char dir[MAX_PATH])
{
    if (GetEnvironmentVariableA("ZHO_CONTENT_DIR", dir, MAX_PATH) && dir[0]) return;
    if (!GetEnvironmentVariableA("ZHO_ORIGIN", dir, MAX_PATH) || !dir[0]) snprintf(dir, MAX_PATH, "%s", g_self);
    char *s = strrchr(dir, '\\'); if (s) *s = 0; else dir[0] = 0;
}

static void content_update(void)
{
    snprintf(g_content, sizeof g_content, "%s\\content", g_saves);
    CreateDirectoryA(g_content, NULL);
    char src_dir[MAX_PATH]; content_source(src_dir);

    /* bring each zh-content-*.pak next to the exe into the profile */
    if (src_dir[0] && _stricmp(src_dir, g_content)) {
        char pat[MAX_PATH]; snprintf(pat, sizeof pat, "%s\\" CONTENT_PREFIX "*.pak", src_dir);
        WIN32_FIND_DATAA fd; HANDLE h = FindFirstFileA(pat, &fd);
        if (h != INVALID_HANDLE_VALUE) {
            do {
                if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
                char sp[MAX_PATH], dp[MAX_PATH], side[MAX_PATH], what[64];
                snprintf(sp, sizeof sp, "%s\\%s", src_dir, fd.cFileName);
                snprintf(dp, sizeof dp, "%s\\%s", g_content, fd.cFileName);
                snprintf(side, sizeof side, "%s.sha256", dp);
                content_what(fd.cFileName, what);
                if (!content_sync(sp, dp, what)) logf_("content: %s not updated, using what is kept", fd.cFileName);
                else DeleteFileA(side);   /* the kept copy is the local one now, not a GitHub download */
            } while (FindNextFileA(h, &fd));
            FindClose(h);
        }
    }

    /* the rest from GitHub */
    content_remote(_stricmp(src_dir, g_content) ? src_dir : "");

    /* every kept content pak goes to the game; leftovers of a copy that was cut off are removed */
    char pat[MAX_PATH]; snprintf(pat, sizeof pat, "%s\\*", g_content);
    WIN32_FIND_DATAA fd; HANDLE h = FindFirstFileA(pat, &fd);
    g_extra[0] = 0;
    if (h == INVALID_HANDLE_VALUE) return;
    do {
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        char p[MAX_PATH]; snprintf(p, sizeof p, "%s\\%s", g_content, fd.cFileName);
        size_t n = strlen(fd.cFileName);
        if (n > 4 && !_stricmp(fd.cFileName + n - 4, ".tmp")) {
            const char *s = fd.cFileName + n - 4; while (s > fd.cFileName && s[-1] != '.') s--;
            DWORD pid = strtoul(s, NULL, 10);
            HANDLE ph = pid ? OpenProcess(SYNCHRONIZE, FALSE, pid) : NULL;
            BOOL alive = ph && WaitForSingleObject(ph, 0) == WAIT_TIMEOUT;
            if (ph) CloseHandle(ph);
            if (!alive) DeleteFileA(p);
        } else if (n > 4 && !_stricmp(fd.cFileName + n - 4, ".pak") && !_strnicmp(fd.cFileName, CONTENT_PREFIX, strlen(CONTENT_PREFIX))) {
            if (strlen(g_extra) + strlen(p) + 2 >= sizeof g_extra) { logf_("content: too many paks, %s left out", p); continue; }
            if (g_extra[0]) strcat(g_extra, ";");
            strcat(g_extra, p);
            logf_("content: using %s", p);
        }
    } while (FindNextFileA(h, &fd));
    FindClose(h);
}

/* ------------------------------------------------------------------------------------------- focus */

/* Windows lets only the process the user just started take the foreground. The game is our child (or our
 * grandchild, through the local copy): without this its fullscreen window starts inactive, the game takes
 * that as alt-tab and minimizes itself (EA logo cut off, only the blue splash left). */
typedef struct { DWORD pid; HWND found; } find_ctx;
static BOOL CALLBACK find_top(HWND h, LPARAM l)
{
    find_ctx *c = (find_ctx *)l; DWORD pid = 0;
    GetWindowThreadProcessId(h, &pid);
    if (pid == c->pid && IsWindowVisible(h) && !GetWindow(h, GW_OWNER)) { c->found = h; return FALSE; }
    return TRUE;
}

static DWORD WINAPI focus_thread(void *arg)
{
    DWORD pid = (DWORD)(UINT_PTR)arg;
    HANDLE ph = OpenProcess(SYNCHRONIZE, FALSE, pid);
    HWND last = NULL; int given = 0;
    for (int i = 0; i < 600 && given < 3; i++) {                /* the first minute: splash, then the game window */
        if (ph && WaitForSingleObject(ph, 100) != WAIT_TIMEOUT) break;
        find_ctx c = { pid, NULL };
        EnumWindows(find_top, (LPARAM)&c);
        if (!c.found || c.found == last) continue;
        last = c.found;
        DWORD fg = 0; GetWindowThreadProcessId(GetForegroundWindow(), &fg);
        if (fg == pid) { logf_("focus: the game has the foreground"); given++; continue; }
        BOOL ok = SetForegroundWindow(c.found);
        if (!ok) {                              /* refused: join the input of the window in front, then again */
            DWORD ft = GetWindowThreadProcessId(GetForegroundWindow(), NULL), me = GetCurrentThreadId();
            BOOL att = ft && ft != me && AttachThreadInput(me, ft, TRUE);
            BringWindowToTop(c.found);
            ok = SetForegroundWindow(c.found);
            if (att) AttachThreadInput(me, ft, FALSE);
        }
        if (IsIconic(c.found)) ShowWindow(c.found, SW_RESTORE);
        logf_("focus: gave the game window the foreground: %s", ok ? "yes" : "no (Windows refused)");
        given++;
    }
    if (ph) CloseHandle(ph);
    return 0;
}

static void hand_focus(DWORD pid, BOOL watch)
{
    if (g_background) return;
    if (!AllowSetForegroundWindow(pid)) logf_("focus: AllowSetForegroundWindow refused (error %lu)", GetLastError());
    if (watch) { HANDLE t = CreateThread(NULL, 0, focus_thread, (void *)(UINT_PTR)pid, 0, NULL); if (t) CloseHandle(t); }
}

/* ------------------------------------------------------------------------------------- local copy */

/* The game reads all its data out of the exe. From a network share (W:\ on a NAS) that is several times
 * slower and on a slow link the game seems to hang. So an exe on a network or removable drive copies itself
 * once to <profile>\generals.exe and starts that copy; that copy updates itself like any other.
 * ZHO_LOCALCOPY=0 turns this off, =1 forces it (tests). */
static BOOL on_slow_drive(const char *path)
{
    if (path[0] == '\\' && path[1] == '\\') return TRUE;    /* UNC */
    char root[4] = { path[0], ':', '\\', 0 };
    UINT t = GetDriveTypeA(root);
    return t == DRIVE_REMOTE || t == DRIVE_REMOVABLE || t == DRIVE_CDROM;
}

static uint64_t g_cp_total;
static DWORD CALLBACK copy_progress(LARGE_INTEGER total, LARGE_INTEGER done, LARGE_INTEGER s1, LARGE_INTEGER s2,
                                    DWORD sn, DWORD reason, HANDLE a, HANDLE b, LPVOID ctx)
{
    (void)s1; (void)s2; (void)sn; (void)reason; (void)a; (void)b; (void)ctx;
    static int last = -1;
    int pct = total.QuadPart ? (int)(done.QuadPart * 100 / total.QuadPart) : 0;
    if (pct != last) { last = pct; status_window("Copying " GAME_TITLE " to this PC ... %d%%", pct); }
    return PROGRESS_CONTINUE;
}

/* returns the exit code of the local copy, or -1 to go on with this exe */
static int run_local_copy(const char *cmd)
{
    char force[8] = "";
    GetEnvironmentVariableA("ZHO_LOCALCOPY", force, sizeof force);
    if (!strcmp(force, "0")) return -1;
    if (strcmp(force, "1") && !on_slow_drive(g_self)) return -1;
    char local[MAX_PATH]; snprintf(local, sizeof local, "%s\\generals.exe", g_saves);
    if (!_stricmp(local, g_self)) return -1;

    WIN32_FILE_ATTRIBUTE_DATA me, lc;
    if (!GetFileAttributesExA(g_self, GetFileExInfoStandard, &me)) return -1;
    BOOL reuse = FALSE;
    pak lp;
    if (GetFileAttributesExA(local, GetFileExInfoStandard, &lc) && pak_open(&lp, local)) {
        const char *lv = lp.ft.version[0] ? lp.ft.version : "0.0.0";
        int c = version_cmp(lv, g_own_ver);
        /* newer (it updated itself), or the same file as this one (same version, size and time) */
        reuse = c > 0 || (c == 0 && me.nFileSizeHigh == lc.nFileSizeHigh && me.nFileSizeLow == lc.nFileSizeLow
                          && CompareFileTime(&me.ftLastWriteTime, &lc.ftLastWriteTime) == 0);
        logf_("local copy: %s has %s, %s", local, lv, reuse ? "using it" : "replacing it");
        pak_close(&lp);
    }
    if (!reuse) {
        char tmp[MAX_PATH + 16]; snprintf(tmp, sizeof tmp, "%s.copying", local);
        DWORD t0 = GetTickCount();
        BOOL ok = CopyFileExA(g_self, tmp, copy_progress, NULL, NULL, 0);
        status_close();
        if (!ok) { logf_("local copy: copying failed (error %lu), running from %s", GetLastError(), g_self); DeleteFileA(tmp); return -1; }
        HANDLE h = CreateFileA(tmp, FILE_WRITE_ATTRIBUTES, 0, NULL, OPEN_EXISTING, 0, NULL);
        if (h != INVALID_HANDLE_VALUE) { SetFileTime(h, NULL, NULL, &me.ftLastWriteTime); CloseHandle(h); }
        if (!MoveFileExA(tmp, local, MOVEFILE_REPLACE_EXISTING)) {
            /* the old copy is running (a second game): put it aside */
            char old[MAX_PATH + 32]; snprintf(old, sizeof old, "%s.%lu.zho-old", local, GetCurrentProcessId());
            if (!MoveFileExA(local, old, 0) || !MoveFileExA(tmp, local, 0)) {
                logf_("local copy: cannot put it in place (error %lu), running from %s", GetLastError(), g_self);
                DeleteFileA(tmp); return -1;
            }
            SetFileAttributesA(old, FILE_ATTRIBUTE_HIDDEN);
        }
        logf_("local copy: copied to %s in %lu s", local, (GetTickCount() - t0) / 1000);
    }

    char line[MAX_PATH * 3]; snprintf(line, sizeof line, "\"%s\" %s", local, cmd ? cmd : "");
    SetEnvironmentVariableA("ZHO_LOCALCOPY", "0");
    SetEnvironmentVariableA("ZHO_ORIGIN", g_self);
    STARTUPINFOA si; GetStartupInfoA(&si);
    si.cb = sizeof si; si.lpReserved = NULL; si.lpDesktop = NULL; si.lpTitle = NULL; si.cbReserved2 = 0; si.lpReserved2 = NULL;
    si.dwFlags &= STARTF_USESHOWWINDOW;
    PROCESS_INFORMATION pi;
    logf_("local copy: starting it");
    if (g_log) { fclose(g_log); g_log = NULL; }   /* it writes launcher.log itself */
    if (!CreateProcessA(local, line, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
        DWORD err = GetLastError();
        char lp2[MAX_PATH]; snprintf(lp2, sizeof lp2, "%s\\launcher.log", g_saves); g_log = fopen(lp2, "a");
        SetEnvironmentVariableA("ZHO_ORIGIN", NULL);
        logf_("local copy: cannot start it (error %lu), running from %s", err, g_self);
        return -1;
    }
    hand_focus(pi.dwProcessId, FALSE);           /* it passes it on to the game */
    CloseHandle(pi.hThread);
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 0; GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hProcess);
    return (int)code;
}

#include "prelaunch.c"         /* the settings window before the game, log copying */

/* ------------------------------------------------------------------------------------- update only */

/* --update-only (TwoFly's UPDATE button): the normal self-update (same checks, same files, same place as a
 * normal start: the kept update in <profile>\update, the content paks, the exe rewritten in place), then exit
 * without the settings window or the game. No dialog ever waits for a click; started hidden, it shows nothing.
 * Exit code: 0 up to date or updated, 1 update failed (offline, bad download), 2 updates are off. */
static int update_only(BOOL all)
{
    logf_("update-only: checking (this exe has %s)", g_own_ver);
    self_update(FALSE);                          /* check, download, pick the newest kept version */
    int code;
    if (!strncmp(g_upd_status, "Off", 3)) {
        code = 2;
        logf_("update-only: updates are off: %s", g_upd_status + 3);
    } else if (g_fetch_result == -1 || g_fetch_result == -2) {
        code = 1;
        logf_("update-only: update failed (%s)", g_fetch_result == -2 ? "no answer from GitHub" : "download failed, see above");
    } else {
        code = 0;
        if (!all) content_update();              /* the HD textures etc., as at a normal start */
        if (g_upd_pak.f) {
            logf_("update-only: updated to %s", g_upd_pak.ft.version);
            if (!env_is("ZHO_UPDATE_INPLACE", "0")) {
                status_window("Installing " GAME_TITLE " %s ...", g_upd_pak.ft.version);
                rewrite_thread(NULL);            /* nothing runs from the exe now: write it at once */
                status_close();
            }
        } else logf_("update-only: up to date (%s)", g_own_ver);
    }
    logf_("update-only: exit code %d", code);
    return code;
}

/* the command line for the log: the value after -password is never written down */
static void log_cmdline(const char *what, const char *line)
{
    char safe[MAX_PATH * 3 + 64]; snprintf(safe, sizeof safe, "%s", line ? line : "");
    for (char *p = safe; (p = strstr(p, "-password")) != NULL; p += 9) {
        if (p != safe && p[-1] != ' ' && p[-1] != '"') continue;
        if (p[9] != ' ') continue;
        char *v = p + 10; while (*v == ' ') v++;
        char *e = v;
        if (*e == '"') { e++; while (*e && *e != '"') e++; if (*e) e++; } else while (*e && *e != ' ') e++;
        if (e > v) { memmove(v + 3, e, strlen(e) + 1); memcpy(v, "***", 3); }
    }
    logf_("%s %s", what, safe);
}

/* ------------------------------------------------------------------------------------------- main */

int WINAPI WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    (void)inst; (void)prev; (void)show;
    GetModuleFileNameA(NULL, g_self, sizeof g_self);
    for (const char *a = cmd; a && (a = strstr(a, "-background")) != NULL; a += 11)   /* the game gets it too */
        if ((a == cmd || a[-1] == ' ') && (a[11] == 0 || a[11] == ' ')) { g_background = TRUE; break; }
    for (const char *a = cmd; a && (a = strstr(a, "--update-only")) != NULL; a += 13)
        if ((a == cmd || a[-1] == ' ') && (a[13] == 0 || a[13] == ' ')) { g_update_only = TRUE; break; }
    if (g_update_only) {                        /* started hidden (TwoFly may): no progress window either */
        STARTUPINFOA st; GetStartupInfoA(&st);
        if ((st.dwFlags & STARTF_USESHOWWINDOW) && st.wShowWindow == SW_HIDE) g_background = TRUE;
    }

    char docs[MAX_PATH];
    if (SHGetFolderPathA(NULL, CSIDL_PERSONAL | CSIDL_FLAG_CREATE, NULL, 0, docs) != S_OK) die("Cannot find the Documents folder.");
    snprintf(g_saves, sizeof g_saves, "%s\\My Games\\" PROFILE_LEAF, docs);
    char given[MAX_PATH] = "";                  /* ZHO_SAVES: another profile folder (test runs) */
    if (GetEnvironmentVariableA("ZHO_SAVES", given, sizeof given) && given[0]) snprintf(g_saves, sizeof g_saves, "%s", given);
    size_t sl = strlen(g_saves); if (sl && g_saves[sl - 1] == '\\') g_saves[sl - 1] = 0;
    char probe[MAX_PATH]; snprintf(probe, sizeof probe, "%s\\update\\x", g_saves); mkdirs(probe);
    snprintf(g_upd_root, sizeof g_upd_root, "%s\\update", g_saves);
    char logp[MAX_PATH]; snprintf(logp, sizeof logp, "%s\\launcher.log", g_saves);
    char origin[MAX_PATH] = "";                 /* started by the copy on a network drive: it wrote the first lines */
    GetEnvironmentVariableA("ZHO_ORIGIN", origin, sizeof origin);
    g_log = fopen(logp, (origin[0] || g_background || g_update_only) ? "a" : "w");

    if (!pak_open(&g_self_pak, g_self)) die("%s is damaged: the game inside it cannot be read.", g_self);
    snprintf(g_own_ver, sizeof g_own_ver, "%s", g_self_pak.ft.version[0] ? g_self_pak.ft.version : LAUNCHER_VERSION);
    logf_("%s %s (launcher %s), %u files", g_self, g_own_ver, LAUNCHER_VERSION, g_self_pak.ft.count);
    if (pak_find(&g_self_pak, GAME_EXE) < 0) die("%s is damaged: %s is missing.", g_self, GAME_EXE);

    if (origin[0]) logf_("started from %s", origin);
    int lc = run_local_copy(cmd);
    if (lc >= 0) { pak_close(&g_self_pak); ExitProcess((UINT)lc); }

    delete_old_exes();
    if (g_update_only) {                        /* the local copy (network drive) did the same above */
        int code = update_only((g_self_pak.ft.flags & ZHO_PAK_EXTRACT_ALL) != 0);
        pak_close(&g_upd_pak); pak_close(&g_self_pak);
        if (g_log) fclose(g_log);
        return code;
    }
    BOOL window = prelaunch_will_show(cmd);   /* the window shows: the update check runs while it is open */
    self_update(window);
    if (!prelaunch_show(cmd)) { pak_close(&g_upd_pak); pak_close(&g_self_pak); if (g_log) fclose(g_log); return 0; }
    if (window) update_finish();                /* wait for the check (and download) and pick the update */
    cmd = (LPSTR)prelaunch_cmdline(cmd);

    BOOL test = env_is("ZHO_TEST", "1");
    BOOL all = (g_self_pak.ft.flags & ZHO_PAK_EXTRACT_ALL) != 0;
    if (!all) content_update();                 /* the HD textures etc. next to the exe -> <profile>\content */
    HANDLE held = INVALID_HANDLE_VALUE;
    if (all) {
        /* the game cannot read the pak: the whole game as files, kept (only changed files are written again) */
        snprintf(g_run, sizeof g_run, "%s\\%s", g_saves, test ? "game-test" : "game");
        mkdirs(g_run);
        char lock[MAX_PATH]; snprintf(lock, sizeof lock, "%s.lock", g_run);
        held = CreateFileA(lock, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_FLAG_DELETE_ON_CLOSE, NULL);
        if (held == INVALID_HANDLE_VALUE || running_from(g_run)) die(GAME_TITLE " is running already.");
        if (!fill_run(g_run, TRUE)) die("Cannot write %s (error %lu).", g_fill_file, g_fill_err);
    } else {
        char temp[MAX_PATH]; snprintf(temp, sizeof temp, "%s\\", g_saves);
        if (test) g_runname = "run-test";   /* Windows keeps per-exe-path volume: tests stay apart */
        clean_old_runs(temp);
        /* always the same folder, so Windows Firewall remembers its permission for the game (it goes by path);
         * a second game at the same time, or one still running from it, gets its own */
        char lock[MAX_PATH]; snprintf(lock, sizeof lock, "%s%s.lock", temp, g_runname);
        held = CreateFileA(lock, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_FLAG_DELETE_ON_CLOSE, NULL);
        char fixed[MAX_PATH]; snprintf(fixed, sizeof fixed, "%s%s", temp, g_runname);
        BOOL ok = FALSE;
        if (held != INVALID_HANDLE_VALUE && !running_from(fixed)) { snprintf(g_run, sizeof g_run, "%s", fixed); ok = fill_run(g_run, FALSE); }
        if (!ok) {
            snprintf(g_run, sizeof g_run, "%s%s-%lu", temp, g_runname, GetCurrentProcessId());
            if (!fill_run(g_run, FALSE)) { delete_tree(g_run); die("Cannot write %s (error %lu).", g_fill_file, g_fill_err); }
        }
    }

    char ud[MAX_PATH]; snprintf(ud, sizeof ud, "%s\\", g_saves);
    SetEnvironmentVariableA("ZHO_PAK", all ? NULL : g_self);
    SetEnvironmentVariableA("ZHO_PAK_OVERLAY", (!all && g_upd_pak.f) ? g_upd_pak.path : NULL);
    SetEnvironmentVariableA("ZHO_PAK_EXTRA", (!all && g_extra[0]) ? g_extra : NULL);
    SetEnvironmentVariableA("ZHO_USERDATA", ud);
    SetEnvironmentVariableA("ZHO_VERSION", g_upd_pak.f ? g_upd_pak.ft.version : g_own_ver);
    SetEnvironmentVariableA("ZHO_UPDATE_STATUS", g_upd_status);

    /* the rewrite needs the exe as it is now: it runs during the game, after the files are written */
    HANDLE rw = NULL;
    if (g_upd_pak.f && !env_is("ZHO_UPDATE_INPLACE", "0")) rw = CreateThread(NULL, 0, rewrite_thread, NULL, 0, NULL);

    while (cmd && *cmd == ' ') cmd++;
    char exe[MAX_PATH], line[MAX_PATH * 3];
    snprintf(exe, sizeof exe, "%s\\" GAME_EXE, g_run);
    snprintf(line, sizeof line, "\"%s\" %s", exe, cmd ? cmd : "");

    /* the game is in a job: ending this launcher (it is "generals.exe" in Task Manager) ends the game too */
    HANDLE job = CreateJobObjectA(NULL, NULL);
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION lim; memset(&lim, 0, sizeof lim);
    lim.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    BOOL use_job = job && SetInformationJobObject(job, JobObjectExtendedLimitInformation, &lim, sizeof lim);

    STARTUPINFOA si; GetStartupInfoA(&si);       /* keeps the show state the launcher was started with */
    si.cb = sizeof si; si.lpReserved = NULL; si.lpDesktop = NULL; si.lpTitle = NULL; si.cbReserved2 = 0; si.lpReserved2 = NULL;
    si.dwFlags &= STARTF_USESHOWWINDOW;
    PROCESS_INFORMATION pi;
    log_cmdline("starting", line);
    if (!CreateProcessA(exe, line, NULL, NULL, FALSE, CREATE_SUSPENDED, NULL, g_run, &si, &pi)) {
        DWORD err = GetLastError();
        if (!all) delete_tree(g_run);
        die("Could not start the game (error %lu).", err);
    }
    if (use_job) AssignProcessToJobObject(job, pi.hProcess);
    hand_focus(pi.dwProcessId, TRUE);
    ResumeThread(pi.hThread);
    CloseHandle(pi.hThread);
    prelaunch_watch(pi.dwProcessId);
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 0; GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hProcess);
    logf_("game exited (code %lu)", code);
    prelaunch_done();

    if (rw) {
        if (!g_rewrite_done) logf_("rewrite: still writing, waiting for it");
        WaitForSingleObject(rw, INFINITE);
        CloseHandle(rw);
    }
    pak_close(&g_upd_pak);
    pak_close(&g_self_pak);
    if (!all) {
        for (int k = 0; k < 20; k++) {             /* files may stay locked for a moment after exit */
            delete_tree(g_run);
            if (!file_exists(g_run)) break;
            Sleep(250);
        }
    }
    if (held != INVALID_HANDLE_VALUE) CloseHandle(held);
    if (g_log) fclose(g_log);
    return (int)code;
}
