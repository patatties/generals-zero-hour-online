// Test for InstallBundledMaps: runs the real BundledMaps.cpp against a source folder and a temporary user data
// folder (never the real My Games). Usage: test_install <BundledMaps dir> <empty temp user data dir>
#include "Common/BundledMaps.h"
#include "Common/LocalFileSystem.h"
#include <stdio.h>
#include <stdlib.h>

const AsciiString AsciiString::TheEmptyString;
static LocalFileSystem disk;
LocalFileSystem *TheLocalFileSystem = &disk;

static int failures = 0;
#define CHECK(cond, ...) do { if (!(cond)) { printf("FAIL: "); printf(__VA_ARGS__); printf("\n"); ++failures; } else { printf("ok: "); printf(__VA_ARGS__); printf("\n"); } } while (0)

static bool exists(const char *p) { return GetFileAttributesA(p) != INVALID_FILE_ATTRIBUTES; }
static void writeText(const char *p, const char *t) { FILE *f = fopen(p, "wb"); fputs(t, f); fclose(f); }
static long fileSize(const char *p) { FILE *f = fopen(p, "rb"); if (!f) return -1; fseek(f, 0, SEEK_END); long n = ftell(f); fclose(f); return n; }

int main(int argc, char **argv)
{
	if (argc != 3) { printf("usage: test_install <source dir> <temp user data dir>\n"); return 2; }
	AsciiString src(argv[1]); src.concat('\\');
	AsciiString user(argv[2]); user.concat('\\');

	// 1. No bundled maps: no-op.
	CHECK(InstallBundledMaps("does-not-exist\\", user) == 0, "no-op without bundled maps");

	// 2. Pre-existing user map file must survive untouched.
	AsciiString keepDir = user; keepDir.concat("Maps\\Sylt v5\\");
	AsciiString keep = keepDir; keep.concat("map.str");
	AsciiString mapsDir = user; mapsDir.concat("Maps\\");
	CreateDirectoryA(user.str(), nullptr); CreateDirectoryA(mapsDir.str(), nullptr); CreateDirectoryA(keepDir.str(), nullptr);
	writeText(keep.str(), "USER EDIT");

	// 3. First install copies everything except the kept file.
	Int copied = InstallBundledMaps(src, user);
	printf("copied %d files\n", copied);
	CHECK(copied > 100, "first run copies files (%d)", copied);
	CHECK(fileSize(keep.str()) == 9, "colliding bundled file (map.str) skipped, user copy kept");
	CHECK(fileSize(keep.str()) == 9, "existing user file not overwritten");
	AsciiString ver = user; ver.concat("bundled-maps.version");
	CHECK(exists(ver.str()), "version file written");
	AsciiString sylt = user; sylt.concat("Maps\\Sylt v5\\Sylt v5.map");
	AsciiString syltSrc = src; syltSrc.concat("Sylt v5\\Sylt v5.map");
	CHECK(fileSize(sylt.str()) == fileSize(syltSrc.str()) && fileSize(sylt.str()) > 0, "map copied byte-complete");
	AsciiString stray = user; stray.concat("Maps\\bundled-maps.version");
	CHECK(!exists(stray.str()), "version file not copied into Maps");

	// 4. Same version again: nothing happens, even if the user deleted a map.
	DeleteFileA(sylt.str());
	CHECK(InstallBundledMaps(src, user) == 0, "second run with same version is a no-op");
	CHECK(!exists(sylt.str()), "deleted map not restored within the same version");

	// 5. New mapset version: missing files come back, existing ones stay.
	writeText(ver.str(), "older");
	CHECK(InstallBundledMaps(src, user) == 1, "new version copies only the missing file");
	CHECK(fileSize(keep.str()) == 9, "existing user file still not overwritten");

	printf(failures ? "\n%d FAILED\n" : "\nALL PASSED\n", failures);
	return failures ? 1 : 0;
}
