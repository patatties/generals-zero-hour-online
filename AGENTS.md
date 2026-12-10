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

# Gaming pc as build machine

Heavy jobs (realism bakes with Blender, other long repo scripts) go through `tools\buildfarm\submit.ps1`: it runs them
on Peter's gaming pc when that is on (hidden, idle priority, efficiency cores only) and on this machine when it is
not, or when it goes away mid-job. Push the commit first: the gaming pc builds it from GitHub. Never start work on the
gaming pc any other way (no visible windows, sound, input or GPU use there). Details: `tools\buildfarm\README.md`.
