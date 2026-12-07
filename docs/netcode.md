# Netcode

Research behind this work: the netcode report (Dutch) in the project thread. Multiplayer is mod-only
(`changelog-decisions.md`, 2026-12-04), so the network protocol may change freely as long as every
player runs the same mod exe.

## Transport interface (one interface for LAN, Steam and anything else)

```
LANAPI (lobby)             ConnectionManager (lockstep game)
      \                           /
       Transport  (queues, packet CRC + magic, XOR, statistics, debug latency/loss simulation)
           |
       NetSocket  (abstract datagram backend, IPv4 + port addressing)
       /       \
 UdpNetSocket   SteamSocket (Steam thread, ISteamNetworkingMessages)   ... other backends
```

- `engine/Core/GameEngine/Include/GameNetwork/NetSocket.h`: the interface.
  - `open(localIP, localPort)`, `close()`
  - `read(buf, maxLen, &fromIP, &fromPort)`: > 0 bytes, 0 nothing waiting, -1 error
  - `write(buf, len, toIP, toPort)`: > 0 sent, <= 0 not sent now (Transport keeps it queued)
  - `allowBroadcasts(bool)`, `isAddressUnavailable()`, `getName()`
- Addresses stay IPv4 + port in host byte order, so `GameSlot`, `LANAPI` and `ConnectionManager` are
  unchanged. A backend that is not IP based maps its peers onto virtual IPv4 addresses (the Steam
  backend uses the 32-bit Steam account id). `0xFFFFFFFF` means "everyone" for that backend.
- Backend selection: `NetSocket_SetFactory(factory)`. Every `Transport::init(ip, port, purpose)` after
  that asks the factory for a socket; `nullptr` (the default) means plain UDP. The purpose tells the
  backend which channel it is for: `NETSOCKET_LOBBY` (LANAPI) or `NETSOCKET_GAME` (ConnectionManager).
  The Steam lobby code installs its factory when the player enters a Steam lobby and removes it when
  they go back to LAN.
- Winsock start-up moved from `Transport` into the UDP backend.

## Latency

- `RETAIL_COMPATIBLE_NETWORKING` is 0: game packets carry up to 1100 bytes of UDP payload instead of 476.
- Retransmission (`Connection.cpp`): the original resent an unacked command only after a fixed 2 s, so one lost
  packet stalled every player for up to 2 s. Now the retry time follows the measured round trip
  (RFC 6298: `srtt + 4 * rttvar`, clamped to 60 ms .. 2 s). Only commands sent once give a sample (Karn's rule),
  and each further retry of the same command doubles its wait (up to 16x, still capped at 2 s).
- Send grouping (`Network::processRunAheadCommand`): the original waited `(runAhead / 2)` logic frames between
  sends (up to ~166 ms). Now it sends every half logic frame (~16 ms at 30 Hz).

## Join check

`LANAPIhandlers.cpp` compares the joiner's exe CRC and INI CRC with the host's and refuses the join on a
difference. Upstream had this compiled out for Zero Hour (`#if !RTS_ZEROHOUR`); it is on again, so players with
different mod builds cannot start a match that would desync later.

## Out of sync (desync)

Every 100 logic frames all players compare a CRC of the game state.
- `GameNetwork/DesyncReport.h`: `DesyncReport_Analyze` finds the CRC that a strict majority of the connected
  players share. `DesyncReport_Write` writes `<user data>\Desync\Desync-YYYYMMDD-HHMMSS.txt` (frame, every
  player's CRC, the majority), and the chat shows "Out of sync: <name>" and the report path.
- When a strict majority agrees and the local player is in it, only the odd players are dropped
  ("leaves the game, the match goes on"); their CRCs are no longer counted (`GameLogic::m_outOfSyncSlots`).
  An odd player sees the mismatch itself and leaves through the normal end-game path.
- Without a strict majority (for example 1 against 1) the original behaviour stays: the match ends for everyone.
- Reconnect and resync of a dropped player are not built.

## Automated LAN test

`mod\test\lan-test.ps1` runs a LAN match on one PC without the user noticing: a host and joiners as
`-background` test runs, each with its own profile and loopback address (127.0.0.1, 127.0.0.2, ...). The game
walks itself through the LAN lobby (`GameNetwork/NetTest.h`, command line `-netTest*`), plays an idle match and
writes `NetTest\result.txt` (frames, logic fps, longest stall, stalls over 250 ms, mismatch, bandwidth).
`-Loss` simulates packet loss, `-DesyncPlayer` makes one joiner report wrong CRCs to test mismatch handling.
