/* prelaunch.c - the settings window of generals.exe (included by launcher.c, one compile unit).
 *
 * Before the game starts the launcher shows a small window in the style of the game's menus, like GTA2 Manager
 * does for GTA2: features on/off, how much the game logs, and a folder the logs are copied to while the game
 * runs (a network share, so a game PC's logs can be read on another PC). Settings live in
 * <profile>\Launcher.ini; game options the engine reads itself go to <profile>\Options.ini and Steam.ini.
 *
 * The window is skipped (the saved settings still apply) when "show at start" is off (hold Shift to get it
 * anyway), for -nolauncher, and for -steamJoin / +connect (a Steam invite must start straight away). Test
 * runs (-background, ZHO_TEST=1) skip all of it: they get no window, no extra arguments, no copying.
 * Except ZHO_PRELAUNCH_SHOT=<file.bmp> (set it before mod\test\zh.ps1 start): the window is drawn off-screen without
 * taking the focus, saved to that file, and answered with ZHO_PRELAUNCH_SHOT_ACTION (play or quit).
 *
 * Features that need a newer game (60 fps, UI scaling, Steam) are found by looking for the option's name in the
 * game exe inside the pak (its INI key or environment name is a string in the exe); missing ones are greyed out.
 *
 * What it gives the game:
 *   arguments  -win (windowed), -nologo (no intro movies; the EA logo is where some PCs hang), -noshellmap
 *   env        ZHO_LOG_LEVEL 0/1/2 (engine: Lib/ZhoLog.h, <profile>\Logs\game.log), ZHO_NO_MAP_DOWNLOAD=1
 *   ini        Options.ini DecoupledRenderFps / AnchoredUIScaling, Steam.ini Enabled
 * While the game runs a thread copies the logs every 2 s to <LogCopy>\<computer name>\ and notes in
 * launcher.log when the game window is minimized, loses the foreground or stops answering.
 */

#include <shellapi.h>
#include <objbase.h>

/* ---------------------------------------------------------------------------------------- strings */

typedef struct {
    const char *display, *online, *logging, *windowed, *skipintro, *noshell, *fps, *uiscale, *steam, *maps,
               *level, *off, *normal, *detail, *copyto, *copyhint, *openlogs, *showstart, *play, *quit,
               *notyet, *unreach, *browse, *version, *ready_bad;
} pl_text;

static const pl_text PL_EN = {
    "DISPLAY", "ONLINE", "LOGGING",
    "Play in a window", "Skip the intro movies (EA logo)", "No battle behind the main menu (shell map)",
    "Smooth rendering (60 fps and more)", "Scale the interface on wide screens",
    "Steam online play and lobby browser", "Download missing maps",
    "Log level", "Off", "Normal", "Detailed",
    "Also copy the logs to (a network share, for example):",
    "Each PC gets its own subfolder. The logs themselves are in Documents\\My Games\\...\\Logs.",
    "Open logs", "Show this window at every start (hold Shift to get it anyway)", "PLAY", "QUIT",
    "  (needs a newer version)", "The log folder %s cannot be written to.\n\nStart the game anyway?",
    "Choose the folder the logs are copied to", "version %s", ""
};

static const pl_text PL_NL = {
    "BEELD", "ONLINE", "LOGBOEK",
    "In een venster spelen", "Intro-video's overslaan (EA-logo)", "Geen gevecht achter het hoofdmenu (shellmap)",
    "Vloeiend beeld (60 fps en meer)", "Interface schalen op brede schermen",
    "Online spelen via Steam en lobbylijst", "Ontbrekende maps downloaden",
    "Logniveau", "Uit", "Normaal", "Uitgebreid",
    "Logs ook kopi\xEBren naar (bijvoorbeeld een netwerkschijf):",
    "Elke pc krijgt een eigen submap. De logs zelf staan in Documenten\\My Games\\...\\Logs.",
    "Logs openen", "Dit venster bij elke start tonen (Shift ingedrukt toont het toch)", "SPELEN", "AFSLUITEN",
    "  (vraagt een nieuwere versie)", "In de logmap %s kan niet geschreven worden.\n\nHet spel toch starten?",
    "Kies de map waar de logs naartoe gekopieerd worden", "versie %s", ""
};

static const pl_text *T = &PL_EN;

/* ---------------------------------------------------------------------------------------- settings */

enum { PL_WINDOWED, PL_SKIPINTRO, PL_NOSHELL, PL_FPS, PL_UISCALE, PL_STEAM, PL_MAPS, PL_SHOWSTART, PL_NTOGGLE };

typedef struct {
    int on[PL_NTOGGLE];
    int level;                   /* 0 off, 1 normal, 2 detailed */
    char copyto[MAX_PATH];
} pl_settings;

static pl_settings g_pl, g_pl_start;
static BOOL g_pl_has[PL_NTOGGLE];   /* the game supports it */
static BOOL g_pl_active;            /* not a test run: settings apply */
static char g_pl_ini[MAX_PATH], g_pl_opt[MAX_PATH], g_pl_steam[MAX_PATH], g_pl_logs[MAX_PATH];

