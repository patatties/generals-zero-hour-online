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


// NetTest.cpp ///////////////////////////////////////////////////////////////

#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "GameNetwork/NetTest.h"

#include "Common/GameEngine.h"
#include "Common/GlobalData.h"
#include "Common/MessageStream.h"
#include "GameClient/MapUtil.h"
#include "GameClient/Shell.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"
#include "GameNetwork/LANAPI.h"
#include "GameNetwork/LANAPICallbacks.h"
#include "GameNetwork/LANGameInfo.h"
#include "GameNetwork/NetworkInterface.h"
#include "GameNetwork/networkutil.h"

#include <stdio.h>
#include <stdlib.h>

NetTestConfig TheNetTest = { NETTEST_OFF, 0, 2, 120, 0, 0, 0, "", 0 };

namespace
{
	Bool s_lobbyOpened = FALSE;
	Int s_lobbyTicks = 0;
	UnsignedInt s_lastJoinTry = 0;
	Bool s_created = FALSE;
	Bool s_startRequested = FALSE;
	UnsignedInt s_lastAcceptTry = 0;
	Bool s_resultWritten = FALSE;

	UnsignedInt s_lastFrame = 0;
	UnsignedInt s_lastFrameTime = 0;
	UnsignedInt s_maxStallMs = 0;
	UnsignedInt s_stallsOver250 = 0;
	UnsignedInt s_firstFrameTime = 0;
	UnsignedInt s_framesSeen = 0;
	UnsignedInt s_droppedPackets = 0;

	const char *roleName()
	{
		return TheNetTest.role == NETTEST_HOST ? "host" : "join";
	}

	Bool s_stressSent = FALSE;
	Int s_maxGroundUnits = 0;

	Int countGroundUnits()
	{
		Int n = 0;
		for (Object *obj = TheGameLogic->getFirstObject(); obj; obj = obj->getNextObject())
		{
			if (!obj->isEffectivelyDead() && (obj->isKindOf(KINDOF_INFANTRY) || obj->isKindOf(KINDOF_VEHICLE)) && !obj->isKindOf(KINDOF_AIRCRAFT))
				++n;
		}
		return n;
	}

	void writeResult( const char *outcome, UnsignedInt frame )
	{
		if (s_resultWritten || !TheGlobalData)
			return;
		s_resultWritten = TRUE;

		AsciiString dir = TheGlobalData->getPath_UserData();
		dir.concat("NetTest\\");
		CreateDirectory(dir.str(), nullptr);
		AsciiString path = dir;
		path.concat("result.txt");

		FILE *fp = fopen(path.str(), "w");
		if (!fp)
			return;
		const UnsignedInt now = timeGetTime();
		const UnsignedInt wallMs = s_firstFrameTime ? now - s_firstFrameTime : 0;
		fprintf(fp, "role=%s\n", roleName());
		fprintf(fp, "outcome=%s\n", outcome);
		fprintf(fp, "frame=%u\n", frame);
		fprintf(fp, "targetFrame=%d\n", TheNetTest.seconds * LOGICFRAMES_PER_SECOND);
		fprintf(fp, "wallMs=%u\n", wallMs);
		fprintf(fp, "logicFps=%.2f\n", wallMs ? (s_framesSeen * 1000.0) / wallMs : 0.0);
		fprintf(fp, "maxStallMs=%u\n", s_maxStallMs);
		fprintf(fp, "stallsOver250ms=%u\n", s_stallsOver250);
		fprintf(fp, "lossPercent=%d\n", TheNetTest.lossPercent);
		fprintf(fp, "droppedPackets=%u\n", s_droppedPackets);
		fprintf(fp, "desyncFrame=%d\n", TheNetTest.desyncFrame);
		fprintf(fp, "sawCRCMismatch=%d\n", (TheNetwork && TheNetwork->sawCRCMismatch()) ? 1 : 0);
		if (TheNetwork)
		{
			fprintf(fp, "runAhead=%u\n", TheNetwork->getRunAhead());
			fprintf(fp, "inBytesPerSec=%.0f\n", TheNetwork->getIncomingBytesPerSecond());
			fprintf(fp, "outBytesPerSec=%.0f\n", TheNetwork->getOutgoingBytesPerSecond());
		}
		fprintf(fp, "exeCRC=%8.8X\niniCRC=%8.8X\n", TheGlobalData->m_exeCRC, TheGlobalData->m_iniCRC);
		fprintf(fp, "stressUnits=%d\nstressSent=%d\nmaxGroundUnits=%d\n", TheNetTest.stressUnits, s_stressSent ? 1 : 0, s_maxGroundUnits);
		fclose(fp);
	}
} // namespace

