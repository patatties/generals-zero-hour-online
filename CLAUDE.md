# Programmeerregels van Peter

- De coordinator ontwikkelt niets zelf en zoekt zelf niets uit, behalve heel korte snelle dingen. Al het grotere werk wordt uitgevoerd door sub-agents/threads. De coordinator blijft beschikbaar voor communicatie terwijl het werk loopt.
- Gebruik modellen die geschikt zijn voor de taak, als de usage limits het toestaan. Is een taak te pittig, geef hem aan een subagent met een sterker model.
- In mod builds moet in het main menu ergens klein het versienummer van de mod zichtbaar zijn (voor troubleshooting en testing).
- Mods en exe's die in publieke repo's worden bijgehouden moeten auto-updaten bij starten.
- Bestaande .exe's of modded installaties moeten auto-updaten bij launch.
- Games die naar 1 .exe worden gerepackt zijn stateless, en slaan game-instellingen en stateful informatie op in de gebruikersprofielmap: Documenten\My Games\
- Moderniseer de games met courante LAN- en Steam-communicatie. De interface past bij hoe het spel altijd al was, maar maakt internetspel via Steam makkelijk. Voor games die niet (makkelijk) op Steam te krijgen zijn of niet steam-native zijn: gebruik Spacewar (AppID 480). Voeg ook een lobby-browser toe, zodat mensen makkelijk lopende games kunnen vinden.
- Zelfstandige testruns (zonder gebruiker) draaien in de achtergrond, zonder geluid en zonder muis en toetsenbord te grabben, zodat de gebruiker ongestoord door kan werken op de ontwikkelserver.

# Project

Mod for vanilla C&C Generals: Zero Hour (Steam). End result: Zero Hour packed into one .exe, delivered to
`W:\Command and Conquer Generals ZH` (local only: it contains EA data, so never in the repo). Read `README.md`, `goal.md`, `to-do.md` and
`changelog-decisions.md` first. EA's game files (`.big`, exe's, assets) never go into this repository;
`engine/` is EA's GPL-3.0 source via TheSuperHackers/GeneralsGameCode, and nothing is ever submitted upstream.

# Taken: GitHub-issues in patatties/gamesdev-tracker

Alle taken voor Peters games staan als issues in de privé-repo `patatties/gamesdev-tracker`, met een label per game
(`cod2`, `cod4`, `generals`, `deathrally`, `tab`, `gta2`, `fifa98`). Deze repo is `generals`. Werkwijze (Peter,
2026-12-11):

- Kijk bij de start van elke sessie naar de open issues met label `generals`:
  `gh issue list --repo patatties/gamesdev-tracker --label generals --state open`.
- Pak ze op volgens de programmeerregels hierboven: een branch en PR in deze repo.
- Breng een release uit via de release-manager (thread "Beheer merges en releases"); threads mergen of releasen niet zelf.
- Sluit het issue pas na de release, met een korte uitleg van wat er nu kan (zoals nieuwe opdrachtregel-opties).

# Werkmap

Alle werk gebeurt voortaan vanuit `C:\Users\peter\OneDrive\Gamesdev\claude-generals` (sinds 2026-12-11, op verzoek van
Peter: houd de rest van zijn OneDrive schoon). Daarin: `repo\` (deze git-repo, branch `main`), `shots\` (screenshots en
vergelijkingen), `realism-share\` (plaatjes van de realism-mod), `ref\` (referentiemateriaal), `misc\`. Maak niets meer
aan elders in OneDrive. Grote build-output en git-worktrees blijven buiten OneDrive: `%USERPROFILE%\GeneralsBuild` en
`%USERPROFILE%\GeneralsWork` (OneDrive-sync van gigabytes aan build-output en worktrees maakt git traag).
# Gaming pc as build machine

Realism bakes (`tools\realism\build.ps1`, also via `mod\release-full.ps1`) are shared with Peter's gaming pc by
themselves when it is on: both machines bake units at once and finish together; off, the laptop bakes all. Push the
commit first (the gaming pc builds it from GitHub), or it all bakes here. Other long jobs: `tools\buildfarm\submit.ps1`.
Never start work on the gaming pc any other way (no visible windows, sound, input or GPU use there). Details:
`tools\buildfarm\README.md`.

# Release notes

Every release's notes are in English and written for players: TwoFly shows them under "What's new" as plain text
(no pictures, no links). Start with what changed for the player, one short line per change, grouped as New, Changed
and Fixed (leave out an empty group). Build details (commit, build date, tests run, tiles, atlases) come after that
or go in the README. Don't guess: write only what the commits show. `mod\release-full.ps1 -Publish` needs
`-NotesFile <file>` with that player text and adds the build line under it. To fix the notes of an existing release,
change only its text (`gh release edit vX.Y.Z --notes-file ...`): leave tags, assets and the pre-release/latest
state alone, because the updaters depend on them.

# W:\ is for delivery only

`W:\` (the NAS) holds only what players and the build farm use: the current `generals.exe` and its `zh-content-*.pak`
files in `W:\Command and Conquer Generals ZH`, and the farm queue `W:\ZHO-buildfarm`. Never leave work files, test
output or half-finished copies there, and never test from it. Once a release is delivered, remove the old builds
(`*.zho-old`, `*.copying`, old exes) and finished farm jobs that are no longer needed.

## Elke wijziging: doel, toets en bewijs

Geldt voor elke wijziging aan deze game, groot of klein (volledige uitleg: `C:\DEV\GamesDev\AGENTS.md` 8b). Leg vóór je begint vast in de opdracht aan de sub-agent en in `work\notes\<onderwerp>.md` of de commit/PR-beschrijving, en voer het na de wijziging uit:

1. **Doel** — welk waarneembaar resultaat moet er voor de gebruiker of speler aantoonbaar beter worden (gedrag en beleving, niet "iets verbeteren"), en aan welk doel van deze sessie en van het spel draagt het bij? Benoem ook de maatstaf die verbetert, welk bestaand gedrag niet mag veranderen en wat buiten scope blijft. Voeg niets toe dat de gebruiker niet vroeg en dat niet aantoonbaar bijdraagt: een extra optie, knop of scherm maakt het spel meestal slechter.
2. **Toets** — de concrete check(s) met verwachte uitkomst (meting, logregel, screenshot, testcommando, exe-/repack-test, self-update-proef of echte klikreeks op de build), plus de regressietoets voor de kern die geraakt kan worden (opstarten, hoofdmenu, host/join, saves, updaten, bestaande tests). "Werkt" of "ziet er goed uit" zonder waarneming is geen toets.
3. **Bewijs** — voer de toets uit op het echte product (niet alleen een unittest of mock), leg de uitkomst vast (voor/na, commando's, logs, screenshots) en beoordeel eerlijk of het spel of de UI er niet slechter van wordt. Mislukt de toets of wordt het drukker, trager of onnodig ingewikkelder: niet shipen — terugdraaien of opnieuw ontwerpen, en eerlijk melden.

**Klaar = doel vastgelegd + toets uitgevoerd + bewijs geleverd.** Zonder die drie is een wijziging niet af, ook niet als hij compileert en de tests groen zijn.