/* "Key = Value" files as the game writes them (Options.ini). FALSE: no such key */
static BOOL ini_get(const char *path, const char *key, char *val, size_t size)
{
    FILE *f = fopen(path, "rb");
    if (!f) return FALSE;
    char line[1024]; BOOL found = FALSE; size_t kl = strlen(key);
    while (!found && fgets(line, sizeof line, f)) {
        char *s = line; while (*s == ' ' || *s == '\t') s++;
        if (_strnicmp(s, key, kl)) continue;
        char *e = s + kl; while (*e == ' ' || *e == '\t') e++;
        if (*e != '=') continue;
        e++; while (*e == ' ' || *e == '\t') e++;
        size_t n = strcspn(e, "\r\n");
        while (n && (e[n - 1] == ' ' || e[n - 1] == '\t')) n--;
        if (n >= size) n = size - 1;
        memcpy(val, e, n); val[n] = 0; found = TRUE;
    }
    fclose(f);
    return found;
}

/* sets key in place (or adds it), keeping every other line as it is */
static BOOL ini_set(const char *path, const char *key, const char *val)
{
    char *data = NULL; long len = 0;
    FILE *f = fopen(path, "rb");
    if (f) {
        fseek(f, 0, SEEK_END); len = ftell(f); fseek(f, 0, SEEK_SET);
        data = malloc(len + 1);
        if (!data || fread(data, 1, len, f) != (size_t)len) { fclose(f); free(data); return FALSE; }
        data[len] = 0; fclose(f);
    }
    char tmp[MAX_PATH + 8]; snprintf(tmp, sizeof tmp, "%s.new", path);
    mkdirs(path);
    FILE *o = fopen(tmp, "wb");
    if (!o) { free(data); return FALSE; }
    BOOL done = FALSE; size_t kl = strlen(key);
    const char *nl = (data && strstr(data, "\r\n")) || !data ? "\r\n" : "\n";
    for (char *p = data; p && *p; ) {
        char *end = strchr(p, '\n'); size_t n = end ? (size_t)(end - p + 1) : strlen(p);
        char *s = p; while (*s == ' ' || *s == '\t') s++;
        char *e = s + kl; while (!_strnicmp(s, key, kl) && (*e == ' ' || *e == '\t')) e++;
        if (!done && !_strnicmp(s, key, kl) && *e == '=') { fprintf(o, "%s = %s%s", key, val, nl); done = TRUE; }
        else fwrite(p, 1, n, o);
        p += n;
    }
    if (len && data[len - 1] != '\n' && !done) fputs(nl, o);
    if (!done) fprintf(o, "%s = %s%s", key, val, nl);
    free(data);
    BOOL ok = fflush(o) == 0; fclose(o);
    if (ok) ok = MoveFileExA(tmp, path, MOVEFILE_REPLACE_EXISTING);
    if (!ok) DeleteFileA(tmp);
    return ok;
}

static BOOL ini_bool(const char *path, const char *key, BOOL def)
{
    char v[32];
    if (!ini_get(path, key, v, sizeof v)) return def;
    return !_stricmp(v, "yes") || !_stricmp(v, "true") || !strcmp(v, "1");
}

static const char *PL_KEYS[PL_NTOGGLE] = { "Windowed", "SkipIntro", "NoShellMap", NULL, NULL, NULL, "MapDownload", "ShowAtStart" };

static void pl_load(void)
{
    static const int def[PL_NTOGGLE] = { 0, 0, 0, 1, 1, 1, 1, 1 };
    for (int i = 0; i < PL_NTOGGLE; i++) g_pl.on[i] = PL_KEYS[i] ? ini_bool(g_pl_ini, PL_KEYS[i], def[i]) : def[i];
    g_pl.on[PL_FPS] = ini_bool(g_pl_opt, "DecoupledRenderFps", TRUE);
    g_pl.on[PL_UISCALE] = ini_bool(g_pl_opt, "AnchoredUIScaling", TRUE);
    g_pl.on[PL_STEAM] = ini_bool(g_pl_steam, "Enabled", TRUE);
    char v[16];
    g_pl.level = ini_get(g_pl_ini, "LogLevel", v, sizeof v) ? atoi(v) : 1;
    if (g_pl.level < 0 || g_pl.level > 2) g_pl.level = 1;
    if (!ini_get(g_pl_ini, "LogCopyTo", g_pl.copyto, sizeof g_pl.copyto)) g_pl.copyto[0] = 0;
    g_pl_start = g_pl;
}

static void pl_save(void)
{
    for (int i = 0; i < PL_NTOGGLE; i++) if (PL_KEYS[i]) ini_set(g_pl_ini, PL_KEYS[i], g_pl.on[i] ? "1" : "0");
    char v[8]; snprintf(v, sizeof v, "%d", g_pl.level);
    ini_set(g_pl_ini, "LogLevel", v);
    ini_set(g_pl_ini, "LogCopyTo", g_pl.copyto);
    /* the game's own files only when changed here, so the game's defaults stay in charge otherwise */
    if (g_pl.on[PL_FPS] != g_pl_start.on[PL_FPS]) ini_set(g_pl_opt, "DecoupledRenderFps", g_pl.on[PL_FPS] ? "yes" : "no");
    if (g_pl.on[PL_UISCALE] != g_pl_start.on[PL_UISCALE]) ini_set(g_pl_opt, "AnchoredUIScaling", g_pl.on[PL_UISCALE] ? "yes" : "no");
    if (g_pl.on[PL_STEAM] != g_pl_start.on[PL_STEAM]) ini_set(g_pl_steam, "Enabled", g_pl.on[PL_STEAM] ? "yes" : "no");
    logf_("settings: windowed %d, skip intro %d, no shell map %d, 60fps %d, ui scaling %d, steam %d, map download %d, log level %d, copy logs to \"%s\"",
          g_pl.on[PL_WINDOWED], g_pl.on[PL_SKIPINTRO], g_pl.on[PL_NOSHELL], g_pl.on[PL_FPS], g_pl.on[PL_UISCALE],
          g_pl.on[PL_STEAM], g_pl.on[PL_MAPS], g_pl.level, g_pl.copyto);
}

