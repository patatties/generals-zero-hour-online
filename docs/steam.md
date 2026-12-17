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

- **steam_api.dll is loaded at run time** with its full path (`LoadLibraryEx`): next to our exe (the packed
  generals.exe extracts it into its run folder in the profile, with `steam_appid.txt` = 480), else the working
  directory, else a Steam install of Zero Hour (registry `Steam App 2732960`, `SteamPath` and every library in
  `libraryfolders.vdf`; EA ships a 32-bit copy there). `game.log` lists every place tried (`steam: no ...`,
  `steam: cannot load ... (error N)`, `steam: loaded ...`), and Online names the real problem: DLL missing,
  DLL not loadable (Windows error), Steam not running, not logged in, or `SteamAPI_Init` refused.
  `pack.ps1` fails without the DLL (or when it is not 32-bit) unless `-NoSteam`. Only the flat C API is used, declared in `SteamService.cpp`; no Steamworks SDK header is
  compiled in and nothing from Valve is shipped. Checked on the Steam install (DLL from 2024-06-18):
  all functions used exist (`SteamAPI_InitSafe`, manual dispatch, `SteamUser_v023`, `SteamFriends_v017`,
  `SteamMatchmaking_v009`, `SteamNetworkingMessages_SteamAPI_v002`, `SteamNetworkingUtils_SteamAPI_v004`).
- **AppID**: `Steam.ini` in the user data folder, `AppID = 2732960` (Command & Conquer: Generals Zero Hour,
  default since 0.9.9) and `Enabled = yes`. Spacewar (480) can still be forced with `AppID = 480` in `Steam.ini`
  for tests; the packed `steam_appid.txt` is `2732960` (the engine rewrites it in the run folder from the
  effective AppID). Zero Hour is a real Steam app (2732960), so AGENTS 5.2's Spacewar fallback does not apply.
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
  In Steam mode the *Direct Connect* button becomes *Invite Friend* (selected friend, else the Steam overlay).
- **Multiplayer screen** (AoE2-DE style, `LanLobbyMenu.cpp`, section "the multiplayer screen"): one screen
  for Online (Steam) and LAN, switched with the *Online* / *LAN* buttons at the top right (recreates `TheLAN`
  on the other transport). The game list is a server browser with columns Game, Map, Players, Ping, Status;
  click a header to sort (again: reverse); games in progress always sink to the bottom. Filters *Hide full*
  and *Hide in game*; *Refresh* asks every host to announce and shows the count. Choices are kept in
  `Network.ini` (user data folder). Bottom right: tabs *Lobby* (players in the room) and *Friends* (Steam
  friends that are online: in lobby / hosting / in Zero Hour / online / away). Double-click a friend (or
  select and press *Invite Friend* or *Join*): joins the game they host, goes to their lobby when they are in
  another room (`GetFriendGamePlayed` gives their lobby), or sends a Steam invite (`InviteUserToGame` with
  `-steamJoin <our id>`). *Host for friends only* sets room member data `vis=friends`: other players' browsers
  hide that host's games. Ping: every member publishes their Steam relay ping location as member data `ping`;
  the browser estimates the round trip with `EstimatePingTimeFromLocalHost` (no packets sent).
  EA's `.wnd` is not changed: the existing controls are moved and the new ones are created in code with the
  look of the existing ones, mapped from the 800x600 layout onto the real screen via two anchor buttons.
  While in the screen, rich presence `connect` lets friends *Join game* to land in the same lobby.
- **Off switches**: `-nosteam`, headless runs, or `Enabled = no`. Without Steam, Online shows why and
  LAN works as before.

## Limits and next steps

- With AppID 2732960 Steam shows the game as Zero Hour, but *Join game* / an invite would start EA's `generals.exe`:
  a Steam launch option pointing at our `generals.exe` is needed (see `docs/haalbaarheid.md`, section 6). With the
  old Spacewar AppID 480 Steam showed friends "Spacewar" and *Join game* only worked while the friend already ran our exe.
- The Steam overlay may not draw on the DirectX 8 renderer; inviting from the Steam friends window works
  regardless.
- Every lobby message is a broadcast to the whole room, as on a LAN. Fine for hundreds of players; with
  more, split rooms by region or send game-setup traffic only to the players in that game.
- UI strings are English literals for now (the mod has no string table yet).
- Not built or tested on Windows yet: checked with a MinGW syntax-only compile of every changed file.
