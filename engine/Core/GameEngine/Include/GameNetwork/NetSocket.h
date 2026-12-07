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


// NetSocket.h ///////////////////////////////////////////////////////////////
// Datagram backend underneath Transport.
//
// Transport keeps doing what it always did (send/receive queues, packet CRC and magic,
// the XOR obfuscation, bandwidth statistics, debug latency/packet-loss simulation).
// Only the actual datagram I/O goes through a NetSocket, so LAN (plain UDP), Steam and any
// other backend share one interface and the rest of the network code (LANAPI,
// ConnectionManager, Connection, NetPacket, file transfer) stays unchanged.
//
// Addressing stays IPv4 + port in host byte order. A backend that is not IP based (Steam)
// maps its peers onto virtual IPv4 addresses. Address 0xFFFFFFFF means "broadcast" to the
// backend's own notion of "everyone" (LAN subnet, all members of a Steam lobby, ...).

#pragma once

#include "Lib/BaseType.h"

enum NetSocketPurpose CPP_11(: Int)
{
	NETSOCKET_LOBBY,	///< LANAPI lobby traffic (game list, join, slots, chat)
	NETSOCKET_GAME,		///< in-game lockstep traffic (ConnectionManager)
	NETSOCKET_COUNT
};

class NetSocket
{
public:
	virtual ~NetSocket() {}

	/// Open the socket on the given local address/port. Returns true on success.
	virtual Bool open( UnsignedInt localIP, UnsignedShort localPort ) = 0;
	/// Close the socket. open() may be called again afterwards.
	virtual void close() = 0;

	/// Non-blocking read of one datagram.
	/// Returns the number of bytes read (> 0), 0 when nothing is waiting, -1 on a socket error.
	virtual Int read( UnsignedByte *buf, Int maxLen, UnsignedInt *fromIP, UnsignedShort *fromPort ) = 0;
	/// Send one datagram. Returns the number of bytes sent (> 0), or <= 0 when it could not be sent
	/// now (the caller keeps it queued and retries).
	virtual Int write( const UnsignedByte *buf, Int len, UnsignedInt toIP, UnsignedShort toPort ) = 0;

	/// Allow sending to the broadcast address. Returns true when the backend supports it.
	virtual Bool allowBroadcasts( Bool allow ) { return false; }
	/// True when the last error means the local address is gone (network adapter lost);
	/// LANAPI shows its "socket error" dialog on this.
	virtual Bool isAddressUnavailable() const { return false; }
	/// Short backend name for logs ("UDP", "Steam", ...).
	virtual const char *getName() const = 0;
};

/// Creates the socket for one purpose. Returning nullptr falls back to plain UDP.
typedef NetSocket *(*NetSocketFactory)( NetSocketPurpose purpose );

/// Install the backend used by every Transport created after this call.
/// Pass nullptr to go back to plain UDP (LAN / Direct Connect).
void NetSocket_SetFactory( NetSocketFactory factory );
NetSocketFactory NetSocket_GetFactory();

/// Create a socket from the installed factory, or a plain UDP socket.
NetSocket *NetSocket_Create( NetSocketPurpose purpose );
/// Always creates a plain UDP socket, whatever factory is installed.
NetSocket *NetSocket_CreateUDP();
