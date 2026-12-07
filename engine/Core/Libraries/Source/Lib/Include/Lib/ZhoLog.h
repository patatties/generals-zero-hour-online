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

// GZHO @feature Release log (Zero Hour Online). DEBUG_LOG is compiled out of Release builds, so a player's
// startup problems (a hang in the EA intro, a window that minimizes itself) left no trace. ZHO_LOG writes a
// few lines per startup step into <profile>\Logs\game.log, in every build.
//
// The level comes from the environment, set by the launcher's settings window (mod/launcher/prelaunch.c):
//   ZHO_LOG_LEVEL  0 = off, 1 = normal (default: startup steps, window state, errors), 2 = detailed
//   ZHO_LOG_DIR    the folder for game.log (default <ZHO_USERDATA>\Logs, else Documents\My Games\...\Logs)
// A level 0 call costs one compare; nothing is formatted unless the level is on.

#pragma once

#ifdef __cplusplus
extern "C" {
#endif

int ZhoLogLevel(void);
void ZhoLogWrite(const char *format, ...);
const char *ZhoLogFileName(void);   // "" when no log is open

#ifdef __cplusplus
}
#endif

enum
{
	ZHO_LOG_OFF = 0,
	ZHO_LOG_NORMAL = 1,
	ZHO_LOG_DETAIL = 2,
};

// ZHO_LOG(ZHO_LOG_NORMAL, ("device created: %dx%d", w, h));
#define ZHO_LOG(level, m)	do { if (ZhoLogLevel() >= (level)) { ZhoLogWrite m ; } } while (0)
