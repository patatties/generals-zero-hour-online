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

// ZhoPak.h - Zero Hour Online: reads the game's files straight from the one-file generals.exe.
//
// generals.exe (mod/launcher) is a launcher with the whole game appended as a zho pak (mod/pak/zhopak.h). It
// writes only the programs to a run folder and starts this game there with ZHO_PAK set to itself (and
// ZHO_PAK_OVERLAY to a newer mod version, whose files go over the exe's own). Win32LocalFileSystem asks
// ZhoPak first, so every read of a game file (the .big archives, loose Data\ files, maps) comes from the pak,
// as if the files were in the run folder. Without ZHO_PAK nothing changes.

#pragma once

#include "Common/AsciiString.h"
#include "Common/FileSystem.h"

class File;

namespace ZhoPak
{
	void init();                                   ///< mounts ZHO_PAK_OVERLAY and ZHO_PAK; no-op without them
	Bool isActive();
	/// HD terrain tiles in use: HDTerrain\Art\Terrain\x.tga aliased over Art\Terrain\x.tga (0 without them, or
	/// with ZHO_HDTEX=0). The terrain renderer uses 64 texels per cell (128 a tile of 2x2 cells) instead of 32 when this is above 0.
	Int hdTerrainCount();
	/// Size of the HD terrain tiles in use, in multiples of EA's (2 or 4); 1 when none are in use.
	Int hdTerrainScale();
	File *openFile(const Char *filename);          ///< read-only File for a file in the pak, else nullptr
	Bool doesFileExist(const Char *filename);
	Bool getFileInfo(const AsciiString &filename, FileInfo *fileInfo);
	/// adds the pak's files in directory (+ subdirectories) that match searchName, named like the disk search does
	void addFilesInDirectory(const AsciiString &directory, const AsciiString &searchName, FilenameList &filenameList, Bool searchSubdirectories);
	/// for code that needs a real file on disk (Bink movies): writes it from the pak into the run folder if needed
	Bool materialize(const Char *filename);
	void log(const char *format, ...);             ///< <user data>\zho-files.log (ZHO_USERDATA), for troubleshooting
}
