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

///////////////////////////////////////////////////////////////////////////////////////
// FILE: SteamService.cpp
// Description: Steam integration through the flat C API of a run-time loaded steam_api.dll.
// See SteamService.h for the model.
///////////////////////////////////////////////////////////////////////////////////////

#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "GameNetwork/Steam/SteamService.h"
#include "Common/UserPreferences.h"
#include "Common/version.h"
#include "Common/GlobalData.h"
#include "GameNetwork/NetworkDefs.h"
#include "Lib/ZhoLog.h"

//-------------------------------------------------------------------------------------------------
// Steamworks ABI, declared here so that no Steamworks header is needed.
// Layouts follow steam_api_common.h / steamnetworkingtypes.h (Windows: callbacks packed at 8).
//-------------------------------------------------------------------------------------------------
typedef unsigned __int64 SteamU64;
typedef SteamU64 SteamAPICall_t;
typedef Int HSteamPipe;
typedef Int HSteamUser;

#pragma pack(push, 8)
struct SteamCallbackMsg
{
	HSteamUser m_hSteamUser;
	Int m_iCallback;
	UnsignedByte *m_pubParam;
	Int m_cubParam;
};

struct SteamAPICallCompleted
{
	enum { k_iCallback = 703 };
	SteamAPICall_t m_hAsyncCall;
	Int m_iCallback;
	UnsignedInt m_cubParam;
};

struct SteamLobbyEnter
{
	enum { k_iCallback = 504 };
	SteamU64 m_ulSteamIDLobby;
	UnsignedInt m_rgfChatPermissions;
	bool m_bLocked;
	UnsignedInt m_EChatRoomEnterResponse;
};

struct SteamLobbyMatchList
{
	enum { k_iCallback = 510 };
	UnsignedInt m_nLobbiesMatching;
};

struct SteamLobbyCreated
{
	enum { k_iCallback = 513 };
	Int m_eResult;
	SteamU64 m_ulSteamIDLobby;
};

struct SteamFriendGameInfo
{
	SteamU64 m_gameID;
	UnsignedInt m_unGameIP;
	UnsignedShort m_usGamePort;
	UnsignedShort m_usQueryPort;
	SteamU64 m_steamIDLobby;
};

struct SteamRichPresenceJoinRequested
{
	enum { k_iCallback = 337 };
	SteamU64 m_steamIDFriend;
	char m_rgchConnect[256];
};
#pragma pack(pop)

/// SteamNetworkPingLocation_t: opaque.
struct SteamPingLocation
{
	UnsignedByte m_data[512];
};

#pragma pack(push, 1)
struct SteamNetIdentity
{
	Int m_eType;		///< 16 = SteamID
	Int m_cbSize;
	union
	{
		SteamU64 m_steamID64;
		UnsignedInt m_reserved[32];
	};
};
#pragma pack(pop)

struct SteamNetMessageSessionRequest
{
	enum { k_iCallback = 1251 };
	SteamNetIdentity m_identityRemote;
};

struct SteamNetMessage
{
	void *m_pData;
	Int m_cbSize;
	UnsignedInt m_conn;
	SteamNetIdentity m_identityPeer;
	__int64 m_nConnUserData;
	__int64 m_usecTimeReceived;
	__int64 m_nMessageNumber;
	void (*m_pfnFreeData)(SteamNetMessage *);
	void (*m_pfnRelease)(SteamNetMessage *);
	Int m_nChannel;
	Int m_nFlags;
	__int64 m_nUserData;
	UnsignedShort m_idxLane;
	UnsignedShort _pad1__;
};

// Guard the hand-written layouts against the Steamworks headers (32-bit Windows build).
static_assert(sizeof(SteamNetIdentity) == 136, "SteamNetworkingIdentity layout");
static_assert(sizeof(SteamLobbyEnter) == 24, "LobbyEnter_t layout");
static_assert(sizeof(SteamLobbyCreated) == 16, "LobbyCreated_t layout");
static_assert(sizeof(SteamAPICallCompleted) == 16, "SteamAPICallCompleted_t layout");
static_assert(sizeof(SteamFriendGameInfo) == 24, "FriendGameInfo_t layout");
static_assert(sizeof(SteamRichPresenceJoinRequested) == 264, "GameRichPresenceJoinRequested_t layout");
static_assert(sizeof(void *) != 4 || offsetof(SteamNetMessage, m_identityPeer) == 12, "SteamNetworkingMessage_t layout");
static_assert(sizeof(void *) != 4 || offsetof(SteamNetMessage, m_nConnUserData) == 152, "SteamNetworkingMessage_t layout");
static_assert(sizeof(void *) != 4 || sizeof(SteamCallbackMsg) == 16, "CallbackMsg_t layout");

enum
{
	k_ESteamNetworkingIdentityType_SteamID = 16,
	k_ELobbyTypePublic = 2,
	k_ELobbyComparisonEqual = 0,
	k_ELobbyDistanceFilterWorldwide = 3,
	k_EChatRoomEnterResponseSuccess = 1,
	k_EResultOK = 1,
	k_nSteamNetworkingSend_UnreliableNoNagleAutoRestart = 1 | 32,
	k_EFriendFlagImmediate = 4,
	k_EFriendRelationshipFriend = 3,
	k_EPersonaStateOffline = 0,
	k_EPersonaStateAway = 3,
	k_EPersonaStateSnooze = 4,
	k_EPersonaStateInvisible = 7,
};

static const UnsignedInt PING_LOCATION_RETRY_MS = 5 * 1000;
static const UnsignedInt PING_LOCATION_REFRESH_MS = 5 * 60 * 1000;
static const UnsignedInt PING_CACHE_MS = 15 * 1000;
static const char *PING_KEY = "ping";

static const Int ROOM_MAX_MEMBERS = 250;
static const UnsignedInt ROOM_MERGE_INTERVAL_MS = 30 * 1000;
static const char *ROOM_KEY = "gzh_room";
static const char *VERSION_KEY = "gzh_ver";
static const SteamU64 STEAMID_INDIVIDUAL_BASE = 0x0110000100000000ULL;	// public universe, individual, desktop instance

//-------------------------------------------------------------------------------------------------
// Flat API function pointers
//-------------------------------------------------------------------------------------------------
#define STEAMCALL __cdecl

typedef bool (STEAMCALL *PFN_Init)();
typedef void (STEAMCALL *PFN_Shutdown)();
typedef HSteamPipe (STEAMCALL *PFN_GetHSteamPipe)();
typedef void (STEAMCALL *PFN_ManualDispatch_Init)();
typedef void (STEAMCALL *PFN_ManualDispatch_RunFrame)(HSteamPipe);
typedef bool (STEAMCALL *PFN_ManualDispatch_GetNextCallback)(HSteamPipe, SteamCallbackMsg *);
typedef void (STEAMCALL *PFN_ManualDispatch_FreeLastCallback)(HSteamPipe);
typedef bool (STEAMCALL *PFN_ManualDispatch_GetAPICallResult)(HSteamPipe, SteamAPICall_t, void *, Int, Int, bool *);
typedef void *(STEAMCALL *PFN_Accessor)();

typedef SteamU64 (STEAMCALL *PFN_User_GetSteamID)(void *);
typedef const char *(STEAMCALL *PFN_Friends_GetPersonaName)(void *);
typedef const char *(STEAMCALL *PFN_Friends_GetFriendPersonaName)(void *, SteamU64);
typedef bool (STEAMCALL *PFN_Friends_SetRichPresence)(void *, const char *, const char *);
typedef void (STEAMCALL *PFN_Friends_ClearRichPresence)(void *);
typedef void (STEAMCALL *PFN_Friends_ActivateGameOverlay)(void *, const char *);
typedef Int (STEAMCALL *PFN_Friends_GetFriendCount)(void *, Int);
typedef SteamU64 (STEAMCALL *PFN_Friends_GetFriendByIndex)(void *, Int, Int);
typedef Int (STEAMCALL *PFN_Friends_GetFriendPersonaState)(void *, SteamU64);
typedef Int (STEAMCALL *PFN_Friends_GetFriendRelationship)(void *, SteamU64);
typedef bool (STEAMCALL *PFN_Friends_GetFriendGamePlayed)(void *, SteamU64, SteamFriendGameInfo *);
typedef bool (STEAMCALL *PFN_Friends_InviteUserToGame)(void *, SteamU64, const char *);