/* which options the game exe knows: their names are strings inside it */
static void pl_detect(void)
{
    static const char *needle[PL_NTOGGLE] = { "-win", "-nologo", "-noshellmap", "DecoupledRenderFps", "AnchoredUIScaling",
                                              "Steam.ini", "ZHO_NO_MAP_DOWNLOAD", "" };
    const pak *src = &g_self_pak; int k = pak_find(&g_self_pak, GAME_EXE);
    if (g_upd_pak.f) { int u = pak_find(&g_upd_pak, GAME_EXE); if (u >= 0) { src = &g_upd_pak; k = u; } }
    for (int i = 0; i < PL_NTOGGLE; i++) g_pl_has[i] = needle[i][0] == 0;
    if (k < 0) return;
    enum { CH = 1 << 20, OV = 64 };
    uint8_t *buf = malloc(CH + OV);
    if (!buf) return;
    uint64_t off = src->ent[k].data_off, left = src->ent[k].size; size_t keep = 0;
    while (left) {
        DWORD n = left > CH ? CH : (DWORD)left;
        if (!pak_read(src, off, buf + keep, n)) break;
        size_t have = keep + n;
        for (int i = 0; i < PL_NTOGGLE; i++) {
            size_t nl = strlen(needle[i]);
            if (g_pl_has[i] || !nl) continue;
            for (size_t p = 0; p + nl <= have; p++)
                if (buf[p] == (uint8_t)needle[i][0] && !memcmp(buf + p, needle[i], nl)) { g_pl_has[i] = TRUE; break; }
        }
        keep = have < OV ? have : OV;
        memmove(buf, buf + have - keep, keep);
        off += n; left -= n;
    }
    free(buf);
    logf_("settings: game knows 60fps %d, ui scaling %d, steam %d, map download %d", g_pl_has[PL_FPS], g_pl_has[PL_UISCALE],
          g_pl_has[PL_STEAM], g_pl_has[PL_MAPS]);
}

/* ------------------------------------------------------------------------------------------- window */

#define PL_BG      RGB(10, 13, 18)
#define PL_PANEL   RGB(20, 26, 35)
#define PL_BORDER  RGB(64, 82, 104)
#define PL_GOLD    RGB(232, 178, 52)
#define PL_GOLD_DK RGB(150, 110, 30)
#define PL_TEXT    RGB(222, 222, 212)
#define PL_DIM     RGB(118, 122, 128)

enum { ID_TOGGLE = 100, ID_LEVEL = 120, ID_COPYTO = 130, ID_BROWSE, ID_OPENLOGS };

static HWND g_pl_wnd, g_pl_edit;
static HFONT g_f_title, g_f_sub, g_f_body, g_f_label, g_f_button;
static HBRUSH g_b_bg, g_b_panel;
static int g_dpi = 96;
static int g_pl_result;   /* 1 play, 0 quit */
static char g_pl_shot[MAX_PATH];   /* test: picture of the window */
static int g_sec_y[3];    /* where the section labels go */
static int g_hint_y, g_level_y;

static int S(int v) { return MulDiv(v, g_dpi, 96); }

/* the version the game will be: the kept update's when one is used */
static const char *pl_version(void) { return g_upd_pak.f ? g_upd_pak.ft.version : g_own_ver; }

static void fill(HDC dc, int x, int y, int w, int h, COLORREF c)
{
    RECT r = { x, y, x + w, y + h }; HBRUSH b = CreateSolidBrush(c); FillRect(dc, &r, b); DeleteObject(b);
}

static void frame(HDC dc, const RECT *r, COLORREF c)
{
    HBRUSH b = CreateSolidBrush(c); FrameRect(dc, r, b); DeleteObject(b);
}

static void text(HDC dc, HFONT f, COLORREF c, int x, int y, const char *s, UINT fmt, int w)
{
    SelectObject(dc, f); SetTextColor(dc, c); SetBkMode(dc, TRANSPARENT);
    RECT r = { x, y, x + w, y + S(40) };
    DrawTextA(dc, s, -1, &r, fmt | DT_NOPREFIX | DT_SINGLELINE);
}

