/*
**	Command & Conquer Generals Zero Hour(tm)
**	Copyright 2025 Electronic Arts Inc.
**
**	This program is free software: you can redistribute it and/or modify
**	it under the terms of the GNU General Public License as published by
**	the Free Software Foundation, either version 3 of the License, or
**	(at your option) any later version.
**
**	This program is distributed in the hope that it will be useful,
**	but WITHOUT ANY WARRANTY; without even the implied warranty of
**	MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
**	GNU General Public License for more details.
**
**	You should have received a copy of the GNU General Public License
**	along with this program.  If not, see <http://www.gnu.org/licenses/>.
*/

// MapDownloadsCore.h - Zero Hour Online: downloads bundled maps that an install does not have yet from their
// original sources (no map files in our GitHub releases). Engine-independent (Win32, zlib, LZMA SDK) so that
// mod/maps/test can build and test it on its own. The engine side is MapDownloads.h.
//
// The manifest ("maps.sources", written by mod/maps/fetch-maps.ps1 from manifest.json, UTF-8):
//
//   zho-map-sources 1
//   mapset 2026.12.2
//   source <id> <7z|zip|rar|map> <size in bytes> <sha256>
//   url <primary url>
//   url <mirror url>                              (any number, tried in this order)
//   map <install name>|<folder in archive>|<map file name without .map>
//   end
//
// Lines starting with '#' and empty lines are ignored.

#pragma once

#include <string>
#include <vector>

namespace ZhoMaps
{
	struct MapEntry
	{
		std::string name;     ///< install name: Maps\<name>\<name>.map
		std::string folder;   ///< folder in the archive that holds the map's files ('\' separators)
		std::string base;     ///< the .map's file name in the archive, without .map
	};

	struct Source
	{
		std::string id;
		std::string format;   ///< "7z", "zip", "rar" (unpacked with Windows' tar.exe) or "map"
		unsigned long long size;
		std::string sha256;   ///< lower case hex
		std::vector<std::string> urls;
		std::vector<MapEntry> maps;
	};

	struct Manifest
	{
		std::string mapset;
		std::vector<Source> sources;
	};

	/// FALSE with a reason in error when the text is not a valid manifest.
	bool parseManifest(const char *text, size_t length, Manifest &manifest, std::string &error);

	/// Compares dotted version strings numerically ("2026.12.10" > "2026.12.9"); an empty string is the oldest.
	inline int compareVersions(const std::string &a, const std::string &b)
	{
		size_t i = 0, j = 0;
		while (i < a.size() || j < b.size())
		{
			unsigned long x = 0, y = 0;
			while (i < a.size() && a[i] != '.') { if (a[i] >= '0' && a[i] <= '9') x = x * 10 + (a[i] - '0'); ++i; }
			while (j < b.size() && b[j] != '.') { if (b[j] >= '0' && b[j] <= '9') y = y * 10 + (b[j] - '0'); ++j; }
			if (x != y)
				return x < y ? -1 : 1;
			++i;
			++j;
		}
		return 0;
	}

	typedef void (*LogFunction)(const char *line);

	struct Settings
	{
		std::string userDataDir;     ///< in the system code page, ends with '\'
		LogFunction log;
		volatile long *abort;        ///< set to nonzero to stop as soon as possible
		unsigned long timeoutMs;     ///< per network operation
		int attemptsPerUrl;
	};

	/// Downloads every source that has a map <userDataDir>Maps\<name>\<name>.map lacks, checks its sha256 and installs
	/// those maps (only .map .tga .ini .str .txt .wak files, never overwriting anything). Downloads go to
	/// <userDataDir>cache\maps\, which is emptied before and after. Writes nothing else. TRUE when every map of the
	/// manifest is installed afterwards.
	bool fetchMissingMaps(const Manifest &manifest, const Settings &settings);

	/// Cancels a running fetchMissingMaps from another thread (closes its network handles).
	void cancelDownloads();
}