typedef SteamAPICall_t (STEAMCALL *PFN_MM_RequestLobbyList)(void *);
typedef void (STEAMCALL *PFN_MM_AddStringFilter)(void *, const char *, const char *, Int);
typedef void (STEAMCALL *PFN_MM_AddDistanceFilter)(void *, Int);
typedef void (STEAMCALL *PFN_MM_AddResultCountFilter)(void *, Int);
typedef SteamU64 (STEAMCALL *PFN_MM_GetLobbyByIndex)(void *, Int);
typedef SteamAPICall_t (STEAMCALL *PFN_MM_CreateLobby)(void *, Int, Int);
typedef SteamAPICall_t (STEAMCALL *PFN_MM_JoinLobby)(void *, SteamU64);
typedef void (STEAMCALL *PFN_MM_LeaveLobby)(void *, SteamU64);
typedef Int (STEAMCALL *PFN_MM_GetNumLobbyMembers)(void *, SteamU64);
typedef SteamU64 (STEAMCALL *PFN_MM_GetLobbyMemberByIndex)(void *, SteamU64, Int);
typedef bool (STEAMCALL *PFN_MM_SetLobbyData)(void *, SteamU64, const char *, const char *);
typedef void (STEAMCALL *PFN_MM_SetLobbyMemberData)(void *, SteamU64, const char *, const char *);
typedef const char *(STEAMCALL *PFN_MM_GetLobbyMemberData)(void *, SteamU64, SteamU64, const char *);

typedef Int (STEAMCALL *PFN_NM_SendMessageToUser)(void *, const SteamNetIdentity &, const void *, UnsignedInt, Int, Int);
typedef Int (STEAMCALL *PFN_NM_ReceiveMessagesOnChannel)(void *, Int, SteamNetMessage **, Int);
typedef bool (STEAMCALL *PFN_NM_AcceptSessionWithUser)(void *, const SteamNetIdentity &);
typedef void (STEAMCALL *PFN_NU_InitRelayNetworkAccess)(void *);
typedef float (STEAMCALL *PFN_NU_GetLocalPingLocation)(void *, SteamPingLocation *);
typedef Int (STEAMCALL *PFN_NU_EstimatePingTimeFromLocalHost)(void *, const SteamPingLocation *);
typedef void (STEAMCALL *PFN_NU_ConvertPingLocationToString)(void *, const SteamPingLocation *, char *, Int);
typedef bool (STEAMCALL *PFN_NU_ParsePingLocationString)(void *, const char *, SteamPingLocation *);
typedef void (STEAMCALL *PFN_Message_Release)(SteamNetMessage *);

struct SteamFlat
{
	PFN_Init Init;
	PFN_Shutdown Shutdown;
	PFN_GetHSteamPipe GetHSteamPipe;
	PFN_ManualDispatch_Init MD_Init;
	PFN_ManualDispatch_RunFrame MD_RunFrame;
	PFN_ManualDispatch_GetNextCallback MD_GetNextCallback;
	PFN_ManualDispatch_FreeLastCallback MD_FreeLastCallback;
	PFN_ManualDispatch_GetAPICallResult MD_GetAPICallResult;

	PFN_User_GetSteamID User_GetSteamID;
	PFN_Friends_GetPersonaName Friends_GetPersonaName;
	PFN_Friends_GetFriendPersonaName Friends_GetFriendPersonaName;
	PFN_Friends_SetRichPresence Friends_SetRichPresence;
	PFN_Friends_ClearRichPresence Friends_ClearRichPresence;
	PFN_Friends_ActivateGameOverlay Friends_ActivateGameOverlay;
	PFN_Friends_GetFriendCount Friends_GetFriendCount;
	PFN_Friends_GetFriendByIndex Friends_GetFriendByIndex;
	PFN_Friends_GetFriendPersonaState Friends_GetFriendPersonaState;
	PFN_Friends_GetFriendRelationship Friends_GetFriendRelationship;
	PFN_Friends_GetFriendGamePlayed Friends_GetFriendGamePlayed;
	PFN_Friends_InviteUserToGame Friends_InviteUserToGame;

	PFN_MM_RequestLobbyList MM_RequestLobbyList;
	PFN_MM_AddStringFilter MM_AddStringFilter;
	PFN_MM_AddDistanceFilter MM_AddDistanceFilter;
	PFN_MM_AddResultCountFilter MM_AddResultCountFilter;
	PFN_MM_GetLobbyByIndex MM_GetLobbyByIndex;
	PFN_MM_CreateLobby MM_CreateLobby;
	PFN_MM_JoinLobby MM_JoinLobby;
	PFN_MM_LeaveLobby MM_LeaveLobby;
	PFN_MM_GetNumLobbyMembers MM_GetNumLobbyMembers;
	PFN_MM_GetLobbyMemberByIndex MM_GetLobbyMemberByIndex;
	PFN_MM_SetLobbyData MM_SetLobbyData;
	PFN_MM_SetLobbyMemberData MM_SetLobbyMemberData;
	PFN_MM_GetLobbyMemberData MM_GetLobbyMemberData;

	PFN_NM_SendMessageToUser NM_SendMessageToUser;
	PFN_NM_ReceiveMessagesOnChannel NM_ReceiveMessagesOnChannel;
	PFN_NM_AcceptSessionWithUser NM_AcceptSessionWithUser;
	PFN_NU_InitRelayNetworkAccess NU_InitRelayNetworkAccess;
	PFN_NU_GetLocalPingLocation NU_GetLocalPingLocation;
	PFN_NU_EstimatePingTimeFromLocalHost NU_EstimatePingTimeFromLocalHost;
	PFN_NU_ConvertPingLocationToString NU_ConvertPingLocationToString;
	PFN_NU_ParsePingLocationString NU_ParsePingLocationString;
	PFN_Message_Release Message_Release;
};

static SteamFlat s_api;

SteamService *TheSteam = nullptr;

SteamService *GetSteamService()
{
	if (TheSteam == nullptr)
		TheSteam = NEW SteamService;
	return TheSteam;
}

//-------------------------------------------------------------------------------------------------
static UnicodeString utf8ToUnicode(const char *text)
{
	UnicodeString result;
	if (text == nullptr || *text == 0)
		return result;
	WCHAR wide[256];
	Int len = MultiByteToWideChar(CP_UTF8, 0, text, -1, wide, ARRAY_SIZE(wide));
	if (len <= 0)
		return result;
	wide[ARRAY_SIZE(wide) - 1] = 0;
	result = wide;
	return result;
}

static SteamNetIdentity identityForIP(UnsignedInt ip)
{
	SteamNetIdentity id;
	memset(&id, 0, sizeof(id));
	id.m_eType = k_ESteamNetworkingIdentityType_SteamID;
	id.m_cbSize = sizeof(SteamU64);
	id.m_steamID64 = SteamService::steamIDFromIP(ip);
	return id;
}