static void pl_paint(HWND h)
{
    PAINTSTRUCT ps; HDC dc = BeginPaint(h, &ps);
    RECT cr; GetClientRect(h, &cr);
    FillRect(dc, &cr, g_b_bg);
    /* header: a dark band with a gold rule, like the game's menu frames */
    int hh = S(76);
    for (int i = 0; i < hh; i++) fill(dc, 0, i, cr.right, 1, RGB(18 + i / 6, 24 + i / 5, 34 + i / 4));
    fill(dc, 0, hh, cr.right, S(2), PL_GOLD);
    fill(dc, 0, hh + S(2), cr.right, S(1), PL_GOLD_DK);
    text(dc, g_f_title, PL_GOLD, S(22), S(12), "ZERO HOUR ONLINE", DT_LEFT, cr.right);
    text(dc, g_f_sub, PL_TEXT, S(24), S(46), "Command & Conquer Generals Zero Hour", DT_LEFT, cr.right);
    char v[64]; snprintf(v, sizeof v, T->version, pl_version());
    text(dc, g_f_label, PL_DIM, 0, S(50), v, DT_RIGHT, cr.right - S(20));
    /* sections */
    const char *sec[3] = { T->display, T->online, T->logging };
    for (int i = 0; i < 3; i++) {
        text(dc, g_f_label, PL_GOLD, S(22), g_sec_y[i], sec[i], DT_LEFT, S(200));
        fill(dc, S(22) + S(90), g_sec_y[i] + S(9), cr.right - S(44) - S(90), S(1), PL_BORDER);
    }
    text(dc, g_f_body, PL_TEXT, S(30), g_level_y + S(5), T->level, DT_LEFT, S(150));
    SelectObject(dc, g_f_label); SetTextColor(dc, PL_DIM);
    RECT hr = { S(30), g_hint_y, cr.right - S(150), g_hint_y + S(32) };
    DrawTextA(dc, T->copyhint, -1, &hr, DT_LEFT | DT_WORDBREAK | DT_NOPREFIX);
    EndPaint(h, &ps);
}

static void pl_draw_item(const DRAWITEMSTRUCT *d)
{
    HDC dc = d->hDC; RECT r = d->rcItem; int id = (int)d->CtlID;
    BOOL dis = (d->itemState & ODS_DISABLED) != 0, focus = (d->itemState & ODS_FOCUS) != 0, down = (d->itemState & ODS_SELECTED) != 0;
    FillRect(dc, &r, g_b_bg);
    char s[256]; GetWindowTextA(d->hwndItem, s, sizeof s);
    if (id >= ID_TOGGLE && id < ID_TOGGLE + PL_NTOGGLE) {
        int i = id - ID_TOGGLE, b = S(16), y = r.top + (r.bottom - r.top - b) / 2;
        RECT box = { r.left + S(8), y, r.left + S(8) + b, y + b };
        fill(dc, box.left, box.top, b, b, PL_PANEL);
        frame(dc, &box, dis ? PL_DIM : (focus ? PL_GOLD : PL_BORDER));
        if (g_pl.on[i] && !dis) fill(dc, box.left + S(4), box.top + S(4), b - S(8), b - S(8), PL_GOLD);
        char t[300]; snprintf(t, sizeof t, "%s%s", s, dis ? T->notyet : "");
        text(dc, g_f_body, dis ? PL_DIM : PL_TEXT, box.right + S(10), r.top + (r.bottom - r.top - S(18)) / 2, t, DT_LEFT, r.right - box.right);
    } else if (id >= ID_LEVEL && id < ID_LEVEL + 3) {
        BOOL sel = g_pl.level == id - ID_LEVEL;
        fill(dc, r.left, r.top, r.right - r.left, r.bottom - r.top, sel ? PL_GOLD : PL_PANEL);
        frame(dc, &r, focus ? PL_TEXT : (sel ? PL_GOLD : PL_BORDER));
        text(dc, g_f_body, sel ? PL_BG : PL_TEXT, r.left, r.top + (r.bottom - r.top - S(18)) / 2, s, DT_CENTER, r.right - r.left);
    } else {
        BOOL primary = id == IDOK;
        COLORREF bg = primary ? (down ? PL_GOLD_DK : PL_GOLD) : (down ? PL_BORDER : PL_PANEL);
        fill(dc, r.left, r.top, r.right - r.left, r.bottom - r.top, bg);
        frame(dc, &r, primary ? PL_GOLD_DK : (focus ? PL_GOLD : PL_BORDER));
        if (focus && !primary) { RECT in = { r.left + 1, r.top + 1, r.right - 1, r.bottom - 1 }; frame(dc, &in, PL_GOLD_DK); }
        if (focus && primary) { RECT in = { r.left + 2, r.top + 2, r.right - 2, r.bottom - 2 }; frame(dc, &in, PL_BG); }
        HFONT f = (id == IDOK || id == IDCANCEL) ? g_f_button : g_f_body;
        int th = (id == IDOK || id == IDCANCEL) ? S(20) : S(18);
        text(dc, f, primary ? PL_BG : PL_TEXT, r.left, r.top + (r.bottom - r.top - th) / 2, s, DT_CENTER, r.right - r.left);
    }
}

static HWND pl_button(HWND parent, int id, const char *label, int x, int y, int w, int h)
{
    return CreateWindowExA(0, "BUTTON", label, WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_OWNERDRAW,
                           x, y, w, h, parent, (HMENU)(INT_PTR)id, NULL, NULL);
}

static void pl_open_logs(void)
{
    char d[MAX_PATH + 2]; snprintf(d, sizeof d, "%s\\x", g_pl_logs); mkdirs(d);
    ShellExecuteA(g_pl_wnd, "open", g_pl_logs, NULL, NULL, SW_SHOWNORMAL);
}

static void pl_browse(void)
{
    char path[MAX_PATH] = "";
    BROWSEINFOA bi; memset(&bi, 0, sizeof bi);
    bi.hwndOwner = g_pl_wnd; bi.lpszTitle = T->browse; bi.pszDisplayName = path;
    bi.ulFlags = BIF_RETURNONLYFSDIRS | BIF_NEWDIALOGSTYLE | BIF_EDITBOX;
    LPITEMIDLIST il = SHBrowseForFolderA(&bi);
    if (il) {
        if (SHGetPathFromIDListA(il, path)) SetWindowTextA(g_pl_edit, path);
        CoTaskMemFree(il);
    }
}

