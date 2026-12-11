/* prelaunch.c - the settings window of generals.exe (included by launcher.c, one compile unit).
 *
 * Before the game starts the launcher shows a window in the style of the game's menus, like GTA2 Manager does
 * for GTA2: the display settings (mode, screen, resolution, fps limit, anti-aliasing, texture filter), features
 * on/off, how much the game logs and a folder the logs are copied to while the game runs (a network share, so a
 * game PC's logs can be read on another PC), and an Update button that lights up when GitHub has a newer version.
 * Settings live in <profile>\Launcher.ini; options the engine reads itself go to <profile>\Options.ini and
 * Steam.ini, and only when they were changed here (so the game's own options screen stays in charge otherwise).
 *
 * The window is skipped (the saved settings still apply) when "show at start" is off (hold Shift to get it
 * anyway), for -nolauncher, and for -steamJoin / +connect / -join / -host (a Steam invite or a TwoFly join or
 * host must start straight away). --update-only never gets here (launcher.c: update_only). Test
 * runs (-background, ZHO_TEST=1) skip all of it: they get no window, no extra arguments, no copying.
 * Except ZHO_PRELAUNCH_SHOT=<file.bmp> (set it before mod\test\zh.ps1 start): the window is drawn off-screen without
 * taking the focus, saved to that file, and answered with ZHO_PRELAUNCH_SHOT_ACTION (play, quit or update: the
 * last presses Update, waits for the download and saves the picture again as <file>-updated.bmp, then plays).
 *
 * Options that need a newer game (borderless, 60 fps, UI scaling, Steam) are found by looking for the option's
 * name in the game exe inside the pak (its INI key or environment name is a string in the exe); missing ones are
 * greyed out.
 *
 * Update: launcher.c starts the update check before the window (self_update(TRUE)); a newer version lights the
 * Update button; pressing it lets the download go (g_go_download) and the button shows the progress. Play
 * without pressing it updates too (the mod's rule: always up to date), with the launcher's progress window.
 *
 * What it gives the game:
 *   borderless  -win -xres W -yres H (the chosen screen's size) + ZHO_BORDERLESS=1 + ZHO_BORDERLESS_RECT="l t r b"
 *               (some PCs lose exclusive fullscreen several times a second: borderless never has it)
 *   window      -win + Options.ini Resolution (exclusive fullscreen is no longer offered; an old "fullscreen"
 *               setting becomes borderless, and the engine runs any start without -win borderless)
 *   arguments   -nologo (no intro movies; the EA logo is where some PCs hang), -noshellmap
 *   env         ZHO_LOG_LEVEL 0/1/2 (engine: Lib/ZhoLog.h, <profile>\Logs\game.log), ZHO_NO_MAP_DOWNLOAD=1
 *   ini         Options.ini FPSLimit or MaxRenderFps + DecoupledRenderFps, AntiAliasing, TextureFilter,
 *               AnisotropyLevel (default anisotropic 16x), FXQuality, UIScale (menu size in percent, 50-100,
 *               default 80), AnchoredUIScaling; Steam.ini Enabled;
 *               ZHO_HDTEX=1/0 (HD textures in the pak), ZHO_REALISM=1/0 (Real-units: the tools/realism models in
 *               zh-content-realism.pak / RealismMod.big; default off, the game then mounts neither)
 * Feedback: a button opens a window for a message (and an optional name); it goes with the logs (the newest 3 MB of
 * each, 8 MB in all) to the mod's Discord channel through a webhook that mod\tools.ps1 builds in (never in git).
 * While the game runs a thread copies the logs every 2 s to <LogCopy>\<computer name>\ and notes in
 * launcher.log when the game window is minimized, loses the foreground or stops answering.
 */

#include <shellapi.h>
#include <objbase.h>
#include <ctype.h>

/* ---------------------------------------------------------------------------------------- strings */

typedef struct {
    const char *display, *online, *logging, *skipintro, *noshell, *uiscale, *steam, *maps,
               *level, *off, *normal, *detail, *copyto, *copyhint, *openlogs, *showstart, *play, *quit,
               *notyet, *unreach, *browse, *version,
               *mode, *borderless, *fullscreen, *window, *screen, *resolution, *fps, *aa, *filter,
               *native, *screen_item, *mainscreen, *fullscreen_main,
               *fps_old[2], *fps_new[6], *aa_items[4], *filter_items[6],
               *upd_check, *upd_found, *upd_dl, *upd_done, *upd_none, *upd_noanswer, *upd_failed, *hdtex, *realunits, *fx, *fx_items[3], *menusize,
               *feedback, *fb_intro, *fb_button, *fb_name, *fb_msg, *fb_files, *fb_send, *fb_cancel, *fb_sending, *fb_sent,
               *fb_failed, *fb_empty;
} pl_text;

static const pl_text PL_EN = {
    "DISPLAY", "ONLINE", "LOGGING",
    "Skip the intro movies (EA logo)", "No battle behind the main menu (shell map)",
    "Scale the interface on wide screens", "Steam online play and lobby browser", "Download missing maps",
    "Log level", "Off", "Normal", "Detailed",
    "Also copy the logs to (a network share, for example):",
    "Each PC gets its own subfolder there.",
    "Open logs", "Show this window at every start (hold Shift to get it anyway)", "PLAY", "QUIT",
    "  (coming soon)", "The log folder %s cannot be written to.\n\nStart the game anyway?",
    "Choose the folder the logs are copied to", "version %s",
    "Mode", "Borderless", "Fullscreen", "Window", "Screen", "Resolution", "Frame rate", "Anti-aliasing", "Textures",
    "Native (%d x %d)", "Screen %d: %d x %d%s", " (main)", "Fullscreen always uses the main screen.",
    { "Game default (limited)", "Unlimited" },
    { "Screen refresh rate", "60 fps", "120 fps", "144 fps", "240 fps", "Unlimited" },
    { "Off", "2x", "4x", "8x" },
    { "Bilinear", "Trilinear", "Anisotropic 2x", "Anisotropic 4x", "Anisotropic 8x", "Anisotropic 16x" },
    "Checking for updates...", "UPDATE TO %s", "Downloading... %.1f MB", "Updated to %s", "Up to date",
    "No connection to GitHub", "Update failed (see launcher.log)", "HD textures", "Real-units", "Effects", { "Classic", "High", "Ultra" },
    "Menu size",
    "FEEDBACK", "Patatties is always looking for feedback and bugs. Send a message and your logs go along with it.",
    "Send feedback...", "Your name (optional)", "What happened, or what could be better?", "Sent along: %s", "SEND", "CANCEL",
    "Sending...", "Sent. Thank you!", "Sending failed (see launcher.log). Try again?", "Write a message first."
};

static const pl_text PL_NL = {
    "BEELD", "ONLINE", "LOGBOEK",
    "Intro-video's overslaan (EA-logo)", "Geen gevecht achter het hoofdmenu (shellmap)",
    "Interface schalen op brede schermen", "Online spelen via Steam en lobbylijst", "Ontbrekende maps downloaden",
    "Logniveau", "Uit", "Normaal", "Uitgebreid",
    "Logs ook kopi\xEBren naar (bijvoorbeeld een netwerkschijf):",
    "Elke pc krijgt daar een eigen submap.",
    "Logs openen", "Dit venster bij elke start tonen (Shift ingedrukt toont het toch)", "SPELEN", "AFSLUITEN",
    "  (komt eraan)", "In de logmap %s kan niet geschreven worden.\n\nHet spel toch starten?",
    "Kies de map waar de logs naartoe gekopieerd worden", "versie %s",
    "Weergave", "Randloos", "Volledig scherm", "Venster", "Scherm", "Resolutie", "Beelden per sec.", "Anti-aliasing", "Texturen",
    "Eigen resolutie (%d x %d)", "Scherm %d: %d x %d%s", " (hoofdscherm)", "Volledig scherm gebruikt altijd het hoofdscherm.",
    { "Spelstandaard (begrensd)", "Onbegrensd" },
    { "Verversing van het scherm", "60 fps", "120 fps", "144 fps", "240 fps", "Onbegrensd" },
    { "Uit", "2x", "4x", "8x" },
    { "Bilineair", "Trilineair", "Anisotroop 2x", "Anisotroop 4x", "Anisotroop 8x", "Anisotroop 16x" },
    "Zoeken naar updates...", "UPDATE NAAR %s", "Downloaden... %.1f MB", "Bijgewerkt naar %s", "Up-to-date",
    "Geen verbinding met GitHub", "Update mislukt (zie launcher.log)", "HD-textures", "Real-units", "Effecten", { "Origineel", "Hoog", "Ultra" },
    "Menugrootte",
    "FEEDBACK", "Patatties is altijd op zoek naar feedback en bugs. Stuur een bericht, dan gaan je logs mee.",
    "Feedback sturen...", "Je naam (mag leeg)", "Wat ging er mis, of wat kan beter?", "Gaat mee: %s", "VERSTUREN", "ANNULEREN",
    "Versturen...", "Verstuurd, bedankt!", "Versturen mislukt (zie launcher.log). Opnieuw proberen?", "Schrijf eerst een bericht."
};

static const pl_text *T = &PL_EN;

/* ---------------------------------------------------------------------------------------- settings */

enum { PL_SKIPINTRO, PL_NOSHELL, PL_UISCALE, PL_HDTEX, PL_REALISM, PL_STEAM, PL_MAPS, PL_SHOWSTART, PL_NTOGGLE };
enum { MODE_BORDERLESS, MODE_FULLSCREEN, MODE_WINDOW };
enum { HAS_BORDERLESS, HAS_MAXFPS, HAS_UISCALE, HAS_STEAM, HAS_MAPS, HAS_HDTEX, HAS_FX, HAS_UISCALEPCT, HAS_REALISM, HAS_N };

typedef struct {
    int on[PL_NTOGGLE];
    int mode;
    char screen[CCHDEVICENAME];   /* "\\.\DISPLAY2"; "" = the main screen */
    int resw, resh;               /* 0 = the screen's own resolution */
    int fps, aa, filter, fx;      /* indexes into the lists above */
    int uiscale;                  /* Options.ini UIScale: menu size in percent, 50-100 */
    int level;                    /* 0 off, 1 normal, 2 detailed */
    char copyto[MAX_PATH];
} pl_settings;

static pl_settings g_pl, g_pl_start;
static BOOL g_filter_unset;        /* Options.ini has no TextureFilter yet */
static BOOL g_has[HAS_N];           /* the game supports it */
static BOOL g_pl_active;            /* not a test run: settings apply */
static BOOL g_pl_will;              /* the window will be shown */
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