//-------------------------------------------------------------------------------------------------
SteamService::SteamService() :
	m_initTried(FALSE),
	m_available(FALSE),
	m_disabled(FALSE),
	m_appID(2732960),
	m_dll(nullptr),
	m_pipe(0),
	m_localSteamID(0),
	m_localIP(0),
	m_user(nullptr),
	m_friends(nullptr),
	m_matchmaking(nullptr),
	m_netMessages(nullptr),
	m_netUtils(nullptr),
	m_roomState(ROOM_IDLE),
	m_room(0),
	m_roomEntered(FALSE),
	m_wantRoom(FALSE),
	m_mergeSearch(FALSE),
	m_nextMergeCheck(0),
	m_pendingJoinIP(0),
	m_numMemberData(0),
	m_nextPingLocationUpdate(0),
	m_numPingCache(0)
{
	memset(&s_api, 0, sizeof(s_api));
}

SteamService::~SteamService()
{
	shutdown();
}

SteamU64 SteamService::steamIDFromIP(UnsignedInt ip)
{
	return STEAMID_INDIVIDUAL_BASE | (SteamU64)ip;
}

UnsignedInt SteamService::ipFromSteamID(SteamU64 steamID)
{
	return (UnsignedInt)(steamID & 0xFFFFFFFFULL);
}

//-------------------------------------------------------------------------------------------------
// Where steam_api.dll can be: next to our exe (the packed generals.exe extracts it into its run folder),
// the working directory, and the Steam install of Zero Hour (EA ships a 32-bit copy there). Old packs
// and anti-virus quarantine can leave the run folder without it, so the Steam install is the fallback.
//-------------------------------------------------------------------------------------------------
static const char *ZH_STEAM_FOLDER = "steamapps\\common\\Command & Conquer Generals - Zero Hour";

static Bool readRegString(HKEY root, const char *key, const char *value, REGSAM view, char *out, DWORD size)
{
	HKEY h;
	if (RegOpenKeyExA(root, key, 0, KEY_READ | view, &h) != ERROR_SUCCESS)
		return FALSE;
	DWORD type = 0, len = size - 1;
	LONG r = RegQueryValueExA(h, value, nullptr, &type, (LPBYTE)out, &len);
	RegCloseKey(h);
	if (r != ERROR_SUCCESS || (type != REG_SZ && type != REG_EXPAND_SZ) || len == 0)
		return FALSE;
	out[len] = 0;
	for (char *c = out; *c; ++c)
		if (*c == '/')
			*c = '\\';
	return TRUE;
}

static void addCandidate(char (*list)[MAX_PATH], Int &count, Int max, const char *dir, const char *sub)
{
	if (count >= max || dir == nullptr || dir[0] == 0)
		return;
	char path[MAX_PATH];
	size_t n = strlen(dir);
	const char *sep = (n > 0 && dir[n - 1] == '\\') ? "" : "\\";
	if (sub && sub[0])
		snprintf(path, MAX_PATH, "%s%s%s\\steam_api.dll", dir, sep, sub);
	else
		snprintf(path, MAX_PATH, "%s%ssteam_api.dll", dir, sep);
	for (Int i = 0; i < count; ++i)
		if (_stricmp(list[i], path) == 0)
			return;
	strncpy(list[count], path, MAX_PATH - 1);
	list[count][MAX_PATH - 1] = 0;
	++count;
}

/// Steam library folders from <Steam>\steamapps\libraryfolders.vdf ("path" lines).
static void addSteamLibraries(char (*list)[MAX_PATH], Int &count, Int max, const char *steamDir)
{
	char vdf[MAX_PATH];
	snprintf(vdf, MAX_PATH, "%s\\steamapps\\libraryfolders.vdf", steamDir);
	FILE *f = fopen(vdf, "rb");
	if (f == nullptr)
		return;
	char line[1024];
	while (fgets(line, sizeof(line), f))
	{
		char *key = strstr(line, "\"path\"");
		if (key == nullptr)
			continue;
		char *open = strchr(key + 6, '"');
		char *close = open ? strchr(open + 1, '"') : nullptr;
		if (close == nullptr)
			continue;
		*close = 0;
		// vdf escapes backslashes: "C:\\SteamLibrary"
		char dir[MAX_PATH];
		Int n = 0;
		for (const char *c = open + 1; *c && n < MAX_PATH - 1; ++c)
		{
			if (c[0] == '\\' && c[1] == '\\')
				++c;
			dir[n++] = *c;
		}
		dir[n] = 0;
		addCandidate(list, count, max, dir, ZH_STEAM_FOLDER);
	}
	fclose(f);
}

Bool SteamService::loadLibrary()
{
	enum { MAX_CANDIDATES = 12 };
	char candidates[MAX_CANDIDATES][MAX_PATH];
	Int numCandidates = 0;
	char path[MAX_PATH];

	if (GetModuleFileNameA(nullptr, path, MAX_PATH) > 0)
	{
		char *slash = strrchr(path, '\\');
		if (slash)
		{
			slash[1] = 0;
			addCandidate(candidates, numCandidates, MAX_CANDIDATES, path, nullptr);
		}
	}
	if (GetCurrentDirectoryA(MAX_PATH, path) > 0)
		addCandidate(candidates, numCandidates, MAX_CANDIDATES, path, nullptr);

	// Steam's own install of Zero Hour (app 2732960), then every Steam library.
	if (readRegString(HKEY_LOCAL_MACHINE, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\Steam App 2732960",
			"InstallLocation", KEY_WOW64_64KEY, path, MAX_PATH))
		addCandidate(candidates, numCandidates, MAX_CANDIDATES, path, nullptr);
	char steamDir[MAX_PATH];
	if (readRegString(HKEY_CURRENT_USER, "Software\\Valve\\Steam", "SteamPath", 0, steamDir, MAX_PATH)
		|| readRegString(HKEY_LOCAL_MACHINE, "SOFTWARE\\Valve\\Steam", "InstallPath", KEY_WOW64_32KEY, steamDir, MAX_PATH))
	{
		addCandidate(candidates, numCandidates, MAX_CANDIDATES, steamDir, ZH_STEAM_FOLDER);
		addSteamLibraries(candidates, numCandidates, MAX_CANDIDATES, steamDir);
	}

	Int found = 0;
	DWORD loadError = 0;
	AsciiString failedPath;
	for (Int i = 0; i < numCandidates && m_dll == nullptr; ++i)
	{
		if (GetFileAttributesA(candidates[i]) == INVALID_FILE_ATTRIBUTES)
		{
			ZHO_LOG(ZHO_LOG_NORMAL, ("steam: no %s (error %lu)", candidates[i], GetLastError()));
			continue;
		}
		++found;
		// Full path, and the DLL's own folder for its dependencies.
		m_dll = LoadLibraryExA(candidates[i], nullptr, LOAD_WITH_ALTERED_SEARCH_PATH);
		if (m_dll)
		{
			ZHO_LOG(ZHO_LOG_NORMAL, ("steam: loaded %s", candidates[i]));
		}
		else
		{
			loadError = GetLastError();
			if (failedPath.isEmpty())
				failedPath = candidates[i];
			ZHO_LOG(ZHO_LOG_NORMAL, ("steam: cannot load %s (error %lu)", candidates[i], loadError));
		}
	}
	if (m_dll != nullptr)
		return TRUE;

	if (found == 0)
	{
		m_lastError = "steam_api.dll is missing: it is not next to the game nor in a Steam install of Zero Hour";
	}
	else
	{
		char reason[256] = "";
		FormatMessageA(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, nullptr, loadError, 0, reason, sizeof(reason), nullptr);
		for (char *c = reason; *c; ++c)
			if (*c == '\r' || *c == '\n')
				*c = ' ';
		m_lastError.format("steam_api.dll could not be loaded (Windows error %lu: %s) from %s", loadError, reason, failedPath.str());
	}
	return FALSE;
}

