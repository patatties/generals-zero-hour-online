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
// FILE: SteamSocket.h
// Description: NetSocket backend that sends Transport's datagrams over Steam
// (ISteamNetworkingMessages). Addresses are virtual IPv4 addresses (Steam account IDs);
// the lobby and the game each use their own Steam channel. See SteamService.h.
///////////////////////////////////////////////////////////////////////////////////////

#pragma once

#include "GameNetwork/NetSocket.h"

class SteamSocket : public NetSocket
{
public:
	explicit SteamSocket(NetSocketPurpose purpose);
	virtual ~SteamSocket() override;

	virtual Bool open(UnsignedInt localIP, UnsignedShort port) override;
	virtual void close() override;
	virtual Int read(UnsignedByte *buf, Int maxLen, UnsignedInt *fromIP, UnsignedShort *fromPort) override;
	virtual Int write(const UnsignedByte *buf, Int len, UnsignedInt toIP, UnsignedShort toPort) override;
	virtual Bool allowBroadcasts(Bool val) override { return TRUE; }
	virtual Bool isAddressUnavailable() const override { return FALSE; }
	virtual const char *getName() const override { return "Steam"; }

private:
	Int m_channel;
	UnsignedShort m_port;
	Bool m_open;
};

/// Steam mode = the Online menu: LANAPI and the game talk over Steam instead of UDP.
/// Turning it on installs the Steam socket factory and enters the shared Steam room.
void SteamLAN_SetActive(Bool active);
Bool SteamLAN_IsActive();
