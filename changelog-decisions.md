# Changelog and decisions

## 2026-12-11 (TwoFly: join, host and update from the command line)
- Tracker issue patatties/gamesdev-tracker#5. TwoFly (Peter's launcher for all his games) wants to join, host and
  update without going through the game's menus. New switches (README, section "Command line"): `--update-only`
  (launcher; exit 0/1/2), `-join <ip>`, `-password`, `-host lan|online`, `-gameName`, `-hostMap`, `-players`,
  `-startingCash`, `-superweapons on|off`, `-who all|friends` (engine, `GameNetwork/ZhoQuickPlay.cpp`).
- `-hostMap` and not `-map`: EA's `-map` loads a map straight into a game.
- LAN games had no name of their own (the 16-character game key holds only the host's IP and a seed) and no
  password. The host now sends `MSG_ZHO_GAME_TITLE` after each announce (title + "locked"), and a join request
  carries a hash of `-password` (FNV-1a with a fixed prefix, never the password itself). A host started with
  `-password` refuses a wrong or missing one (`RET_ZHO_WRONG_PASSWORD`). Older builds ignore the new message. This
  is a lobby change only, no simulation change: replays and matches are unaffected.
- A player without TwoFly cannot type a password in the browser yet; the refusal says how to join with one.
- `-join` tries every 3 s for 20 s (the listed game, else a direct connect to the address), with no message boxes while it
  retries. A refusal (full, wrong password, other version) stops it with the game's normal message.

## 2026-12-11 (hotfix: black ground in 0.9.5)
- Peter's GAMING-PC (3440x1440, AA 8x) drew the ground black in 0.9.5 (roads, buildings, units fine). The same exe
  and the same paks (SHA-256 equal to the GitHub assets) draw it on the laptop at his settings, on five maps, and on
  its other GPU path; his logs show the 8192 atlas (256 texels a tile) made without error. So the device there
  does not show what the atlas holds; the exact cause cannot be seen from here. The engine now makes sure:
  - after making the atlas it draws two small patches of a bright tile from it into a 16x16 render target (the
    smallest mip and full size) and reads them back (TerrainTextureClass::checkOnDevice). If they come out black,
    the atlas is made again with half the texels per tile (TileData::lowerPixelExtent: 128, then EA's 64), which
    the tiles already hold as mips. Logged: "terrain: atlas on the device: ... shown/BLACK".
  - an atlas the device makes smaller than asked or in another format also falls back (it drew nothing before).
  - the atlas mips are made by our own 2x2 filter, one level at a time, not D3DXFilterTexture (a float copy of a
    whole level, up to 1 GB inside this 32-bit process, and its failure was silent).
  - with less than 2x the atlas + 1 GB of address space left (or no block for its first level), it takes 128.
  - the log names the driver, the largest texture, the atlas size and the free address space.
  - ZHO_TERRAIN_TEXELS=64/128/256 caps the texels per tile (workaround, tests). Test hooks: ZHO_TEST_ATLAS_BLACK,
    ZHO_TEST_ATLAS_FAIL, ZHO_TEST_EAT_VM=<MB>, ZHO_TEST_NO_VM_GUARD, ZHO_TEST_D3DX_MIPS.
- Checked with the release paks: normal (256 shown), forced black (falls back to 128, ground shown), old 2x terrain
  pak (128), no terrain pak (EA's 64). Drawing only, no sync change.
- The realism Dragon looks the same with 0.9.5 and 0.9.2 and the released realism pak: no regression there (the
  China restyle is not in a released pak yet).
- mod/test/terrain-compare.ps1 -ExtraOptions 'AntiAliasing = 8;...' adds Options.ini lines (a player's setup).

## 2026-12-10 (terrain repetition broken with Wang tiles)
- Peter: the repetition in the ground texture is obvious and breaks the illusion. Every texture class repeats one
  block of 4x4 tiles (8x8 cells); the same pebbles come back on a fixed grid. Now the 116 natural ground files of
  4x4 tiles (sand, dirt, grass, snow, rock fields) are Wang tile sets made from the texture itself
  (mod/hdtex/terrain-wang.py): a tile is its original middle, strips from two fixed places of the source along its
  edges (one place per edge colour, chosen to look like the average ground), joined along minimum-error cuts.
  Nothing is drawn or invented. The engine picks, per block of 2x2 cells, the tile whose edge colours match a hash of
  the block's edges (WorldHeightMap::wangTileNdx), so there is no period any more. Drawing only: the map's tile
  indices are not changed. Cliffs, roads, concrete, asphalt, fields and the 2x2 and bigger files keep their layout.
- The file stays a seamless 4x4 texture and says it is a Wang set only after its pixels ("ZHOWANG1"), so an exe
  that predates this draws it as before. terrain-pack.py --wang <dir> writes them; ZHO_NO_WANG=1 turns it off.
- The large light and dark patches repeated every 31.5 cells: the engine stretches the ground light map (TSNoiseUrb)
  and the cloud shadow (TSCloudMed) once over that. mod/hdtex/terrain-macro.py makes ZHOMacroNoise/ZHOMacroCloud: 4x4
  repeats of EA's texture, each bent differently by a smooth shift that repeats once over the whole texture (the light
  map also times itself at 3x3, turned). Packed with the HD terrain (HDTerrain4\Art\Textures\); the engine stretches
  them over 126 cells when they are there (TerrainTex.cpp zhoMacroName). A map's own macro texture is left alone.
  ZHO_NO_MACRO2=1 turns it off. No measurable fps cost (paused 603 vs 568, running 200 vs 197, within run noise).

## 2026-12-10 (HD terrain at 256 texels, camera further out)
- Peter: the terrain may have a much higher resolution and the camera more distance; next to the units the ground
  looked coarse because the view is so close. Ground now 256 texels per tile of 2x2 cells, 128 a cell (was 64 with PR 78, EA: 32), the user
  camera zooms out to 2.0x retail MaxCameraHeight (was 1.6x).
- Tiles: `terrain-hd.py --out-scale 4` keeps the drawing Peter approved for the 2x set: SDXL gets the same input and
  seed and draws at the same size (1024 px for EA's 128 and 256 px files, 215 of 250 tiles), and that drawing is now
  kept at 4x instead of shrunk to 2x. The 35 bigger cliff/field files were drawn at their 2x size (768 or 1280 px),
  so at 4x they are that drawing enlarged; drawing them at 4x made other pictures (sand turned into pebbles), which
  is not what Peter wants. Packed as `HDTerrain4\Art\Terrain\` in zh-content-realism-terrain.pak (Real-units).
- Engine: 256 texels a tile when the device takes an 8192 wide atlas, else 128 (the 4x tiles are scaled down when
  read) or 64. With HD tiles the atlas is 32 bit (A1R5G5B5 banded the gradients), has a mip level per doubling (5,
  smallest still 16 texels a tile so the tile borders hold as in EA's 3 levels), and the terrain is sampled
  trilinear + 8x anisotropic whatever the texture filter option says (default bilinear showed mip bands and blur at
  the flat top of the screen). An exe that predates this ignores HDTerrain4 (no HD terrain, EA's tiles).
- Camera: `ViewMaxCameraHeightScale` 2.0. Client side only: GameData.ini is in the INI CRC, so MaxCameraHeight stays
  310. Zoomed out that far the far corners of a 16:9 view pass the low-angle terrain area, so the user camera draws
  3x the normal area (`FAR_DRAW_WIDTH`, 385 cells); the far clip plane follows the draw area.
- Sync: replays recorded with the old and the new build each play back in sync on both (mod/test/build-sync.ps1).
- Cost (laptop, RTX 4070 8 GB, 1920x1080 uncapped, Twilight Flame, 3 AI + 25 units each, mod/test/terrain-compare.ps1,
  two runs each): game paused (render only) 470/462 fps before, 422/401 after fully zoomed out, 439 after at the old
  max height; running 165/165 before, 144/146 after, 149 at the old height. About 1 ms a frame more, of which the
  larger view is a third. The terrain pak grows from 175 to 703 MB.

## 2026-12-10 (formation move: no more column, face the front)
- Peter: a group of tanks still squeezed into one long line on the way, and after a formation drag the tanks must
  turn to face forward, square to the dragged line. Cause of the line: a formation unit only got its final place
  (the group path was dropped unless it had two corners far from both ends), so every unit searched its own long
  path; those searches went through the same coarse cells and around the same side of each obstacle, and the
  whole group converged on one line. Now every unit gets its own waypoint next to the group path (or the straight
  line) every 8 cells (longer for 30+ units, up to 24 cells, which also keeps 400-unit groups free of stalls);
  where that place is blocked it moves to half the offset or onto the path, so the block narrows through a pass
  and widens after it. friend_computeGroundPath no longer keeps the path of an earlier move.
- At the end of a formation move every unit turns in place to the formation's front (dragged line: square to it,
  facing the way it was dragged; plain formation move: the move direction). AIFollowPathState end turn, at most
  3 s, only for units that can turn on the spot.
- Test: mod/test/formation-shots.ps1 (series of shots of 12 tanks on a formation move or drag; engine:
  ZHO_STRESS_TARGET and test hook cmd 7, -background only). 12 Crusaders, 900 ahead: before a diagonal snake,
  single file at the back; after 3-4 columns side by side. LAN 2 x 400 units in formation: 0 desyncs, 0 stalls
  over 250 ms.

## 2026-12-08 (group movement, plan step 3)
- Peter: groups move in formation by default, at the speed of their slowest unit (like AoE2), with an option.
  A player move order for a group of ground units now lines them up in a compact block facing the move
  direction (a bit wider than deep, units nearest the goal in front, rows ordered as they stand), which keeps
  its shape along the shared group path. Aircraft, held units, single units and a click inside the group
  (gather) keep the classic move. Options.ini `GroupFormationMove = no` turns it off; the issuing player's
  setting travels with the move order (extra boolean argument of MSG_DO_MOVETO), so every machine and the
  replay move the group the same way.
- Peter: formation drag like BFME2 (card: right-drag). With two or more ground units selected (and no command
  mode), holding the right button and dragging lays the formation out along the dragged line: its width is the
  line, it faces across the line away from the group, front row on the line. Green markers preview every slot
  (InGameUI runs the logic's own AIGroup::computeFormationLayout). On release one MSG_DO_MOVETO goes out with the
  line (middle, TRUE, start, end), so it stays lockstep-safe. A short right-click keeps its old meaning; with
  nothing (or aircraft) selected, right-drag still scrolls. Zero Hour only; Generals keeps right-drag scrolling.
- Group attack-move: every unit used to get the exact same goal, so big groups funnelled into one point. Ground
  units now keep their offset from the group center (as a normal group move) and reserve their own goal cell.
  1000-unit test: stuck unit-seconds -18% (s4242) and -6% (s777).
- China EMP mine upgrade: all structures replaced all their mines in one tick (175 ms); now structure by
  structure within half a second.
- Bench: TickCpuStats (thread CPU time per tick) next to wall time. It does not remove the effect of a busy
  machine (shared cores, caches), so clean comparisons still need a quiet machine; it does show when a wall-time
  spike is only waiting.
- Formation stress test (-stressFormation, 4 x 250 units in one formation each): pathfinding halves and CPU
  ticks >33 ms drop 1050 -> 29, but contact pairs +53% and stuck time +34% (very large tight blocks). LAN 2 x 500
  in formation: 0 desyncs, 28 fps.

## 2026-12-08 (Real-units switch)
- Peter approved the Abrams (Crusader look, tools/realism) and wants it behind a pre-launcher checkbox
  "Real-units", default off. On: ZHO_REALISM=1 and the game mounts zh-content-realism.pak (one-file exe) or
  RealismMod.big (a normal install, there also with -realUnits). Off: neither is mounted, the game reads exactly
  the files it did before. Visual only (bones copied from EA's models), so players with and without it play together.
- The realism art is generated by tools\realism\build.ps1 (Blender on the CPU), never in git. release-full.ps1
  builds it again only when tools\realism changed (-IfChanged, hash in realism-source.txt) and pack.ps1 ships it as
  a content pak next to generals.exe; -Publish puts it in the GitHub release "content". The launcher downloads it
  only while Real-units is on.
- The still-shot test hook (WM_APP + 0x5A1) only works with -background and takes any unit (ZHO_SCENE_UNIT).

## 2026-12-08 (mouse always in the window, no exclusive fullscreen)
- Peter: the mouse must stay in the game window in every display mode, and the fullscreen option may go.
- The cursor is confined to the game window in Borderless and Window, in game and in menus (Mouse::canCapture),
  whatever Options.ini CursorCaptureEnabledIn* says; Alt-Tab, pause and losing focus still free it. Edge
  scrolling works in both modes (unless ScreenEdgeScrollEnabledInFullscreenApp = no).
- Pre-launcher: display mode is Borderless or Window; an old Launcher.ini "fullscreen" becomes Borderless. The
  engine runs any start without -win (generalszh.exe by hand, -fullscreen) borderless on the main screen at its
  size (ZHO_BORDERLESS_FILL), so exclusive fullscreen and its lost-device trouble are gone.

## 2026-12-08 (feedback button)
- Pre-launcher (Peter: players can always send feedback or bugs, a message AND their logs, to his Discord): a
  FEEDBACK section with a "Send feedback..." button. Its window takes a message and an optional name; it posts them
  with launcher.log, game.log, game-prev.log, the crash info and the ini files (newest 3 MB of each, 8 MB in all,
  under Discord's 10 MB) to a Discord webhook. Mentions are switched off (allowed_mentions), so a message cannot
  ping the channel; a message over 1500 bytes goes along whole as message.txt.
- The webhook URL is never in the public repo: mod\tools.ps1 reads it from $env:ZHO_FEEDBACK_WEBHOOK or
  %USERPROFILE%\GeneralsBuild\feedback-webhook.txt and writes it XOR-masked into a generated zho_feedback.h next to
  the built tools. Without one there is no button. It does end up inside the released exe (masked, not secret):
  if the channel gets abused, make a new webhook in Discord and rebuild.

## 2026-12-08 (detailed post-game statistics)
- Peter found the Generals score screen thin and wanted AoE2 DE style statistics. The score screen gets a
  DETAILED STATS button (in the bottom row, where the defunct GameSpy buddy button was) that opens tabs over
  the original screen: SCORE (the original, unchanged) | SUMMARY | MILITARY | ECONOMY | TECHNOLOGY | TIMELINE |
  CHARTS. Drawn in the screen's own style (copied button look, Generals/Arial fonts, player colours).
- Summary: game time, winner, score with Military / Economy / Buildings (these add up to the original score)
  and Technology (100 per upgrade and general's power, 200 per rank, 300 per superweapon), APM avg/peak.
  Military: built/killed/lost per infantry/vehicles/aircraft, K/D, peak army value, buildings
  built/destroyed/lost/captured, vehicles hijacked, most built unit and unit with most kills.
  Economy: money earned by source (supplies, oil derricks, black market etc., hackers, crates, other), spent
  on units/buildings/upgrades, peak collectors, crates. Technology: rank, upgrades (list), general's powers
  chosen, superweapons built/fired, powers used (top 3), map scouted. Timeline: per player a bar with
  promotions, powers chosen, superweapon built/launch, Command Center lost, eliminated. Charts: army value,
  income per minute, money earned, units alive, score; sampled every 10 s of game time.
- Decision: a pure observer (Common/MatchStats). Hooks sit next to the ScoreKeeper calls and a few logic events
  and only read; the data lives outside the logic (not xfer'd, not CRC'd, not saved, not sent). No logic random.
  The simulation does not change: patch version. A replay played back gives exactly the same numbers.
  After loading a savegame only what happens after the load is counted.
- "Map explored" would always be 100%: Zero Hour reveals the map as fog at the start of skirmish/MP games. It
  counts the cells the player actually had in view at one of the 10 s samples ("map scouted").
- APM counts the network commands each player sends (also in replays); AI players send none, so they show "AI".
- Test aid: env ZHO_STATS_SHOTS=1 with -autoSkirmish (or a replay) ends on the score screen, screenshots every
  tab and chart into <profile>\Screenshots and quits.

## 2026-12-08 (pathfinding, plan step 2)
- Found with new counters: the block-level ("hierarchical") path search of Zero Hour never left the start block.
  processHierarchicalCell skipped every cell without pathfind info, i.e. every cell the search had not touched yet.
  So findPath searched the whole map without a corridor (14k of ~27k searches in the 1000-unit test, 99% of its
  cells), and findClosestPath only searched the blocks around the unit: walk a bit, repath, repeat. Fixed: skip
  only cells this search already opened or closed; the corridor is widened by one block on every side so units
  can still go around units and small obstacles next to the block path.
- Cell budgets: findClosestPath stops after 6000 cells and walks to the best cell so far (the unit repaths from
  there), findPath gives up after 12000 cells (then findClosestPath). A goal the terrain does not connect to is
  first moved to the nearest connected cell (ring search, 24 cells). Path optimizing looks at most 64 nodes ahead
  (was nodes^2 line tests, 10-18 ms on one long path). Goals on a structure get a corridor next to it.
- AI: findDozer walked every object for every build-list entry (6-10 ms per base-building pass late in a game);
  the player's dozers are now collected once per frame.
- 1000-unit test (Twilight Flame, 4 AI x 250, 15 min, seed 4242): mean 11.1 -> 8.9 ms, ticks >33 ms 280 -> 4
  (apart from loading), pathfinding 64 -> 24 s, failed searches 7391 -> 72, stuck unit-seconds 134k -> 108k.
  LAN 2 x 500 units: 0 desyncs, 27.9 fps, max stall 159 ms. Simulation changed: not compatible with 0.6.x.
- Left: partition contacts (114 of 241 s, plan steps 3-4), zone recalculation 13-15 ms when structures change,
  AI script group paths up to 28 ms.

## 2026-12-08 (AI build-spot stalls, plan step 1)
- The remaining one-off stalls (up to 409 ms on Defcon 6, every 2 s while it kept failing) were
  AIPlayer::buildStructureWithDozer: when the build-list spot is blocked it tests up to ~3700 spots around it
  in one tick. It now tests 48 spots per tick in the same order and resumes next tick; the AI finds the same
  spot a few ticks later. Search state is not saved (after a load the search restarts).
- Defcon 6, 5 AI: ticks >33 ms 5 -> 0 (apart from the loading frame), worst tick 411 -> 14 ms.
- Profiler: partition split (cells, collide, contacts, shroud), contact pairs vs real collisions, onCollide per
  collide module, player and AI player phases, top 3 modules per worst tick. At 1000 units the contact
  handling is the biggest cost (107 s of 279 s; 159 million pairs tested, 48 million collisions, almost all
  in PhysicsBehavior -> AIUpdate::processCollision); that is for plan steps 3 and 4 (group movement, avoidance).

## 2026-12-08 (world behind the control bar)
- Peter (0.5.2, 3440x1440): black areas left and right of the control bar. Cause: the engine draws the world only
  in the top 80% of the screen while the control bar is up (GlobalData `ViewportHeightScale` 0.8, made for the
  800x600 bar that covered the whole bottom). Since anchored UI scaling the bar only covers the middle, so the
  cut-off strip showed as black beside it.
- Decision: the world is drawn on the whole screen and the bar is an overlay, like the Control Bar Pro addons
  (GenTool) did. The bar's windows still take the clicks on the bar; clicks beside it go to the world. Same scale
  and Hor+ width as before; the screen center (and so "jump to" targets) moves down by 10% of the screen height.
  Options.ini `FullViewport = no` restores the old cut. When scrolled fully south, the last strip of the map can
  sit behind the bar (maps have an unplayable border there, and GenTool users played this way for years).

## 2026-12-08 (1000-unit stress test, plan step 0)
- Peter: the bar is AoE2 DE, smooth with ~1000 units, very stable in single and multiplayer.
- `-autoSkirmishStress <n>`: at 1 s every player with a command center gets n units that attack-move as one
  group to the command center across the map (logic message MSG_ZHO_STRESS_SPAWN, recorded in the replay;
  ignored in network games unless -netTest runs). `lan-test.ps1 -Stress <n>` does the same under lockstep.
- Benchmark prints TickBehavior: max ground units and stuck episodes (a unit with a route that moved <10
  world units in 10 s).
- Baseline (Twilight Flame, 4 AI x 250 = 1019 ground units, 15 min): mean 10.6 ms, p99 29.2 ms, 71 ticks
  >33 ms; units with a route are stuck 47% of their time. Biggest costs: partition 118 s, object updates
  95 s, pathfinding 64 s. LAN 2 players x 500 units, 5 min: 0 mismatches, logic 28.3 fps, max stall 173 ms.

## 2026-12-08 (edge scrolling in borderless)
- Peter: edge scrolling with the mouse no longer worked. Cause: borderless (the launcher default since 0.4.1) is
  a windowed D3D game, and the engine's defaults only scroll at the screen edge in fullscreen
  (`ScreenEdgeScrollMode_Default`) and only confine the cursor in windowed menus when asked. So in borderless the
  map never scrolled at the edge, and in menus the cursor could slide onto a second monitor.
- Decision: borderless counts as fullscreen for input (GameClient/ZhoBorderless.h): cursor confined to the game's
  monitor in game and menus (unless Options.ini CursorCaptureEnabledInFullscreen* says no) and edge scrolling on
  (unless ScreenEdgeScrollEnabledInFullscreenApp = no). A real window (launcher "Window") keeps the old rules.
- The fallback from a fullscreen that keeps getting lost now goes on borderless on the same monitor instead of a
  framed window. game.log shows `mouse: cursor confined to l,t-r,b` when the cursor is captured.

## 2026-12-08 (pathfinder spikes)
- Profiler (headless replay only) now splits ticks above 33 ms per subsystem and pathfinder entry point and
  lists the 12 worst ticks. Result on Twilight Flame 7 AI: the spikes were single findPath searches of
  20,000-44,000 cells at 95-145 ms; ~90% of that was the straight-line expansion towards the goal, which every
  expanded cell walked again over cells already searched (1.8 billion line cells in 20 minutes).
- Decision: the line expansion stops at a cell already on the open or closed list at least as cheaply (variant
  2 of 3 measured; fewest cells, shortest paths of the two). Routes differ slightly from retail (same for every
  player, deterministic). Found paths are on average ~3% longer relative to straight distance (1.44 vs 1.41,
  different games, so indicative).
- findGroundPath (group and script team moves) memoizes clearCellForDiameter per search; identical results.
- Twilight Flame 7 AI 20 min: mean 4.11 -> 2.94 ms, p99 39.6 -> 11.7 ms, ticks >33 ms 787 -> 9 (1291 before
  the heap). Defcon 6 unchanged (0.88 ms mean). 0 mismatches on own recordings.

## 2026-12-08 (main menu fixes)
- Main menu without buttons in test shots: retail Zero Hour keeps the menu hidden until the mouse moves
  (shell map attract mode); -background runs never get mouse input, so they now show the menu right away.
- Mod version label in the main menu had the gadget default look (a red box); created without it now.
- Scripted cameras (shell map, cinematics, recorded replay camera) keep the retail 50 degree field of view;
  Hor+ is for the user camera only. Hor+ showed the black area past the edge of the shell map at 16:9.

## 2026-12-08 (camera zoom)
- Peter: the game is zoomed in too far. The user camera now zooms out 1.6x further than retail
  (`ViewMaxCameraHeightScale` on GameData MaxCameraHeight), it starts fully zoomed out and the mouse wheel zooms
  in and out as before. Same for every player (no option), so multiplayer stays fair. The user camera always
  uses the larger terrain draw area so no terrain edge shows when zoomed out. Scripted cameras are unchanged.

## 2026-12-08 (UI scale)
- Peter: menu scaling too large, should be smaller and more modern. New Options.ini key `UIScale` (percent,
  default 80, 50 to 100): menus and control bar are drawn at that share of the height-fitted size, also on 4:3.
- Layouts now anchor vertically too (top/middle/bottom thirds), so the control bar stays at the bottom edge and
  top bars at the top; the control bar scheme images follow the same offset.
- Only full width top level windows stretch; all their children (frames included) scale as one centered 4:3
  layout, so the LAN lobby frame and its dark panel line up again on 16:9.
- Fonts use the same uniform scale as the layouts when anchored scaling is on (the classic method followed the
  width, which made "DIRECT CONNECT" wrap out of its button on 1280x720).
- Button audit (Peter: "een knop heeft een missing item achtig iets"): game.log now lists every text that shows
  as `MISSING: '...'` (`ui: missing text`) and every layout image the game does not have (`ui: missing image`).
  `mod/test/ui-audit.py` checks all .wnd layouts and engine text/image lookups against the game's own string
  table and MappedImages, read only from the installed .big files.
- Audit result on vanilla Steam Zero Hour: the visible MISSING texts were the hotkeys in the keyboard options
  (CommandMap.ini names SaveView5-8, ViewView5-8, AddTeam0-9 and SelectHero, which the string table lacks); they
  now read "Save View 5", "Add Team 0", "Select Hero" (`MetaMap::replaceMissingText`). The random colour "???"
  and Chat:Players were fixed in fix/missing-labels. The rest is GameSpy/WOL screens that are not reachable,
  and images missing in vanilla too (they draw nothing).

## 2026-12-08
- Multiplayer screen like AoE2 DE (Peter: "multiplayer interface zoals AOE2 DE, LAN en Steam, vrienden direct en
  een server-browser"): the LAN lobby becomes one screen for Online (Steam) and LAN with a source switch, a
  server browser (Game/Map/Players/Ping/Status, sort by header, Hide full / Hide in game, Refresh), a Steam
  friends panel (join, follow to their lobby, invite) and "Host for friends only". Decision: EA's
  LanLobbyMenu.wnd is not edited or shipped; controls are moved and new ones made in code with the look of
  the existing ones. Ping comes from Steam ping locations in room member data. See `docs/steam.md`.

- HD textures (Peter: "textures een stuk mooier, van assets, terrain, alles"): mod/hdtex/build-hdtex.ps1 takes
  every texture of the local Zero Hour install (Art\Textures + Data\<lang>\Art\Textures; Zero Hour's archives over
  Generals'), scales it 2x (to at most 2048) and writes DXT1/DXT5 DDS with full mipmaps (own encoder in
  mod/hdtex/HdTex.cs, C# 5, compiled with the .NET Framework's csc). Upscaler: Real-ESRGAN ncnn-vulkan (x4plus,
  GPU) when -Upscaler points at it, else Lanczos-3 + light sharpen. The colour is upscaled with wrap padding (no
  seams on tiling textures); alpha with Lanczos, cut-outs kept hard. Output outside the repo and outside OneDrive
  (%USERPROFILE%\GeneralsBuild\hdtex): upscaled EA art never goes to GitHub.
- In the exe as HDTextures\Art\Textures\x.dds.zl (CompressionManager zlib, "ZL9"): uncompressed the set is
  ~1.5 GB and Windows refuses to start an exe of 4 GB or more (tested: 3.9 GB runs, 4.1 GB "not a valid
  application"). pack.ps1 leaves the HD textures out, with a warning, when the exe would cross that line.
- Engine ZhoPak.cpp: at start every HDTextures\... entry also answers to its normal name (.zl unpacked on
  open), unless ZHO_HDTEX=0 (pre-launcher switch "HD textures", Launcher.ini HDTextures=1, done by the
  pre-launcher thread). A loose .dds wins over the .big and over the .tga, so nothing else changes in the engine;
  MappedImage UVs come from the INI sizes, so 2x UI pages work too. Bundled-map art keeps its own textures.
- generalszh.exe is now large-address-aware (4 GB on 64-bit Windows, as the community 4GB patch): D3D8 keeps a
  system-memory copy of each managed texture, and 2x textures take four times as much.
- Not yet: terrain. Terrain tiles are 64 px fixed in the engine (TILE_PIXEL_EXTENT, TileData, the 2048 atlas);
  HD terrain needs that made variable (follow-up).

- Pre-launcher: a "Menu size" slider under DISPLAY for Options.ini UIScale (percent, 50-100 in steps of 5,
  default 80; the engine side is the 60 fps thread's). Written only when changed, and only when the game exe
  holds the whole string "UIScale" (else greyed, "coming soon"). Own owner-drawn control in the game's colours
  (mouse and arrow keys) instead of the Windows trackbar, so no comctl32.
## 2026-12-07 (UI scaling)
- Anchored UI scaling on displays wider than 4:3 (Options.ini `AnchoredUIScaling`, default yes): WND layouts
  scale uniformly with the display height. Top level windows anchor left/center/right by their position,
  full width panels still stretch and their content is centered as one 4:3 layout. ControlBar.wnd and the
  control bar scheme images are centered as a whole.

## 2026-12-07 (high fps)
- Research report on modern resolutions and 60 FPS: logic stays at 30 Hz (lockstep, determinism, all
  frame-based timers), the render rate is raised and interpolated. A 60 Hz logic mode like Generals Online's
  is possible later but costs months of retuning.
- Render fps decoupled from game speed (`FramePacer` decoupled mode): the INI/skirmish/script fps limit now
  only sets the game speed; the render rate has its own limit, by default the display refresh rate.
  Options.ini keys: `DecoupledRenderFps` (yes), `MaxRenderFps` (0 = refresh rate, a number, or `uncapped`),
  `RenderInterpolation` (yes). Headless runs keep the old coupling.
- Drawables of logic objects and their turrets are drawn between the previous and current logic frame
  (`Drawable::applyRenderInterpolation`, `W3DModelDraw::interpolateTurret`). Jumps over 100 units snap.
  Render-only, so it cannot desync; costs up to one logic frame (33 ms) of visual latency.
- Hor+ field of view: 4:3 vertical view kept on wide displays, extra view at the sides up to
  `MaxViewAspectRatio` in Options.ini (default 16:9, so ultrawide gives no multiplayer advantage).

## 2026-12-07
- Settings window: HD textures checkbox (Launcher.ini `HDTextures`, default on; `ZHO_HDTEX=1/0`), Effects list
  (Options.ini `FXQuality` Classic/High/Ultra, default High, written only when changed); both greyed out until the
  game exe has the string. Textures default to anisotropic 16x (written on Play when Options.ini has no TextureFilter).
- Settings window, second version (Peter: all display settings there, and an Update button like GTA2 Manager):
  two columns; display mode Borderless (default, needs `ZHO_BORDERLESS` in the engine: `-win -xres -yres` of the
  chosen screen + `ZHO_BORDERLESS_RECT`) / Fullscreen / Window, screen, resolution (the screen's modes; written to
  Options.ini `Resolution`), frame rate (`FPSLimit`, or `MaxRenderFps` once the game has it), anti-aliasing,
  texture filter. The update check runs while the window is open; a newer version lights up the Update button,
  which downloads it with progress. Play without pressing it still updates (always up to date).
- Settings window before the game (branch `feature/prelauncher`, `mod/launcher/prelaunch.c`, included by
  launcher.c), in the spirit of GTA2 Manager: window/fullscreen, skip intro movies (`-nologo`, skips the EA logo
  where a game PC hung), no shell map, 60 fps / UI scaling / Steam (greyed out until the game exe contains the
  option: the launcher looks for its INI key in the exe), map download, log level (off/normal/detailed) and a
  folder the logs are copied to every 2 s while the game runs (`<folder>\<computer name>\`, e.g. a share on W:).
  Settings in `<profile>\Launcher.ini`; game options in `Options.ini`/`Steam.ini` only when changed there.
  Hidden with "show at start" off (Shift shows it), `-nolauncher`, `-steamJoin`; never in test runs.
  English, or Dutch on a Dutch Windows. Version shown in the header and title bar.
- Release log in the engine: `Lib/ZhoLog.h` (`ZHO_LOG(level, (...))`), `ZHO_LOG_LEVEL` 0/1/2 (default 1), writes
  `<profile>\Logs\game.log` (+ `game-prev.log`): command line, screen, each startup subsystem with its time, render
  device, intro steps, movies, window focus/minimize messages, a main-loop heartbeat (30 s; 5 s detailed), crashes.
  The launcher logs the game window's state (minimized, foreground, not responding) in launcher.log.
- Bundled custom maps: the exe ships 106 maps from the GenPatcher Community Map Pack (Skirmish & MP + AOD & comp-stomp, plus the 3 cXn no-money maps). Map files are never in the repo; `mod/maps/fetch-maps.ps1` downloads them (sha256-checked) at build time. The engine copies them into `<user data>\Maps\` before the map cache is built, never overwrites, and runs again only when the mapset version changes. Missions pack left out (not listed in LAN/online), the other mod maps left out (they belong to other mods).
- Release pipeline (thread "release-pipeline"): `generals.exe` = launcher (`mod/launcher/launcher.c`, built with
  llvm-mingw or MSVC by `mod/tools.ps1`) + the whole game appended as a zho pak (`mod/pak/zhopak.h`,
  `mod/pak/zhopack.c`). Only programs are written to a run folder; the engine reads all data straight from the
  exe (`ZhoPak.cpp` in Win32LocalFileSystem; Bink movies are written out on demand). Packing 2.7 GB takes ~1 min.
- User (2026-12-07): the exe writes NOTHING outside `Documents\My Games\Command and Conquer Generals Zero Hour\`
  (options, custom maps, replays, run folder, updates) and keeps debug logs there (`launcher.log`, `zho-files.log`).
- Pack contents from the Steam install: all root `*.big`, `Data\`, `ZH_Generals\*.big` + `ZH_Generals\Data\`
  (the engine finds the base Generals archives by its recursive *.big search, as with Steam's layout),
  `MSS\`, `mss32.dll`, `binkw32.dll`, `Install_Final.bmp`, `langdata.dat`. Not packed: GenTool's `d3d8.dll`,
  GenLauncher, `modded.exe`, Steam's `Generals.exe`/`Game.dat`, `steam_api.dll` (Steam thread adds it when needed).
- Self-update: launcher checks the repo's releases (pre-releases too) for `zh-online-<version>.pak` (our files +
  `zho-launcher.exe`), verifies GitHub's SHA-256 digest, keeps it in the profile's `update\`, runs it at once
  (`ZHO_PAK_OVERLAY`) and rewrites `generals.exe` in the background while the game runs (tested: 20 s for 2.7 GB on
  local disk). `mod/release-full.ps1 -Publish` publishes it; only the coordinator releases.
- Bundled maps, mapset 2026.12.2: +10 competitive maps. Nine come from the World Series map packs on GameReplays.org (Arabia v2, Koujou Okawa v3, Oxygen 1, Tremble v2, Battle Plan ZH v3, Shivas Paradise v4, Thermopylae v5, Tiny Tactics ZH v2, Canyon Frost ZH v1); they keep their tournament folder names so they match other players' copies. Casino - Islands Of Fortune v6 comes from GenPatcher's mscr pack. Casino Island v1_06 (DR_Detox) was skipped: there is no download without a login. Each download is unpacked into an empty folder, and only .map/.tga/.ini/.str/.txt files are taken from it. The extra textures and models of the mskr pack (.webp/.avif + .W3D) are converted to .tga with Windows' own WIC codecs; nothing extra is installed. They go into the pak as Art\..., not into the profile.
- Retail-compatible simulation off (user decision): `RETAIL_COMPATIBLE_CRC`, `RETAIL_COMPATIBLE_PATHFINDING`,
  `RETAIL_COMPATIBLE_PATHFINDING_ALLOCATION` and `RETAIL_COMPATIBLE_AIGROUP` set to 0 (branch `perf/retail-sim-off`).
  This turns on the upstream fixes, deterministic GameMath and the pure fixed pathfinder. Kept at 1:
  `RETAIL_COMPATIBLE_DATA` (we load vanilla data files), `RETAIL_COMPATIBLE_XFER_SAVE` (save games),
  `RETAIL_COMPATIBLE_CIRCLE_FILL_ALGORITHM`; `RETAIL_COMPATIBLE_NETWORKING` is the netcode thread's.
- Map ticks, step 1 (branch `perf/pathfinder-partition`): ported open upstream performance PRs that keep the
  simulation identical (#3713 examineNeighboringCells, #3513 getClosestObjects) or only touch the fixed
  pathfinder (#3714 tie-break, #3715 octile heuristic). Headless replay now prints ms/tick stats
  (`TickStats`, `TickMinutes`); `mod/bench.ps1` collects them in `GeneralsBuild\bench\results.csv` with a CRC
  fingerprint (`crc_trace`) to prove two builds simulate a replay identically. `mod/build.ps1 -BuildName`
  gives parallel worktrees their own build folder.
- Map downloads by the game (Peter's choice): update paks never carry map files. They carry `BundledMaps\maps.sources` (URLs + sha256 + map lists). When its mapset is newer than the installed one, a background thread downloads the missing maps from their original sources (WinINet, system proxy, 2 attempts per URL, sha256 checked; zip via zlib, 7z via LZMA SDK 26.06 (public domain), rar via Windows' own tar.exe). It installs them without overwriting anything and writes the version only when complete; otherwise it retries next start, with no error in the game. `ZHO_NO_MAP_DOWNLOAD=1` switches it off. Art is not downloaded (the engine reads art only from the game folder or pak). InstallBundledMaps now only installs newer mapsets.
- Steam (user go-ahead): Online in the main menu plays over Steam in the LAN screens. One shared Steam
  lobby (the room) acts as the network; the LAN game list is the lobby browser; friends join through
  Steam rich presence. Players are addressed by their Steam account id (`docs/steam.md`). Steam app id
  480 by default, set in `Steam.ini`.
- Netcode: one transport interface for LAN, Steam and other backends (`NetSocket`, see `docs/netcode.md`).
  `Transport` keeps its queues, CRC, statistics and debug simulation; only the datagram I/O moved behind
  `NetSocket`. Addressing stays IPv4 + port; non-IP backends (Steam) map peers onto virtual IPv4 addresses.
- Netcode latency: `RETAIL_COMPATIBLE_NETWORKING` off (multiplayer is mod-only, so larger packets are fine);
  adaptive retransmission (smoothed RTT + 4x variance, 60 ms..2 s, per-command back-off) instead of a fixed 2 s;
  commands are sent at least twice per logic frame instead of being grouped for run-ahead/2 frames.
- Netcode join check: the LAN/Direct Connect exe + INI CRC check (disabled for Zero Hour upstream) is on, so a
  player with another mod version, simulation build or INI data is refused in the lobby instead of desyncing.
- Netcode: on a CRC mismatch with a strict majority (3+ players), only the players whose state differs leave
  (through the normal mismatch window and exit); the majority keeps playing and ignores their CRCs.
- Netcode desync diagnostics: on a CRC mismatch the game names the player whose game state differs from the
  majority and writes `Desync\Desync-<time>.txt` in the user data folder (version, exe/INI CRC, map, frame,
  CRC per player, replay name).
- End result (user): Generals Zero Hour packed together into one .exe, delivered to
  `W:\Command and Conquer Generals ZH`. That exe holds EA data, so it is local only, never in the repo.
- GitHub repo: public, `patatties/generals-zero-hour-online` (user). The mod source goes there; the packed exe only to W:.
- Auto-update (user): existing exe's and modded installs update themselves at launch. `CLAUDE.md`/`AGENTS.md` added with the user's rules.

## 2026-12-04
- Project folder created. Goal for now: the vanilla game.
- Generals Online removed completely: uninstaller run (GO exes, EasyAntiCheat files, plugins, EOS SDK,
  Sentry, Discord RPC removed from the game folder), `GeneralsOnlineData` and `GeneralsOnlineCrashData`
  deleted from Documents. The shared `EasyAntiCheat_EOS` Windows service is left in place (other games
  such as Helldivers 2 may use EAC).
- GenPatcher leftovers removed (`CustomContentMaps.big`, `game.dat-GAMING-PC.log`,
  `Documents\Command and Conquer Generals Data`), plus the profile: 578 downloaded maps, map previews,
  replay, crash dumps and the ini files (they held Generals Online/community settings). Only
  `Save\steam_autocloud.vdf` kept.
- Steam verify: 1 file restored, `Data\INI\INIZH.big` (had been replaced). Install is vanilla again.
- Goal set (see `goal.md`): stability + map-tick optimization, own single exe, vanilla files untouched.
  Base: EA's GPL-3.0 source via TheSuperHackers/GeneralsGameCode.
- Multiplayer/replays: **mod-only** (user decision). Simulation optimizations may change game logic;
  network games only against players with the same mod exe. A vanilla/retail-compatible build is not a goal.
- Target maps for tick optimization: large 8-player maps (with many AI armies).
- Toolchain: VS 2022 Build Tools (C++ x86, Windows 11 SDK, CMake) installed via winget (user approved).
- Engine: TheSuperHackers/GeneralsGameCode cloned into `engine/` (own git repo, ignored by this repo for
  now), with the `GeneralsReplays` submodule. Their `AI_POLICY.md` forbids autonomous AI agents from
  opening pull requests/comments: **we never submit anything upstream**; we only pull their changes.
- Measuring tool: the engine's headless replay mode (`-headless -replay x.rep -jobs N`).
- **No fork** (user decision): own project. The engine source is imported into `engine/` as one squashed
  `git subtree` commit (upstream commit 7cd970487); this repo is GPL-3.0 (`LICENSE.md`) because it
  contains that code. Test replays (`GeneralsReplays`) live outside the repo in `%USERPROFILE%\GeneralsBuild`.
- Goal extended with quality of life (user): good multiplayer interface, Steam direct join + server
  browser, modern resolutions, high fps, stable multiplayer without crashes or desyncs.
- First build (`mod/build.ps1`, VS 2022 x86 + ATL/MFC component) works. Exe outside the Steam folder with
  `-setCwd <steam dir>` loads the vanilla data; Steam folder verified unchanged.
- First measurement: retail replay 2v6 Hard AI (8 players, 11:35, 20,850 frames), headless with
  `-ignoreReplaySyncErrors`: 103 s, ~4.9 ms/tick. The retail replay desyncs from frame 110 with our MSVC
  build (expected: not retail compatible), so the real baseline will use our own replays.
- Feasibility study written (`docs/haalbaarheid.md`): all goals feasible; realistic tick target ~2x
  average and most >33 ms spikes gone (pathfinding = 70% of time in 8-AI games per upstream); key lever is
  turning off `RETAIL_COMPATIBLE_*` (fixes, GameMath, new pathfinder). Verified: exe not large-address-aware;
  EA's `steam_api.dll` in the game folder exports the lobby/P2P/invite functions; Generals Online's client
  is public GPL-3 and has a Steam-networking transport to learn from.
- Explosion effects (2026-12-08, `mod/fx`): extra layers on EA's explosion FXLists via a new INI block
  `FXListExtend` (no copies of EA INI), own generated textures, setting `Options.ini FXQuality`
  Classic/High/Ultra. Lockstep-safe because FXLists are client-only (they already differ per player via
  the shroud) and the quality is a run-time filter: every player loads the same INI, so the INI CRC matches.
  Our layers drop first near the particle cap or at low dynamic LOD. Hard edges where big smoke billboards
  meet the ground are EA's too (no soft particles in the D3D8 renderer); a possible later renderer job.
- Realism infantry: EA's soldiers refined (2026-12-10, owner's choice "EA verfijnd", proposal A of the review
  page, after first picking B): Real-units infantry are EA's own models, subdivided (hands, feet and props keep
  EA's shape), with EA's texture at 512 from mod/hdtex's 4x upscale (team colour exactly on EA's team texels) and
  real weapons where the unit has one. Every other EA sub-object (flags, packs, Toxin tanks, the mob's props) stays
  EA's. Built by `tools/realism/models/infantry_hd.py` on this machine only (LocalOnly: the upscales are local);
  EA's textures are read from the install, never packed or committed. Proposal B (EA's design modelled anew) is kept
  on branch realism/infantry-hd-b. Skeletons, animations, pick boxes and the simulation are EA's.
- Realism infantry: every soldier, whole joints (2026-12-11, owner's yes to the Technical's gunner and the
  partisans): the Technical's gunner (and the crew man it throws out), the Combat Cycle's terrorist rider
  (UITer_Local_SKN, packed in Data\English\Art\W3D too, where the game looks first) and the three partisans are
  refined as the other infantry; two partisans carry the Rebel's AK-47. Every infantry model now keeps EA's faces
  across a joint that bends more than 25 degrees in EA's animations (rigid one-bone skinning: subdivided, those
  faces broke into steps and flaps when crouching, firing or dying); the rest is subdivided up to them.
