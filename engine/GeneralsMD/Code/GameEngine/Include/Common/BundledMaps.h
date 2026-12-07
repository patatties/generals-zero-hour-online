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

// BundledMaps.h - Zero Hour Online: installs the custom maps that ship inside generals.exe.
//
// The pack step puts build/bundled-maps/ (made by mod/maps/fetch-maps.ps1) into generals.exe as
// BundledMaps\<Map>\<Map>.map, .tga, map.ini, map.str, ... plus BundledMaps\bundled-maps.version.
// InstallBundledMaps reads them through TheLocalFileSystem, so from the exe's pak when ZHO_PAK is set and
// otherwise from a real BundledMaps\ folder in the current directory, and copies them to <userDataDir>Maps\.

#pragma once

#include "Common/AsciiString.h"

/// Copies <sourceDir><Map>\... to <userDataDir>Maps\<Map>\... . Never overwrites a file that exists. Runs only when
/// <sourceDir>bundled-maps.version is newer than <userDataDir>bundled-maps.version, and writes the latter when every
/// copy succeeded. Logs to <userDataDir>bundled-maps.log. Without bundled maps it does nothing.
/// Call after TheLocalFileSystem and TheGlobalData exist and before TheMapCache is built.
/// Returns the number of files copied.
Int InstallBundledMaps(const AsciiString &sourceDir, const AsciiString &userDataDir);
