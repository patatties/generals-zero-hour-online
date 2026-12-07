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
// FILE: SteamSocket.cpp
// Description: NetSocket over Steam. See SteamSocket.h.
///////////////////////////////////////////////////////////////////////////////////////

#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "GameNetwork/Steam/SteamSocket.h"
#include "GameNetwork/Steam/SteamService.h"
#include "GameNetwork/NetworkDefs.h"

static Bool s_steamLANActive = FALSE;

SteamSocket::SteamSocket(NetSocketPurpose purpose) :
	m_channel(purpose == NETSOCKET_GAME ? STEAM_CHANNEL_GAME : STEAM_CHANNEL_LOBBY),
	m_port(0),
	m_open(FALSE)
{
}

SteamSocket::~SteamSocket()
{
	close();
}

Bool SteamSocket::open(UnsignedInt localIP, UnsignedShort port)
{
	m_port = port;
	m_open = TheSteam != nullptr && TheSteam->isAvailable();
	DEBUG_LOG(("SteamSocket::open - channel %d, port %d: %s", m_channel, port, m_open ? "ok" : "Steam unavailable"));
	return m_open;
}

void SteamSocket::close()
{
	m_open = FALSE;
}

Int SteamSocket::read(UnsignedByte *buf, Int maxLen, UnsignedInt *fromIP, UnsignedShort *fromPort)
{
	if (!m_open)
		return -1;
	UnsignedInt ip = 0;
	Int len = TheSteam->receive(m_channel, buf, maxLen, &ip);
	if (len > 0)
	{
		if (fromIP)
			*fromIP = ip;
		// Every peer "listens" on the same port as we do: the channel picks the purpose.
		if (fromPort)
			*fromPort = m_port;
	}
	return len;
}

Int SteamSocket::write(const UnsignedByte *buf, Int len, UnsignedInt toIP, UnsignedShort toPort)
{
	if (!m_open)
		return -1;
	// Like UDP, a datagram that cannot be delivered is dropped rather than retried: the lobby and
	// game protocols resend what matters, and a stuck send would block the queue for everyone.
	if (!TheSteam->sendTo(toIP, m_channel, buf, len))
	{
		DEBUG_LOG(("SteamSocket::write - send to %d.%d.%d.%d failed, dropped", PRINTF_IP_AS_4_INTS(toIP)));
	}
	return len;
}

//-------------------------------------------------------------------------------------------------
static NetSocket *steamSocketFactory(NetSocketPurpose purpose)
{
	return NEW SteamSocket(purpose);
}

void SteamLAN_SetActive(Bool active)
{
	s_steamLANActive = active && TheSteam != nullptr && TheSteam->isAvailable();
	NetSocket_SetFactory(s_steamLANActive ? steamSocketFactory : nullptr);
	if (TheSteam)
	{
		if (s_steamLANActive)
			TheSteam->enterRoom();
		else
		{
			TheSteam->leaveRoom();
			TheSteam->setHostingPresence(FALSE);
		}
	}
}

Bool SteamLAN_IsActive()
{
	return s_steamLANActive;
}