void NetTest_MainMenuUpdate()
{
	if (!NetTest_IsActive() || s_lobbyOpened || !TheShell)
		return;
	s_lobbyOpened = TRUE;
	TheShell->push("Menus/LanLobbyMenu.wnd");
}

void NetTest_LanLobbyUpdate()
{
	if (!NetTest_IsActive() || !TheLAN)
		return;
	if (++s_lobbyTicks == 1 && TheNetTest.name[0] != '\0')
	{
		UnicodeString name;
		name.translate(AsciiString(TheNetTest.name));
		TheLAN->RequestSetName(name);
	}
	// Give the lobby a moment to come up and announce us.
	if (s_lobbyTicks < 60)
		return;
	if (TheLAN->GetMyGame() != nullptr)
		return;

	if (TheNetTest.role == NETTEST_HOST)
	{
		if (!s_created)
		{
			s_created = TRUE;
			TheLAN->RequestGameCreate(L"", FALSE);
		}
		return;
	}

	const UnsignedInt now = timeGetTime();
	if (TheNetTest.joinIP != 0 && now - s_lastJoinTry > 3000)
	{
		s_lastJoinTry = now;
		TheLAN->RequestGameJoinDirectConnect(TheNetTest.joinIP);
	}
}

Bool NetTest_LanGameOptionsUpdate()
{
	if (!NetTest_IsActive() || !TheLAN)
		return FALSE;
	LANGameInfo *game = TheLAN->GetMyGame();
	if (!game || game->isGameInProgress())
		return FALSE;

	const UnsignedInt now = timeGetTime();
	if (now - s_lastAcceptTry < 2000)
		return FALSE;
	s_lastAcceptTry = now;

	if (TheNetTest.role == NETTEST_JOIN)
	{
		const Int local = game->getLocalSlotNum();
		LANGameSlot *slot = local >= 0 ? game->getLANSlot(local) : nullptr;
		if (slot && !slot->isAccepted())
			TheLAN->RequestAccept();
		return FALSE;
	}

	// Host: start once enough human players accepted.
	Int humans = 0;
	Int accepted = 0;
	for (Int i = 0; i < MAX_SLOTS; ++i)
	{
		LANGameSlot *slot = game->getLANSlot(i);
		if (slot && slot->isHuman())
		{
			++humans;
			if (i == 0 || slot->isAccepted())
				++accepted;
		}
	}
	// Start once: StartPressed() begins the start countdown, and pressing it again restarts it.
	if (!s_startRequested && humans >= TheNetTest.players && accepted == humans)
	{
		s_startRequested = TRUE;
		return TRUE;
	}
	return FALSE;
}

AsciiString NetTest_PickMap( const AsciiString &preferred )
{
	if (!NetTest_IsActive() || !TheMapCache)
		return preferred;
	const MapMetaData *current = TheMapCache->findMap(preferred);
	if (current && current->m_numPlayers >= TheNetTest.players)
		return preferred;

	AsciiString best = preferred;
	Int bestSlots = 0;
	for (MapCache::const_iterator it = TheMapCache->begin(); it != TheMapCache->end(); ++it)
	{
		const MapMetaData &md = it->second;
		if (!md.m_isMultiplayer || !md.m_isOfficial || md.m_numPlayers < TheNetTest.players)
			continue;
		if (bestSlots == 0 || md.m_numPlayers < bestSlots)
		{
			bestSlots = md.m_numPlayers;
			best = it->first;
		}
	}
	return best;
}

