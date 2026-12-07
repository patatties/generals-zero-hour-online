/*
**	Command & Conquer Generals Zero Hour(tm)
**	Copyright 2026 generals-zero-hour-online contributors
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


#include <gtest/gtest.h>

#include <deque>
#include <string.h>
#include <vector>

#include "GameNetwork/NetSocket.h"
#include "GameNetwork/Transport.h"

namespace
{

const UnsignedInt LOOPBACK = 0x7F000001; // 127.0.0.1, host byte order

struct FakeDatagram
{
	std::vector<UnsignedByte> data;
	UnsignedInt ip;
	UnsignedShort port;
};

// In-memory backend: what one socket writes, the test can read back or feed into another.
std::deque<FakeDatagram> g_fakeWire;
Int g_fakeOpened = 0;
NetSocketPurpose g_fakePurpose = NETSOCKET_COUNT;

class FakeSocket : public NetSocket
{
public:
	virtual Bool open( UnsignedInt, UnsignedShort ) override { ++g_fakeOpened; return true; }
	virtual void close() override {}
	virtual Int read( UnsignedByte *buf, Int maxLen, UnsignedInt *fromIP, UnsignedShort *fromPort ) override
	{
		if (g_fakeWire.empty())
			return 0;
		FakeDatagram d = g_fakeWire.front();
		g_fakeWire.pop_front();
		const Int len = (Int)d.data.size() < maxLen ? (Int)d.data.size() : maxLen;
		memcpy(buf, d.data.data(), len);
		*fromIP = d.ip;
		*fromPort = d.port;
		return len;
	}
	virtual Int write( const UnsignedByte *buf, Int len, UnsignedInt toIP, UnsignedShort toPort ) override
	{
		FakeDatagram d;
		d.data.assign(buf, buf + len);
		d.ip = toIP;
		d.port = toPort;
		g_fakeWire.push_back(d);
		return len;
	}
	virtual Bool allowBroadcasts( Bool ) override { return true; }
	virtual const char *getName() const override { return "Fake"; }
};

NetSocket *createFakeSocket( NetSocketPurpose purpose )
{
	g_fakePurpose = purpose;
	return new FakeSocket;
}

class NetSocketTest : public ::testing::Test
{
protected:
	virtual void SetUp() override
	{
		g_fakeWire.clear();
		g_fakeOpened = 0;
		g_fakePurpose = NETSOCKET_COUNT;
		NetSocket_SetFactory(nullptr);
	}
	virtual void TearDown() override
	{
		NetSocket_SetFactory(nullptr);
		g_fakeWire.clear();
	}
};

Int findMessage( Transport &transport )
{
	for (Int i = 0; i < MAX_MESSAGES; ++i)
	{
		if (transport.m_inBuffer[i].length > 0)
			return i;
	}
	return -1;
}

} // namespace

TEST_F(NetSocketTest, DefaultBackendIsUdp)
{
	EXPECT_EQ(NetSocket_GetFactory(), (NetSocketFactory)nullptr);
	NetSocket *sock = NetSocket_Create(NETSOCKET_GAME);
	ASSERT_NE(sock, nullptr);
	EXPECT_STREQ(sock->getName(), "UDP");
	delete sock;
}

TEST_F(NetSocketTest, TransportUsesInstalledFactoryWithPurpose)
{
	NetSocket_SetFactory(createFakeSocket);
	Transport *transport = new Transport;
	ASSERT_TRUE(transport->init(LOOPBACK, 47110, NETSOCKET_LOBBY));
	EXPECT_STREQ(transport->getBackendName(), "Fake");
	EXPECT_EQ(g_fakeOpened, 1);
	EXPECT_EQ(g_fakePurpose, NETSOCKET_LOBBY);
	EXPECT_TRUE(transport->allowBroadcasts(true));
	delete transport;
}

TEST_F(NetSocketTest, TransportRoundTripOverFakeBackend)
{
	NetSocket_SetFactory(createFakeSocket);
	Transport *transport = new Transport;
	ASSERT_TRUE(transport->init(LOOPBACK, 47110, NETSOCKET_GAME));

	const char payload[] = "lockstep frame 42";
	ASSERT_TRUE(transport->queueSend(0x0A000002, 8088, (const UnsignedByte *)payload, sizeof(payload)));
	transport->doSend();

	// The wire carries the CRC'd, obfuscated packet, addressed to the virtual peer.
	ASSERT_EQ(g_fakeWire.size(), 1u);
	EXPECT_EQ(g_fakeWire.front().ip, 0x0A000002u);
	EXPECT_EQ(g_fakeWire.front().port, 8088);
	EXPECT_EQ(g_fakeWire.front().data.size(), sizeof(TransportMessageHeader) + sizeof(payload));
	EXPECT_NE(memcmp(g_fakeWire.front().data.data() + sizeof(TransportMessageHeader), payload, sizeof(payload)), 0);

	// Feed it back in as if the peer had sent it: Transport must accept and decode it.
	transport->doRecv();
	const Int slot = findMessage(*transport);
	ASSERT_GE(slot, 0);
	EXPECT_EQ(transport->m_inBuffer[slot].length, (Int)sizeof(payload));
	EXPECT_EQ(transport->m_inBuffer[slot].addr, 0x0A000002u);
	EXPECT_EQ(transport->m_inBuffer[slot].port, 8088);
	EXPECT_EQ(memcmp(transport->m_inBuffer[slot].data, payload, sizeof(payload)), 0);
	delete transport;
}

TEST_F(NetSocketTest, TransportDropsForeignPackets)
{
	NetSocket_SetFactory(createFakeSocket);
	Transport *transport = new Transport;
	ASSERT_TRUE(transport->init(LOOPBACK, 47110, NETSOCKET_GAME));

	FakeDatagram junk;
	junk.data.assign(64, 0xAB);
	junk.ip = 0x0A000003;
	junk.port = 1234;
	g_fakeWire.push_back(junk);
	transport->doRecv();
	EXPECT_EQ(findMessage(*transport), -1);
	delete transport;
}

TEST_F(NetSocketTest, TransportRoundTripOverUdpLoopback)
{
	Transport *sender = new Transport;
	Transport *receiver = new Transport;
	ASSERT_TRUE(sender->init(LOOPBACK, 47111, NETSOCKET_GAME));
	ASSERT_TRUE(receiver->init(LOOPBACK, 47112, NETSOCKET_GAME));
	EXPECT_STREQ(sender->getBackendName(), "UDP");

	const char payload[] = "hello over udp";
	ASSERT_TRUE(sender->queueSend(LOOPBACK, 47112, (const UnsignedByte *)payload, sizeof(payload)));
	sender->doSend();

	Int slot = -1;
	for (Int tries = 0; tries < 100 && slot < 0; ++tries)
	{
		receiver->doRecv();
		slot = findMessage(*receiver);
		if (slot < 0)
			Sleep(10);
	}
	ASSERT_GE(slot, 0);
	EXPECT_EQ(receiver->m_inBuffer[slot].length, (Int)sizeof(payload));
	EXPECT_EQ(receiver->m_inBuffer[slot].addr, LOOPBACK);
	EXPECT_EQ(receiver->m_inBuffer[slot].port, 47111);
	EXPECT_EQ(memcmp(receiver->m_inBuffer[slot].data, payload, sizeof(payload)), 0);

	delete sender;
	delete receiver;
}