/// The packed generals.exe runs the game from its run folder in the user profile: put steam_appid.txt there
/// too (Steam reads it from the working directory), next to the SteamAppId variables. Never in a game
/// folder: the Steam install of Zero Hour has its own (2732960).
static void writeAppIdFile(const char *appID)
{
	char exeDir[MAX_PATH], cwd[MAX_PATH];
	if (GetEnvironmentVariableA("ZHO_USERDATA", cwd, MAX_PATH) == 0)
		return;
	if (GetModuleFileNameA(nullptr, exeDir, MAX_PATH) == 0 || GetCurrentDirectoryA(MAX_PATH, cwd) == 0)
		return;
	char *slash = strrchr(exeDir, '\\');
	if (slash == nullptr)
		return;
	*slash = 0;
	size_t n = strlen(cwd);
	if (n > 0 && cwd[n - 1] == '\\')
		cwd[n - 1] = 0;
	if (_stricmp(exeDir, cwd) != 0)
		return;
	char file[MAX_PATH];
	snprintf(file, MAX_PATH, "%s\\steam_appid.txt", cwd);
	FILE *f = fopen(file, "wb");
	if (f)
	{
		fputs(appID, f);
		fclose(f);
	}
}

static void *findAccessor(HMODULE dll, const char *format, Int fromVersion, Int toVersion)
{
	char name[96];
	for (Int v = fromVersion; v >= toVersion; --v)
	{
		snprintf(name, sizeof(name), format, v);
		PFN_Accessor accessor = (PFN_Accessor)GetProcAddress(dll, name);
		if (accessor)
		{
			void *iface = accessor();
			DEBUG_LOG(("SteamService: %s -> %p", name, iface));
			return iface;
		}
	}
	return nullptr;
}

#define STEAM_RESOLVE(member, name) s_api.member = (decltype(s_api.member))GetProcAddress(dll, name)

Bool SteamService::resolveInterfaces()
{
	HMODULE dll = (HMODULE)m_dll;

	STEAM_RESOLVE(GetHSteamPipe, "SteamAPI_GetHSteamPipe");
	STEAM_RESOLVE(MD_Init, "SteamAPI_ManualDispatch_Init");
	STEAM_RESOLVE(MD_RunFrame, "SteamAPI_ManualDispatch_RunFrame");
	STEAM_RESOLVE(MD_GetNextCallback, "SteamAPI_ManualDispatch_GetNextCallback");
	STEAM_RESOLVE(MD_FreeLastCallback, "SteamAPI_ManualDispatch_FreeLastCallback");
	STEAM_RESOLVE(MD_GetAPICallResult, "SteamAPI_ManualDispatch_GetAPICallResult");

	STEAM_RESOLVE(User_GetSteamID, "SteamAPI_ISteamUser_GetSteamID");
	STEAM_RESOLVE(Friends_GetPersonaName, "SteamAPI_ISteamFriends_GetPersonaName");
	STEAM_RESOLVE(Friends_GetFriendPersonaName, "SteamAPI_ISteamFriends_GetFriendPersonaName");
	STEAM_RESOLVE(Friends_SetRichPresence, "SteamAPI_ISteamFriends_SetRichPresence");
	STEAM_RESOLVE(Friends_ClearRichPresence, "SteamAPI_ISteamFriends_ClearRichPresence");
	STEAM_RESOLVE(Friends_ActivateGameOverlay, "SteamAPI_ISteamFriends_ActivateGameOverlay");
	// Optional (friends panel, invites): the multiplayer screen works without them.
	STEAM_RESOLVE(Friends_GetFriendCount, "SteamAPI_ISteamFriends_GetFriendCount");
	STEAM_RESOLVE(Friends_GetFriendByIndex, "SteamAPI_ISteamFriends_GetFriendByIndex");
	STEAM_RESOLVE(Friends_GetFriendPersonaState, "SteamAPI_ISteamFriends_GetFriendPersonaState");
	STEAM_RESOLVE(Friends_GetFriendRelationship, "SteamAPI_ISteamFriends_GetFriendRelationship");
	STEAM_RESOLVE(Friends_GetFriendGamePlayed, "SteamAPI_ISteamFriends_GetFriendGamePlayed");
	STEAM_RESOLVE(Friends_InviteUserToGame, "SteamAPI_ISteamFriends_InviteUserToGame");

	STEAM_RESOLVE(MM_RequestLobbyList, "SteamAPI_ISteamMatchmaking_RequestLobbyList");
	STEAM_RESOLVE(MM_AddStringFilter, "SteamAPI_ISteamMatchmaking_AddRequestLobbyListStringFilter");
	STEAM_RESOLVE(MM_AddDistanceFilter, "SteamAPI_ISteamMatchmaking_AddRequestLobbyListDistanceFilter");
	STEAM_RESOLVE(MM_AddResultCountFilter, "SteamAPI_ISteamMatchmaking_AddRequestLobbyListResultCountFilter");
	STEAM_RESOLVE(MM_GetLobbyByIndex, "SteamAPI_ISteamMatchmaking_GetLobbyByIndex");
	STEAM_RESOLVE(MM_CreateLobby, "SteamAPI_ISteamMatchmaking_CreateLobby");
	STEAM_RESOLVE(MM_JoinLobby, "SteamAPI_ISteamMatchmaking_JoinLobby");
	STEAM_RESOLVE(MM_LeaveLobby, "SteamAPI_ISteamMatchmaking_LeaveLobby");
	STEAM_RESOLVE(MM_GetNumLobbyMembers, "SteamAPI_ISteamMatchmaking_GetNumLobbyMembers");
	STEAM_RESOLVE(MM_GetLobbyMemberByIndex, "SteamAPI_ISteamMatchmaking_GetLobbyMemberByIndex");
	STEAM_RESOLVE(MM_SetLobbyData, "SteamAPI_ISteamMatchmaking_SetLobbyData");
	STEAM_RESOLVE(MM_SetLobbyMemberData, "SteamAPI_ISteamMatchmaking_SetLobbyMemberData");
	STEAM_RESOLVE(MM_GetLobbyMemberData, "SteamAPI_ISteamMatchmaking_GetLobbyMemberData");

	STEAM_RESOLVE(NM_SendMessageToUser, "SteamAPI_ISteamNetworkingMessages_SendMessageToUser");
	STEAM_RESOLVE(NM_ReceiveMessagesOnChannel, "SteamAPI_ISteamNetworkingMessages_ReceiveMessagesOnChannel");
	STEAM_RESOLVE(NM_AcceptSessionWithUser, "SteamAPI_ISteamNetworkingMessages_AcceptSessionWithUser");
	STEAM_RESOLVE(NU_InitRelayNetworkAccess, "SteamAPI_ISteamNetworkingUtils_InitRelayNetworkAccess");
	STEAM_RESOLVE(NU_GetLocalPingLocation, "SteamAPI_ISteamNetworkingUtils_GetLocalPingLocation");
	STEAM_RESOLVE(NU_EstimatePingTimeFromLocalHost, "SteamAPI_ISteamNetworkingUtils_EstimatePingTimeFromLocalHost");
	STEAM_RESOLVE(NU_ConvertPingLocationToString, "SteamAPI_ISteamNetworkingUtils_ConvertPingLocationToString");
	STEAM_RESOLVE(NU_ParsePingLocationString, "SteamAPI_ISteamNetworkingUtils_ParsePingLocationString");
	STEAM_RESOLVE(Message_Release, "SteamAPI_SteamNetworkingMessage_t_Release");

	// The flat API pairs each method with the interface version that this DLL was built with,
	// so take the accessor that the DLL exports instead of asking for one fixed version.
	m_user = findAccessor(dll, "SteamAPI_SteamUser_v%03d", 30, 19);
	m_friends = findAccessor(dll, "SteamAPI_SteamFriends_v%03d", 25, 15);
	m_matchmaking = findAccessor(dll, "SteamAPI_SteamMatchmaking_v%03d", 12, 9);
	m_netMessages = findAccessor(dll, "SteamAPI_SteamNetworkingMessages_SteamAPI_v%03d", 6, 1);
	m_netUtils = findAccessor(dll, "SteamAPI_SteamNetworkingUtils_SteamAPI_v%03d", 8, 1);

	const void *required[] = {
		(void *)s_api.GetHSteamPipe, (void *)s_api.MD_Init, (void *)s_api.MD_RunFrame, (void *)s_api.MD_GetNextCallback,
		(void *)s_api.MD_FreeLastCallback, (void *)s_api.MD_GetAPICallResult,
		(void *)s_api.User_GetSteamID, (void *)s_api.Friends_GetPersonaName, (void *)s_api.Friends_SetRichPresence,
		(void *)s_api.MM_RequestLobbyList, (void *)s_api.MM_AddStringFilter, (void *)s_api.MM_GetLobbyByIndex,
		(void *)s_api.MM_CreateLobby, (void *)s_api.MM_JoinLobby, (void *)s_api.MM_LeaveLobby,
		(void *)s_api.MM_GetNumLobbyMembers, (void *)s_api.MM_GetLobbyMemberByIndex, (void *)s_api.MM_SetLobbyData,
		(void *)s_api.NM_SendMessageToUser, (void *)s_api.NM_ReceiveMessagesOnChannel, (void *)s_api.NM_AcceptSessionWithUser,
		(void *)s_api.Message_Release,
		m_user, m_friends, m_matchmaking, m_netMessages,
	};
	for (Int i = 0; i < ARRAY_SIZE(required); ++i)
	{
		if (required[i] == nullptr)
		{
			m_lastError.format("steam_api.dll misses a needed function (#%d)", i);
			return FALSE;
		}
	}
	return TRUE;
}