/* writes key only when it differs from what the file has */
static void ini_put(const char *path, const char *key, const char *val)
{
    char cur[128];
    if (ini_get(path, key, cur, sizeof cur) && !_stricmp(cur, val)) return;
    if (!ini_set(path, key, val)) logf_("settings: cannot write %s in %s", key, path);
}

static BOOL ini_bool(const char *path, const char *key, BOOL def)
{
    char v[32];
    if (!ini_get(path, key, v, sizeof v)) return def;
    return !_stricmp(v, "yes") || !_stricmp(v, "true") || !strcmp(v, "1");
}

/* --------------------------------------------------------------------------------------- screens */

typedef struct { char dev[CCHDEVICENAME]; RECT r; BOOL main; } pl_screen;
static pl_screen g_scr[8]; static int g_nscr;
typedef struct { int w, h; } pl_res;
static pl_res g_res[64]; static int g_nres;

static BOOL CALLBACK pl_enum_screen(HMONITOR m, HDC dc, LPRECT r, LPARAM l)
{
    (void)dc; (void)r; (void)l;
    if (g_nscr >= 8) return FALSE;
    MONITORINFOEXA mi; memset(&mi, 0, sizeof mi); mi.cbSize = sizeof mi;
    if (!GetMonitorInfoA(m, (MONITORINFO *)&mi)) return TRUE;
    pl_screen *s = &g_scr[g_nscr++];
    snprintf(s->dev, sizeof s->dev, "%s", mi.szDevice);
    s->r = mi.rcMonitor; s->main = (mi.dwFlags & MONITORINFOF_PRIMARY) != 0;
    return TRUE;
}

static void pl_screens(void)
{
    g_nscr = 0;
    EnumDisplayMonitors(NULL, NULL, pl_enum_screen, 0);
    for (int i = 1; i < g_nscr; i++) if (g_scr[i].main) { pl_screen t = g_scr[0]; g_scr[0] = g_scr[i]; g_scr[i] = t; }
}

/* the chosen screen, else the main one */
static const pl_screen *pl_screen_of(const char *dev)
{
    for (int i = 0; i < g_nscr; i++) if (dev[0] && !_stricmp(g_scr[i].dev, dev)) return &g_scr[i];
    return g_nscr ? &g_scr[0] : NULL;
}

static void pl_resolutions(const pl_screen *s)
{
    g_nres = 0;
    if (!s) return;
    DEVMODEA dm; memset(&dm, 0, sizeof dm); dm.dmSize = sizeof dm;
    for (DWORD i = 0; EnumDisplaySettingsA(s->dev, i, &dm) && g_nres < 64; i++) {
        int w = (int)dm.dmPelsWidth, h = (int)dm.dmPelsHeight, dup = 0;
        if (dm.dmBitsPerPel != 32 || w < 800 || h < 600) continue;
        for (int k = 0; k < g_nres; k++) if (g_res[k].w == w && g_res[k].h == h) dup = 1;
        if (dup) continue;
        g_res[g_nres].w = w; g_res[g_nres].h = h; g_nres++;
    }
    for (int i = 0; i < g_nres; i++)        /* biggest first */
        for (int k = i + 1; k < g_nres; k++)
            if (g_res[k].w > g_res[i].w || (g_res[k].w == g_res[i].w && g_res[k].h > g_res[i].h)) { pl_res t = g_res[i]; g_res[i] = g_res[k]; g_res[k] = t; }
}

/* ------------------------------------------------------------------------------------- load/save */

static const char *PL_KEYS[PL_NTOGGLE] = { "SkipIntro", "NoShellMap", NULL, "HDTextures", "RealUnits", NULL, "MapDownload", "ShowAtStart" };
static const char *FPS_NEW[6] = { "0", "60", "120", "144", "240", "uncapped" };
static const int AA_VAL[4] = { 0, 2, 4, 8 };
static const char *FX_VAL[3] = { "Classic", "High", "Ultra" };   /* Options.ini FXQuality (explosions work) */

static void pl_load(void)
{
    static const int def[PL_NTOGGLE] = { 0, 0, 1, 1, 0, 1, 1, 1 };   /* Real-units: off */
    char v[64];
    for (int i = 0; i < PL_NTOGGLE; i++) g_pl.on[i] = PL_KEYS[i] ? ini_bool(g_pl_ini, PL_KEYS[i], def[i]) : def[i];
    g_pl.on[PL_UISCALE] = ini_bool(g_pl_opt, "AnchoredUIScaling", TRUE);
    g_pl.on[PL_STEAM] = ini_bool(g_pl_steam, "Enabled", TRUE);

    g_pl.mode = MODE_BORDERLESS;
    if (ini_get(g_pl_ini, "DisplayMode", v, sizeof v)) {
        /* "fullscreen" (exclusive) is gone since 0.7.x: it becomes borderless */
        if (!_stricmp(v, "window")) g_pl.mode = MODE_WINDOW;
    } else if (ini_bool(g_pl_ini, "Windowed", FALSE)) g_pl.mode = MODE_WINDOW;   /* the first window's setting */
    if (!ini_get(g_pl_ini, "Screen", g_pl.screen, sizeof g_pl.screen)) g_pl.screen[0] = 0;
    g_pl.resw = g_pl.resh = 0;
    if ((ini_get(g_pl_ini, "Resolution", v, sizeof v) || ini_get(g_pl_opt, "Resolution", v, sizeof v)) && _stricmp(v, "native"))
        if (sscanf(v, "%d %d", &g_pl.resw, &g_pl.resh) != 2 || g_pl.resw < 640 || g_pl.resh < 480) g_pl.resw = g_pl.resh = 0;

    g_pl.fps = 0;
    if (g_has[HAS_MAXFPS]) {
        if (ini_get(g_pl_opt, "MaxRenderFps", v, sizeof v))
            for (int i = 0; i < 6; i++) if (!_stricmp(v, FPS_NEW[i])) g_pl.fps = i;
    } else g_pl.fps = ini_bool(g_pl_opt, "FPSLimit", TRUE) ? 0 : 1;
    g_pl.aa = 0;
    if (ini_get(g_pl_opt, "AntiAliasing", v, sizeof v)) for (int i = 0; i < 4; i++) if (atoi(v) == AA_VAL[i]) g_pl.aa = i;
    /* no choice made yet: anisotropic 16x (the HD textures want it); written to Options.ini on Play */
    g_pl.filter = 5; g_filter_unset = TRUE;
    if (ini_get(g_pl_opt, "TextureFilter", v, sizeof v)) {
        g_filter_unset = FALSE; g_pl.filter = 0;
        if (!_stricmp(v, "Trilinear")) g_pl.filter = 1;
        else if (!_stricmp(v, "Anisotropic")) {
            char a[16]; int lv = ini_get(g_pl_opt, "AnisotropyLevel", a, sizeof a) ? atoi(a) : 16;
            g_pl.filter = lv >= 16 ? 5 : lv >= 8 ? 4 : lv >= 4 ? 3 : 2;
        }
    }
    g_pl.fx = 1;
    if (ini_get(g_pl_opt, "FXQuality", v, sizeof v)) for (int i = 0; i < 3; i++) if (!_stricmp(v, FX_VAL[i])) g_pl.fx = i;
    g_pl.uiscale = ini_get(g_pl_opt, "UIScale", v, sizeof v) ? atoi(v) : 80;
    if (g_pl.uiscale < 50) g_pl.uiscale = 50;
    if (g_pl.uiscale > 100) g_pl.uiscale = 100;
    g_pl.level = ini_get(g_pl_ini, "LogLevel", v, sizeof v) ? atoi(v) : 1;
    if (g_pl.level < 0 || g_pl.level > 2) g_pl.level = 1;
    if (!ini_get(g_pl_ini, "LogCopyTo", g_pl.copyto, sizeof g_pl.copyto)) g_pl.copyto[0] = 0;
    g_pl_start = g_pl;
}

static void pl_save(void)
{
    for (int i = 0; i < PL_NTOGGLE; i++) if (PL_KEYS[i]) ini_set(g_pl_ini, PL_KEYS[i], g_pl.on[i] ? "1" : "0");
    static const char *modes[3] = { "borderless", "fullscreen", "window" };
    char v[64];
    ini_set(g_pl_ini, "DisplayMode", modes[g_pl.mode]);
    ini_set(g_pl_ini, "Screen", g_pl.screen);
    if (g_pl.resw) snprintf(v, sizeof v, "%d %d", g_pl.resw, g_pl.resh); else snprintf(v, sizeof v, "native");
    ini_set(g_pl_ini, "Resolution", v);
    snprintf(v, sizeof v, "%d", g_pl.level);
    ini_set(g_pl_ini, "LogLevel", v);
    ini_set(g_pl_ini, "LogCopyTo", g_pl.copyto);
    /* the game's own files only for what was changed here */
    if (g_pl.fps != g_pl_start.fps) {
        if (g_has[HAS_MAXFPS]) { ini_put(g_pl_opt, "MaxRenderFps", FPS_NEW[g_pl.fps]); ini_put(g_pl_opt, "DecoupledRenderFps", "yes"); }
        else ini_put(g_pl_opt, "FPSLimit", g_pl.fps ? "no" : "yes");
    }
    if (g_pl.aa != g_pl_start.aa) { snprintf(v, sizeof v, "%d", AA_VAL[g_pl.aa]); ini_put(g_pl_opt, "AntiAliasing", v); }
    if (g_pl.filter != g_pl_start.filter || g_filter_unset) {
        static const char *fl[3] = { "Bilinear", "Trilinear", "Anisotropic" };
        ini_put(g_pl_opt, "TextureFilter", fl[g_pl.filter < 2 ? g_pl.filter : 2]);
        if (g_pl.filter >= 2) { snprintf(v, sizeof v, "%d", 2 << (g_pl.filter - 2)); ini_put(g_pl_opt, "AnisotropyLevel", v); }
    }
    if (g_pl.fx != g_pl_start.fx && g_has[HAS_FX]) ini_put(g_pl_opt, "FXQuality", FX_VAL[g_pl.fx]);
    if (g_pl.uiscale != g_pl_start.uiscale && g_has[HAS_UISCALEPCT]) { snprintf(v, sizeof v, "%d", g_pl.uiscale); ini_put(g_pl_opt, "UIScale", v); }
    if (g_pl.on[PL_UISCALE] != g_pl_start.on[PL_UISCALE]) ini_put(g_pl_opt, "AnchoredUIScaling", g_pl.on[PL_UISCALE] ? "yes" : "no");
    if (g_pl.on[PL_STEAM] != g_pl_start.on[PL_STEAM]) ini_put(g_pl_steam, "Enabled", g_pl.on[PL_STEAM] ? "yes" : "no");
    logf_("settings: mode %s, screen \"%s\", resolution %s, fps %d, aa %d, filter %d, fx %d, menu size %d%%, skip intro %d, no shell map %d, ui scaling %d, real units %d, steam %d, map download %d, log level %d, copy logs to \"%s\"",
          modes[g_pl.mode], g_pl.screen, g_pl.resw ? "chosen" : "native", g_pl.fps, g_pl.aa, g_pl.filter, g_pl.fx, g_pl.uiscale, g_pl.on[PL_SKIPINTRO],
          g_pl.on[PL_NOSHELL], g_pl.on[PL_UISCALE], g_pl.on[PL_REALISM], g_pl.on[PL_STEAM], g_pl.on[PL_MAPS], g_pl.level, g_pl.copyto);
}

