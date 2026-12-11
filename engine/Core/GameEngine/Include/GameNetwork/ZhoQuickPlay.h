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

// ZhoQuickPlay.h ////////////////////////////////////////////////////////////
// Mod: join or host a multiplayer game straight from the command line (TwoFly, shortcuts), without
// going through the menus. The game opens the multiplayer screen itself and joins or creates the game;
// the host still presses Start when everybody is in. Anything that fails falls back to the normal
// multiplayer screen (never a dead end) and writes the reason to Logs\game.log. Passwords are never logged.
//
//   -join <ip or name>        LAN: join the game hosted at that address (listed game, else direct connect),
//                             trying for 20 s; then stay in the LAN screen.
//   -password <pw>            with -join: the host's password; with -host: joining needs it.
//   -host lan|online          create a game in the LAN or Online (Steam) screen and wait in its setup screen.
//   -gameName <name>          the game's name in the browser (default: the host's player name).
//   -hostMap <map>            map: its folder/file name ("Tournament Desert"), its display name, or the path
//                             under Maps ("Maps\Tournament Desert\Tournament Desert.map"). Default: the last map.
//   -players <n>              at most n players (2..8): the other slots are closed.
//   -startingCash <n>         starting money; the nearest amount the game offers (10000 is the usual default).
//   -superweapons on|off      off = "Limit Superweapons" checked.
//   -who all|friends          Online only: who sees the game (friends = Steam friends only).
//
// The game name and password travel in MSG_ZHO_GAME_TITLE and the join request (LANAPI.h): only builds
// with this code see them; older ones just see the game without its name and cannot join a locked one.

#pragma once

#include "Lib/BaseType.h"
#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"

enum ZhoQuickMode CPP_11(: Int)
{
	ZHOQUICK_OFF,
	ZHOQUICK_JOIN,				///< -join
	ZHOQUICK_HOST_LAN,		///< -host lan
	ZHOQUICK_HOST_ONLINE,	///< -host online
};

/// What the command line asked for; the menus read it.
ZhoQuickMode ZhoQuickPlay_GetMode();
Bool ZhoQuickPlay_IsHost();
Bool ZhoQuickPlay_IsOnline();

/// The main menu opened the multiplayer screen for it (once per run).
Bool ZhoQuickPlay_WantsMultiplayerScreen();
void ZhoQuickPlay_MultiplayerScreenOpened();
/// Stops the whole thing (a failure, or the player left the screen). Writes `why` to game.log.
void ZhoQuickPlay_Cancel( const char *why );

// --- join -------------------------------------------------------------------------------------
UnsignedInt ZhoQuickPlay_GetJoinIP();
/// The password hash a join request carries (0: no -password).
UnsignedInt ZhoQuickPlay_JoinPasswordHash();
/// A join answer arrived (LANAPI::handleJoinDeny / OnGameJoin).
void ZhoQuickPlay_OnJoinResult( Int lanReturnType );

// --- host -------------------------------------------------------------------------------------
UnicodeString ZhoQuickPlay_GetGameName();
Int ZhoQuickPlay_GetWho();				///< -1 not given, 0 all, 1 friends
/// Remembers the game created for -host: the password and the title apply to that game only.
void ZhoQuickPlay_SetHostedGame( const UnicodeString &gameKey );
Bool ZhoQuickPlay_IsHostedGame( const UnicodeString &gameKey );
/// The hash a joiner must send for the hosted game, 0: no password.
UnsignedInt ZhoQuickPlay_HostPasswordHash();
/// Game setup (host): the map file to use instead of `preferred` (preferred when -hostMap is not given or not found).
AsciiString ZhoQuickPlay_PickMap( const AsciiString &preferred );
Int ZhoQuickPlay_GetMaxPlayers();		///< 0 not given
Int ZhoQuickPlay_GetStartingCash();	///< -1 not given
Int ZhoQuickPlay_GetSuperweapons();	///< -1 not given, 0 off (limited), 1 on

/// The hash of a password as it goes over the network (never 0).
UnsignedInt ZhoQuickPlay_PasswordHash( const char *password );

/// Command line parsers (CommandLine.cpp).
Int ZhoQuickPlay_ParseJoin( char *args[], int num );
Int ZhoQuickPlay_ParsePassword( char *args[], int num );
Int ZhoQuickPlay_ParseHost( char *args[], int num );
Int ZhoQuickPlay_ParseGameName( char *args[], int num );
Int ZhoQuickPlay_ParseHostMap( char *args[], int num );
Int ZhoQuickPlay_ParsePlayers( char *args[], int num );
Int ZhoQuickPlay_ParseStartingCash( char *args[], int num );
Int ZhoQuickPlay_ParseSuperweapons( char *args[], int num );
Int ZhoQuickPlay_ParseWho( char *args[], int num );
