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
// FILE: SteamService.h
// Description: Steam integration for internet play (mod).
//
// steam_api.dll is loaded at run time (the copy EA ships in the game folder), through
// Steam's flat C API. Nothing from the Steamworks SDK is compiled in or shipped.
//
// Model: "Steam as a virtual LAN".
//  - Every player is addressed by a virtual IPv4 address: his 32-bit Steam account ID.
//  - Packets travel over ISteamNetworkingMessages (Steam relay, no NAT or port forwarding).
//    The lobby protocol and the game traffic each use their own channel.
//  - Everybody in the Online menu sits in one shared Steam lobby: the "room". A LAN
//    broadcast goes to every room member, so the existing LAN lobby (player list, chat,
//    game list = lobby browser, game setup) works unchanged over the internet.
//  - Friends join through Steam rich presence ("Join game" / "Invite to game").
///////////////////////////////////////////////////////////////////////////////////////

#pragma once

enum SteamChannel
{
	STEAM_CHANNEL_LOBBY = 0,	///< LANAPI lobby protocol
	STEAM_CHANNEL_GAME = 1,		///< in-game traffic (ConnectionManager)
	STEAM_CHANNEL_COUNT
};

class SteamService
{
public:
	SteamService();
	~SteamService();

	/// Loads steam_api.dll and initializes Steam. Safe to call more than once. Returns isAvailable().
	Bool init();
	void shutdown();

	/// Pumps Steam callbacks. Call once per engine frame.
	void update();

	Bool isAvailable() const { return m_available; }
	Bool isDisabled() const { return m_disabled; }
	void setDisabled() { m_disabled = TRUE; }		///< -nosteam, headless runs
	UnsignedInt getAppID() const { return m_appID; }
	AsciiString getLastError() const { return m_lastError; }

	/// The local player's virtual IPv4 address (Steam account ID), 0 when Steam is unavailable.
	UnsignedInt getLocalIP() const { return m_localIP; }
	UnicodeString getPersonaName() const;
	UnicodeString getNameForIP(UnsignedInt ip) const;

	// --- packets -------------------------------------------------------------------
	/// Sends one datagram to a virtual IP. 0xFFFFFFFF sends it to every other room member.
	Bool sendTo(UnsignedInt ip, Int channel, const void *data, Int len);
	/// Receives one datagram. Returns its length, 0 when nothing is waiting, -1 on error.
	Int receive(Int channel, UnsignedByte *buf, Int maxLen, UnsignedInt *fromIP);

	// --- the room (shared lobby of everybody in the Online menu) ------------------
	void enterRoom();
	void leaveRoom();
	Bool isInRoom() const { return m_room != 0; }
	Bool isRoomBusy() const { return m_roomState != ROOM_IDLE; }
	Int getRoomMemberCount() const;
	UnsignedInt getRoomMemberIP(Int index) const;
	Bool isRoomMember(UnsignedInt ip) const;
	/// TRUE once each time the room has been (re)entered; the menu then announces itself.
	Bool consumeRoomEntered();

	// --- friends -----------------------------------------------------------------
	/// While hosting, friends get "Join game" in their Steam friends list.
	void setHostingPresence(Bool hosting);
	/// While in the multiplayer screen, friends get "Join game" to come to the same lobby.
	void setLobbyPresence();
	void openFriendsOverlay();

	/// Steam friends for the multiplayer screen's friends panel.
	enum FriendState
	{
		FRIEND_OFFLINE,
		FRIEND_ONLINE,			///< online, not playing Zero Hour Online
		FRIEND_AWAY,			///< away or snoozing
		FRIEND_PLAYING_OTHER,	///< in another game
		FRIEND_IN_GAME,			///< running Zero Hour Online (not in our room)
		FRIEND_IN_ROOM,			///< in the multiplayer screen with us
	};
	struct FriendInfo
	{
		UnsignedInt ip;			///< virtual IP (account ID)
		UnicodeString name;
		FriendState state;
		unsigned __int64 lobby;	///< the room the friend is in, 0 when unknown
	};
	/// Fills list with up to maxCount friends that are online, best first. Returns the count.
	Int getFriends(FriendInfo *list, Int maxCount) const;
	Bool isFriend(UnsignedInt ip) const;
	/// Sends a Steam invite; accepting it opens the multiplayer screen and joins us (and our game).
	Bool inviteFriend(UnsignedInt ip);
	/// Joins a friend: moves to their room when needed, then joins the game they host.
	void joinFriend(UnsignedInt ip);

	// --- ping -----------------------------------------------------------------------
	/// Estimated round trip to a room member in milliseconds, -1 while unknown.
	Int getPingToIP(UnsignedInt ip);

	// --- room member data -----------------------------------------------------------
	/// Our own key/value in the room, seen by everybody in it (kept when the room changes).
	void setMemberData(const char *key, const char *value);
	AsciiString getMemberData(UnsignedInt ip, const char *key) const;

	/// Host to join after a Steam "Join game" (command line -steamJoin or a Steam callback).
	void setPendingJoin(UnsignedInt hostIP);
	UnsignedInt getPendingJoin() const { return m_pendingJoinIP; }
	void clearPendingJoin() { m_pendingJoinIP = 0; }

	static unsigned __int64 steamIDFromIP(UnsignedInt ip);
	static UnsignedInt ipFromSteamID(unsigned __int64 steamID);

private:
	enum RoomState { ROOM_IDLE, ROOM_SEARCHING, ROOM_CREATING, ROOM_JOINING };

	Bool initSteam();
	Bool loadLibrary();
	Bool resolveInterfaces();
	void handleCallback(Int id, const void *data, Int size);
	void handleLobbyList(UnsignedInt count);
	void handleLobbyCreated(Int result, unsigned __int64 lobby);
	void handleLobbyEnter(unsigned __int64 lobby, UnsignedInt response);
	void requestRoomList();
	void joinRoom(unsigned __int64 lobby);
	void maybeMergeRooms();
	void updatePingLocation();
	void publishMemberData();
	void moveToLobby(unsigned __int64 lobby);
public:
	/// The room a friend running this game is in (Steam rich presence), 0 when unknown.
	unsigned __int64 getFriendLobby(UnsignedInt ip) const;
	unsigned __int64 getRoomID() const { return m_room; }
private:
	AsciiString getVersionKey() const;

	Bool m_initTried;
	Bool m_available;
	Bool m_disabled;
	UnsignedInt m_appID;
	AsciiString m_lastError;
	void *m_dll;
	Int m_pipe;
	unsigned __int64 m_localSteamID;
	UnsignedInt m_localIP;

	void *m_user;
	void *m_friends;
	void *m_matchmaking;
	void *m_netMessages;
	void *m_netUtils;

	RoomState m_roomState;
	unsigned __int64 m_room;
	Bool m_roomEntered;
	Bool m_wantRoom;
	Bool m_mergeSearch;
	UnsignedInt m_nextMergeCheck;

	UnsignedInt m_pendingJoinIP;

	enum { MAX_MEMBER_DATA = 4, MAX_PING_CACHE = 64 };
	struct MemberData { AsciiString key; AsciiString value; };
	MemberData m_memberData[MAX_MEMBER_DATA];
	Int m_numMemberData;
	AsciiString m_pingLocation;
	UnsignedInt m_nextPingLocationUpdate;
	struct PingEntry { UnsignedInt ip; Int ping; UnsignedInt time; };
	PingEntry m_pingCache[MAX_PING_CACHE];
	Int m_numPingCache;
};

extern SteamService *TheSteam;

/// The single Steam instance, created on first use.
SteamService *GetSteamService();