/* can the copy folder be written? (creates <dir>\<computer>) */
static BOOL pl_copy_dir(char out[MAX_PATH])
{
    if (!g_pl.copyto[0]) return FALSE;
    char comp[MAX_COMPUTERNAME_LENGTH + 1] = "pc"; DWORD cl = sizeof comp; GetComputerNameA(comp, &cl);
    size_t n = strlen(g_pl.copyto);
    snprintf(out, MAX_PATH, "%s%s%s", g_pl.copyto, (n && g_pl.copyto[n - 1] == '\\') ? "" : "\\", comp);
    char probe[MAX_PATH + 16]; snprintf(probe, sizeof probe, "%s\\x", out); mkdirs(probe);
    snprintf(probe, sizeof probe, "%s\\write-test.tmp", out);
    HANDLE f = CreateFileA(probe, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_FLAG_DELETE_ON_CLOSE, NULL);
    if (f == INVALID_HANDLE_VALUE) return FALSE;
    CloseHandle(f);
    return TRUE;
}

static LRESULT CALLBACK pl_proc(HWND h, UINT m, WPARAM w, LPARAM l)
{
    switch (m) {
    case WM_PAINT: pl_paint(h); return 0;
    case WM_ERASEBKGND: return 1;
    case WM_DRAWITEM: pl_draw_item((const DRAWITEMSTRUCT *)l); return TRUE;
    case WM_CTLCOLORSTATIC:
        SetTextColor((HDC)w, PL_TEXT); SetBkColor((HDC)w, PL_BG); return (LRESULT)g_b_bg;
    case WM_CTLCOLOREDIT:
        SetTextColor((HDC)w, PL_TEXT); SetBkColor((HDC)w, PL_PANEL); return (LRESULT)g_b_panel;
    case WM_COMMAND: {
        int id = LOWORD(w);
        if (HIWORD(w) != BN_CLICKED && id != IDOK && id != IDCANCEL) break;
        if (id >= ID_TOGGLE && id < ID_TOGGLE + PL_NTOGGLE) { g_pl.on[id - ID_TOGGLE] ^= 1; InvalidateRect((HWND)l, NULL, FALSE); }
        else if (id >= ID_LEVEL && id < ID_LEVEL + 3) {
            g_pl.level = id - ID_LEVEL;
            for (int i = 0; i < 3; i++) InvalidateRect(GetDlgItem(h, ID_LEVEL + i), NULL, FALSE);
        }
        else if (id == ID_BROWSE) pl_browse();
        else if (id == ID_OPENLOGS) pl_open_logs();
        else if (id == IDOK) {
            GetWindowTextA(g_pl_edit, g_pl.copyto, sizeof g_pl.copyto);
            char d[MAX_PATH], msg[MAX_PATH + 200];
            if (g_pl.copyto[0] && !pl_copy_dir(d)) {
                snprintf(msg, sizeof msg, T->unreach, g_pl.copyto);
                if (MessageBoxA(h, msg, GAME_TITLE, MB_YESNO | MB_ICONWARNING) != IDYES) return 0;
            }
            g_pl_result = 1; DestroyWindow(h);
        }
        else if (id == IDCANCEL) { g_pl_result = 0; DestroyWindow(h); }
        return 0;
    }
    case WM_TIMER:
        if (w == 1 && g_pl_shot[0]) {
            KillTimer(h, 1);
            RECT r; GetClientRect(h, &r);
            HDC wdc = GetDC(h), mdc = CreateCompatibleDC(wdc);
            HBITMAP bmp = CreateCompatibleBitmap(wdc, r.right, r.bottom);
            HGDIOBJ old = SelectObject(mdc, bmp);
            PrintWindow(h, mdc, 1 /* PW_CLIENTONLY */);
            BITMAPINFOHEADER bi; memset(&bi, 0, sizeof bi);
            bi.biSize = sizeof bi; bi.biWidth = r.right; bi.biHeight = r.bottom; bi.biPlanes = 1; bi.biBitCount = 24;
            DWORD stride = ((r.right * 3) + 3) & ~3u, bytes = stride * r.bottom;
            uint8_t *px = malloc(bytes);
            SelectObject(mdc, old);
            if (px && GetDIBits(mdc, bmp, 0, r.bottom, px, (BITMAPINFO *)&bi, DIB_RGB_COLORS)) {
                BITMAPFILEHEADER fh; memset(&fh, 0, sizeof fh);
                fh.bfType = 0x4D42; fh.bfOffBits = sizeof fh + sizeof bi; fh.bfSize = fh.bfOffBits + bytes;
                FILE *f = fopen(g_pl_shot, "wb");
                if (f) { fwrite(&fh, sizeof fh, 1, f); fwrite(&bi, sizeof bi, 1, f); fwrite(px, 1, bytes, f); fclose(f); }
                logf_("settings: test picture %s", g_pl_shot);
            }
            free(px); DeleteObject(bmp); DeleteDC(mdc); ReleaseDC(h, wdc);
            char act[16] = ""; GetEnvironmentVariableA("ZHO_PRELAUNCH_SHOT_ACTION", act, sizeof act);
            if (!_stricmp(act, "play")) { GetWindowTextA(g_pl_edit, g_pl.copyto, sizeof g_pl.copyto); g_pl_result = 1; }
            else g_pl_result = 0;
            DestroyWindow(h);
        }
        return 0;
    case WM_CLOSE: g_pl_result = 0; DestroyWindow(h); return 0;
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProcA(h, m, w, l);
}

static HFONT pl_font(const char *face, int px, int weight)
{
    return CreateFontA(-S(px), 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, OUT_TT_PRECIS, CLIP_DEFAULT_PRECIS,
                       CLEARTYPE_QUALITY, DEFAULT_PITCH, face);
}

/* TRUE: start the game */
static BOOL pl_window(void)
{
    HMODULE u = GetModuleHandleA("user32.dll");
    BOOL (WINAPI *aware)(void) = u ? (BOOL (WINAPI *)(void))GetProcAddress(u, "SetProcessDPIAware") : NULL;
    if (aware) aware();
    HDC sdc = GetDC(NULL); g_dpi = GetDeviceCaps(sdc, LOGPIXELSY); ReleaseDC(NULL, sdc);
    if (g_dpi < 96) g_dpi = 96;
    CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);

    g_f_title = pl_font("Arial Black", 28, FW_BLACK);
    g_f_sub = pl_font("Arial", 14, FW_BOLD);
    g_f_body = pl_font("Segoe UI", 15, FW_NORMAL);
    g_f_label = pl_font("Segoe UI", 13, FW_SEMIBOLD);
    g_f_button = pl_font("Arial", 17, FW_BOLD);
    g_b_bg = CreateSolidBrush(PL_BG); g_b_panel = CreateSolidBrush(PL_PANEL);

    WNDCLASSA wc; memset(&wc, 0, sizeof wc);
    wc.lpfnWndProc = pl_proc; wc.hInstance = GetModuleHandleA(NULL); wc.lpszClassName = "ZhoPrelaunch";
    wc.hCursor = LoadCursor(NULL, IDC_ARROW); wc.hbrBackground = g_b_bg;
    wc.hIcon = LoadIconA(GetModuleHandleA(NULL), MAKEINTRESOURCEA(1));
    if (!wc.hIcon) wc.hIcon = LoadIcon(NULL, IDI_APPLICATION);
    RegisterClassA(&wc);

    int cw = S(560), row = S(28), x = S(22), y = S(76) + S(14);
    /* layout first, then the window around it */
    g_sec_y[0] = y; y += S(24);
    int ty[PL_NTOGGLE];
    for (int i = PL_WINDOWED; i <= PL_UISCALE; i++) { ty[i] = y; y += row; }
    y += S(8); g_sec_y[1] = y; y += S(24);
    for (int i = PL_STEAM; i <= PL_MAPS; i++) { ty[i] = y; y += row; }
    y += S(8); g_sec_y[2] = y; y += S(26);
    g_level_y = y; y += S(36);
    int copy_label_y = y; y += S(22);
    int edit_y = y; y += S(34);
    g_hint_y = y; y += S(40);
    ty[PL_SHOWSTART] = y; y += row + S(14);
    int btn_y = y; y += S(42) + S(18);
    int ch = y;

    RECT wr = { 0, 0, cw, ch };
    DWORD style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX;
    AdjustWindowRect(&wr, style, FALSE);
    int ww = wr.right - wr.left, wh = wr.bottom - wr.top;
    char title[96]; snprintf(title, sizeof title, GAME_TITLE " %s", pl_version());
    g_pl_wnd = CreateWindowExA(WS_EX_APPWINDOW, "ZhoPrelaunch", title, style,
                               (GetSystemMetrics(SM_CXSCREEN) - ww) / 2, (GetSystemMetrics(SM_CYSCREEN) - wh) / 2, ww, wh,
                               NULL, NULL, wc.hInstance, NULL);
    if (!g_pl_wnd) { logf_("settings: cannot create the window (error %lu)", GetLastError()); return TRUE; }

    const char *lab[PL_NTOGGLE] = { T->windowed, T->skipintro, T->noshell, T->fps, T->uiscale, T->steam, T->maps, T->showstart };
    for (int i = 0; i < PL_NTOGGLE; i++) {
        HWND b = pl_button(g_pl_wnd, ID_TOGGLE + i, lab[i], x, ty[i], cw - 2 * x, row);
        if (!g_pl_has[i]) EnableWindow(b, FALSE);
    }
    const char *lv[3] = { T->off, T->normal, T->detail };
    int lw = S(104), lx = x + S(150);
    for (int i = 0; i < 3; i++) pl_button(g_pl_wnd, ID_LEVEL + i, lv[i], lx + i * (lw - 1), g_level_y, lw, S(28));
    HWND cl = CreateWindowExA(0, "STATIC", T->copyto, WS_CHILD | WS_VISIBLE, x + S(8), copy_label_y, cw - 2 * x, S(20), g_pl_wnd, NULL, NULL, NULL);
    (void)cl;
    g_pl_edit = CreateWindowExA(0, "EDIT", g_pl.copyto, WS_CHILD | WS_VISIBLE | WS_TABSTOP | WS_BORDER | ES_AUTOHSCROLL,
                                x + S(8), edit_y, cw - 2 * x - S(8) - S(48), S(28), g_pl_wnd, (HMENU)ID_COPYTO, NULL, NULL);
    pl_button(g_pl_wnd, ID_BROWSE, "...", cw - x - S(42), edit_y, S(42), S(28));
    pl_button(g_pl_wnd, ID_OPENLOGS, T->openlogs, cw - x - S(120), g_hint_y, S(120), S(28));
    pl_button(g_pl_wnd, IDCANCEL, T->quit, x, btn_y, S(150), S(42));
    HWND play = pl_button(g_pl_wnd, IDOK, T->play, cw - x - S(200), btn_y, S(200), S(42));
    for (HWND c = GetWindow(g_pl_wnd, GW_CHILD); c; c = GetWindow(c, GW_HWNDNEXT)) SendMessageA(c, WM_SETFONT, (WPARAM)g_f_body, FALSE);
    SendMessageA(g_pl_edit, EM_SETMARGINS, EC_LEFTMARGIN | EC_RIGHTMARGIN, MAKELPARAM(S(6), S(6)));
    /* the static label: drawn with the dark background */
    SetWindowLongPtrA(cl, GWL_STYLE, GetWindowLongPtrA(cl, GWL_STYLE) | SS_NOPREFIX);

    if (g_pl_shot[0]) {          /* test: off-screen, never the focus */
        SetWindowPos(g_pl_wnd, NULL, -10000 - ww, 0, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE);
        ShowWindow(g_pl_wnd, SW_SHOWNOACTIVATE);
        SetTimer(g_pl_wnd, 1, 700, NULL);
    } else {
        ShowWindow(g_pl_wnd, SW_SHOWNORMAL);
        SetForegroundWindow(g_pl_wnd);
    }
    if (!g_pl_shot[0]) SetFocus(play);
    g_pl_result = 0;
    MSG msg;
    while (GetMessageA(&msg, NULL, 0, 0) > 0) {
        if (msg.message == WM_KEYDOWN && msg.wParam == VK_RETURN && msg.hwnd != g_pl_edit) {
            HWND f = GetFocus();
            int id = f ? GetDlgCtrlID(f) : 0;
            if (f && GetParent(f) == g_pl_wnd && id != IDOK && id != IDCANCEL) { SendMessageA(g_pl_wnd, WM_COMMAND, IDOK, 0); continue; }
        }
        if (!IsDialogMessageA(g_pl_wnd, &msg)) { TranslateMessage(&msg); DispatchMessageA(&msg); }
    }
    g_pl_wnd = NULL;
    DeleteObject(g_f_title); DeleteObject(g_f_sub); DeleteObject(g_f_body); DeleteObject(g_f_label); DeleteObject(g_f_button);
    DeleteObject(g_b_bg); DeleteObject(g_b_panel);
    CoUninitialize();
    return g_pl_result == 1;
}

