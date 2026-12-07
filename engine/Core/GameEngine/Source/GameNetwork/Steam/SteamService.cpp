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

struct SteamRichPresenceJoinRequested
{
	enum { k_iCallback = 337 };
	SteamU64 m_steamIDFriend;
	char m_rgchConnect[256];
};
#pragma pack(pop)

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
};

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

typedef Int (STEAMCALL *PFN_NM_SendMessageToUser)(void *, const SteamNetIdentity &, const void *, UnsignedInt, Int, Int);
typedef Int (STEAMCALL *PFN_NM_ReceiveMessagesOnChannel)(void *, Int, SteamNetMessage **, Int);
typedef bool (STEAMCALL *PFN_NM_AcceptSessionWithUser)(void *, const SteamNetIdentity &);
typedef void (STEAMCALL *PFN_NU_InitRelayNetworkAccess)(void *);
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

	PFN_NM_SendMessageToUser NM_SendMessageToUser;
	PFN_NM_ReceiveMessagesOnChannel NM_ReceiveMessagesOnChannel;
	PFN_NM_AcceptSessionWithUser NM_AcceptSessionWithUser;
	PFN_NU_InitRelayNetworkAccess NU_InitRelayNetworkAccess;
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
	m_appID(480),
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
	m_pendingJoinIP(0)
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
Bool SteamService::loadLibrary()
{
	// Prefer a steam_api.dll next to our exe, then the one in the game folder (working directory).
	char path[MAX_PATH];
	char candidates[2][MAX_PATH];
	Int numCandidates = 0;

	if (GetModuleFileNameA(nullptr, path, MAX_PATH) > 0)
	{
		char *slash = strrchr(path, '\\');
		if (slash)
		{
			slash[1] = 0;
			snprintf(candidates[numCandidates++], MAX_PATH, "%ssteam_api.dll", path);
		}
	}
	if (GetCurrentDirectoryA(MAX_PATH, path) > 0)
	{
		snprintf(candidates[numCandidates++], MAX_PATH, "%s\\steam_api.dll", path);
	}

	for (Int i = 0; i < numCandidates && m_dll == nullptr; ++i)
	{
		if (GetFileAttributesA(candidates[i]) != INVALID_FILE_ATTRIBUTES)
		{
			m_dll = LoadLibraryA(candidates[i]);
			DEBUG_LOG(("SteamService: loading %s -> %s", candidates[i], m_dll ? "ok" : "failed"));
		}
	}
	return m_dll != nullptr;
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

	STEAM_RESOLVE(NM_SendMessageToUser, "SteamAPI_ISteamNetworkingMessages_SendMessageToUser");
	STEAM_RESOLVE(NM_ReceiveMessagesOnChannel, "SteamAPI_ISteamNetworkingMessages_ReceiveMessagesOnChannel");
	STEAM_RESOLVE(NM_AcceptSessionWithUser, "SteamAPI_ISteamNetworkingMessages_AcceptSessionWithUser");
	STEAM_RESOLVE(NU_InitRelayNetworkAccess, "SteamAPI_ISteamNetworkingUtils_InitRelayNetworkAccess");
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

	if (m_disabled || (TheGlobalData && TheGlobalData->m_headless))
	{
		m_lastError = "Steam is turned off for this run";
		return FALSE;
	}

	// Steam.ini in the user data folder: AppID (default 480 = Spacewar), Enabled (default yes).
	UserPreferences prefs;
	prefs.load("Steam.ini");
	if (!prefs.getBool("Enabled", TRUE))
	{
		m_lastError = "Steam is turned off in Steam.ini";
		return FALSE;
	}
	m_appID = (UnsignedInt)prefs.getInt("AppID", 480);

	if (!loadLibrary())
	{
		m_lastError = "steam_api.dll not found";
		return FALSE;
	}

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

	if (!s_api.Init())
	{
		m_lastError = "Steam is not running or you are not logged in";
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
				setPendingJoin(host);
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
