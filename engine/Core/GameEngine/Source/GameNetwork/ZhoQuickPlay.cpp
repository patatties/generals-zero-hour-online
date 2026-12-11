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

// ZhoQuickPlay.cpp //////////////////////////////////////////////////////////
// Mod: join or host from the command line. See ZhoQuickPlay.h.

#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "GameNetwork/ZhoQuickPlay.h"

#include "Lib/ZhoLog.h"
#include "GameClient/MapUtil.h"
#include "GameNetwork/LANAPI.h"
#include "GameNetwork/networkutil.h"

#include <stdlib.h>
#include <string.h>

namespace
{
	ZhoQuickMode s_mode = ZHOQUICK_OFF;
	UnsignedInt s_joinIP = 0;
	AsciiString s_joinTarget;			// as given, for the log
	UnsignedInt s_passwordHash = 0;	// the password itself is not kept
	UnicodeString s_gameName;
	AsciiString s_map;
	Int s_maxPlayers = 0;
	Int s_startingCash = -1;
	Int s_superweapons = -1;
	Int s_who = -1;

	Bool s_screenOpened = FALSE;
	Bool s_cancelled = FALSE;
	UnicodeString s_hostedGame;

	Bool sameNoCase( const AsciiString &a, const char *b )
	{
		return stricmp(a.str(), b) == 0;
	}

	// "maps\tournament desert\tournament desert.map" -> "tournament desert"
	AsciiString leafName( const AsciiString &path )
	{
		const char *s = path.str();
		const char *slash = strrchr(s, '\\');
		const char *fs = strrchr(s, '/');
		if (fs && (!slash || fs > slash))
			slash = fs;
		AsciiString leaf(slash ? slash + 1 : s);
		const char *dot = strrchr(leaf.str(), '.');
		if (dot)
			leaf.truncateTo((Int)(dot - leaf.str()));
		return leaf;
	}
} // namespace

ZhoQuickMode ZhoQuickPlay_GetMode()
{
	return s_cancelled ? ZHOQUICK_OFF : s_mode;
}

Bool ZhoQuickPlay_IsHost()
{
	ZhoQuickMode m = ZhoQuickPlay_GetMode();
	return m == ZHOQUICK_HOST_LAN || m == ZHOQUICK_HOST_ONLINE;
}

Bool ZhoQuickPlay_IsOnline()
{
	return ZhoQuickPlay_GetMode() == ZHOQUICK_HOST_ONLINE;
}

Bool ZhoQuickPlay_WantsMultiplayerScreen()
{
	return ZhoQuickPlay_GetMode() != ZHOQUICK_OFF && !s_screenOpened;
}

void ZhoQuickPlay_MultiplayerScreenOpened()
{
	s_screenOpened = TRUE;
}

void ZhoQuickPlay_Cancel( const char *why )
{
	if (s_mode == ZHOQUICK_OFF || s_cancelled)
		return;
	s_cancelled = TRUE;
	ZHO_LOG(ZHO_LOG_NORMAL, ("quickplay: stopped, %s", why ? why : "no reason"));
}

UnsignedInt ZhoQuickPlay_GetJoinIP()
{
	// resolved on first use: a host name needs Winsock, which is up once the multiplayer screen is
	if (s_joinIP == 0 && s_mode == ZHOQUICK_JOIN && !s_cancelled)
	{
		s_joinIP = ResolveIP(s_joinTarget);
		if (s_joinIP == 0)
			ZhoQuickPlay_Cancel("-join: the address cannot be found");
	}
	return s_joinIP;
}

UnsignedInt ZhoQuickPlay_JoinPasswordHash()
{
	return s_mode == ZHOQUICK_JOIN ? s_passwordHash : 0;
}