/* ---------------------------------------------------------------------------------------- the API */

static BOOL arg_has(const char *cmd, const char *a)
{
    size_t n = strlen(a);
    for (const char *p = cmd; p && (p = strstr(p, a)) != NULL; p += n)
        if ((p == cmd || p[-1] == ' ') && (p[n] == 0 || p[n] == ' ')) return TRUE;
    return FALSE;
}

/* After the update check. FALSE: the player chose Quit. */
static BOOL prelaunch_show(const char *cmd)
{
    GetEnvironmentVariableA("ZHO_PRELAUNCH_SHOT", g_pl_shot, sizeof g_pl_shot);
    g_pl_active = g_pl_shot[0] || (!g_background && !env_is("ZHO_TEST", "1"));
    if (!g_pl_active) return TRUE;
    LANGID lang = GetUserDefaultUILanguage();
    if (PRIMARYLANGID(lang) == LANG_DUTCH) T = &PL_NL;
    snprintf(g_pl_ini, sizeof g_pl_ini, "%s\\Launcher.ini", g_saves);
    snprintf(g_pl_opt, sizeof g_pl_opt, "%s\\Options.ini", g_saves);
    snprintf(g_pl_steam, sizeof g_pl_steam, "%s\\Steam.ini", g_saves);
    snprintf(g_pl_logs, sizeof g_pl_logs, "%s\\Logs", g_saves);
    pl_load();
    pl_detect();
    BOOL shift = (GetAsyncKeyState(VK_SHIFT) & 0x8000) != 0;
    BOOL skip = arg_has(cmd, "-nolauncher") || arg_has(cmd, "-steamJoin") || strstr(cmd ? cmd : "", "+connect") != NULL;
    if (!g_pl_shot[0] && (skip || (!g_pl.on[PL_SHOWSTART] && !shift))) {
        logf_("settings: window skipped (%s)", skip ? "command line" : "turned off");
        return TRUE;
    }
    BOOL play = pl_window();
    if (!play) { logf_("settings: the player chose quit"); return FALSE; }
    pl_save();
    return TRUE;
}

