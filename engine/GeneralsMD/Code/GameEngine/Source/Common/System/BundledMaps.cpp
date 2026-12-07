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

// BundledMaps.cpp - Zero Hour Online: installs the custom maps that ship inside generals.exe. See BundledMaps.h.

#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "Common/BundledMaps.h"
#include "Common/MapDownloadsCore.h"
#include "Common/FileSystem.h"
#include "Common/LocalFileSystem.h"
#include "Common/file.h"

#include <windows.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

static const char *VERSION_FILE = "bundled-maps.version";

static AsciiString withBackslash(AsciiString path)
{
	if (!path.isEmpty() && !path.endsWith("\\") && !path.endsWith("/"))
		path.concat('\\');
	return path;
}

static void logLine(const AsciiString &userDataDir, const char *format, ...)
{
	char line[1024];
	va_list args;
	va_start(args, format);
	_vsnprintf(line, sizeof(line) - 1, format, args);
	va_end(args);
	line[sizeof(line) - 1] = 0;

	DEBUG_LOG(("BundledMaps: %s", line));

	AsciiString path = userDataDir;
	path.concat("bundled-maps.log");
	FILE *f = fopen(path.str(), "a");
	if (f)
	{
		SYSTEMTIME t;
		GetLocalTime(&t);
		fprintf(f, "%04d-%02d-%02d %02d:%02d:%02d %s\n", t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond, line);
		fclose(f);
	}
}

/// First line of a small text file in the game's file system (pak or disk), trimmed; empty if there is none.
static AsciiString readSourceVersion(const AsciiString &path)
{
	File *file = TheLocalFileSystem->openFile(path.str(), File::READ | File::BINARY);
	if (!file)
		return AsciiString::TheEmptyString;
	char buf[128];
	Int n = file->read(buf, sizeof(buf) - 1);
	file->close();
	buf[n > 0 ? n : 0] = 0;
	char *end = strpbrk(buf, "\r\n");
	if (end)
		*end = 0;
	AsciiString version(buf);
	version.trim();
	return version;
}

static AsciiString readDiskVersion(const AsciiString &path)
{
	FILE *f = fopen(path.str(), "rb");
	if (!f)
		return AsciiString::TheEmptyString;
	char buf[128];
	size_t n = fread(buf, 1, sizeof(buf) - 1, f);
	fclose(f);
	buf[n] = 0;
	char *end = strpbrk(buf, "\r\n");
	if (end)
		*end = 0;
	AsciiString version(buf);
	version.trim();
	return version;
}

/// Creates every missing folder on the way to the file at path.
static void createFoldersFor(const AsciiString &path)
{
	char buf[MAX_PATH * 2];
	strncpy(buf, path.str(), sizeof(buf) - 1);
	buf[sizeof(buf) - 1] = 0;
	for (char *p = buf + 1; *p; ++p)
	{
		if ((*p == '\\' || *p == '/') && p[-1] != ':')
		{
			char c = *p;
			*p = 0;
			CreateDirectoryA(buf, nullptr);
			*p = c;
		}
	}
}

enum CopyResult { COPIED, EXISTS, FAILED };

