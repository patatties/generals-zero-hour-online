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


// DesyncReport.cpp //////////////////////////////////////////////////////////

#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "GameNetwork/DesyncReport.h"

#include "Common/GlobalData.h"
#include "Common/Player.h"
#include "Common/PlayerList.h"
#include "Common/Recorder.h"
#include "Common/version.h"
#include "GameNetwork/GameInfo.h"

#include <stdio.h>
#include <time.h>

DesyncAnalysis DesyncReport_Analyze( const std::map<Int, UnsignedInt> &crcs )
{
	DesyncAnalysis result;
	result.majorityCRC = 0;
	result.majorityCount = 0;
	result.playerCount = (Int)crcs.size();
	result.hasStrictMajority = FALSE;

	std::map<UnsignedInt, Int> counts;
	for (std::map<Int, UnsignedInt>::const_iterator it = crcs.begin(); it != crcs.end(); ++it)
		++counts[it->second];

	Int tiesAtTop = 0;
	for (std::map<UnsignedInt, Int>::const_iterator it = counts.begin(); it != counts.end(); ++it)
	{
		if (it->second > result.majorityCount)
		{
			result.majorityCount = it->second;
			result.majorityCRC = it->first;
			tiesAtTop = 1;
		}
		else if (it->second == result.majorityCount)
		{
			++tiesAtTop;
		}
	}

	result.hasStrictMajority = (tiesAtTop == 1) && (result.majorityCount * 2 > result.playerCount);
	return result;
}

static AsciiString playerName( Int playerIndex )
{
	AsciiString name;
	Player *player = ThePlayerList ? ThePlayerList->getNthPlayer(playerIndex) : nullptr;
	if (player)
		name.translate(player->getPlayerDisplayName());
	if (name.isEmpty())
		name.format("player %d", playerIndex);
	return name;
}

AsciiString DesyncReport_Write( UnsignedInt frame, const std::map<Int, UnsignedInt> &crcs )
{
	if (!TheGlobalData)
		return AsciiString::TheEmptyString;

	time_t now = time(nullptr);
	struct tm *local = localtime(&now);
	char stamp[32];
	if (local)
		strftime(stamp, sizeof(stamp), "%Y%m%d-%H%M%S", local);
	else
		snprintf(stamp, sizeof(stamp), "%u", (unsigned)now);

	AsciiString dir = TheGlobalData->getPath_UserData();
	dir.concat("Desync\\");
	CreateDirectory(dir.str(), nullptr);

	AsciiString path;
	path.format("%sDesync-%s.txt", dir.str(), stamp);

	FILE *fp = fopen(path.str(), "w");
	if (!fp)
	{
		DEBUG_LOG(("DesyncReport_Write - could not open %s", path.str()));
		return AsciiString::TheEmptyString;
	}

	const DesyncAnalysis analysis = DesyncReport_Analyze(crcs);
	Player *localPlayer = ThePlayerList ? ThePlayerList->getLocalPlayer() : nullptr;
	const Int localIndex = localPlayer ? localPlayer->getPlayerIndex() : -1;

	fprintf(fp, "Desync report (CRC mismatch)\n");
	fprintf(fp, "============================\n\n");
	if (local)
	{
		char when[64];
		strftime(when, sizeof(when), "%Y-%m-%d %H:%M:%S", local);
		fprintf(fp, "Time:         %s\n", when);
	}
	if (TheVersion)
	{
		fprintf(fp, "Version:      %s (%s)\n", TheVersion->getAsciiVersion().str(), TheVersion->getAsciiGitTagOrHash().str());
	}
	fprintf(fp, "Exe CRC:      %8.8X\n", TheGlobalData->m_exeCRC);
	fprintf(fp, "INI CRC:      %8.8X\n", TheGlobalData->m_iniCRC);
	if (TheGameInfo)
		fprintf(fp, "Map:          %s\n", TheGameInfo->getMap().str());
	fprintf(fp, "Logic frame:  %u\n", frame);
	if (TheRecorder)
		fprintf(fp, "Replay:       %s (saved as the last replay; copy it before the next game)\n", RecorderClass::getLastReplayFileName().str());
	fprintf(fp, "\n");

	fprintf(fp, "Game state CRC per player\n");
	fprintf(fp, "-------------------------\n");
	for (std::map<Int, UnsignedInt>::const_iterator it = crcs.begin(); it != crcs.end(); ++it)
	{
		const Bool differs = analysis.hasStrictMajority && it->second != analysis.majorityCRC;
		fprintf(fp, "%-24s %8.8X%s%s\n",
			playerName(it->first).str(), it->second,
			(it->first == localIndex) ? "  (you)" : "",
			differs ? "  <-- differs from the majority" : "");
	}
	fprintf(fp, "\n");

	if (analysis.hasStrictMajority)
	{
		fprintf(fp, "%d of %d players agree on %8.8X.\n", analysis.majorityCount, analysis.playerCount, analysis.majorityCRC);
	}
	else
	{
		fprintf(fp, "No majority: with %d players it cannot be told which game state is the odd one out.\n", analysis.playerCount);
	}
	fprintf(fp, "\nTo investigate: keep this file and the replay. Playing the replay back headless\n");
	fprintf(fp, "(-headless -replay <file> ) on each player's exe shows the first frame where they part.\n");

	fclose(fp);
	DEBUG_LOG(("DesyncReport_Write - wrote %s", path.str()));
	return path;
}