/* the game's command line with the chosen arguments added; sets the environment */
static const char *prelaunch_cmdline(const char *cmd)
{
    static char line[MAX_PATH * 2];
    if (!cmd) cmd = "";
    if (!g_pl_active) return cmd;
    snprintf(line, sizeof line, "%s", cmd);
    if (g_pl.on[PL_WINDOWED] && !arg_has(cmd, "-win") && !arg_has(cmd, "-fullscreen")) strncat(line, " -win", sizeof line - strlen(line) - 1);
    if (g_pl.on[PL_SKIPINTRO] && !arg_has(cmd, "-nologo")) strncat(line, " -nologo", sizeof line - strlen(line) - 1);
    if (g_pl.on[PL_NOSHELL] && !arg_has(cmd, "-noshellmap")) strncat(line, " -noshellmap", sizeof line - strlen(line) - 1);
    char lv[8]; snprintf(lv, sizeof lv, "%d", g_pl.level);
    if (!GetEnvironmentVariableA("ZHO_LOG_LEVEL", NULL, 0)) SetEnvironmentVariableA("ZHO_LOG_LEVEL", lv);
    if (!g_pl.on[PL_MAPS]) SetEnvironmentVariableA("ZHO_NO_MAP_DOWNLOAD", "1");
    const char *s = line; while (*s == ' ') s++;
    return s;
}