//-------------------------------------------------------------------------------------------------
Bool SteamService::init()
{
	if (m_initTried)
		return m_available;
	m_initTried = TRUE;
	Bool ok = initSteam();
	if (ok)
		ZHO_LOG(ZHO_LOG_NORMAL, ("steam: ready, app %u", m_appID));
	else
		ZHO_LOG(ZHO_LOG_NORMAL, ("steam: not available: %s", m_lastError.str()));
	return ok;
}

Bool SteamService::initSteam()
{

	if (m_disabled || (TheGlobalData && TheGlobalData->m_headless))
	{
		m_lastError = "Steam is turned off for this run";
		return FALSE;
	}

	// Steam.ini in the user data folder: AppID (default 2732960 = Command & Conquer: Generals Zero Hour;
	// 480 = Spacewar only as an explicit override for tests), Enabled (default yes).
	UserPreferences prefs;
	prefs.load("Steam.ini");
	if (!prefs.getBool("Enabled", TRUE))
	{
		m_lastError = "Steam is turned off in Steam.ini";
		return FALSE;
	}
	m_appID = (UnsignedInt)prefs.getInt("AppID", 2732960);

	if (!loadLibrary())
		return FALSE;	// loadLibrary says why

	HMODULE dll = (HMODULE)m_dll;
	s_api.Init = (PFN_Init)GetProcAddress(dll, "SteamAPI_InitSafe");
	if (s_api.Init == nullptr)
		s_api.Init = (PFN_Init)GetProcAddress(dll, "SteamAPI_Init");
	s_api.Shutdown = (PFN_Shutdown)GetProcAddress(dll, "SteamAPI_Shutdown");
	if (s_api.Init == nullptr)
	{
		m_lastError = "steam_api.dll has no init function";
		return FALSE;
	}

	char appID[16];
	snprintf(appID, sizeof(appID), "%u", m_appID);
	SetEnvironmentVariableA("SteamAppId", appID);
	SetEnvironmentVariableA("SteamGameId", appID);
	writeAppIdFile(appID);

	if (!s_api.Init())
	{
		// Steam keeps its pid and the logged-in account in the registry: tell the two cases apart.
		DWORD pid = 0, user = 0, size = sizeof(DWORD);
		HKEY h;
		if (RegOpenKeyExA(HKEY_CURRENT_USER, "Software\\Valve\\Steam\\ActiveProcess", 0, KEY_READ, &h) == ERROR_SUCCESS)
		{
			RegQueryValueExA(h, "pid", nullptr, nullptr, (LPBYTE)&pid, &size);
			size = sizeof(DWORD);
			RegQueryValueExA(h, "ActiveUser", nullptr, nullptr, (LPBYTE)&user, &size);
			RegCloseKey(h);
		}
		HANDLE steam = pid ? OpenProcess(SYNCHRONIZE, FALSE, pid) : nullptr;
		Bool running = FALSE;
		if (steam)
		{
			running = WaitForSingleObject(steam, 0) == WAIT_TIMEOUT;
			CloseHandle(steam);
		}
		if (!running)
			m_lastError = "Steam is not running";
		else if (user == 0)
			m_lastError = "Steam is running but you are not logged in";
		else
			m_lastError.format("Steam is running, but did not let the game in (SteamAPI_Init failed, app %u)", m_appID);
		ZHO_LOG(ZHO_LOG_NORMAL, ("steam: init failed, steam pid %lu running %d, active user %lu", pid, (Int)running, user));
		return FALSE;
	}

	if (!resolveInterfaces())
	{
		if (s_api.Shutdown)
			s_api.Shutdown();
		return FALSE;
	}

	s_api.MD_Init();
	m_pipe = s_api.GetHSteamPipe();
	m_localSteamID = s_api.User_GetSteamID(m_user);
	m_localIP = ipFromSteamID(m_localSteamID);
	if (m_netUtils && s_api.NU_InitRelayNetworkAccess)
		s_api.NU_InitRelayNetworkAccess(m_netUtils);

	m_available = (m_localIP != 0);
	DEBUG_LOG(("SteamService: initialized, app %u, local virtual IP %d.%d.%d.%d", m_appID, PRINTF_IP_AS_4_INTS(m_localIP)));
	return m_available;
}

void SteamService::shutdown()
{
	if (m_available)
	{
		leaveRoom();
		if (s_api.Friends_ClearRichPresence)
			s_api.Friends_ClearRichPresence(m_friends);
		if (s_api.Shutdown)
			s_api.Shutdown();
	}
	m_available = FALSE;
	// The DLL stays loaded: Steam may still have threads in it.
}

//-------------------------------------------------------------------------------------------------
void SteamService::update()
{
	if (!m_available)
		return;

	s_api.MD_RunFrame(m_pipe);
	SteamCallbackMsg msg;
	while (s_api.MD_GetNextCallback(m_pipe, &msg))
	{
		if (msg.m_iCallback == SteamAPICallCompleted::k_iCallback)
		{
			// Call results (lobby list, created, entered) also arrive as regular callbacks; route them
			// through the same handler, which ignores duplicates.
			const SteamAPICallCompleted *done = (const SteamAPICallCompleted *)msg.m_pubParam;
			UnsignedByte result[512];
			bool failed = false;
			if (done->m_cubParam <= sizeof(result)
				&& s_api.MD_GetAPICallResult(m_pipe, done->m_hAsyncCall, result, done->m_cubParam, done->m_iCallback, &failed)
				&& !failed)
			{
				handleCallback(done->m_iCallback, result, done->m_cubParam);
			}
		}
		else
		{
			handleCallback(msg.m_iCallback, msg.m_pubParam, msg.m_cubParam);
		}
		s_api.MD_FreeLastCallback(m_pipe);
	}

	maybeMergeRooms();
	updatePingLocation();
}