void ZhoQuickPlay_OnJoinResult( Int lanReturnType )
{
	if (ZhoQuickPlay_GetMode() != ZHOQUICK_JOIN)
		return;
	if (lanReturnType == LANAPIInterface::RET_OK)
	{
		ZHO_LOG(ZHO_LOG_NORMAL, ("quickplay: joined the game at %s", s_joinTarget.str()));
		s_cancelled = TRUE;	// done: nothing more to do
		return;
	}
	const char *why = "refused";
	switch (lanReturnType)
	{
		case LANAPIInterface::RET_GAME_FULL: why = "the game is full"; break;
		case LANAPIInterface::RET_DUPLICATE_NAME: why = "a player there has the same name"; break;
		case LANAPIInterface::RET_CRC_MISMATCH: why = "the host runs another version"; break;
		case LANAPIInterface::RET_GAME_STARTED: why = "the game has started"; break;
		case LANAPIInterface::RET_ZHO_WRONG_PASSWORD: why = s_passwordHash ? "wrong password" : "the game needs a password (-password)"; break;
		case LANAPIInterface::RET_GAME_GONE:	// not hosting (yet)
		case LANAPIInterface::RET_TIMEOUT: return;	// no answer: the lobby keeps trying until the 20 s are over
		case LANAPIInterface::RET_BUSY: return;
		default: break;
	}
	AsciiString text;
	text.format("join of %s refused: %s; staying in the multiplayer screen", s_joinTarget.str(), why);
	ZhoQuickPlay_Cancel(text.str());
}

UnicodeString ZhoQuickPlay_GetGameName()
{
	return s_gameName;
}

Int ZhoQuickPlay_GetWho()
{
	return s_who;
}

void ZhoQuickPlay_SetHostedGame( const UnicodeString &gameKey )
{
	s_hostedGame = gameKey;
	ZHO_LOG(ZHO_LOG_NORMAL, ("quickplay: hosting%s%s", s_passwordHash ? " with a password" : "", s_gameName.isEmpty() ? "" : " under its own name"));
}

Bool ZhoQuickPlay_IsHostedGame( const UnicodeString &gameKey )
{
	return !s_hostedGame.isEmpty() && s_hostedGame.compare(gameKey) == 0;
}

UnsignedInt ZhoQuickPlay_HostPasswordHash()
{
	return (s_mode == ZHOQUICK_HOST_LAN || s_mode == ZHOQUICK_HOST_ONLINE) ? s_passwordHash : 0;
}

AsciiString ZhoQuickPlay_PickMap( const AsciiString &preferred )
{
	if (!ZhoQuickPlay_IsHost() || s_map.isEmpty() || TheMapCache == nullptr)
		return preferred;

	char buf[_MAX_PATH];
	strlcpy(buf, s_map.str(), ARRAY_SIZE(buf));
	for (char *p = buf; *p; ++p)
		*p = (*p == '/') ? '\\' : (char)tolower((UnsignedByte)*p);
	AsciiString want(buf);
	AsciiString wantSub, wantSubMap;
	wantSub.format("\\%s", buf);
	wantSubMap.format("\\%s.map", buf);
	AsciiString wantLeaf = leafName(want);
	UnicodeString wantDisplay;
	wantDisplay.translate(s_map);

	const MapMetaData *byLeaf = nullptr;
	const MapMetaData *byDisplay = nullptr;
	for (MapCache::const_iterator it = TheMapCache->begin(); it != TheMapCache->end(); ++it)
	{
		const MapMetaData &md = it->second;
		if (!md.m_isMultiplayer)
			continue;
		AsciiString key = it->first;	// lower case path
		// the path under the user data or game folder, with or without "maps\"
		if (key.compareNoCase(want) == 0 || key.endsWithNoCase(wantSub) || key.endsWithNoCase(wantSubMap))
		{
			ZHO_LOG(ZHO_LOG_NORMAL, ("quickplay: map %s", md.m_fileName.str()));
			return md.m_fileName;
		}
		if (byLeaf == nullptr && sameNoCase(leafName(key), wantLeaf.str()))
			byLeaf = &md;
		if (byDisplay == nullptr && md.m_displayName.compareNoCase(wantDisplay) == 0)
			byDisplay = &md;
	}
	const MapMetaData *found = byLeaf ? byLeaf : byDisplay;
	if (found)
	{
		ZHO_LOG(ZHO_LOG_NORMAL, ("quickplay: map %s", found->m_fileName.str()));
		return found->m_fileName;
	}
	ZHO_LOG(ZHO_LOG_NORMAL, ("quickplay: map '%s' not found among the multiplayer maps, using %s", s_map.str(), preferred.str()));
	return preferred;
}

Int ZhoQuickPlay_GetMaxPlayers()
{
	return ZhoQuickPlay_IsHost() ? s_maxPlayers : 0;
}

