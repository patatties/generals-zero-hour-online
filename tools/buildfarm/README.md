# Build farm: the gaming pc bakes along with the laptop

Peter's gaming pc (`GAMING-PC`: i5-13600K, RTX 4080, 64 GB) shares heavy jobs (realism bakes, other repo scripts)
with the laptop **when it is on**. It is off at night and in use for games by day, so:

* the work always falls back to the laptop on its own; nothing ever waits for the gaming pc
* on the gaming pc everything runs hidden (no window, no sound, no input, no focus), at **Idle** priority on
  every core: a game or anything else Peter runs always goes first, the build gets what is left. Blender bakes with
  Cycles on the CPU, so the GPU stays free. (Blender uses every core on the laptop too, at below-normal priority.)

## How it works

A queue on the NAS: `W:\ZHO-buildfarm` (`\\172.16.1.198\public\ZHO-buildfarm`). Requesters find it as `$env:ZHO_FARM`,
else `W:\ZHO-buildfarm` (the mapped drive, with its saved credentials), else by address; the folder needs read/write
for the account each machine uses on the NAS.

| folder | |
|---|---|
| `hosts\<PC>.json` | a host's heartbeat, every 15 s from a thread of its own (seq, state idle/busy, job) |
| `batches\<batch>.alive` | a shared bake's requester, every 15 s from a thread of its own (seq) |
| `queue\<id>.json` | jobs waiting |
| `running\<id>.json` | the job a host took (moved there); delete it to take the job back, the host then stops it |
| `results\<id>\` | `result.json` (status, commit, minutes), `job.log`, and the output |

* `runner.ps1`: the host side. `install.ps1` copies it to `%USERPROFILE%\GeneralsBuild\farm` and registers the
  Task Scheduler task "ZHO build-farm runner" (at logon and every 15 min if it stopped, `conhost --headless`, task
  priority 10). One job at a time. It checks out exactly the requested commit from GitHub in
  `%USERPROFILE%\GeneralsBuild\farm\src`, so **the commit must be pushed**. Log: `...\farm\runner.log`.
  It keeps itself up to date: when idle it compares itself with `tools/buildfarm/runner.ps1` on GitHub's `main`
  every 10 minutes; a different one that parses replaces it (the old one kept as `runner.ps1.prev`) and is started
  hidden in its place. A merged runner change reaches the gaming pc within about 10 minutes.
* `submit.ps1`: the requester side (the laptop, or any thread).

## Realism bakes: shared automatically

`tools\realism\build.ps1` (and so `mod\release-full.ps1`) shares its bakes with the gaming pc by itself, nothing
to pass: when two or more units need baking (after the bake cache), the gaming pc is on and the commit is pushed with
no local changes in `tools\realism`, every unit to bake becomes a `bake` job in the queue. The gaming pc takes them
from the front of the list, the laptop from the back (`-Jobs` at a time, as always), each claiming a unit by taking
its file out of the queue: the faster machine just bakes more units, and both finish at about the same time. The
gaming pc's units come back as `units\<unit>` (outputs and bake manifest), are checked (bones, shadows) and
recorded in the laptop's bake cache like a local bake; cameos and packs are made on the laptop as before. If the
gaming pc goes away mid-bake, its unit is taken back and baked on the laptop. Not shared, and why, is printed
(`farm: ...`). `-Local` never shares. Code: `farmlib.ps1`.

## Other jobs (other threads)

```powershell
# a realism bake of some units, of the pushed commit this checkout is at
powershell -ExecutionPolicy Bypass -File tools\buildfarm\submit.ps1 -Units abrams,f16 -Render
# any repo script, bringing files back
powershell -ExecutionPolicy Bypass -File tools\buildfarm\submit.ps1 -Script mod\some.ps1 -ScriptArgs x,y -Collect build\out.txt
```

* `-Ref <branch|sha>` builds another pushed commit (default: this checkout's HEAD).
* The results land in `-Dest` (default `%USERPROFILE%\GeneralsBuild\farm-results\<id>`), never in the default
  `%USERPROFILE%\GeneralsBuild\realism`, so a bake running on the laptop is not touched. For a realism job they are
  the build.ps1 output dir without `orig\` (EA's models) and the preview scenes: `zh-content-realism.pak`,
  `RealismMod.big`, `out\Art\...`, `realunits\`, `renders\`, the logs and reports.
* **Fallback**: `submit.ps1` runs the job on this machine, at exactly `-Ref` (a temporary git worktree when this
  checkout is elsewhere; a branch name means the GitHub branch), when
  the share is not reachable, no host heartbeat is younger than 4 minutes, no host takes the job within 5 minutes, or
  the host's heartbeat goes stale mid-job (it then takes the job back). `-NoFallback` exits with 3 instead, for a
  thread that wants to decide itself. A job that *fails* on the host exits with 1 and does not fall back (the
  same commit would fail here too).
* Use this for a whole realism build only when this machine lacks the tools; normally run `build.ps1` (above).
* The realism output dir on the host (`%USERPROFILE%\GeneralsBuild\realism-farm`) stays between jobs, so a per-unit
  bake cache in build.ps1's `-Out` is reused there.
* Long jobs: run `submit.ps1` itself in the background (it waits for the result).

## Setting up a host

Tools as on the laptop, under `%USERPROFILE%\GeneralsBuild\tools`: `blender-4.2.9-windows-x64` (the zip from
download.blender.org), `python` (the Python 3.12 embeddable zip from python.org), `OpenSAGE.BlenderPlugin`
(`git clone --recurse-submodules https://github.com/OpenSAGE/OpenSAGE.BlenderPlugin.git`: the GitHub zip lacks the
`blender_addon_updater` submodule and the cameos then fail on `import io_mesh_w3d`). Zero Hour installed through Steam. Then `install.ps1` (once; again only when `install.ps1`
itself changes, the runner updates itself; `-Uninstall` removes the task).

## Liveness, and why

Each side decides that the other is gone only by **its own clock**: a heartbeat or batch mark that has not
*changed* (its `seq`) for 8 minutes (the host, seen by a requester) or 10 minutes (a batch, seen by the host). The
two machines' clocks are never compared (the gaming pc runs without the Windows time service). Both marks are
written by a thread of their own at raised thread priority, so a long check, copy or git call in the main loop,
or a game on the gaming pc taking every core, cannot make them lapse. The runner itself runs at BelowNormal (it
only polls); everything it starts is put at Idle at once and kept there. The 0.9.0 bake most likely lost the gaming pc this way: with the runner at Idle
and heartbeats written from its main loop, a busy gaming pc let them go stale, the laptop took the units back, and
the host dropped a live batch whose mark (checked against a 3-minute limit) had lapsed while the laptop was busy.