/* which options the game exe knows: their names are strings inside it */
static void pl_detect(void)
{
    static const char *needle[HAS_N] = { "ZHO_BORDERLESS", "MaxRenderFps", "AnchoredUIScaling", "Steam.ini", "ZHO_NO_MAP_DOWNLOAD", "ZHO_HDTEX", "FXQuality", "UIScale", "ZHO_REALISM" };
    const pak *src = &g_self_pak; int k = pak_find(&g_self_pak, GAME_EXE);
    char kp[MAX_PATH], kv[32]; pak kept; BOOL use_kept = FALSE;
    if (best_kept(g_own_ver, kp, kv) && pak_open(&kept, kp)) {   /* a kept update: its game exe */
        int u = pak_find(&kept, GAME_EXE);
        if (u >= 0) { src = &kept; k = u; use_kept = TRUE; } else pak_close(&kept);
    }
    for (int i = 0; i < HAS_N; i++) g_has[i] = FALSE;
    enum { CH = 1 << 20, OV = 64 };
    uint8_t *buf = k >= 0 ? malloc(CH + OV) : NULL;
    if (buf) {
        uint64_t off = src->ent[k].data_off, left = src->ent[k].size; size_t keep = 0;
        while (left) {
            DWORD n = left > CH ? CH : (DWORD)left;
            if (!pak_read(src, off, buf + keep, n)) break;
            size_t have = keep + n;
            for (int i = 0; i < HAS_N; i++) {
                size_t nl = strlen(needle[i]) + 1;   /* a whole C string: "SetMaxRenderFps" or "ZHO_BORDERLESS_RECT" do not count */
                if (g_has[i]) continue;
                for (size_t p = 0; p + nl <= have; p++)
                    if (buf[p] == (uint8_t)needle[i][0] && !memcmp(buf + p, needle[i], nl)
                        && (p == 0 || !(isalnum(buf[p - 1]) || buf[p - 1] == '_' || buf[p - 1] == ':'))) { g_has[i] = TRUE; break; }
            }
            keep = have < OV ? have : OV;
            memmove(buf, buf + have - keep, keep);
            off += n; left -= n;
        }
        free(buf);
    }
    if (use_kept) pak_close(&kept);
    logf_("settings: game knows borderless %d, max fps %d, ui scaling %d, steam %d, map download %d, hd textures %d, fx quality %d, menu size %d, real units %d", g_has[HAS_BORDERLESS],
          g_has[HAS_MAXFPS], g_has[HAS_UISCALE], g_has[HAS_STEAM], g_has[HAS_MAPS], g_has[HAS_HDTEX], g_has[HAS_FX], g_has[HAS_UISCALEPCT], g_has[HAS_REALISM]);
}

/* the version the game will be: the newest kept update's, else ours; after a download the new one */
static const char *pl_version(void)
{
    static char v[32]; char p[MAX_PATH];
    if (g_fetch_done && g_fetch_result == 1) return g_rel.version;
    if (g_upd_pak.f) return g_upd_pak.ft.version;
    if (best_kept(g_own_ver, p, v)) return v;
    return g_own_ver;
}

/* ------------------------------------------------------------------------------------------- window */

#define PL_BG      RGB(10, 13, 18)
#define PL_PANEL   RGB(20, 26, 35)
#define PL_BORDER  RGB(64, 82, 104)
#define PL_GOLD    RGB(232, 178, 52)
#define PL_GOLD_DK RGB(150, 110, 30)
#define PL_TEXT    RGB(222, 222, 212)
#define PL_DIM     RGB(118, 122, 128)

enum { ID_TOGGLE = 100, ID_LEVEL = 120, ID_MODE = 125, ID_COPYTO = 130, ID_BROWSE, ID_OPENLOGS, ID_UPDATE,
       ID_SCREEN = 140, ID_RES, ID_FPS, ID_AA, ID_FILTER, ID_FX, ID_UISCALE,
       ID_FEEDBACK = 160, ID_FB_NAME, ID_FB_MSG };

static HWND g_pl_wnd, g_pl_edit;
static HFONT g_f_title, g_f_sub, g_f_body, g_f_label, g_f_button;
static HBRUSH g_b_bg, g_b_panel;
static int g_dpi = 96;
static int g_pl_result;             /* 1 play, 0 quit */
static char g_pl_shot[MAX_PATH];    /* test: picture of the window */
static int g_shot_stage;            /* test "update": 0 first picture, 1 waiting for the download */

typedef struct { const char *s; int x, y, w; BOOL gold; } pl_label;
static pl_label g_lab[24]; static int g_nlab;
static int g_hint_x, g_hint_y, g_hint_w, g_note_y;
static int g_fb_y, g_fb_x, g_fb_w, g_fb_btn_y;   /* the feedback section's text (g_fb_w 0: no feedback) */
static volatile LONG g_fb_state;          /* feedback: 0 nothing yet, 1 sending, 2 sent, 3 failed, 4 empty message */
static char g_upd_text[96]; static int g_upd_state;   /* 0 hidden, 1 busy/info, 2 can update */

static int S(int v) { return MulDiv(v, g_dpi, 96); }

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

