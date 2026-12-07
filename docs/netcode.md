# Netcode

## Automated LAN test

`mod\test\lan-test.ps1` runs a LAN match on one PC without the user noticing: a host and joiners as
`-background` test runs, each with its own profile and loopback address (127.0.0.1, 127.0.0.2, ...). The game
walks itself through the LAN lobby (`GameNetwork/NetTest.h`, command line `-netTest*`), plays an idle match and
writes `NetTest\result.txt` (frames, logic fps, longest stall, stalls over 250 ms, mismatch, bandwidth).
`-Loss` simulates packet loss, `-DesyncPlayer` makes one joiner report wrong CRCs to test mismatch handling.
