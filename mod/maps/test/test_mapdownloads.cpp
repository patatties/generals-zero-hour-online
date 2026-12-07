// Test driver for MapDownloadsCore.cpp (the game's own map download): runs fetchMissingMaps for a manifest file
// against a user data folder and prints the log. Exit code: 0 = every map installed, 2 = not complete,
// 3 = bad manifest. Built and run by run-download-test.ps1.
#include <stdio.h>
#include <string>
#include <vector>
#include "Common/MapDownloadsCore.h"

static void printLine(const char *line) { printf("%s\n", line); fflush(stdout); }

int main(int argc, char **argv)
{
	if (argc < 3)
	{
		printf("usage: test_mapdownloads <maps.sources> <user data folder>\\\n");
		return 1;
	}
	FILE *f = fopen(argv[1], "rb");
	if (!f)
		return 1;
	std::string text;
	char buf[4096];
	size_t n;
	while ((n = fread(buf, 1, sizeof(buf), f)) > 0)
		text.append(buf, n);
	fclose(f);

	ZhoMaps::Manifest manifest;
	std::string error;
	if (!ZhoMaps::parseManifest(text.data(), text.size(), manifest, error))
	{
		printf("manifest: %s\n", error.c_str());
		return 3;
	}

	static volatile long abortFlag = 0;
	ZhoMaps::Settings settings;
	settings.userDataDir = argv[2];
	if (settings.userDataDir.empty() || settings.userDataDir[settings.userDataDir.size() - 1] != '\\')
		settings.userDataDir += '\\';
	settings.log = printLine;
	settings.abort = &abortFlag;
	settings.timeoutMs = 5000;
	settings.attemptsPerUrl = 2;
	return ZhoMaps::fetchMissingMaps(manifest, settings) ? 0 : 2;
}