static void label(const char *s, int x, int y, int w, BOOL gold)
{
    if (g_nlab < 24) { pl_label l = { s, x, y, w, gold }; g_lab[g_nlab++] = l; }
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
    text(dc, g_f_label, PL_DIM, 0, S(50), v, DT_RIGHT, cr.right - S(22));
    for (int i = 0; i < g_nlab; i++) {
        pl_label *l = &g_lab[i];
        if (l->gold) {
            text(dc, g_f_label, PL_GOLD, l->x, l->y, l->s, DT_LEFT, l->w);
            SIZE sz; SelectObject(dc, g_f_label); GetTextExtentPoint32A(dc, l->s, (int)strlen(l->s), &sz);
            fill(dc, l->x + sz.cx + S(10), l->y + S(9), l->w - sz.cx - S(10), S(1), PL_BORDER);
        } else text(dc, g_f_body, PL_TEXT, l->x, l->y, l->s, DT_LEFT, l->w);
    }
    SelectObject(dc, g_f_label); SetTextColor(dc, PL_DIM);
    RECT hr = { g_hint_x, g_hint_y, g_hint_x + g_hint_w, g_hint_y + S(34) };
    DrawTextA(dc, T->copyhint, -1, &hr, DT_LEFT | DT_WORDBREAK | DT_NOPREFIX);
    if (g_pl.mode == MODE_FULLSCREEN && g_nscr > 1) {
        RECT nr = { S(30), g_note_y, S(30) + S(400), g_note_y + S(20) };
        DrawTextA(dc, T->fullscreen_main, -1, &nr, DT_LEFT | DT_SINGLELINE | DT_NOPREFIX);
    }
    if (g_fb_w) {                /* feedback: the invitation, and the thanks once sent */
        SelectObject(dc, g_f_body); SetTextColor(dc, PL_TEXT);
        RECT fr = { g_fb_x, g_fb_y, g_fb_x + g_fb_w, g_fb_y + S(44) };
        DrawTextA(dc, T->fb_intro, -1, &fr, DT_LEFT | DT_WORDBREAK | DT_NOPREFIX);
        if (g_fb_state == 2 || g_fb_state == 1) {
            SelectObject(dc, g_f_label); SetTextColor(dc, PL_GOLD);
            RECT sr = { g_fb_x, g_fb_btn_y, g_fb_x + g_fb_w - S(180), g_fb_btn_y + S(28) };
            DrawTextA(dc, g_fb_state == 2 ? T->fb_sent : T->fb_sending, -1, &sr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
        }
    }
    EndPaint(h, &ps);
}

static BOOL seg_selected(int id)
{
    if (id >= ID_LEVEL && id < ID_LEVEL + 3) return g_pl.level == id - ID_LEVEL;
    if (id >= ID_MODE && id < ID_MODE + 3) return g_pl.mode == id - ID_MODE;
    return FALSE;
}

static void pl_draw_item(const DRAWITEMSTRUCT *d)
{
    HDC dc = d->hDC; RECT r = d->rcItem; int id = (int)d->CtlID;
    BOOL dis = (d->itemState & ODS_DISABLED) != 0, focus = (d->itemState & ODS_FOCUS) != 0;
    if (d->CtlType == ODT_COMBOBOX) {
        if ((int)d->itemID < 0) { FillRect(dc, &r, g_b_panel); return; }
        char s[128] = ""; SendMessageA(d->hwndItem, CB_GETLBTEXT, d->itemID, (LPARAM)s);
        BOOL field = (d->itemState & ODS_COMBOBOXEDIT) != 0, sel = (d->itemState & ODS_SELECTED) != 0 && !field;
        fill(dc, r.left, r.top, r.right - r.left, r.bottom - r.top, sel ? PL_GOLD : PL_PANEL);
        text(dc, g_f_body, sel ? PL_BG : (dis ? PL_DIM : PL_TEXT), r.left + S(6), r.top + (r.bottom - r.top - S(20)) / 2, s, DT_LEFT, r.right - r.left - S(8));
        if (field && focus) frame(dc, &r, PL_GOLD);
        return;
    }
    BOOL down = (d->itemState & ODS_SELECTED) != 0;
    FillRect(dc, &r, g_b_bg);
    char s[256]; GetWindowTextA(d->hwndItem, s, sizeof s);
    if (id >= ID_TOGGLE && id < ID_TOGGLE + PL_NTOGGLE) {
        int i = id - ID_TOGGLE, b = S(16), y = r.top + (r.bottom - r.top - b) / 2;
        RECT box = { r.left + S(8), y, r.left + S(8) + b, y + b };
        fill(dc, box.left, box.top, b, b, PL_PANEL);
        frame(dc, &box, dis ? PL_DIM : (focus ? PL_GOLD : PL_BORDER));
        if (g_pl.on[i] && !dis) fill(dc, box.left + S(4), box.top + S(4), b - S(8), b - S(8), PL_GOLD);
        char t[300]; snprintf(t, sizeof t, "%s%s", s, dis ? T->notyet : "");
        text(dc, g_f_body, dis ? PL_DIM : PL_TEXT, box.right + S(10), r.top + (r.bottom - r.top - S(20)) / 2, t, DT_LEFT, r.right - box.right);
    } else if ((id >= ID_LEVEL && id < ID_LEVEL + 3) || (id >= ID_MODE && id < ID_MODE + 3)) {
        BOOL sel = seg_selected(id) && !dis;
        fill(dc, r.left, r.top, r.right - r.left, r.bottom - r.top, sel ? PL_GOLD : PL_PANEL);
        frame(dc, &r, focus ? PL_TEXT : (sel ? PL_GOLD : PL_BORDER));
        text(dc, g_f_body, sel ? PL_BG : (dis ? PL_DIM : PL_TEXT), r.left, r.top + (r.bottom - r.top - S(20)) / 2, s, DT_CENTER, r.right - r.left);
    } else if (id == ID_UPDATE) {
        if (g_upd_state == 0) return;
        BOOL hot = g_upd_state == 2;
        fill(dc, r.left, r.top, r.right - r.left, r.bottom - r.top, hot ? (down ? PL_GOLD_DK : PL_GOLD) : PL_PANEL);
        frame(dc, &r, hot ? (focus ? PL_TEXT : PL_GOLD_DK) : PL_BORDER);
        text(dc, hot ? g_f_button : g_f_label, hot ? PL_BG : PL_TEXT, r.left, r.top + (r.bottom - r.top - S(20)) / 2, g_upd_text, DT_CENTER, r.right - r.left);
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

static HWND pl_button(HWND parent, int id, const char *lab, int x, int y, int w, int h)
{
    return CreateWindowExA(0, "BUTTON", lab, WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_OWNERDRAW,
                           x, y, w, h, parent, (HMENU)(INT_PTR)id, NULL, NULL);
}

static HWND pl_combo(HWND parent, int id, int x, int y, int w)
{
    return CreateWindowExA(0, "COMBOBOX", "", WS_CHILD | WS_VISIBLE | WS_TABSTOP | WS_VSCROLL | CBS_DROPDOWNLIST
                           | CBS_OWNERDRAWFIXED | CBS_HASSTRINGS, x, y, w, S(300), parent, (HMENU)(INT_PTR)id, NULL, NULL);
}

static void combo_fill(int id, const char *const *items, int n, int sel)
{
    HWND c = GetDlgItem(g_pl_wnd, id);
    SendMessageA(c, CB_RESETCONTENT, 0, 0);
    for (int i = 0; i < n; i++) SendMessageA(c, CB_ADDSTRING, 0, (LPARAM)items[i]);
    SendMessageA(c, CB_SETCURSEL, sel, 0);
}

/* the menu size slider (g_pl.uiscale, 50-100 in steps of 5): drawn like the rest, mouse and arrow keys */
static int sl_track_w(HWND h, int w) { return w - (IsWindowEnabled(h) ? S(56) : S(150)); }

static void sl_set(HWND h, int v)
{
    v = (v + 2) / 5 * 5;
    if (v < 50) v = 50;
    if (v > 100) v = 100;
    if (v != g_pl.uiscale) { g_pl.uiscale = v; InvalidateRect(h, NULL, FALSE); }
}

static void sl_from_x(HWND h, int x)
{
    RECT r; GetClientRect(h, &r);
    int tx = S(8), tw = sl_track_w(h, r.right) - S(16);
    if (tw < 1) return;
    sl_set(h, 50 + ((x - tx) * 50 + tw / 2) / tw);
}

static LRESULT CALLBACK sl_proc(HWND h, UINT m, WPARAM w, LPARAM l)
{
    switch (m) {
    case WM_PAINT: {
        PAINTSTRUCT ps; HDC dc = BeginPaint(h, &ps);
        RECT r; GetClientRect(h, &r);
        BOOL dis = !IsWindowEnabled(h), focus = GetFocus() == h;
        FillRect(dc, &r, g_b_bg);
        int tw = sl_track_w(h, r.right), cy = r.bottom / 2, th = S(6);
        RECT tr = { 0, cy - th / 2, tw, cy - th / 2 + th };
        fill(dc, tr.left, tr.top, tw, th, PL_PANEL);
        frame(dc, &tr, PL_BORDER);
        int span = tw - S(16), kx = S(8) + span * (g_pl.uiscale - 50) / 50;
        if (!dis) fill(dc, 1, tr.top + 1, kx, th - 2, PL_GOLD_DK);
        RECT kr = { kx - S(5), cy - S(11), kx + S(5), cy + S(11) };
        fill(dc, kr.left, kr.top, kr.right - kr.left, kr.bottom - kr.top, dis ? PL_PANEL : PL_GOLD);
        frame(dc, &kr, dis ? PL_DIM : (focus ? PL_TEXT : PL_GOLD_DK));
        char t[48];
        if (dis) snprintf(t, sizeof t, "%d%%%s", g_pl.uiscale, T->notyet); else snprintf(t, sizeof t, "%d%%", g_pl.uiscale);
        text(dc, g_f_body, dis ? PL_DIM : PL_TEXT, tw + S(10), cy - S(10), t, DT_LEFT, r.right - tw - S(10));
        EndPaint(h, &ps);
        return 0;
    }
    case WM_ERASEBKGND: return 1;
    case WM_GETDLGCODE: return DLGC_WANTARROWS;
    case WM_LBUTTONDOWN: SetFocus(h); SetCapture(h); sl_from_x(h, (short)LOWORD(l)); return 0;
    case WM_MOUSEMOVE: if (GetCapture() == h) sl_from_x(h, (short)LOWORD(l)); return 0;
    case WM_LBUTTONUP: if (GetCapture() == h) ReleaseCapture(); return 0;
    case WM_KEYDOWN:
        if (w == VK_LEFT || w == VK_DOWN) sl_set(h, g_pl.uiscale - 5);
        else if (w == VK_RIGHT || w == VK_UP) sl_set(h, g_pl.uiscale + 5);
        else if (w == VK_HOME) sl_set(h, 50);
        else if (w == VK_END) sl_set(h, 100);
        else break;
        return 0;
    case WM_SETFOCUS: case WM_KILLFOCUS: case WM_ENABLE: InvalidateRect(h, NULL, FALSE); break;
    }
    return DefWindowProcA(h, m, w, l);
}

/* the resolution list of the chosen screen; selects the saved one (else the screen's own) */
static void pl_fill_res(void)
{
    const pl_screen *s = pl_screen_of(g_pl.screen);
    pl_resolutions(s);
    HWND c = GetDlgItem(g_pl_wnd, ID_RES);
    SendMessageA(c, CB_RESETCONTENT, 0, 0);
    char t[96];
    int nw = s ? s->r.right - s->r.left : 0, nh = s ? s->r.bottom - s->r.top : 0, sel = 0;
    snprintf(t, sizeof t, T->native, nw, nh);
    SendMessageA(c, CB_ADDSTRING, 0, (LPARAM)t);
    for (int i = 0; i < g_nres; i++) {
        snprintf(t, sizeof t, "%d x %d", g_res[i].w, g_res[i].h);
        SendMessageA(c, CB_ADDSTRING, 0, (LPARAM)t);
        if (g_pl.resw == g_res[i].w && g_pl.resh == g_res[i].h) sel = i + 1;
    }
    if (g_pl.mode == MODE_BORDERLESS) sel = 0;
    SendMessageA(c, CB_SETCURSEL, sel, 0);
    EnableWindow(c, g_pl.mode != MODE_BORDERLESS);
}

static void pl_mode_changed(void)
{
    for (int i = 0; i < 3; i++) { HWND b = GetDlgItem(g_pl_wnd, ID_MODE + i); if (b) InvalidateRect(b, NULL, FALSE); }
    pl_fill_res();
    EnableWindow(GetDlgItem(g_pl_wnd, ID_SCREEN), g_pl.mode != MODE_FULLSCREEN || g_nscr < 2);
    InvalidateRect(g_pl_wnd, NULL, FALSE);
}

/* the Update button follows the update thread of launcher.c */
static void pl_update_state(void)
{
    int st; char t[96];
    if (!g_go_download) { st = 0; t[0] = 0; }
    else if (g_fetch_done) {
        st = 1;
        if (g_fetch_result == 1) snprintf(t, sizeof t, T->upd_done, g_rel.version);
        else if (g_fetch_result == -2) snprintf(t, sizeof t, "%s", T->upd_noanswer);
        else if (g_fetch_result == -1) snprintf(t, sizeof t, "%s", T->upd_failed);
        else snprintf(t, sizeof t, "%s", T->upd_none);
    } else if (g_downloading) { st = 1; snprintf(t, sizeof t, T->upd_dl, g_dl_bytes / 1048576.0); }
    else if (g_found && WaitForSingleObject(g_go_download, 0) == WAIT_TIMEOUT) { st = 2; snprintf(t, sizeof t, T->upd_found, g_rel.version); }
    else { st = 1; snprintf(t, sizeof t, "%s", T->upd_check); }
    if (st == g_upd_state && !strcmp(t, g_upd_text)) return;
    BOOL ver_changed = g_upd_state == 1 && g_fetch_done && g_fetch_result == 1 && strcmp(t, g_upd_text);
    g_upd_state = st; snprintf(g_upd_text, sizeof g_upd_text, "%s", t);
    HWND b = GetDlgItem(g_pl_wnd, ID_UPDATE);
    ShowWindow(b, st ? SW_SHOWNA : SW_HIDE);
    EnableWindow(b, st == 2);
    InvalidateRect(b, NULL, FALSE);
    if (ver_changed || (g_fetch_done && g_fetch_result == 1)) {
        char title[96]; snprintf(title, sizeof title, GAME_TITLE " %s", pl_version()); SetWindowTextA(g_pl_wnd, title);
        RECT hr; GetClientRect(g_pl_wnd, &hr); hr.bottom = S(76); InvalidateRect(g_pl_wnd, &hr, FALSE);
    }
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

/* the controls' values into g_pl */
static void pl_read_controls(void)
{
    GetWindowTextA(g_pl_edit, g_pl.copyto, sizeof g_pl.copyto);
    int si = (int)SendMessageA(GetDlgItem(g_pl_wnd, ID_SCREEN), CB_GETCURSEL, 0, 0);
    if (si >= 0 && si < g_nscr) snprintf(g_pl.screen, sizeof g_pl.screen, "%s", si == 0 ? "" : g_scr[si].dev);
    int ri = (int)SendMessageA(GetDlgItem(g_pl_wnd, ID_RES), CB_GETCURSEL, 0, 0);
    if (g_pl.mode != MODE_BORDERLESS) {
        if (ri > 0 && ri <= g_nres) { g_pl.resw = g_res[ri - 1].w; g_pl.resh = g_res[ri - 1].h; }
        else g_pl.resw = g_pl.resh = 0;
    }
    int v;
    if ((v = (int)SendMessageA(GetDlgItem(g_pl_wnd, ID_FPS), CB_GETCURSEL, 0, 0)) >= 0) g_pl.fps = v;
    if ((v = (int)SendMessageA(GetDlgItem(g_pl_wnd, ID_AA), CB_GETCURSEL, 0, 0)) >= 0) g_pl.aa = v;
    if ((v = (int)SendMessageA(GetDlgItem(g_pl_wnd, ID_FILTER), CB_GETCURSEL, 0, 0)) >= 0) g_pl.filter = v;
    if ((v = (int)SendMessageA(GetDlgItem(g_pl_wnd, ID_FX), CB_GETCURSEL, 0, 0)) >= 0) g_pl.fx = v;
}

static void pl_save_shot(HWND h, const char *file)
{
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
        FILE *f = fopen(file, "wb");
        if (f) { fwrite(&fh, sizeof fh, 1, f); fwrite(&bi, sizeof bi, 1, f); fwrite(px, 1, bytes, f); fclose(f); }
        logf_("settings: test picture %s", file);
    }
    free(px); DeleteObject(bmp); DeleteDC(mdc); ReleaseDC(h, wdc);
}

/* --------------------------------------------------------------------------------------- feedback */
/* A message plus the logs to the mod's Discord channel (a webhook). The webhook is never in the public source:
 * mod\tools.ps1 writes it XOR-masked into zho_feedback.h next to the built tools; without one there is no button.
 * Test runs (ZHO_TEST=1) may point it elsewhere with ZHO_FEEDBACK_URL (a local server). */
#ifdef ZHO_FEEDBACK_H
#include "zho_feedback.h"
#else
#define ZHO_FEEDBACK_LEN 0
static const unsigned char ZHO_FEEDBACK_URL[] = { 0 };
#endif

#define FB_FILE_MAX  (3u << 20)   /* the newest 3 MB of each log */
#define FB_TOTAL_MAX (8u << 20)   /* Discord takes 10 MB per message */
#define WM_FB_DONE   (WM_APP + 7)

static HWND g_fb_wnd, g_fb_name_ed, g_fb_msg_ed;
static HANDLE g_fb_thread;
static char g_fb_name[192], g_fb_text[24576];   /* UTF-8 */
static char g_fb_list[400];               /* the files that go along, for the window */

static const char *FB_FILES[] = { "launcher.log", "Logs\\game.log", "Logs\\game-prev.log", "ReleaseCrashInfo.txt",
                                  "ReleaseCrashInfoPrev.txt", "zho-files.log", "Options.ini", "Launcher.ini", "Steam.ini" };

static const char *fb_url(void)
{
    static char u[600];
    if (env_is("ZHO_TEST", "1") && GetEnvironmentVariableA("ZHO_FEEDBACK_URL", u, sizeof u) && u[0]) { g_allow_http = TRUE; return u; }
    int n = ZHO_FEEDBACK_LEN;
    if (n <= 0 || n >= (int)sizeof u) return NULL;
    for (int i = 0; i < n; i++) u[i] = (char)(ZHO_FEEDBACK_URL[i] ^ ZHO_FEEDBACK_URL[n]);
    u[n] = 0;
    return u;
}

static uint64_t fb_size(const char *rel)
{
    char p[MAX_PATH]; snprintf(p, sizeof p, "%s\\%s", g_saves, rel);
    WIN32_FILE_ATTRIBUTE_DATA a;
    if (!GetFileAttributesExA(p, GetFileExInfoStandard, &a) || (a.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) return 0;
    return ((uint64_t)a.nFileSizeHigh << 32) | a.nFileSizeLow;
}

static const char *fb_base(const char *rel) { const char *b = strrchr(rel, '\\'); return b ? b + 1 : rel; }

typedef struct { char *d; size_t n, cap; BOOL bad; } fb_buf;

static void fb_add(fb_buf *b, const void *p, size_t n)
{
    if (b->bad) return;
    if (b->n + n + 1 > b->cap) {
        size_t c = b->cap ? b->cap * 2 : 65536;
        while (c < b->n + n + 1) c *= 2;
        char *d = realloc(b->d, c); if (!d) { b->bad = TRUE; return; }
        b->d = d; b->cap = c;
    }
    memcpy(b->d + b->n, p, n); b->n += n; b->d[b->n] = 0;
}

static void fb_adds(fb_buf *b, const char *s) { fb_add(b, s, strlen(s)); }

static void fb_json(fb_buf *b, const char *s)
{
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s; char e[8];
        if (c == '"' || c == '\\') { e[0] = '\\'; e[1] = (char)c; fb_add(b, e, 2); }
        else if (c == '\n') fb_adds(b, "\\n");
        else if (c == '\t') fb_adds(b, "\\t");
        else if (c < 0x20) { if (c != '\r') { snprintf(e, sizeof e, "\\u%04x", c); fb_adds(b, e); } }
        else fb_add(b, &c, 1);
    }
}

static void fb_part(fb_buf *b, const char *bnd, int i, const char *name)
{
    char h[300];
    snprintf(h, sizeof h, "--%s\r\nContent-Disposition: form-data; name=\"files[%d]\"; filename=\"%s\"\r\n"
             "Content-Type: text/plain\r\n\r\n", bnd, i, name);
    fb_adds(b, h);
}

/* the newest max bytes of <profile>\rel into b; the bytes added */
static size_t fb_file(fb_buf *b, const char *rel, size_t max)
{
    char p[MAX_PATH]; snprintf(p, sizeof p, "%s\\%s", g_saves, rel);
    HANDLE f = CreateFileA(p, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, OPEN_EXISTING, 0, NULL);
    if (f == INVALID_HANDLE_VALUE) return 0;
    LARGE_INTEGER sz; size_t added = 0;
    if (GetFileSizeEx(f, &sz)) {
        if ((uint64_t)sz.QuadPart > max) {
            char note[96]; snprintf(note, sizeof note, "[... the first %llu KB are left out ...]\n", (unsigned long long)((sz.QuadPart - max) / 1024));
            fb_adds(b, note);
            LARGE_INTEGER at; at.QuadPart = sz.QuadPart - max; SetFilePointerEx(f, at, NULL, FILE_BEGIN);
        }
        char buf[65536]; DWORD got;
        while (added < max && ReadFile(f, buf, sizeof buf, &got, NULL) && got) {
            if (added + got > max) got = (DWORD)(max - added);
            fb_add(b, buf, got); added += got;
        }
    }
    CloseHandle(f);
    return added;
}

static DWORD WINAPI fb_thread(void *arg)
{
    (void)arg;
    const char *url = fb_url();
    fb_buf b = { 0 };
    char bnd[48]; snprintf(bnd, sizeof bnd, "zhofeedback%08lx%08lx", GetTickCount(), GetCurrentProcessId());
    /* the text: Discord takes 2000 characters; a longer message goes along as message.txt */
    size_t ml = strlen(g_fb_text), cut = ml;
    if (cut > 1500) { cut = 1500; while (cut && ((unsigned char)g_fb_text[cut] & 0xC0) == 0x80) cut--; }
    char head[300];
    snprintf(head, sizeof head, "**Feedback**, version %s%s%s\n", pl_version(), g_fb_name[0] ? ", from " : "", g_fb_name);
    fb_adds(&b, "--"); fb_adds(&b, bnd);
    fb_adds(&b, "\r\nContent-Disposition: form-data; name=\"payload_json\"\r\nContent-Type: application/json\r\n\r\n"
                "{\"username\":\"ZH Online feedback\",\"allowed_mentions\":{\"parse\":[]},\"content\":\"");
    fb_json(&b, head);
    char *msg = malloc(cut + 1);
    if (msg) { memcpy(msg, g_fb_text, cut); msg[cut] = 0; fb_json(&b, msg); free(msg); }
    if (cut < ml) fb_json(&b, "\n(the whole message is in message.txt)");
    fb_adds(&b, "\"}\r\n");
    int nf = 0; size_t total = 0;
    if (cut < ml) { fb_part(&b, bnd, nf++, "message.txt"); fb_add(&b, g_fb_text, ml); fb_adds(&b, "\r\n"); }
    for (int i = 0; i < (int)(sizeof FB_FILES / sizeof *FB_FILES) && nf < 10; i++) {
        if (!fb_size(FB_FILES[i]) || total + 4096 > FB_TOTAL_MAX) continue;
        size_t room = FB_TOTAL_MAX - total;
        fb_part(&b, bnd, nf++, fb_base(FB_FILES[i]));
        total += fb_file(&b, FB_FILES[i], room < FB_FILE_MAX ? room : FB_FILE_MAX);
        fb_adds(&b, "\r\n");
    }
    fb_adds(&b, "--"); fb_adds(&b, bnd); fb_adds(&b, "--\r\n");
    DWORD code = 0;
    if (url && !b.bad) {
        char ct[96]; snprintf(ct, sizeof ct, "multipart/form-data; boundary=%s", bnd);
        code = http_post(url, ct, b.d, (DWORD)b.n, 30000);
    }
    BOOL ok = code >= 200 && code < 300;
    logf_("feedback: %s (%d files, %u KB, answer %lu)", ok ? "sent" : "NOT sent", nf, (unsigned)(b.n / 1024), code);
    free(b.d);
    g_fb_state = ok ? 2 : 3;
    HWND w = g_fb_wnd;
    if (w) PostMessageA(w, WM_FB_DONE, ok, 0);
    if (g_pl_wnd) InvalidateRect(g_pl_wnd, NULL, FALSE);
    return 0;
}

static void fb_send(void)
{
    if (g_fb_state == 1) return;
    wchar_t wn[64], wm[8192];
    GetWindowTextW(g_fb_name_ed, wn, 64); GetWindowTextW(g_fb_msg_ed, wm, 8192);
    if (!WideCharToMultiByte(CP_UTF8, 0, wn, -1, g_fb_name, sizeof g_fb_name, NULL, NULL)) g_fb_name[0] = 0;
    if (!WideCharToMultiByte(CP_UTF8, 0, wm, -1, g_fb_text, sizeof g_fb_text, NULL, NULL)) g_fb_text[0] = 0;
    const char *p = g_fb_text; while (*p == ' ' || *p == '\r' || *p == '\n' || *p == '\t') p++;
    if (!*p) { g_fb_state = 4; InvalidateRect(g_fb_wnd, NULL, FALSE); SetFocus(g_fb_msg_ed); return; }
    g_fb_state = 1;
    EnableWindow(GetDlgItem(g_fb_wnd, IDOK), FALSE);
    InvalidateRect(g_fb_wnd, NULL, FALSE);
    if (g_fb_thread) CloseHandle(g_fb_thread);
    g_fb_thread = CreateThread(NULL, 0, fb_thread, NULL, 0, NULL);
    if (!g_fb_thread) { g_fb_state = 3; EnableWindow(GetDlgItem(g_fb_wnd, IDOK), TRUE); }
}

static LRESULT CALLBACK fb_proc(HWND h, UINT m, WPARAM w, LPARAM l)
{
    switch (m) {
    case WM_PAINT: {
        PAINTSTRUCT ps; HDC dc = BeginPaint(h, &ps);
        RECT cr; GetClientRect(h, &cr);
        FillRect(dc, &cr, g_b_bg);
        int x = S(20), wdt = cr.right - S(40);
        text(dc, g_f_label, PL_GOLD, x, S(16), T->feedback, DT_LEFT, wdt);
        SIZE sz; SelectObject(dc, g_f_label); GetTextExtentPoint32A(dc, T->feedback, (int)strlen(T->feedback), &sz);
        fill(dc, x + sz.cx + S(10), S(25), wdt - sz.cx - S(10), S(1), PL_BORDER);
        SelectObject(dc, g_f_body); SetTextColor(dc, PL_TEXT); SetBkMode(dc, TRANSPARENT);
        RECT ir = { x, S(42), x + wdt, S(86) };
        DrawTextA(dc, T->fb_intro, -1, &ir, DT_LEFT | DT_WORDBREAK | DT_NOPREFIX);
        text(dc, g_f_body, PL_TEXT, x, S(94), T->fb_name, DT_LEFT, wdt);
        text(dc, g_f_body, PL_TEXT, x, S(154), T->fb_msg, DT_LEFT, wdt);
        char fl[600]; snprintf(fl, sizeof fl, T->fb_files, g_fb_list);
        SelectObject(dc, g_f_label); SetTextColor(dc, PL_DIM);
        RECT fr = { x, S(336), x + wdt, S(372) };
        DrawTextA(dc, fl, -1, &fr, DT_LEFT | DT_WORDBREAK | DT_NOPREFIX);
        const char *st = g_fb_state == 1 ? T->fb_sending : g_fb_state == 3 ? T->fb_failed : g_fb_state == 4 ? T->fb_empty : "";
        RECT sr = { x, S(380), cr.right - S(20) - S(150) - S(10) - S(130) - S(10), S(418) };
        SetTextColor(dc, g_fb_state == 1 ? PL_GOLD : RGB(230, 90, 70));
        DrawTextA(dc, st, -1, &sr, DT_LEFT | DT_WORDBREAK | DT_NOPREFIX);
        EndPaint(h, &ps);
        return 0;
    }
    case WM_ERASEBKGND: return 1;
    case WM_DRAWITEM: pl_draw_item((const DRAWITEMSTRUCT *)l); return TRUE;
    case WM_CTLCOLOREDIT:
        SetTextColor((HDC)w, PL_TEXT); SetBkColor((HDC)w, PL_PANEL); return (LRESULT)g_b_panel;
    case WM_COMMAND:
        if (LOWORD(w) == IDOK) { fb_send(); return 0; }
        if (LOWORD(w) == IDCANCEL) { DestroyWindow(h); return 0; }
        break;
    case WM_FB_DONE:
        if (w) { DestroyWindow(h); return 0; }
        EnableWindow(GetDlgItem(h, IDOK), TRUE); InvalidateRect(h, NULL, FALSE);
        return 0;
    case WM_CLOSE: DestroyWindow(h); return 0;
    case WM_DESTROY:
        g_fb_wnd = NULL;
        EnableWindow(g_pl_wnd, TRUE); SetActiveWindow(g_pl_wnd);
        InvalidateRect(g_pl_wnd, NULL, FALSE);
        return 0;
    }
    return DefWindowProcA(h, m, w, l);
}

static void fb_open(void)
{
    if (g_fb_wnd) return;
    g_fb_list[0] = 0;
    for (int i = 0; i < (int)(sizeof FB_FILES / sizeof *FB_FILES); i++) {
        if (!fb_size(FB_FILES[i])) continue;
        size_t n = strlen(g_fb_list);
        snprintf(g_fb_list + n, sizeof g_fb_list - n, "%s%s", n ? ", " : "", fb_base(FB_FILES[i]));
    }
    if (g_fb_state != 1) g_fb_state = 0;
    int cw = S(560), ch = S(430);
    RECT wr = { 0, 0, cw, ch }; DWORD style = WS_POPUP | WS_CAPTION | WS_SYSMENU;
    AdjustWindowRect(&wr, style, FALSE);
    RECT pr; GetWindowRect(g_pl_wnd, &pr);
    int ww = wr.right - wr.left, wh = wr.bottom - wr.top;
    char title[96]; snprintf(title, sizeof title, GAME_TITLE " - %s", T->feedback);
    g_fb_wnd = CreateWindowExA(WS_EX_DLGMODALFRAME, "ZhoFeedback", title, style, pr.left + (pr.right - pr.left - ww) / 2,
                               pr.top + (pr.bottom - pr.top - wh) / 2, ww, wh, g_pl_wnd, NULL, GetModuleHandleA(NULL), NULL);
    if (!g_fb_wnd) return;
    int x = S(20), w = cw - S(40);
    g_fb_name_ed = CreateWindowExW(0, L"EDIT", L"", WS_CHILD | WS_VISIBLE | WS_TABSTOP | WS_BORDER | ES_AUTOHSCROLL,
                                   x, S(116), S(280), S(28), g_fb_wnd, (HMENU)ID_FB_NAME, NULL, NULL);
    g_fb_msg_ed = CreateWindowExW(0, L"EDIT", L"", WS_CHILD | WS_VISIBLE | WS_TABSTOP | WS_BORDER | WS_VSCROLL | ES_MULTILINE
                                  | ES_WANTRETURN | ES_AUTOVSCROLL, x, S(176), w, S(150), g_fb_wnd, (HMENU)ID_FB_MSG, NULL, NULL);
    SendMessageW(g_fb_name_ed, EM_LIMITTEXT, 40, 0);
    SendMessageW(g_fb_msg_ed, EM_LIMITTEXT, 8000, 0);
    pl_button(g_fb_wnd, IDCANCEL, T->fb_cancel, cw - S(20) - S(150) - S(10) - S(130), S(380), S(130), S(38));
    HWND send = pl_button(g_fb_wnd, IDOK, T->fb_send, cw - S(20) - S(150), S(380), S(150), S(38));
    if (g_fb_state == 1) EnableWindow(send, FALSE);
    for (HWND c = GetWindow(g_fb_wnd, GW_CHILD); c; c = GetWindow(c, GW_HWNDNEXT)) SendMessageA(c, WM_SETFONT, (WPARAM)g_f_body, FALSE);
    SendMessageW(g_fb_name_ed, EM_SETMARGINS, EC_LEFTMARGIN | EC_RIGHTMARGIN, MAKELPARAM(S(6), S(6)));
    SendMessageW(g_fb_msg_ed, EM_SETMARGINS, EC_LEFTMARGIN | EC_RIGHTMARGIN, MAKELPARAM(S(6), S(6)));
    EnableWindow(g_pl_wnd, FALSE);
    if (g_pl_shot[0]) {          /* test: off-screen like the main window */
        SetWindowPos(g_fb_wnd, NULL, -10000 - ww, 0, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE);
        ShowWindow(g_fb_wnd, SW_SHOWNOACTIVATE);
    } else { ShowWindow(g_fb_wnd, SW_SHOWNORMAL); SetFocus(g_fb_msg_ed); }
}

static LRESULT CALLBACK pl_proc(HWND h, UINT m, WPARAM w, LPARAM l)
{
    switch (m) {
    case WM_PAINT: pl_paint(h); return 0;
    case WM_ERASEBKGND: return 1;
    case WM_DRAWITEM: pl_draw_item((const DRAWITEMSTRUCT *)l); return TRUE;
    case WM_MEASUREITEM: ((MEASUREITEMSTRUCT *)l)->itemHeight = S(22); return TRUE;
    case WM_CTLCOLORSTATIC:
        SetTextColor((HDC)w, PL_TEXT); SetBkColor((HDC)w, PL_BG); return (LRESULT)g_b_bg;
    case WM_CTLCOLOREDIT: case WM_CTLCOLORLISTBOX:
        SetTextColor((HDC)w, PL_TEXT); SetBkColor((HDC)w, PL_PANEL); return (LRESULT)g_b_panel;
    case WM_COMMAND: {
        int id = LOWORD(w), code = HIWORD(w);
        if (id == ID_SCREEN && code == CBN_SELCHANGE) {
            int si = (int)SendMessageA((HWND)l, CB_GETCURSEL, 0, 0);
            if (si >= 0 && si < g_nscr) snprintf(g_pl.screen, sizeof g_pl.screen, "%s", si == 0 ? "" : g_scr[si].dev);
            pl_fill_res();
            return 0;
        }
        if (code != BN_CLICKED && id != IDOK && id != IDCANCEL) break;
        if (id >= ID_TOGGLE && id < ID_TOGGLE + PL_NTOGGLE) { g_pl.on[id - ID_TOGGLE] ^= 1; InvalidateRect((HWND)l, NULL, FALSE); }
        else if (id >= ID_LEVEL && id < ID_LEVEL + 3) {
            g_pl.level = id - ID_LEVEL;
            for (int i = 0; i < 3; i++) InvalidateRect(GetDlgItem(h, ID_LEVEL + i), NULL, FALSE);
        }
        else if (id >= ID_MODE && id < ID_MODE + 3) { g_pl.mode = id - ID_MODE; pl_mode_changed(); }
        else if (id == ID_UPDATE) { if (g_go_download && g_found) { SetEvent(g_go_download); pl_update_state(); } }
        else if (id == ID_BROWSE) pl_browse();
        else if (id == ID_OPENLOGS) pl_open_logs();
        else if (id == ID_FEEDBACK) fb_open();
        else if (id == IDOK) {
            pl_read_controls();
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
        if (w == 2) { pl_update_state(); return 0; }
        if (w == 1 && g_pl_shot[0]) {
            char act[16] = ""; GetEnvironmentVariableA("ZHO_PRELAUNCH_SHOT_ACTION", act, sizeof act);
            if (!_stricmp(act, "feedback")) {   /* test: open the feedback window, fill it in, send, picture each step */
                char f2[MAX_PATH + 16]; int bl = (int)(strlen(g_pl_shot) > 4 ? strlen(g_pl_shot) - 4 : strlen(g_pl_shot));
                if (g_shot_stage == 0) {
                    pl_save_shot(h, g_pl_shot);
                    if (!fb_url()) { KillTimer(h, 1); g_pl_result = 0; DestroyWindow(h); return 0; }
                    fb_open();
                    SetWindowTextW(g_fb_name_ed, L"Test");
                    SetWindowTextW(g_fb_msg_ed, L"Test from the pre-launcher: \u00e9\u00eb \"quotes\" and a\r\nsecond line.");
                    g_shot_stage = 2; return 0;
                }
                if (g_shot_stage == 2) {
                    snprintf(f2, sizeof f2, "%.*s-dialog.bmp", bl, g_pl_shot); pl_save_shot(g_fb_wnd, f2);
                    fb_send(); g_shot_stage = 3; return 0;
                }
                if (g_fb_state == 1 && GetTickCount() - (DWORD)GetWindowLongPtrA(h, GWLP_USERDATA) < 90000) return 0;
                if (g_fb_wnd) {
                    RedrawWindow(g_fb_wnd, NULL, NULL, RDW_INVALIDATE | RDW_UPDATENOW);
                    snprintf(f2, sizeof f2, "%.*s-dialog2.bmp", bl, g_pl_shot); pl_save_shot(g_fb_wnd, f2);
                    DestroyWindow(g_fb_wnd);
                }
                RedrawWindow(h, NULL, NULL, RDW_INVALIDATE | RDW_UPDATENOW | RDW_ALLCHILDREN);
                snprintf(f2, sizeof f2, "%.*s-sent.bmp", bl, g_pl_shot); pl_save_shot(h, f2);
                KillTimer(h, 1); g_pl_result = 0; DestroyWindow(h); return 0;
            }
            if (g_shot_stage == 0) {
                pl_save_shot(h, g_pl_shot);
                if (!_stricmp(act, "update")) {
                    g_shot_stage = 1;
                    if (g_go_download) SetEvent(g_go_download);
                    return 0;
                }
            } else {
                if (!g_fetch_done && GetTickCount() - (DWORD)GetWindowLongPtrA(h, GWLP_USERDATA) < 120000) return 0;
                pl_update_state(); UpdateWindow(h);
                char f2[MAX_PATH + 16]; snprintf(f2, sizeof f2, "%.*s-updated.bmp", (int)(strlen(g_pl_shot) > 4 ? strlen(g_pl_shot) - 4 : strlen(g_pl_shot)), g_pl_shot);
                pl_save_shot(h, f2);
            }
            KillTimer(h, 1);
            if (!_stricmp(act, "play") || !_stricmp(act, "update")) { pl_read_controls(); g_pl_result = 1; }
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
    g_f_button = pl_font("Arial", 16, FW_BOLD);
    g_b_bg = CreateSolidBrush(PL_BG); g_b_panel = CreateSolidBrush(PL_PANEL);

    WNDCLASSA wc; memset(&wc, 0, sizeof wc);
    wc.lpfnWndProc = pl_proc; wc.hInstance = GetModuleHandleA(NULL); wc.lpszClassName = "ZhoPrelaunch";
    wc.hCursor = LoadCursor(NULL, IDC_ARROW); wc.hbrBackground = g_b_bg;
    wc.hIcon = LoadIconA(GetModuleHandleA(NULL), MAKEINTRESOURCEA(1));
    if (!wc.hIcon) wc.hIcon = LoadIcon(NULL, IDI_APPLICATION);
    RegisterClassA(&wc);
    WNDCLASSA sc; memset(&sc, 0, sizeof sc);
    sc.lpfnWndProc = sl_proc; sc.hInstance = wc.hInstance; sc.lpszClassName = "ZhoSlider"; sc.hCursor = LoadCursor(NULL, IDC_HAND);
    RegisterClassA(&sc);
    WNDCLASSA fc; memset(&fc, 0, sizeof fc);
    fc.lpfnWndProc = fb_proc; fc.hInstance = wc.hInstance; fc.lpszClassName = "ZhoFeedback"; fc.hCursor = LoadCursor(NULL, IDC_ARROW);
    fc.hIcon = wc.hIcon;
    RegisterClassA(&fc);

    /* two columns: display on the left, online and logging on the right */
    int cw = S(900), row = S(28), crow = S(36), top = S(76) + S(16);
    int lx = S(22), lw = S(420), ctl_x = lx + S(130), ctl_w = lw - S(130);
    int rx = S(472), rw = cw - rx - S(22);
    g_nlab = 0;
    int y = top;
    label(T->display, lx, y, lw, TRUE); y += S(28);
    int y_mode = y; label(T->mode, lx + S(8), y + S(5), S(120), FALSE); y += crow;
    int y_scr = y; label(T->screen, lx + S(8), y + S(5), S(120), FALSE); y += crow;
    int y_res = y; label(T->resolution, lx + S(8), y + S(5), S(120), FALSE); y += crow;
    int y_fps = y; label(T->fps, lx + S(8), y + S(5), S(120), FALSE); y += crow;
    int y_aa = y; label(T->aa, lx + S(8), y + S(5), S(120), FALSE); y += crow;
    int y_flt = y; label(T->filter, lx + S(8), y + S(5), S(120), FALSE); y += crow;
    int y_fx = y; label(T->fx, lx + S(8), y + S(5), S(120), FALSE); y += crow;
    int y_ui = y; label(T->menusize, lx + S(8), y + S(5), S(120), FALSE); y += crow;
    g_note_y = y; y += S(20);
    int ty[PL_NTOGGLE];
    for (int i = PL_SKIPINTRO; i <= PL_REALISM; i++) { ty[i] = y; y += row; }
    int left_end = y;

    y = top;
    label(T->online, rx, y, rw, TRUE); y += S(28);
    for (int i = PL_STEAM; i <= PL_MAPS; i++) { ty[i] = y; y += row; }
    y += S(12);
    label(T->logging, rx, y, rw, TRUE); y += S(28);
    int y_level = y; label(T->level, rx + S(8), y + S(5), S(110), FALSE); y += crow + S(4);
    label(T->copyto, rx + S(8), y, rw - S(8), FALSE); y += S(24);
    int y_edit = y; y += S(36);
    g_hint_x = rx + S(8); g_hint_y = y; g_hint_w = rw - S(8) - S(130);
    int y_open = y; y += S(44);
    BOOL has_fb = fb_url() != NULL;
    if (has_fb) {
        label(T->feedback, rx, y, rw, TRUE); y += S(28);
        g_fb_x = rx + S(8); g_fb_y = y; g_fb_w = rw - S(8); y += S(46);
        g_fb_btn_y = y; y += S(36);
    } else g_fb_w = 0;
    int right_end = y;

    y = (left_end > right_end ? left_end : right_end) + S(16);
    ty[PL_SHOWSTART] = y + (S(42) - row) / 2;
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
    SetWindowLongPtrA(g_pl_wnd, GWLP_USERDATA, (LONG_PTR)GetTickCount());

    /* display */
    if (g_pl.mode == MODE_BORDERLESS && !g_has[HAS_BORDERLESS]) g_pl.mode = MODE_FULLSCREEN;
    /* two buttons: exclusive fullscreen is gone (it kept getting lost on some PCs; borderless looks the same).
       The button ids stay ID_MODE + mode. MODE_FULLSCREEN only remains for a game too old for borderless. */
    const int shown[2] = { MODE_BORDERLESS, MODE_WINDOW };
    const char *md[2] = { T->borderless, T->window };
    int sw = (ctl_w + 1) / 2;
    for (int i = 0; i < 2; i++) {
        HWND b = pl_button(g_pl_wnd, ID_MODE + shown[i], md[i], ctl_x + i * (sw - 1), y_mode, i == 1 ? ctl_w - (sw - 1) : sw, S(28));
        if (shown[i] == MODE_BORDERLESS && !g_has[HAS_BORDERLESS]) EnableWindow(b, FALSE);
    }
    pl_combo(g_pl_wnd, ID_SCREEN, ctl_x, y_scr, ctl_w);
    pl_combo(g_pl_wnd, ID_RES, ctl_x, y_res, ctl_w);
    pl_combo(g_pl_wnd, ID_FPS, ctl_x, y_fps, ctl_w);
    pl_combo(g_pl_wnd, ID_AA, ctl_x, y_aa, ctl_w);
    pl_combo(g_pl_wnd, ID_FILTER, ctl_x, y_flt, ctl_w);
    HWND fxc = pl_combo(g_pl_wnd, ID_FX, ctl_x, y_fx, ctl_w);
    {
        static char names[8][96]; const char *items[8]; int sel = 0;
        for (int i = 0; i < g_nscr; i++) {
            snprintf(names[i], sizeof names[i], T->screen_item, i + 1, (int)(g_scr[i].r.right - g_scr[i].r.left),
                     (int)(g_scr[i].r.bottom - g_scr[i].r.top), g_scr[i].main ? T->mainscreen : "");
            items[i] = names[i];
            if (g_pl.screen[0] && !_stricmp(g_scr[i].dev, g_pl.screen)) sel = i;
        }
        combo_fill(ID_SCREEN, items, g_nscr, sel);
    }
    if (g_has[HAS_MAXFPS]) combo_fill(ID_FPS, T->fps_new, 6, g_pl.fps);
    else combo_fill(ID_FPS, T->fps_old, 2, g_pl.fps);
    combo_fill(ID_AA, T->aa_items, 4, g_pl.aa);
    combo_fill(ID_FILTER, T->filter_items, 6, g_pl.filter);
    combo_fill(ID_FX, T->fx_items, 3, g_pl.fx);
    if (!g_has[HAS_FX]) EnableWindow(fxc, FALSE);
    HWND slc = CreateWindowExA(0, "ZhoSlider", "", WS_CHILD | WS_VISIBLE | WS_TABSTOP, ctl_x, y_ui, ctl_w, S(28),
                               g_pl_wnd, (HMENU)ID_UISCALE, NULL, NULL);
    if (!g_has[HAS_UISCALEPCT]) EnableWindow(slc, FALSE);

    const char *lab[PL_NTOGGLE] = { T->skipintro, T->noshell, T->uiscale, T->hdtex, T->realunits, T->steam, T->maps, T->showstart };
    const int need[PL_NTOGGLE] = { -1, -1, HAS_UISCALE, HAS_HDTEX, HAS_REALISM, HAS_STEAM, HAS_MAPS, -1 };
    for (int i = 0; i < PL_NTOGGLE; i++) {
        int x = i >= PL_STEAM && i <= PL_MAPS ? rx : lx, w = i == PL_SHOWSTART ? S(560) : (i >= PL_STEAM && i <= PL_MAPS ? rw : lw);
        HWND b = pl_button(g_pl_wnd, ID_TOGGLE + i, lab[i], x, ty[i], w, row);
        if (need[i] >= 0 && !g_has[need[i]]) EnableWindow(b, FALSE);
    }
    /* logging */
    const char *lv[3] = { T->off, T->normal, T->detail };
    int lsw = (rw - S(118) + 2) / 3;
    for (int i = 0; i < 3; i++) pl_button(g_pl_wnd, ID_LEVEL + i, lv[i], rx + S(118) + i * (lsw - 1), y_level, lsw, S(28));
    g_pl_edit = CreateWindowExA(0, "EDIT", g_pl.copyto, WS_CHILD | WS_VISIBLE | WS_TABSTOP | WS_BORDER | ES_AUTOHSCROLL,
                                rx + S(8), y_edit, rw - S(8) - S(48), S(28), g_pl_wnd, (HMENU)ID_COPYTO, NULL, NULL);
    pl_button(g_pl_wnd, ID_BROWSE, "...", rx + rw - S(42), y_edit, S(42), S(28));
    pl_button(g_pl_wnd, ID_OPENLOGS, T->openlogs, rx + rw - S(120), y_open, S(120), S(28));
    if (has_fb) pl_button(g_pl_wnd, ID_FEEDBACK, T->fb_button, rx + rw - S(170), g_fb_btn_y, S(170), S(28));
    /* header: the Update button */
    HWND ub = pl_button(g_pl_wnd, ID_UPDATE, "", cw - S(22) - S(250), S(12), S(250), S(32));
    ShowWindow(ub, SW_HIDE);
    /* footer */
    pl_button(g_pl_wnd, IDCANCEL, T->quit, cw - S(22) - S(200) - S(12) - S(150), btn_y, S(150), S(42));
    HWND play = pl_button(g_pl_wnd, IDOK, T->play, cw - S(22) - S(200), btn_y, S(200), S(42));
    for (HWND c = GetWindow(g_pl_wnd, GW_CHILD); c; c = GetWindow(c, GW_HWNDNEXT)) SendMessageA(c, WM_SETFONT, (WPARAM)g_f_body, FALSE);
    SendMessageA(g_pl_edit, EM_SETMARGINS, EC_LEFTMARGIN | EC_RIGHTMARGIN, MAKELPARAM(S(6), S(6)));
    pl_mode_changed();
    pl_update_state();
    SetTimer(g_pl_wnd, 2, 250, NULL);

    if (g_pl_shot[0]) {          /* test: off-screen, never the focus */
        SetWindowPos(g_pl_wnd, NULL, -10000 - ww, 0, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE);
        ShowWindow(g_pl_wnd, SW_SHOWNOACTIVATE);
        SetTimer(g_pl_wnd, 1, 1500, NULL);
    } else {
        ShowWindow(g_pl_wnd, SW_SHOWNORMAL);
        SetForegroundWindow(g_pl_wnd);
        SetFocus(play);
    }
    g_pl_result = 0;
    MSG msg;
    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        if (msg.message == WM_KEYDOWN && msg.wParam == VK_RETURN && msg.hwnd != g_pl_edit) {
            HWND f = GetFocus();
            int id = f ? GetDlgCtrlID(f) : 0;
            char cls[16] = ""; if (f) GetClassNameA(f, cls, sizeof cls);
            if (f && GetParent(f) == g_pl_wnd && id != IDOK && id != IDCANCEL && id != ID_UPDATE && id != ID_FEEDBACK && _stricmp(cls, "ComboBox")) {
                SendMessageA(g_pl_wnd, WM_COMMAND, IDOK, 0); continue;
            }
        }
        if (g_fb_wnd && IsDialogMessageW(g_fb_wnd, &msg)) continue;
        if (!IsDialogMessageW(g_pl_wnd, &msg)) { TranslateMessage(&msg); DispatchMessageW(&msg); }
    }
    g_pl_wnd = NULL;
    if (g_fb_thread) {           /* a message still on its way: let it arrive */
        WaitForSingleObject(g_fb_thread, 60000); CloseHandle(g_fb_thread); g_fb_thread = NULL;
    }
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

/* Before the update check: will the window be shown? (then the check runs while it is open) */
static BOOL prelaunch_will_show(const char *cmd)
{
    GetEnvironmentVariableA("ZHO_PRELAUNCH_SHOT", g_pl_shot, sizeof g_pl_shot);
    g_pl_active = g_pl_shot[0] || (!g_background && !env_is("ZHO_TEST", "1"));
    if (!g_pl_active) return FALSE;
    LANGID lang = GetUserDefaultUILanguage();
    if (PRIMARYLANGID(lang) == LANG_DUTCH) T = &PL_NL;
    snprintf(g_pl_ini, sizeof g_pl_ini, "%s\\Launcher.ini", g_saves);
    snprintf(g_pl_opt, sizeof g_pl_opt, "%s\\Options.ini", g_saves);
    snprintf(g_pl_steam, sizeof g_pl_steam, "%s\\Steam.ini", g_saves);
    snprintf(g_pl_logs, sizeof g_pl_logs, "%s\\Logs", g_saves);
    BOOL shift = (GetAsyncKeyState(VK_SHIFT) & 0x8000) != 0;
    /* a join or host from the command line (TwoFly, Steam) goes straight to the game */
    BOOL skip = arg_has(cmd, "-nolauncher") || arg_has(cmd, "-steamJoin") || arg_has(cmd, "-join") || arg_has(cmd, "-host")
             || strstr(cmd ? cmd : "", "+connect") != NULL;
    BOOL show = ini_bool(g_pl_ini, "ShowAtStart", TRUE);
    g_pl_will = g_pl_shot[0] || (!skip && (show || shift));
    if (!g_pl_will) logf_("settings: window skipped (%s)", skip ? "command line" : "turned off");
    return g_pl_will;
}

/* After the update check started. FALSE: the player chose Quit. */
static BOOL prelaunch_show(const char *cmd)
{
    (void)cmd;
    if (!g_pl_active) return TRUE;
    pl_detect();
    pl_load();
    pl_screens();
    if (!g_pl_will) return TRUE;
    BOOL play = pl_window();
    if (!play) { logf_("settings: the player chose quit"); return FALSE; }
    pl_save();
    return TRUE;
}

/* the game's command line with the chosen arguments added; sets the environment and the resolution */
static const char *prelaunch_cmdline(const char *cmd)
{
    static char line[MAX_PATH * 2];
    if (!cmd) cmd = "";
    if (!g_pl_active) return cmd;
    snprintf(line, sizeof line, "%s", cmd);
    char a[96];
    BOOL chosen = arg_has(cmd, "-win") || arg_has(cmd, "-fullscreen");
    BOOL res_given = arg_has(cmd, "-xres") || arg_has(cmd, "-yres");
    const pl_screen *s = pl_screen_of(g_pl.screen);
    int mode = g_pl.mode;
    if (mode == MODE_BORDERLESS && !g_has[HAS_BORDERLESS]) mode = MODE_FULLSCREEN;
    if (!chosen && s) {
        int sw = s->r.right - s->r.left, sh = s->r.bottom - s->r.top;
        if (mode == MODE_BORDERLESS) {
            /* borderless fullscreen: a window as big as the screen, never exclusive mode */
            strncat(line, " -win", sizeof line - strlen(line) - 1);
            if (!res_given) { snprintf(a, sizeof a, " -xres %d -yres %d", sw, sh); strncat(line, a, sizeof line - strlen(line) - 1); }
            SetEnvironmentVariableA("ZHO_BORDERLESS", "1");
            snprintf(a, sizeof a, "%ld %ld %ld %ld", s->r.left, s->r.top, s->r.right, s->r.bottom);
            SetEnvironmentVariableA("ZHO_BORDERLESS_RECT", a);
            logf_("settings: borderless on %s at %s", s->dev, a);
        } else {
            if (mode == MODE_WINDOW) strncat(line, " -win", sizeof line - strlen(line) - 1);
            if (!res_given) {
                int w = g_pl.resw ? g_pl.resw : sw, h = g_pl.resw ? g_pl.resh : sh;
                snprintf(a, sizeof a, "%d %d", w, h);
                ini_put(g_pl_opt, "Resolution", a);
            }
            if (mode == MODE_FULLSCREEN && !s->main) logf_("settings: fullscreen uses the main screen, not %s", s->dev);
        }
    }
    if (g_pl.on[PL_SKIPINTRO] && !arg_has(cmd, "-nologo")) strncat(line, " -nologo", sizeof line - strlen(line) - 1);
    if (g_pl.on[PL_NOSHELL] && !arg_has(cmd, "-noshellmap")) strncat(line, " -noshellmap", sizeof line - strlen(line) - 1);
    char lv[8]; snprintf(lv, sizeof lv, "%d", g_pl.level);
    if (!GetEnvironmentVariableA("ZHO_LOG_LEVEL", NULL, 0)) SetEnvironmentVariableA("ZHO_LOG_LEVEL", lv);
    if (!g_pl.on[PL_MAPS]) SetEnvironmentVariableA("ZHO_NO_MAP_DOWNLOAD", "1");
    if (!GetEnvironmentVariableA("ZHO_HDTEX", NULL, 0)) SetEnvironmentVariableA("ZHO_HDTEX", g_pl.on[PL_HDTEX] ? "1" : "0");
    if (!GetEnvironmentVariableA("ZHO_REALISM", NULL, 0)) SetEnvironmentVariableA("ZHO_REALISM", g_pl.on[PL_REALISM] ? "1" : "0");
    const char *p = line; while (*p == ' ') p++;
    return p;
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