void SteamService::handleCallback(Int id, const void *data, Int size)
{
	switch (id)
	{
	case SteamLobbyMatchList::k_iCallback:
		if (size >= (Int)sizeof(SteamLobbyMatchList))
			handleLobbyList(((const SteamLobbyMatchList *)data)->m_nLobbiesMatching);
		break;
	case SteamLobbyCreated::k_iCallback:
		if (size >= (Int)sizeof(SteamLobbyCreated))
			handleLobbyCreated(((const SteamLobbyCreated *)data)->m_eResult, ((const SteamLobbyCreated *)data)->m_ulSteamIDLobby);
		break;
	case SteamLobbyEnter::k_iCallback:
		if (size >= (Int)sizeof(SteamLobbyEnter))
			handleLobbyEnter(((const SteamLobbyEnter *)data)->m_ulSteamIDLobby, ((const SteamLobbyEnter *)data)->m_EChatRoomEnterResponse);
		break;
	case SteamRichPresenceJoinRequested::k_iCallback:
		if (size >= (Int)sizeof(SteamRichPresenceJoinRequested))
		{
			// Our connect string is "-steamJoin <host account id>".
			const SteamRichPresenceJoinRequested *req = (const SteamRichPresenceJoinRequested *)data;
			char connect[257];
			memcpy(connect, req->m_rgchConnect, 256);
			connect[256] = 0;
			const char *arg = strstr(connect, "-steamJoin");
			UnsignedInt host = arg ? (UnsignedInt)strtoul(arg + strlen("-steamJoin"), nullptr, 10) : 0;
			DEBUG_LOG(("SteamService: join requested through Steam, connect='%s'", connect));
			if (host != 0)
				joinFriend(host);
		}
		break;
	case SteamNetMessageSessionRequest::k_iCallback:
		if (size >= (Int)sizeof(SteamNetMessageSessionRequest))
		{
			// Only talk to people who are in the room with us.
			const SteamNetIdentity &remote = ((const SteamNetMessageSessionRequest *)data)->m_identityRemote;
			UnsignedInt ip = ipFromSteamID(remote.m_steamID64);
			if (remote.m_eType == k_ESteamNetworkingIdentityType_SteamID && isRoomMember(ip))
			{
				s_api.NM_AcceptSessionWithUser(m_netMessages, remote);
			}
			else
			{
				DEBUG_LOG(("SteamService: ignoring session request from %d.%d.%d.%d (not in the room)", PRINTF_IP_AS_4_INTS(ip)));
			}
		}
		break;
	default:
		break;
	}
}

//-------------------------------------------------------------------------------------------------
UnicodeString SteamService::getPersonaName() const
{
	if (!m_available)
		return UnicodeString::TheEmptyString;
	return utf8ToUnicode(s_api.Friends_GetPersonaName(m_friends));
}

UnicodeString SteamService::getNameForIP(UnsignedInt ip) const
{
	if (!m_available || s_api.Friends_GetFriendPersonaName == nullptr)
		return UnicodeString::TheEmptyString;
	return utf8ToUnicode(s_api.Friends_GetFriendPersonaName(m_friends, steamIDFromIP(ip)));
}

//-------------------------------------------------------------------------------------------------
Bool SteamService::sendTo(UnsignedInt ip, Int channel, const void *data, Int len)
{
	if (!m_available || len <= 0)
		return FALSE;

	if (ip == 0xFFFFFFFF)
	{
		// Broadcast: every other member of the room.
		Bool ok = TRUE;
		Int count = getRoomMemberCount();
		for (Int i = 0; i < count; ++i)
		{
			UnsignedInt member = getRoomMemberIP(i);
			if (member != 0 && member != m_localIP)
				ok = sendTo(member, channel, data, len) && ok;
		}
		return ok;
	}

	SteamNetIdentity target = identityForIP(ip);
	Int result = s_api.NM_SendMessageToUser(m_netMessages, target, data, (UnsignedInt)len,
		k_nSteamNetworkingSend_UnreliableNoNagleAutoRestart, channel);
	return result == k_EResultOK;
}

Int SteamService::receive(Int channel, UnsignedByte *buf, Int maxLen, UnsignedInt *fromIP)
{
	if (!m_available)
		return -1;

	SteamNetMessage *msg = nullptr;
	Int count = s_api.NM_ReceiveMessagesOnChannel(m_netMessages, channel, &msg, 1);
	if (count <= 0 || msg == nullptr)
		return 0;

	Int len = msg->m_cbSize;
	if (len > maxLen)
	{
		DEBUG_LOG(("SteamService: dropping oversized message (%d > %d bytes)", len, maxLen));
		len = 0;
	}
	else
	{
		memcpy(buf, msg->m_pData, len);
	}
	if (fromIP)
		*fromIP = ipFromSteamID(msg->m_identityPeer.m_steamID64);
	s_api.Message_Release(msg);

	// A dropped oversized message is not an error; try the next one.
	if (len == 0)
		return receive(channel, buf, maxLen, fromIP);
	return len;
}

//-------------------------------------------------------------------------------------------------
// The room
//-------------------------------------------------------------------------------------------------
AsciiString SteamService::getVersionKey() const
{
	// Only identical builds can play together (LAN join checks the exe and INI CRCs), so only
	// identical builds share a room: players never see games they cannot join.
	AsciiString key;
	if (TheGlobalData && (TheGlobalData->m_exeCRC != 0 || TheGlobalData->m_iniCRC != 0))
	{
		key.format("%08X-%08X", TheGlobalData->m_exeCRC, TheGlobalData->m_iniCRC);
	}
	else if (TheVersion)
	{
		key = TheVersion->getAsciiGitShortHash();
	}
	if (key.isEmpty())
		key = "dev";
	return key;
}

void SteamService::enterRoom()
{
	m_wantRoom = TRUE;
	if (!m_available || m_room != 0 || m_roomState != ROOM_IDLE)
		return;
	m_mergeSearch = FALSE;
	// Coming in through a friend's invite or "Join game": go straight to the friend's room.
	SteamU64 friendLobby = m_pendingJoinIP != 0 ? getFriendLobby(m_pendingJoinIP) : 0;
	if (friendLobby != 0)
	{
		joinRoom(friendLobby);
		return;
	}
	requestRoomList();
}

void SteamService::requestRoomList()
{
	AsciiString version = getVersionKey();
	s_api.MM_AddStringFilter(m_matchmaking, ROOM_KEY, "1", k_ELobbyComparisonEqual);
	s_api.MM_AddStringFilter(m_matchmaking, VERSION_KEY, version.str(), k_ELobbyComparisonEqual);
	if (s_api.MM_AddDistanceFilter)
		s_api.MM_AddDistanceFilter(m_matchmaking, k_ELobbyDistanceFilterWorldwide);
	if (s_api.MM_AddResultCountFilter)
		s_api.MM_AddResultCountFilter(m_matchmaking, 50);
	s_api.MM_RequestLobbyList(m_matchmaking);
	m_roomState = ROOM_SEARCHING;
}

void SteamService::handleLobbyList(UnsignedInt count)
{
	if (m_roomState != ROOM_SEARCHING)
		return;
	m_roomState = ROOM_IDLE;
	if (!m_wantRoom)
		return;

	// Take the fullest room that still has space; ties go to the lowest lobby id, so that
	// two players who are alone in separate rooms both end up in the same one.
	SteamU64 best = 0;
	Int bestMembers = -1;
	for (UnsignedInt i = 0; i < count; ++i)
	{
		SteamU64 lobby = s_api.MM_GetLobbyByIndex(m_matchmaking, (Int)i);
		if (lobby == 0 || lobby == m_room)
			continue;
		Int members = s_api.MM_GetNumLobbyMembers(m_matchmaking, lobby);
		if (members <= 0 || members >= ROOM_MAX_MEMBERS)
			continue;
		if (members > bestMembers || (members == bestMembers && lobby < best))
		{
			best = lobby;
			bestMembers = members;
		}
	}

	if (m_mergeSearch)
	{
		// We are already in a room: only move when the other one is clearly the place to be.
		m_mergeSearch = FALSE;
		Int ourMembers = getRoomMemberCount();
		if (best != 0 && (bestMembers > ourMembers || (bestMembers == ourMembers && best < m_room)))
		{
			DEBUG_LOG(("SteamService: moving to a fuller room (%d members, we have %d)", bestMembers, ourMembers));
			leaveRoom();
			m_wantRoom = TRUE;
			joinRoom(best);
		}
		return;
	}

	if (best != 0)
	{
		joinRoom(best);
	}
	else
	{
		DEBUG_LOG(("SteamService: no room found, creating one"));
		s_api.MM_CreateLobby(m_matchmaking, k_ELobbyTypePublic, ROOM_MAX_MEMBERS);
		m_roomState = ROOM_CREATING;
	}
}