/* ------------------------------------------------------------------------------- copying the logs */

static char g_mirror_dir[MAX_PATH];
static HANDLE g_mirror_stop, g_mirror_thread;
static DWORD g_mirror_pid;

typedef struct { char rel[64]; uint64_t size; FILETIME t; } mirror_seen;
static mirror_seen g_seen[16];

static void mirror_file(const char *rel, int slot)
{
    char src[MAX_PATH], dst[MAX_PATH];
    snprintf(src, sizeof src, "%s\\%s", g_saves, rel);
    const char *leaf = strrchr(rel, '\\'); leaf = leaf ? leaf + 1 : rel;
    snprintf(dst, sizeof dst, "%s\\%s", g_mirror_dir, leaf);
    WIN32_FILE_ATTRIBUTE_DATA a;
    if (!GetFileAttributesExA(src, GetFileExInfoStandard, &a)) return;
    uint64_t sz = ((uint64_t)a.nFileSizeHigh << 32) | a.nFileSizeLow;
    mirror_seen *s = &g_seen[slot];
    if (s->size == sz && !CompareFileTime(&s->t, &a.ftLastWriteTime) && file_exists(dst)) return;
    if (sz > (64u << 20)) return;                 /* logs, not dumps */
    /* the game and this launcher keep their logs open for writing: read with every share flag */
    HANDLE in = CreateFileA(src, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, OPEN_EXISTING, 0, NULL);
    if (in == INVALID_HANDLE_VALUE) return;
    char tmp[MAX_PATH + 8]; snprintf(tmp, sizeof tmp, "%s.part", dst);
    HANDLE out = CreateFileA(tmp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    BOOL ok = out != INVALID_HANDLE_VALUE;
    char buf[65536]; DWORD got, put;
    while (ok && ReadFile(in, buf, sizeof buf, &got, NULL) && got) ok = WriteFile(out, buf, got, &put, NULL) && put == got;
    CloseHandle(in);
    if (out != INVALID_HANDLE_VALUE) CloseHandle(out);
    if (ok) ok = MoveFileExA(tmp, dst, MOVEFILE_REPLACE_EXISTING);
    if (!ok) { DeleteFileA(tmp); return; }
    snprintf(s->rel, sizeof s->rel, "%s", rel); s->size = sz; s->t = a.ftLastWriteTime;
}

static void mirror_all(void)
{
    static const char *files[] = { "launcher.log", "Logs\\game.log", "Logs\\game-prev.log", "ReleaseCrashInfo.txt",
                                   "ReleaseCrashInfoPrev.txt", "zho-files.log", "Options.ini", "Launcher.ini", "Steam.ini" };
    for (int i = 0; i < (int)(sizeof files / sizeof *files); i++) mirror_file(files[i], i);
}

/* the game window's state, logged when it changes */
static void watch_window(int *last)
{
    if (!g_mirror_pid) return;
    find_ctx c = { g_mirror_pid, NULL };
    EnumWindows(find_top, (LPARAM)&c);
    int st = 0;
    if (c.found) {
        DWORD fg = 0; GetWindowThreadProcessId(GetForegroundWindow(), &fg);
        st = 1 | (IsIconic(c.found) ? 2 : 0) | (fg == g_mirror_pid ? 4 : 0) | (IsHungAppWindow(c.found) ? 8 : 0);
    }
    if (st == *last) return;
    *last = st;
    if (!st) { logf_("watch: the game has no window"); return; }
    logf_("watch: game window %s, %s%s", (st & 2) ? "minimized" : "shown", (st & 4) ? "in the foreground" : "not in the foreground",
          (st & 8) ? ", NOT RESPONDING" : "");
}

static DWORD WINAPI mirror_thread(void *arg)
{
    (void)arg;
    int last = -1;
    do {
        watch_window(&last);
        if (g_mirror_dir[0]) mirror_all();
    } while (WaitForSingleObject(g_mirror_stop, 2000) == WAIT_TIMEOUT);
    return 0;
}

/* once the game runs */
static void prelaunch_watch(DWORD pid)
{
    if (!g_pl_active) return;
    g_mirror_pid = pid;
    if (g_pl.copyto[0]) {
        if (pl_copy_dir(g_mirror_dir)) logf_("logs: copied to %s while the game runs", g_mirror_dir);
        else { logf_("logs: cannot write %s, not copying", g_pl.copyto); g_mirror_dir[0] = 0; }
    }
    g_mirror_stop = CreateEventA(NULL, TRUE, FALSE, NULL);
    g_mirror_thread = g_mirror_stop ? CreateThread(NULL, 0, mirror_thread, NULL, 0, NULL) : NULL;
}

/* after the game: the last copy */
static void prelaunch_done(void)
{
    if (!g_mirror_thread) return;
    SetEvent(g_mirror_stop);
    WaitForSingleObject(g_mirror_thread, 10000);
    CloseHandle(g_mirror_thread); CloseHandle(g_mirror_stop);
    g_mirror_thread = NULL;
    g_mirror_pid = 0;
    if (g_mirror_dir[0]) { mirror_all(); }
}
