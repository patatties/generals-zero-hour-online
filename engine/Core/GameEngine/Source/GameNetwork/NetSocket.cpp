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


// NetSocket.cpp /////////////////////////////////////////////////////////////
// Backend selection for Transport, and the plain UDP backend (LAN / Direct Connect).

#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "GameNetwork/NetSocket.h"
#include "GameNetwork/udp.h"

namespace
{

/// Plain UDP: the original Generals socket, plus the Winsock start-up Transport used to own.
class UdpNetSocket : public NetSocket
{
public:
	UdpNetSocket() : m_winsockInit(false), m_udp(nullptr) {}
	virtual ~UdpNetSocket() override { close(); }

	virtual Bool open( UnsignedInt localIP, UnsignedShort localPort ) override
	{
		if (!m_winsockInit)
		{
			WORD verReq = MAKEWORD(2, 2);
			WSADATA wsadata;
			if (WSAStartup(verReq, &wsadata) != 0)
				return false;
			if ((LOBYTE(wsadata.wVersion) != 2) || (HIBYTE(wsadata.wVersion) != 2))
			{
				WSACleanup();
				return false;
			}
			m_winsockInit = true;
		}

		delete m_udp;
		m_udp = NEW UDP();
		if (!m_udp)
			return false;

		// Retry for up to a second: the port may still be held by a socket that is closing.
		int retval = -1;
		UnsignedInt start = timeGetTime();
		while ((retval != 0) && ((timeGetTime() - start) < 1000))
			retval = m_udp->Bind(localIP, localPort);

		if (retval != 0)
		{
			DEBUG_CRASH(("Could not bind to 0x%8.8X:%d", localIP, localPort));
			DEBUG_LOG(("UdpNetSocket::open - Failure to bind socket with error code %x", retval));
			delete m_udp;
			m_udp = nullptr;
			return false;
		}
		return true;
	}

	virtual void close() override
	{
		delete m_udp;
		m_udp = nullptr;
		if (m_winsockInit)
		{
			WSACleanup();
			m_winsockInit = false;
		}
	}

	virtual Int read( UnsignedByte *buf, Int maxLen, UnsignedInt *fromIP, UnsignedShort *fromPort ) override
	{
		if (!m_udp)
			return -1;
		sockaddr_in from;
		memset(&from, 0, sizeof(from));
		Int len = m_udp->Read(buf, maxLen, &from);
		if (len > 0)
		{
			if (fromIP)
				*fromIP = ntohl(from.sin_addr.s_addr);
			if (fromPort)
				*fromPort = ntohs(from.sin_port);
		}
		return len;
	}

	virtual Int write( const UnsignedByte *buf, Int len, UnsignedInt toIP, UnsignedShort toPort ) override
	{
		if (!m_udp)
			return -1;
		return m_udp->Write(buf, len, toIP, toPort);
	}

	virtual Bool allowBroadcasts( Bool allow ) override
	{
		if (!m_udp)
			return false;
		return m_udp->AllowBroadcasts(allow) ? true : false;
	}

	virtual Bool isAddressUnavailable() const override
	{
		return m_udp != nullptr && m_udp->GetStatus() == UDP::ADDRNOTAVAIL;
	}

	virtual const char *getName() const override { return "UDP"; }

private:
	Bool m_winsockInit;
	UDP *m_udp;
};

NetSocketFactory s_netSocketFactory = nullptr;

} // namespace

void NetSocket_SetFactory( NetSocketFactory factory )
{
	s_netSocketFactory = factory;
}

NetSocketFactory NetSocket_GetFactory()
{
	return s_netSocketFactory;
}

NetSocket *NetSocket_CreateUDP()
{
	return NEW UdpNetSocket;
}

NetSocket *NetSocket_Create( NetSocketPurpose purpose )
{
	if (s_netSocketFactory)
	{
		NetSocket *sock = s_netSocketFactory(purpose);
		if (sock)
			return sock;
		DEBUG_LOG(("NetSocket_Create - factory returned no socket for purpose %d, falling back to UDP", (Int)purpose));
	}
	return NetSocket_CreateUDP();
}
