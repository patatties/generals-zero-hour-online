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


// DesyncReport.h ////////////////////////////////////////////////////////////
// Mod: on a CRC mismatch in a network game, work out which player differs from the others and
// write a plain-text report into the user data folder, next to the replay (which already records
// every command and is the way to reproduce the desync).

#pragma once

#include "Lib/BaseType.h"
#include "Common/AsciiString.h"
#include <map>

struct DesyncAnalysis
{
	UnsignedInt majorityCRC;		///< the CRC most players agree on
	Int majorityCount;					///< how many players have it
	Int playerCount;						///< players that sent a CRC this frame and are still connected
	Bool hasStrictMajority;			///< majorityCount > playerCount / 2, and exactly one CRC has that count
};

/// Find the CRC most players agree on. crcs: player index -> CRC (only connected players).
DesyncAnalysis DesyncReport_Analyze( const std::map<Int, UnsignedInt> &crcs );

/// Write the report. Returns the full path of the file, or an empty string when it could not be written.
/// crcs: player index -> CRC of the players that are still connected. frame: the logic frame of the CRCs.
AsciiString DesyncReport_Write( UnsignedInt frame, const std::map<Int, UnsignedInt> &crcs );