Int ZhoQuickPlay_GetStartingCash()
{
	return ZhoQuickPlay_IsHost() ? s_startingCash : -1;
}

Int ZhoQuickPlay_GetSuperweapons()
{
	return ZhoQuickPlay_IsHost() ? s_superweapons : -1;
}

UnsignedInt ZhoQuickPlay_PasswordHash( const char *password )
{
	// FNV-1a over a fixed prefix and the password: the password itself never goes over the network.
	UnsignedInt h = 2166136261u;
	const char *salt = "zho-lan-password:";
	for (const char *p = salt; *p; ++p) { h ^= (UnsignedByte)*p; h *= 16777619u; }
	for (const char *p = password; p && *p; ++p) { h ^= (UnsignedByte)*p; h *= 16777619u; }
	return h ? h : 1;
}

// --- command line ------------------------------------------------------------------------------

Int ZhoQuickPlay_ParseJoin( char *args[], int num )
{
	if (num > 1)
	{
		s_joinTarget = args[1];
		s_joinIP = 0;
		if (s_mode == ZHOQUICK_OFF && s_joinTarget.isNotEmpty())
			s_mode = ZHOQUICK_JOIN;
		return 2;
	}
	return 1;
}

Int ZhoQuickPlay_ParsePassword( char *args[], int num )
{
	if (num > 1)
	{
		s_passwordHash = args[1][0] ? ZhoQuickPlay_PasswordHash(args[1]) : 0;
		return 2;
	}
	return 1;
}

Int ZhoQuickPlay_ParseHost( char *args[], int num )
{
	if (num > 1)
	{
		if (stricmp(args[1], "lan") == 0)
			s_mode = ZHOQUICK_HOST_LAN;
		else if (stricmp(args[1], "online") == 0 || stricmp(args[1], "steam") == 0)
			s_mode = ZHOQUICK_HOST_ONLINE;
		else
			ZHO_LOG(ZHO_LOG_NORMAL, ("quickplay: -host %s: use lan or online", args[1]));
		return 2;
	}
	return 1;
}

Int ZhoQuickPlay_ParseGameName( char *args[], int num )
{
	if (num > 1)
	{
		// UTF-8 from the command line (TwoFly passes what the player typed)
		UnicodeString name;
		WideChar wide[g_zhoGameTitleLength + 1];
		Int n = MultiByteToWideChar(CP_UTF8, 0, args[1], -1, wide, g_zhoGameTitleLength + 1);
		if (n <= 0)
			n = MultiByteToWideChar(CP_ACP, 0, args[1], -1, wide, g_zhoGameTitleLength + 1);
		wide[g_zhoGameTitleLength] = 0;
		if (n > 0)
			name.set(wide);
		name.trim();
		s_gameName = name;
		return 2;
	}
	return 1;
}

Int ZhoQuickPlay_ParseHostMap( char *args[], int num )
{
	if (num > 1)
	{
		s_map = args[1];
		return 2;
	}
	return 1;
}

Int ZhoQuickPlay_ParsePlayers( char *args[], int num )
{
	if (num > 1)
	{
		Int n = atoi(args[1]);
		s_maxPlayers = n < 2 ? 2 : (n > MAX_SLOTS ? MAX_SLOTS : n);
		return 2;
	}
	return 1;
}

Int ZhoQuickPlay_ParseStartingCash( char *args[], int num )
{
	if (num > 1)
	{
		Int n = atoi(args[1]);
		s_startingCash = n < 0 ? 0 : n;
		return 2;
	}
	return 1;
}

Int ZhoQuickPlay_ParseSuperweapons( char *args[], int num )
{
	if (num > 1)
	{
		if (stricmp(args[1], "on") == 0 || stricmp(args[1], "yes") == 0 || strcmp(args[1], "1") == 0)
			s_superweapons = 1;
		else if (stricmp(args[1], "off") == 0 || stricmp(args[1], "no") == 0 || strcmp(args[1], "0") == 0)
			s_superweapons = 0;
		return 2;
	}
	return 1;
}

Int ZhoQuickPlay_ParseWho( char *args[], int num )
{
	if (num > 1)
	{
		if (stricmp(args[1], "friends") == 0)
			s_who = 1;
		else if (stricmp(args[1], "all") == 0)
			s_who = 0;
		return 2;
	}
	return 1;
}
