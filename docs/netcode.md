
## Latency

- `RETAIL_COMPATIBLE_NETWORKING` is 0: game packets carry up to 1100 bytes of UDP payload instead of 476.
- Retransmission (`Connection.cpp`): the original resent an unacked command only after a fixed 2 s, so one lost
  packet stalled every player for up to 2 s. Now the retry time follows the measured round trip
  (RFC 6298: `srtt + 4 * rttvar`, clamped to 60 ms .. 2 s). Only commands sent once give a sample (Karn's rule),
  and each further retry of the same command doubles its wait (up to 16x, still capped at 2 s).
- Send grouping (`Network::processRunAheadCommand`): the original waited `(runAhead / 2)` logic frames between
  sends (up to ~166 ms). Now it sends every half logic frame (~16 ms at 30 Hz).