void SteamService::joinRoom(SteamU64 lobby)
{
	s_api.MM_JoinLobby(m_matchmaking, lobby);
	m_roomState = ROOM_JOINING;
}

void SteamService::handleLobbyCreated(Int result, SteamU64 lobby)
{
	if (m_roomState != ROOM_CREATING)
		return;
	if (result != k_EResultOK || lobby == 0)
	{
		DEBUG_LOG(("SteamService: creating a room failed (%d)", result));
		m_roomState = ROOM_IDLE;
		return;
	}
	AsciiString version = getVersionKey();
	s_api.MM_SetLobbyData(m_matchmaking, lobby, ROOM_KEY, "1");
	s_api.MM_SetLobbyData(m_matchmaking, lobby, VERSION_KEY, version.str());
	// LobbyEnter follows; the creator is placed in the lobby automatically.
	m_roomState = ROOM_JOINING;
}

void SteamService::handleLobbyEnter(SteamU64 lobby, UnsignedInt response)
{
	if (m_roomState != ROOM_JOINING || lobby == m_room)
		return;
	m_roomState = ROOM_IDLE;

	if (response != k_EChatRoomEnterResponseSuccess)
	{
		DEBUG_LOG(("SteamService: entering room failed (%u), searching again", response));
		if (m_wantRoom)
			requestRoomList();
		return;
	}
	if (!m_wantRoom)
	{
		// The player left the Online menu while we were joining.
		s_api.MM_LeaveLobby(m_matchmaking, lobby);
		return;
	}

	m_room = lobby;
	m_roomEntered = TRUE;
	m_numPingCache = 0;
	publishMemberData();
	m_nextMergeCheck = timeGetTime() + ROOM_MERGE_INTERVAL_MS;
	DEBUG_LOG(("SteamService: in room with %d members", getRoomMemberCount()));
}

void SteamService::leaveRoom()
{
	m_wantRoom = FALSE;
	m_mergeSearch = FALSE;
	if (m_available && m_room != 0)
		s_api.MM_LeaveLobby(m_matchmaking, m_room);
	m_room = 0;
	m_roomEntered = FALSE;
}

void SteamService::maybeMergeRooms()
{
	// Two players who open the Online menu at the same moment can each create a room.
	// Every half minute, someone who is alone looks for a room with company.
	if (m_room == 0 || m_roomState != ROOM_IDLE)
		return;
	UnsignedInt now = timeGetTime();
	if (now < m_nextMergeCheck)
		return;
	m_nextMergeCheck = now + ROOM_MERGE_INTERVAL_MS;
	if (getRoomMemberCount() > 1)
		return;
	m_mergeSearch = TRUE;
	requestRoomList();
}

Bool SteamService::consumeRoomEntered()
{
	Bool entered = m_roomEntered;
	m_roomEntered = FALSE;
	return entered;
}

Int SteamService::getRoomMemberCount() const
{
	if (!m_available || m_room == 0)
		return 0;
	return s_api.MM_GetNumLobbyMembers(m_matchmaking, m_room);
}

UnsignedInt SteamService::getRoomMemberIP(Int index) const
{
	if (!m_available || m_room == 0)
		return 0;
	return ipFromSteamID(s_api.MM_GetLobbyMemberByIndex(m_matchmaking, m_room, index));
}

Bool SteamService::isRoomMember(UnsignedInt ip) const
{
	Int count = getRoomMemberCount();
	for (Int i = 0; i < count; ++i)
	{
		if (getRoomMemberIP(i) == ip)
			return TRUE;
	}
	return FALSE;
}

//-------------------------------------------------------------------------------------------------
// Friends
//-------------------------------------------------------------------------------------------------
void SteamService::setHostingPresence(Bool hosting)
{
	if (!m_available)
		return;
	if (hosting)
	{
		char connect[64];
		snprintf(connect, sizeof(connect), "-steamJoin %u", m_localIP);
		s_api.Friends_SetRichPresence(m_friends, "connect", connect);
		s_api.Friends_SetRichPresence(m_friends, "status", "Hosting a Zero Hour game");
	}
	else
	{
		s_api.Friends_SetRichPresence(m_friends, "connect", "");
		s_api.Friends_SetRichPresence(m_friends, "status", "");
	}
}

void SteamService::setLobbyPresence()
{
	// In the multiplayer screen: friends can "Join game" to land in the same lobby.
	if (!m_available)
		return;
	char connect[64];
	snprintf(connect, sizeof(connect), "-steamJoin %u", m_localIP);
	s_api.Friends_SetRichPresence(m_friends, "connect", connect);
	s_api.Friends_SetRichPresence(m_friends, "status", "In the multiplayer lobby");
}

void SteamService::openFriendsOverlay()
{
	if (m_available && s_api.Friends_ActivateGameOverlay)
		s_api.Friends_ActivateGameOverlay(m_friends, "Friends");
}

void SteamService::setPendingJoin(UnsignedInt hostIP)
{
	if (hostIP != 0 && hostIP != m_localIP)
		m_pendingJoinIP = hostIP;
}


//-------------------------------------------------------------------------------------------------
// Mod: AoE2-DE-style multiplayer screen. Friends panel, invites, ping, member data.
//-------------------------------------------------------------------------------------------------
Bool SteamService::isFriend(UnsignedInt ip) const
{
	if (!m_available || ip == 0 || s_api.Friends_GetFriendRelationship == nullptr)
		return FALSE;
	return s_api.Friends_GetFriendRelationship(m_friends, steamIDFromIP(ip)) == k_EFriendRelationshipFriend;
}

SteamU64 SteamService::getFriendLobby(UnsignedInt ip) const
{
	if (!m_available || s_api.Friends_GetFriendGamePlayed == nullptr)
		return 0;
	SteamFriendGameInfo info;
	memset(&info, 0, sizeof(info));
	if (!s_api.Friends_GetFriendGamePlayed(m_friends, steamIDFromIP(ip), &info))
		return 0;
	// CGameID of a plain app: the app id in the low 24 bits, type 0 above it.
	if ((info.m_gameID & 0xFFFFFFFFULL) != m_appID)
		return 0;
	return info.m_steamIDLobby;
}

