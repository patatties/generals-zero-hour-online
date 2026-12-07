/* zhopak.h - the archive format of the one-file game (generals.exe) and of mod updates.
 *
 * Layout of a pak file:
 *   [stub: the launcher exe, stub_size bytes; 0 in an update pak]
 *   [file data, one block per entry]
 *   [names: the entries' paths, relative to the game folder, backslashes, not 0-terminated]
 *   [entries: count x zho_pak_entry]
 *   [footer: zho_pak_footer]  <- always the last bytes of the file
 *
 * Windows ignores bytes appended after an exe's image, so generals.exe is the launcher (mod/launcher) with
 * the whole game appended. The launcher writes only the programs (ZHO_PAK_EXTRACT) to a run folder; the
 * game (engine/.../ZhoPak.cpp) reads every other file straight from generals.exe.
 *
 * Shared by mod/launcher (C), mod/pak/zhopack.c (C) and the engine (C++). Little-endian, packed.
 */
#ifndef ZHOPAK_H
#define ZHOPAK_H

#include <stdint.h>

#define ZHO_PAK_MAGIC "ZHOPAK01"

/* entry flags */
#define ZHO_PAK_EXTRACT  0x1u   /* written to the run folder as a file (exe, dll, Miles plugins, ...) */
#define ZHO_PAK_MOD      0x2u   /* our own GPL file: an update pak replaces it */
#define ZHO_PAK_LAUNCHER 0x4u   /* update pak only: the new launcher stub (zho-launcher.exe) */

/* every pak has this entry (ZHO_PAK_MOD): one line per other file, "<sha256 hex>\t<size>\t<name>\n".
 * A launcher compares it with its own to download only the files an update changed. */
#define ZHO_PAK_MANIFEST "zho-manifest.txt"

/* footer flags */
#define ZHO_PAK_EXTRACT_ALL 0x1u /* the game cannot read the pak itself: write every file (persistent cache) */

#pragma pack(push, 1)
typedef struct zho_pak_entry {
    uint64_t data_off;    /* from the start of the file */
    uint64_t size;
    uint64_t name_off;
    uint32_t name_len;
    uint32_t flags;
} zho_pak_entry;

typedef struct zho_pak_footer {
    char     magic[8];    /* ZHO_PAK_MAGIC */
    uint64_t entries;     /* offset of the entry table */
    uint32_t count;
    uint32_t flags;
    uint64_t stub_size;   /* bytes of launcher before the first data block */
    char     version[32]; /* mod version, 0-terminated, e.g. "0.1.0" */
} zho_pak_footer;
#pragma pack(pop)

#endif
