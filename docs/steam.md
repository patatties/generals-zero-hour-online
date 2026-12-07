# Steam: online play, lobby browser and friends

Research behind this work: the Steam game- and friend-browser report (Dutch) in the project thread.

## How it works

**Online** in the main menu opens the normal LAN screens in *Steam mode*. **Network** stays plain LAN.

```
Main menu: Online ──> LanLobbyMenu in Steam mode        Network ──> LanLobbyMenu (LAN, unchanged)
                         |  LANAPI (unchanged)
                     Transport ── NetSocket = SteamSocket (ISteamNetworkingMessages, Steam relay)
                         |
                     SteamService: steam_api.dll (flat C API), the room, rich presence
```

- **steam_api.dll is loaded at run time** (next to our exe, else the game folder: EA ships a 32-bit
  copy there). Only the flat C API is used, declared in `SteamService.cpp`; no Steamworks SDK header is
  compiled in and nothing from Valve is shipped. Checked on the Steam install (DLL from 2024-06-18):
  all functions used exist (`SteamAPI_InitSafe`, manual dispatch, `SteamUser_v023`, `SteamFriends_v017`,
  `SteamMatchmaking_v009`, `SteamNetworkingMessages_SteamAPI_v002`, `SteamNetworkingUtils_SteamAPI_v004`).
- **AppID**: `Steam.ini` in the user data folder, `AppID = 480` (Spacewar, default) and `Enabled = yes`.
  The Steam app id question (480 vs 2732960) is still open in `to-do.md`.
- **Addresses**: every player's virtual IPv4 address is his 32-bit Steam account id. `SteamSocket`
  (a `NetSocket`, see `docs/netcode.md`) sends datagrams with `ISteamNetworkingMessages` (unreliable,
  like UDP; Steam relays, so no port forwarding and no IP addresses exposed). Lobby traffic uses
  channel 0, game traffic channel 1. Sessions are only accepted from room members.
- **The room** = one public Steam lobby shared by everybody in the Online menu (up to 250 people), keyed
  `gzh_room=1` and `gzh_ver=<exe CRC>-<INI CRC>`, so only identical builds meet. A LAN broadcast
  (`0xFFFFFFFF`) goes to every room member, so the LAN player list, chat, **game list (= lobby browser)**
  and game setup work unchanged. When two players create a room at the same moment, whoever is alone
  moves to the fuller room (checked every 30 s).
- **Friends**: while hosting, rich presence `connect = -steamJoin <account id>` gives friends
  *Join game* in Steam, and *Invite to game* in the Steam friends list. A join request (Steam callback,
  or `-steamJoin <id>` on the command line) opens Online and joins that host's game when it shows up.
  In Steam mode the *Direct Connect* button becomes *Invite Friends* (opens the Steam friends overlay).
- **Off switches**: `-nosteam`, headless runs, or `Enabled = no`. Without Steam, Online shows why and
  LAN works as before.

## Limits and next steps

- With AppID 480 Steam shows friends "Spacewar", and *Join game* only works while the friend already runs
  our exe (Steam would otherwise start Spacewar). With 2732960 Steam would start EA's `generals.exe`:
  a Steam launch option pointing at our exe is needed (see `docs/haalbaarheid.md`, section 6).
- The Steam overlay may not draw on the DirectX 8 renderer; inviting from the Steam friends window works
  regardless.
- Every lobby message is a broadcast to the whole room, as on a LAN. Fine for hundreds of players; with
  more, split rooms by region or send game-setup traffic only to the players in that game.
- UI strings are English literals for now (the mod has no string table yet).
- Not built or tested on Windows yet: checked with a MinGW syntax-only compile of every changed file.
