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

////////////////////////////////////////////////////////////////////////////////
//																																						//
//                                      																				//
//																																						//
////////////////////////////////////////////////////////////////////////////////


// NetTest.h /////////////////////////////////////////////////////////////////
// Mod: unattended LAN match for automated network tests. With -netTest the game walks itself
// through main menu -> LAN lobby -> host or direct-connect join -> accept -> start, plays an idle
// match for -netTestSeconds and writes NetTest\result.txt in the user data folder, then quits.
// Combine with -background so several instances run on one PC without taking focus, mouse,
// keyboard or sound. Each instance needs its own profile (IPAddress in Options.ini, UserName in
// Network.ini), e.g. 127.0.0.1 for the host and 127.0.0.2.. for the joiners. See mod\test\lan-test.ps1.
//
// Command line:
//   -netTest host|join          role of this instance
//   -netTestJoin <ip>           host to direct-connect to (join only)
//   -netTestPlayers <n>         host starts once n human players accepted (default 2)
//   -netTestSeconds <s>         game seconds to play before writing the result (default 120)
//   -netTestDesyncFrame <f>     from logic frame f on, report a wrong game-state CRC (forces a mismatch)
//   -netTestLoss <percent>      drop this share of incoming game packets (simulated packet loss)
//   -netTestIP <ip>             local address for this instance (127.0.0.1, 127.0.0.2, ... on one PC)
//   -netTestName <name>         LAN player name (every instance needs its own)
//   -netTestStress <n>          host: at 1 s every player gets n units that attack-move across the map
//                               (MSG_ZHO_STRESS_SPAWN, pathfinding load under lockstep)

#pragma once

#include "Lib/BaseType.h"
#include "Common/AsciiString.h"

enum NetTestRole CPP_11(: Int)
{
	NETTEST_OFF,
	NETTEST_HOST,
	NETTEST_JOIN
};

struct NetTestConfig
{
	NetTestRole role;
	UnsignedInt joinIP;
	Int players;
	Int seconds;
	Int desyncFrame;	///< 0 = never
	Int lossPercent;
	UnsignedInt localIP;	///< 0 = the game's own choice
	char name[32];				///< empty = the profile's name
	Int stressUnits;			///< host: units per player for the stress spawn, 0 = off
};

extern NetTestConfig TheNetTest;

inline Bool NetTest_IsActive() { return TheNetTest.role != NETTEST_OFF; }

/// Main menu: open the LAN lobby once.
void NetTest_MainMenuUpdate();
/// LAN lobby: host a game, or direct-connect to the host. Returns true when the caller should
/// not do anything else this update.
void NetTest_LanLobbyUpdate();
/// LAN game options: joiners accept; returns true when the host should press Start now.
Bool NetTest_LanGameOptionsUpdate();

/// Host: the map to create the game on. Keeps the preferred map when it has room for -netTestPlayers,
/// else picks the official multiplayer map with the fewest slots that still fits everyone.
AsciiString NetTest_PickMap( const AsciiString &preferred );

/// Every logic frame of a network game. Writes the result and quits when the time is up.
void NetTest_OnLogicFrame( UnsignedInt frame );
/// The match ended with a CRC mismatch on this machine.
void NetTest_OnMismatch( UnsignedInt frame );
/// CRC this machine reports for the frame (perturbed after -netTestDesyncFrame).
UnsignedInt NetTest_ReportedCRC( UnsignedInt crc, UnsignedInt frame );
/// True when an incoming game packet should be dropped (-netTestLoss).
Bool NetTest_DropIncomingPacket();

/// Command line parsers (CommandLine.cpp).
Int NetTest_ParseRole( char *args[], int num );
Int NetTest_ParseJoin( char *args[], int num );
Int NetTest_ParsePlayers( char *args[], int num );
Int NetTest_ParseSeconds( char *args[], int num );
Int NetTest_ParseDesyncFrame( char *args[], int num );
Int NetTest_ParseLoss( char *args[], int num );
Int NetTest_ParseIP( char *args[], int num );
Int NetTest_ParseName( char *args[], int num );
Int NetTest_ParseStress( char *args[], int num );