Int SteamService::getFriends(FriendInfo *list, Int maxCount) const
{
	if (!m_available || list == nullptr || maxCount <= 0
		|| s_api.Friends_GetFriendCount == nullptr || s_api.Friends_GetFriendByIndex == nullptr
		|| s_api.Friends_GetFriendPersonaState == nullptr)
		return 0;

	Int total = s_api.Friends_GetFriendCount(m_friends, k_EFriendFlagImmediate);
	Int count = 0;
	for (Int i = 0; i < total && count < maxCount; ++i)
	{
		SteamU64 id = s_api.Friends_GetFriendByIndex(m_friends, i, k_EFriendFlagImmediate);
		if (id == 0)
			continue;
		Int persona = s_api.Friends_GetFriendPersonaState(m_friends, id);
		if (persona == k_EPersonaStateOffline || persona == k_EPersonaStateInvisible)
			continue;

		FriendInfo &f = list[count];
		f.ip = ipFromSteamID(id);
		f.name = s_api.Friends_GetFriendPersonaName ? utf8ToUnicode(s_api.Friends_GetFriendPersonaName(m_friends, id)) : UnicodeString::TheEmptyString;
		f.lobby = 0;
		f.state = (persona == k_EPersonaStateAway || persona == k_EPersonaStateSnooze) ? FRIEND_AWAY : FRIEND_ONLINE;

		SteamFriendGameInfo info;
		memset(&info, 0, sizeof(info));
		if (s_api.Friends_GetFriendGamePlayed && s_api.Friends_GetFriendGamePlayed(m_friends, id, &info))
		{
			if ((info.m_gameID & 0xFFFFFFFFULL) == m_appID)
			{
				f.state = FRIEND_IN_GAME;
				f.lobby = info.m_steamIDLobby;
			}
			else
			{
				f.state = FRIEND_PLAYING_OTHER;
			}
		}
		if (m_room != 0 && isRoomMember(f.ip))
			f.state = FRIEND_IN_ROOM;
		++count;
	}

	// Best first: in our room, running the game, online, in another game, away. Then by name.
	for (Int a = 1; a < count; ++a)
	{
		for (Int b = a; b > 0; --b)
		{
			static const Int rank[] = { 5, 2, 4, 3, 1, 0 };	// indexed by FriendState
			FriendInfo &x = list[b - 1];
			FriendInfo &y = list[b];
			Int rx = rank[x.state], ry = rank[y.state];
			if (rx < ry || (rx == ry && x.name.compareNoCase(y.name) <= 0))
				break;
			FriendInfo tmp = x;
			x = y;
			y = tmp;
		}
	}
	return count;
}

Bool SteamService::inviteFriend(UnsignedInt ip)
{
	if (!m_available || ip == 0 || s_api.Friends_InviteUserToGame == nullptr)
		return FALSE;
	// The connect string is what the friend's game gets on the command line (or in the
	// GameRichPresenceJoinRequested callback when it is already running).
	char connect[64];
	snprintf(connect, sizeof(connect), "-steamJoin %u", m_localIP);
	return s_api.Friends_InviteUserToGame(m_friends, steamIDFromIP(ip), connect) ? TRUE : FALSE;
}

void SteamService::moveToLobby(SteamU64 lobby)
{
	if (!m_available || lobby == 0 || lobby == m_room)
		return;
	if (m_roomState == ROOM_JOINING || m_roomState == ROOM_CREATING)
		return;	// a join is under way; the pending join retries once we are in a room
	DEBUG_LOG(("SteamService: moving to a friend's room"));
	leaveRoom();
	m_wantRoom = TRUE;
	m_mergeSearch = FALSE;
	m_roomState = ROOM_IDLE;
	joinRoom(lobby);
}

void SteamService::joinFriend(UnsignedInt ip)
{
	if (!m_available || ip == 0 || ip == m_localIP)
		return;
	setPendingJoin(ip);
	// Two rooms can exist at once (they merge within half a minute). Do not wait for that:
	// go straight to the friend's room when Steam tells us which one it is.
	SteamU64 lobby = getFriendLobby(ip);
	if (lobby != 0 && lobby != m_room && m_wantRoom)
		moveToLobby(lobby);
}

//-------------------------------------------------------------------------------------------------
void SteamService::setMemberData(const char *key, const char *value)
{
	if (key == nullptr)
		return;
	Int i;
	for (i = 0; i < m_numMemberData; ++i)
	{
		if (m_memberData[i].key == key)
			break;
	}
	if (i == m_numMemberData)
	{
		if (m_numMemberData >= MAX_MEMBER_DATA)
			return;
		++m_numMemberData;
		m_memberData[i].key = key;
	}
	m_memberData[i].value = value ? value : "";
	if (m_available && m_room != 0 && s_api.MM_SetLobbyMemberData)
		s_api.MM_SetLobbyMemberData(m_matchmaking, m_room, key, m_memberData[i].value.str());
}

AsciiString SteamService::getMemberData(UnsignedInt ip, const char *key) const
{
	AsciiString result;
	if (!m_available || m_room == 0 || s_api.MM_GetLobbyMemberData == nullptr)
		return result;
	const char *value = s_api.MM_GetLobbyMemberData(m_matchmaking, m_room, steamIDFromIP(ip), key);
	if (value)
		result = value;
	return result;
}

void SteamService::publishMemberData()
{
	if (!m_available || m_room == 0 || s_api.MM_SetLobbyMemberData == nullptr)
		return;
	for (Int i = 0; i < m_numMemberData; ++i)
		s_api.MM_SetLobbyMemberData(m_matchmaking, m_room, m_memberData[i].key.str(), m_memberData[i].value.str());
	if (m_pingLocation.isNotEmpty())
		s_api.MM_SetLobbyMemberData(m_matchmaking, m_room, PING_KEY, m_pingLocation.str());
}

//-------------------------------------------------------------------------------------------------
void SteamService::updatePingLocation()
{
	// Everybody in the room publishes where they are on Steam's relay network. From two
	// locations Steam estimates the round trip without sending a single packet.
	if (m_room == 0 || m_netUtils == nullptr || s_api.NU_GetLocalPingLocation == nullptr
		|| s_api.NU_ConvertPingLocationToString == nullptr || s_api.MM_SetLobbyMemberData == nullptr)
		return;
	UnsignedInt now = timeGetTime();
	if ((Int)(now - m_nextPingLocationUpdate) < 0)
		return;

	SteamPingLocation location;
	memset(&location, 0, sizeof(location));
	float age = s_api.NU_GetLocalPingLocation(m_netUtils, &location);
	if (age < 0.0f)
	{
		m_nextPingLocationUpdate = now + PING_LOCATION_RETRY_MS;	// relay network not ready yet
		return;
	}
	m_nextPingLocationUpdate = now + PING_LOCATION_REFRESH_MS;

	char text[1024];
	text[0] = 0;
	s_api.NU_ConvertPingLocationToString(m_netUtils, &location, text, sizeof(text));
	text[sizeof(text) - 1] = 0;
	if (text[0] != 0 && m_pingLocation.compare(text) != 0)
	{
		m_pingLocation = text;
		s_api.MM_SetLobbyMemberData(m_matchmaking, m_room, PING_KEY, text);
	}
}

Int SteamService::getPingToIP(UnsignedInt ip)
{
	if (!m_available || ip == 0)
		return -1;
	if (ip == m_localIP)
		return 0;
	if (s_api.NU_ParsePingLocationString == nullptr || s_api.NU_EstimatePingTimeFromLocalHost == nullptr)
		return -1;

	UnsignedInt now = timeGetTime();
	Int slot = -1;
	for (Int i = 0; i < m_numPingCache; ++i)
	{
		if (m_pingCache[i].ip == ip)
		{
			if (now - m_pingCache[i].time < PING_CACHE_MS)
				return m_pingCache[i].ping;
			slot = i;
			break;
		}
	}
	if (slot < 0)
	{
		if (m_numPingCache < MAX_PING_CACHE)
			slot = m_numPingCache++;
		else
			slot = (Int)(now % MAX_PING_CACHE);	// full: overwrite any entry
	}

	Int ping = -1;
	AsciiString remote = getMemberData(ip, PING_KEY);
	if (remote.isNotEmpty())
	{
		SteamPingLocation location;
		memset(&location, 0, sizeof(location));
		if (s_api.NU_ParsePingLocationString(m_netUtils, remote.str(), &location))
			ping = s_api.NU_EstimatePingTimeFromLocalHost(m_netUtils, &location);
		if (ping < 0)
			ping = -1;
	}
	m_pingCache[slot].ip = ip;
	m_pingCache[slot].ping = ping;
	m_pingCache[slot].time = now;
	return ping;
}