void NetTest_OnLogicFrame( UnsignedInt frame )
{
	if (!NetTest_IsActive() || s_resultWritten)
		return;

	const UnsignedInt now = timeGetTime();
	if (s_firstFrameTime == 0)
	{
		s_firstFrameTime = now;
	}
	else if (frame != s_lastFrame)
	{
		const UnsignedInt gap = now - s_lastFrameTime;
		if (gap > s_maxStallMs)
			s_maxStallMs = gap;
		if (gap > 250)
			++s_stallsOver250;
	}
	if (frame != s_lastFrame)
	{
		++s_framesSeen;
		s_lastFrame = frame;
		s_lastFrameTime = now;
	}

	// ZHO -netTestStress: the host orders the stress spawn once, through the normal command stream
	if (frame % LOGICFRAMES_PER_SECOND == 0)
	{
		const Int units = countGroundUnits();
		if (units > s_maxGroundUnits)
			s_maxGroundUnits = units;
	}
	if (!s_stressSent && TheNetTest.role == NETTEST_HOST && TheNetTest.stressUnits > 0 && frame >= LOGICFRAMES_PER_SECOND)
	{
		s_stressSent = TRUE;
		GameMessage *msg = TheMessageStream->appendMessage(GameMessage::MSG_ZHO_STRESS_SPAWN);
		msg->appendIntegerArgument(TheNetTest.stressUnits);
		msg->appendBooleanArgument(TheGlobalData->m_stressFormation);
	}

	if ((Int)frame >= TheNetTest.seconds * LOGICFRAMES_PER_SECOND)
	{
		writeResult("completed", frame);
		TheGameEngine->setQuitting(TRUE);
	}
}

void NetTest_OnMismatch( UnsignedInt frame )
{
	if (!NetTest_IsActive())
		return;
	writeResult("mismatch", frame);
}

UnsignedInt NetTest_ReportedCRC( UnsignedInt crc, UnsignedInt frame )
{
	if (NetTest_IsActive() && TheNetTest.desyncFrame > 0 && (Int)frame >= TheNetTest.desyncFrame)
		return crc ^ 0x5A5A0001u;
	return crc;
}

Bool NetTest_DropIncomingPacket()
{
	if (!NetTest_IsActive() || TheNetTest.lossPercent <= 0)
		return FALSE;
	// Only once the match runs: lobby traffic is not what is being measured.
	if (!TheGameLogic || !TheGameLogic->isInGame() || TheGameLogic->isInShellGame())
		return FALSE;
	if ((rand() % 100) < TheNetTest.lossPercent)
	{
		++s_droppedPackets;
		return TRUE;
	}
	return FALSE;
}

Int NetTest_ParseRole( char *args[], int num )
{
	if (num > 1)
	{
		if (stricmp(args[1], "host") == 0)
			TheNetTest.role = NETTEST_HOST;
		else if (stricmp(args[1], "join") == 0)
			TheNetTest.role = NETTEST_JOIN;
	}
	return 2;
}

Int NetTest_ParseJoin( char *args[], int num )
{
	if (num > 1)
		TheNetTest.joinIP = ResolveIP(AsciiString(args[1]));
	return 2;
}

Int NetTest_ParsePlayers( char *args[], int num )
{
	if (num > 1)
		TheNetTest.players = atoi(args[1]);
	return 2;
}

Int NetTest_ParseSeconds( char *args[], int num )
{
	if (num > 1)
		TheNetTest.seconds = atoi(args[1]);
	return 2;
}

Int NetTest_ParseDesyncFrame( char *args[], int num )
{
	if (num > 1)
		TheNetTest.desyncFrame = atoi(args[1]);
	return 2;
}

Int NetTest_ParseLoss( char *args[], int num )
{
	if (num > 1)
		TheNetTest.lossPercent = atoi(args[1]);
	return 2;
}

Int NetTest_ParseIP( char *args[], int num )
{
	if (num > 1)
		TheNetTest.localIP = ResolveIP(AsciiString(args[1]));
	return 2;
}

Int NetTest_ParseName( char *args[], int num )
{
	if (num > 1)
	{
		strncpy(TheNetTest.name, args[1], sizeof(TheNetTest.name) - 1);
		TheNetTest.name[sizeof(TheNetTest.name) - 1] = '\0';
	}
	return 2;
}

Int NetTest_ParseStress( char *args[], int num )
{
	if (num > 1)
	{
		Int n = atoi(args[1]);
		TheNetTest.stressUnits = n < 0 ? 0 : (n > 1000 ? 1000 : n);
	}
	return 2;
}
