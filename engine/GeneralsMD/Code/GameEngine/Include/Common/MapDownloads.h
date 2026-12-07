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

// MapDownloads.h - Zero Hour Online: an exe that updated itself (update pak) gets the maps of a newer mapset from
// their original sources, so that no map files go into our GitHub releases.
//
// The update pak carries BundledMaps\maps.sources (made by mod/maps/fetch-maps.ps1; format in MapDownloadsCore.h).
// When its mapset is newer than <userDataDir>bundled-maps.version, StartMapDownloads starts a background thread that
// downloads the sources of the maps <userDataDir>Maps\ lacks and installs them (MapDownloadsCore.cpp). When every map
// is there it writes the new version; otherwise it tries again at the next start. The game never waits for it and
// shows no error; the map screens pick the new maps up when they are opened (they refresh TheMapCache).
// Set ZHO_NO_MAP_DOWNLOAD=1 to switch it off (tests, offline use).

#pragma once

#include "Common/AsciiString.h"

/// Call after InstallBundledMaps. Reads <sourceDir>maps.sources from the game's file system.
void StartMapDownloads(const AsciiString &sourceDir, const AsciiString &userDataDir);

/// Stops the background download, if any (call before the engine shuts down). Waits a few seconds at most.
void StopMapDownloads();