/// Copies one file from the game's file system to a new file on disk, through <dest>.part so that a crash never
/// leaves a half-written map behind. Never replaces a file that is already there.
static CopyResult copyNewFile(const AsciiString &source, const AsciiString &dest)
{
	if (GetFileAttributesA(dest.str()) != INVALID_FILE_ATTRIBUTES)
		return EXISTS;

	File *in = TheLocalFileSystem->openFile(source.str(), File::READ | File::BINARY | File::STREAMING);
	if (!in)
		return FAILED;

	createFoldersFor(dest);
	AsciiString part = dest;
	part.concat(".part");
	HANDLE out = CreateFileA(part.str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
	if (out == INVALID_HANDLE_VALUE)
	{
		in->close();
		return FAILED;
	}

	static char buffer[64 * 1024];
	Bool ok = TRUE;
	for (;;)
	{
		Int n = in->read(buffer, sizeof(buffer));
		if (n < 0) { ok = FALSE; break; }
		if (n == 0) break;
		DWORD written = 0;
		if (!WriteFile(out, buffer, (DWORD)n, &written, nullptr) || written != (DWORD)n) { ok = FALSE; break; }
	}
	in->close();
	CloseHandle(out);

	// No MOVEFILE_REPLACE_EXISTING: if the file appeared meanwhile, it stays.
	if (!ok || !MoveFileExA(part.str(), dest.str(), MOVEFILE_WRITE_THROUGH))
	{
		DeleteFileA(part.str());
		return GetFileAttributesA(dest.str()) != INVALID_FILE_ATTRIBUTES ? EXISTS : FAILED;
	}
	return COPIED;
}

Int InstallBundledMaps(const AsciiString &sourceDirIn, const AsciiString &userDataDirIn)
{
	if (TheLocalFileSystem == nullptr || userDataDirIn.isEmpty())
		return 0;

	const AsciiString sourceDir = withBackslash(sourceDirIn);
	const AsciiString userDataDir = withBackslash(userDataDirIn);

	AsciiString sourceVersionPath = sourceDir;
	sourceVersionPath.concat(VERSION_FILE);
	const AsciiString sourceVersion = readSourceVersion(sourceVersionPath);
	if (sourceVersion.isEmpty())
		return 0; // this build carries no bundled maps

	AsciiString installedVersionPath = userDataDir;
	installedVersionPath.concat(VERSION_FILE);
	const AsciiString installedVersion = readDiskVersion(installedVersionPath);
	// Only a newer mapset installs: the installed version may be newer than this exe's when maps were downloaded
	// for a newer mapset (MapDownloads.cpp).
	if (!installedVersion.isEmpty() && ZhoMaps::compareVersions(installedVersion.str(), sourceVersion.str()) >= 0)
		return 0;

	logLine(userDataDir, "installing mapset %s (installed: %s) from %s",
		sourceVersion.str(), installedVersion.isEmpty() ? "none" : installedVersion.str(), sourceDir.str());

	FilenameList files;
	TheLocalFileSystem->getFileListInDirectory(AsciiString::TheEmptyString, sourceDir, "*", files, TRUE);

	AsciiString mapsDir = userDataDir;
	mapsDir.concat("Maps\\");
	CreateDirectoryA(userDataDir.str(), nullptr);
	CreateDirectoryA(mapsDir.str(), nullptr);

	Int copied = 0, existing = 0, failed = 0;
	for (FilenameListIter it = files.begin(); it != files.end(); ++it)
	{
		const AsciiString &source = *it;
		if (!source.startsWithNoCase(sourceDir.str()))
			continue;
		const char *relative = source.str() + sourceDir.getLength();

		// Only files inside a map folder (<Map>\...): skips bundled-maps.version and anything odd.
		if (strchr(relative, '\\') == nullptr || relative[0] == '\\' || strstr(relative, "..") != nullptr || strchr(relative, ':') != nullptr)
			continue;

		AsciiString dest = mapsDir;
		dest.concat(relative);
		switch (copyNewFile(source, dest))
		{
			case COPIED: ++copied; break;
			case EXISTS: ++existing; break;
			default:
				++failed;
				logLine(userDataDir, "could not copy %s to %s (error %lu)", source.str(), dest.str(), GetLastError());
				break;
		}
	}

	if (failed == 0)
	{
		FILE *f = fopen(installedVersionPath.str(), "wb");
		if (f)
		{
			fputs(sourceVersion.str(), f);
			fclose(f);
		}
	}
	logLine(userDataDir, "mapset %s: %d files copied, %d already there (kept), %d failed%s",
		sourceVersion.str(), copied, existing, failed, failed ? "; will retry next start" : "");
	return copied;
}
