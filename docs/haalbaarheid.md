# Haalbaarheidsonderzoek: Zero Hour-mod

*4 december 2026. Gebaseerd op de broncode in `engine/` (upstream-commit 7cd970487), de geïnstalleerde
Steam-versie, en issues/PR's van TheSuperHackers en de broncode van Generals Online. De belangrijkste
beweringen zijn door mij nagecontroleerd in code of in de gebouwde exe; waar iets een inschatting is staat
dat erbij.*

## Samenvatting

| Idee | Haalbaar? | Grootste obstakel | Ruwe omvang |
|------|-----------|-------------------|-------------|
| 1. Eén eigen exe, vanilla onaangeroerd | **Ja, goed** | Mod-bestanden moeten óók losse bestanden in de Steam-map kunnen overrulen | ~1,5–2 weken |
| 2. Veel stabieler (crashes) | **Ja, grotendeels** | "Nooit crashen" bestaat niet (drivers, 32-bit); wel: zeldzaam + elke crash diagnoseerbaar | ~1–2 weken basis, daarna doorlopend |
| 3. Geen desyncs in multiplayer | **Ja, realistisch** | Vergt een vaste testmethode (replays, CRC-logs), geen eenmalige fix | ~1–2 weken basis |
| 4. Map-ticks sterk optimaliseren | **Deels**: ~2× sneller gemiddeld en de grote haperingen weg is realistisch; 10× niet | Pathfinding (70% van de tijd in 8-AI-potjes) | ~3–6 weken |
| 5. Moderne resolutie + hoge fps | **Ja**, veel is upstream al gedaan | Vloeiende unit-beweging tussen logica-ticks moet zelf gebouwd | ~6–12 weken voor alles |
| 6. Steam: direct join + serverbrowser | **Ja, goed** | Uitnodiging accepteren als het spel nog niet draait (Steam start dan vanilla) | ~3–5 weken |
| 7. Goede multiplayer-interface | **Ja** | Schermen zijn tekstbestanden (.wnd) + C++; veel handwerk | doorlopend, bovenop 6 |

**Belangrijkste inzicht:** bijna alles hangt aan één schakelaar. De engine staat nu in
"retail-compatibele" modus (`RETAIL_COMPATIBLE_CRC=1`). Daardoor staan **~500 bugfixes uit**, staat de
**deterministische rekenbibliotheek uit** (bron van desyncs) en draait de **oude pathfinder**. Omdat
jouw multiplayer alleen mod-tegen-mod is, kunnen we die modus uitzetten. Dat is stap één, maar het vraagt
een beslissing van jou (zie [Beslissingen](#beslissingen-voor-jou)).

---

## 1. Eén eigen exe, vanilla bestanden onaangeroerd

**Gewenst:** één exe die overal mag staan, zelf de Steam-installatie vindt, niets in de Steam-map wijzigt,
alle mod-bestanden in zich draagt en verder vanilla data gebruikt, met een eigen profielmap.

**Hoe het nu is, en waarom**
- De engine gaat ervan uit dat de *werkmap* de spelmap is; bijna alle paden zijn relatief. Met `-setCwd`
  werkt onze exe al vanaf een andere plek (getest: Steam-map bleef identiek).
- Alle `.big`-archieven in de werkmap worden **recursief** geladen, gesorteerd op naam; zo vindt Zero Hour
  ook de basis-Generals-data in `ZH_Generals\`. Gevolg: elk vreemd `.big`-bestand in de Steam-map (zoals
  GenPatcher's `CustomContentMaps.big`) wordt ongemerkt meegeladen.
- **Losse bestanden winnen altijd van archieven.** De Steam-map bevat losse bestanden (o.a.
  `Data\Scripts\SkirmishScripts.scb` = de skirmish-AI, cursors, video's). Een mod-archief kan die nu dus
  níet overschrijven. Dit is de grootste valkuil.
- De bestaande `-mod`-optie wordt pas geladen ná `GameData.ini` en verliest ook van losse bestanden.
- Profielmap = `Documenten\Command and Conquer Generals Zero Hour Data` (uit het register) = dezelfde als
  vanilla.
- Miles (audio) en Bink (video) worden pas tijdens het draaien geladen (`LoadLibrary`), niet ingebouwd.
  Ze zijn eigendom van RAD/Epic: **die mogen we niet meeleveren**, maar we kunnen ze gewoon uit de
  Steam-map laden. De Steam-versie zelf heeft geen DRM nodig voor onze exe: het echte spel is `game.dat`,
  `generals.exe` is alleen een starter.
- Onze exe heeft nog de Visual C++-runtime-DLL's nodig (dynamisch gelinkt).
- Bij normaal spelen schrijft de engine niets in de werkmap (alleen achter debug-vlaggen); wel schrijft
  oude GameSpy-code een paar registerwaarden in HKCU.

**Route**
1. **Installatie zoeken:** eigen optie/ini → EA-registersleutel van Zero Hour → Steam-register +
   `libraryfolders.vdf` + `appmanifest_2732960.acf` → mapkiezer. Controleren op `INIZH.big`.
2. **Vaste lijst vanilla-archieven** in plaats van de open scan: dezelfde data, en vreemde bestanden
   worden genegeerd/gemeld. Goed tegen desyncs.
3. **Mod-archief achter de exe plakken** (standaard BIG-formaat), gemount vóór `GameData.ini`, en met een
   "override"-laag die ook vóór losse bestanden gaat. Liever achter de exe dan als resource: resources
   kosten 32-bit adresruimte.
4. **Eigen profielmap**, bijv. `Documenten\<Modnaam> Data` (of `%LOCALAPPDATA%`, want OneDrive-gesynchroniseerde
   Documenten geeft bekende problemen, upstream issue #458). GameSpy-registerschrijfacties weg; eigen
   instance-ID zodat mod en vanilla naast elkaar kunnen draaien.
5. **Statische C-runtime** (`/MT`) → geen redistributable nodig. Miles/Bink met absoluut pad uit de
   Steam-map laden.
6. **Schrijfbewaking:** elke poging om in de Steam-map te schrijven weigeren en loggen.

**Oordeel:** goed haalbaar, ~7–10 werkdagen. Mooie bijkomstigheid: de multiplayer-check gebruikt een CRC
over het hele exe-bestand, dus ingebouwde mod-data zorgt automatisch dat alleen identieke exe's samen
spelen.

---

## 2. Stabiliteit: geen crashes

**Gewenst:** het spel crasht en bevriest (vrijwel) niet, ook niet in lange 8-spelerpotjes.

**Hoe het nu is, en waarom**
- **De exe is niet "large address aware"** (nagecontroleerd in de exe-header). Een 32-bit proces krijgt
  zo maar 2 GB in plaats van 4 GB. Geheugenuitputting is een klassieke late-game-crash; upstream vond
  bijvoorbeeld een NVIDIA-driverlek dat na 20 minuten alle drie de spelers liet crashen (gefixt, #3439).
- **Veel crashfixes staan uit** door de retail-modus, bijv. use-after-free in transport/containers
  (`OpenContain.cpp`), een crash bij raketlanceerders, AIGroup-fouten (use-after-free/double-free),
  niet-geïnitialiseerde variabelen in de pathfinder en een "oneindig disconnect-scherm".
- Geheugen-op wordt nu een algemene foutmelding zonder oorzaak.
- **Crashdumps bestaan al** en staan aan (`CrashDumps\` + `ReleaseCrashInfo.txt`), maar er is geen
  hang-detectie (bevriezen), geen build-ID in de dump en geen bewaarde symbolen.
- Openstaande bekende problemen upstream: een audio-deadlock (#3110), twee render-crashes (#2827, #2007),
  crashes door kapotte map-/MapCache-bestanden (#1180, #2366).

**Route**
1. `/LARGEADDRESSAWARE` aanzetten (één regel), testen met geforceerde hoge adressen.
2. Retail-modus uit → alle crashfixes actief (zie beslissing 1).
3. Crash-pijplijn: kleine dumps standaard, build-ID + laatste logregels + geheugenstatus erbij,
   PDB-archief per build, handlers voor CRT-fouten, en een **watchdog-thread** die bij bevriezen een dump
   maakt.
4. Regelmatig upstream binnenhalen: zij sluiten elke maand meerdere crash-issues.

**Oordeel:** "nooit" kan niemand garanderen (drivers, overlays, 32-bit). Realistisch: crashes worden
zeldzaam en **elke crash of hang levert een bruikbaar rapport op**, zodat we hem kunnen fixen.

---

## 3. Stabiele multiplayer: geen desyncs

**Gewenst:** potjes lopen uit zonder "mismatch".

**Hoe het nu is, en waarom**
- Het spel is *lockstep*: alle pc's rekenen exact hetzelfde uit; elke ~3,3 s worden checksums vergeleken.
  Eén bit verschil = desync.
- **Rekenen verschilt per pc.** In retail-modus gebruikt de logica de `sinf/acosf` van de Windows-runtime
  (verschilt per Windows-versie) en oude x87-instructies (kunnen verschillen tussen Intel en AMD).
  Upstream vond precies zo'n desync: 1 bit verschil in `acosf` bij een geschutskoepel (#3746). De
  deterministische rekenbibliotheek (GameMath) bestaat al, maar **staat uit in retail-modus**
  (nagecontroleerd in `BaseDefines.h`).
- Overige bekende oorzaken: niet-geïnitialiseerde variabelen (fixes uitgeschakeld), scripts die
  afhangen van de lengte van spraakbestanden (**verschilt per taal**, #2320), `<Local Player>` in scripts.
- De diagnose-tools (per-frame CRC-logs, per-object CRC's) bestaan, maar zitten alleen in builds met
  debug-logging.

**Route**
1. Retail-modus uit → GameMath aan, fixes aan. Statische runtime. Nooit `/fp:fast` of AVX2.
2. Bij verbinden controleren: zelfde exe, zelfde taal, zelfde data, en de bestaande (ongebruikte)
   rekentest `SimulationMathCrc`.
3. Een "releaselog"-build voor testpotjes en een **replay-testbank**: eigen AI-replays twee keer afspelen
   (zelfde pc) en op meerdere pc's vergelijken; bij verschil automatisch de eerste afwijkende regel
   (object + veld) tonen.
4. Bij een mismatch in een echt potje automatisch replay + CRC-gegevens bewaren.

**Oordeel:** met één exe voor iedereen is dit realistisch. Wat dan nog overblijft zijn echte logicafouten,
en die zijn met deze werkwijze vindbaar (upstream doet het al zo).

---

## 4. Map-ticks optimaliseren (grote 8-spelermaps)

**Gewenst:** geen late-game-lag meer op grote maps met veel AI.

**Hoe het nu is, en waarom**
- De logica draait op vaste 30 ticks/s → 33 ms budget per tick. Mijn eerste meting gaf gemiddeld ~4,9
  ms/tick, maar het **gemiddelde is niet het probleem: de pieken zijn het**. Eén zware tick van 100 ms
  voel je als hapering.
- **In multiplayer loopt iedereen op het tempo van de langzaamste pc** (incl. diens render), nagecontroleerd
  in `ConnectionManager.cpp`.
- **Pathfinding is de grootste boosdoener**: upstream mat **70% van de rekentijd** in een 45-minuten
  potje met 8 Brutal AI op Twilight Flame. Waarom:
  - de A*-zoeklijst is een gesorteerde gekoppelde lijst (elk element invoegen kost O(n));
  - één zoekopdracht mag tot 30.000 cellen doorzoeken; het budget per tick (5.000 cellen) wordt pas
    *tussen* zoekopdrachten gecontroleerd, dus één slechte zoekopdracht blaast een hele tick op;
  - onbereikbare doelen laten de zoekopdracht enorme gebieden afgaan; vastzittende units vragen steeds
    opnieuw.
- Verder: ruimtelijke zoekacties (wie is in de buurt) met veel overbodig werk, botsingsparen O(k²) in
  dichte groepen, en elke ~3 s een checksum over álle objecten (periodieke piek).
- Het spel is volledig single-threaded; alle systemen hangen aan globale objecten.
- 64-bit levert weinig snelheid op en is upstream nog ver weg; niet doen.
- Meetgereedschap: Tracy (profiler) zit al in de code, maar met weinig meetpunten. De headless-replay
  telt nu ook het laden van de map mee.

**Route**
1. **Eerst meten:** release-build met Tracy, meetpunten per subsysteem, per-tick CSV (gemiddelde, p99,
   max, tijd boven 33 ms), eigen AI-replays van 30–45 min op 3–4 grote maps.
2. **Bouwinstellingen:** retail-modus uit (nieuwe pathfinder), LTCG/PGO proberen.
3. **Upstream-werk overnemen** dat nog open staat: pathfinder −11–15% (#3713), grotere pool (#3716),
   ruimtelijke zoekacties (#3513).
4. **Pathfinder herzien** (grootste winst): heap i.p.v. gesorteerde lijst, harde limiet per zoekopdracht
   (verdeeld over meerdere ticks), mislukte doelen onthouden, later hiërarchisch zoeken.
5. Allocaties en onnodige locks in hete lussen weg; AI-taken over ticks spreiden.
6. Pas daarna, als pathfinding nog bovenaan staat: pathfinding op meerdere threads (deterministisch kan:
   alle zoekopdrachten van tick N zien de toestand van het begin van tick N).

**Oordeel:** **~2× sneller gemiddeld en het grootste deel van de pieken boven 33 ms weg is realistisch.**
10× gemiddeld niet: na pathfinding is de rest verdeeld over honderden kleine stukjes zonder één hotspot.
Omdat multiplayer mod-only is, mogen optimalisaties de uitkomst veranderen, zolang iedereen dezelfde exe
heeft.

---

## 5. Moderne resolutie en hoge fps

**Gewenst:** elke (breedbeeld)resolutie, 1440p/4K, juiste schaal van de interface, randloos venster,
144+ fps met vloeiend beeld, terwijl de logica op 30 Hz blijft.

**Hoe het nu is, en waarom**
- **Al gedaan upstream:** alle beeldverhoudingen in de lijst, veilige terugval, lettertypeschaling,
  DPI-bewust, camera-scrollen/zoom/invoer/menu-animaties/partikels losgekoppeld van fps, fps-presets tot
  480 en onbeperkt, MSAA/anisotroop filter.
- **Valkuil:** in skirmish/campagne staat de koppeling logica↔fps standaard **uit**: bij 144 fps loopt
  skirmish ~4,8× te snel. "Spelsnelheid" in skirmish ís nu de fps-limiet. (Multiplayer is wel vast 30 Hz.)
- **Units bewegen in stapjes van 30 Hz**: posities en animaties worden alleen per logica-tick bijgewerkt;
  er is geen interpolatie (alleen voor partikels en voertuig-wiebelen). Dit is de hoofdoorzaak van
  "schokkerig" bij hoge fps.
- **Interface rekt uit** in breedbeeld (x en y apart geschaald); camera is "Vert-" (je ziet bij 16:9
  minder in plaats van meer); geen randloos venster; exclusief fullscreen geeft op moderne systemen
  problemen (device-lost, vastzitten op 60 Hz met vsync).
- Renderer is DirectX 8 via Windows' vertaallaag; een nieuwe renderer upstream is pas net begonnen.

**Route**
1. Logica standaard op 30 Hz in alle modi; skirmish-snelheid = logica-snelheid; aparte instelling voor
   render-fps en vsync (~1 week).
2. Randloos venster als standaard, plus venstermodus en Alt+Enter (~1–2 weken).
3. Breedbeeld: camera aanpassen aan beeldverhouding (upstream PR #1711), interface uniform schalen en
   verankeren (centreren/links/rechts), schaalfactor voor iconen, balkjes en cursor (~2–4 weken).
4. **Vloeiende beweging:** vorige en huidige positie/rotatie per object onthouden en tussen ticks
   interpoleren, ook animaties en geschutskoepels (~3–6 weken; puur grafisch, kan geen desync geven).
5. d3d8to9 (BSD-licentie, klein) ín de exe bouwen als standaard-renderer: stabieler en iets sneller
   zonder extra bestanden. DXVK optioneel. dgVoodoo niet (licentie).

**Oordeel:** haalbaar; de basis ligt er. Het grootste eigen werk is interpolatie (stap 4) en de
interface-verankering (stap 3).

---

## 6. Steam: direct join en serverbrowser

**Gewenst:** vrienden uitnodigen/joinen via Steam, en een lijst met open potjes.

**Hoe het nu is, en waarom**
- Online spelen liep via GameSpy, **dood sinds 2014**. Wat werkt is LAN (UDP-broadcast, poort 8086/8088)
  en "direct connect" op IP.
- De Steam-versie gebruikt Steam alleen voor eigendomscontrole en Workshop; **geen Steam-multiplayer**.
- Spelers worden overal als IPv4-adres + poort geïdentificeerd.
- **Gecontroleerd:** de `steam_api.dll` die EA al in de spelmap zet, bevat alle functies die we nodig
  hebben (lobby's, P2P-berichten, uitnodigingen, rich presence).
- **Generals Online heeft precies deze transportlaag al gebouwd** en hun code is openbaar (GPL-3): zij
  maakten van `Transport` een abstracte klasse met een UDP- en een "NextGen"-variant, en laden
  `steam_api.dll` tijdens het draaien met app-id 2732960. Zij draaien wel eigen servers; wij hebben die
  niet nodig.

**Route**
1. **Steam-opstart** (1–2 dagen): `steam_api.dll` uit de spelmap laden, initialiseren, naam en status.
   Zonder Steam: netjes zonder.
2. **LAN over Steam** (1–2 weken): `SteamTransport` via `ISteamNetworkingMessages` (Valve's relay =
   NAT-problemen en IP-adressen verborgen, gratis). Spelers krijgen een "virtueel IP" = hun Steam-account-ID,
   zodat de bestaande LAN-code en het bestaande speloptiescherm ongewijzigd werken. Host = Steam-lobby
   maken; uitnodiging/join → direct-connect naar de host.
3. **Serverbrowser** (1–2 weken): nieuw scherm met de Steam-lobbylijst (gefilterd op onze mod en versie),
   vrienden-/privé-lobby's, na het potje terug naar de lobby.

**Oordeel:** goed haalbaar, ~3–5 weken. Twee kanttekeningen:
- **Uitnodiging accepteren terwijl het spel niet draait**: Steam start dan de vanilla `generals.exe`. Oplossing:
  een Steam-startoptie (`"<pad>\onzemod.exe" %command%`) of een kleine helper die dat instelt.
- **Licentie/voorwaarden:** onze code is GPL-3, Steam niet. Door EA's eigen `steam_api.dll` tijdens het
  draaien te laden (zoals Miles/Bink en zoals Generals Online doet) leveren we niets van Valve mee. Het
  gebruik van EA's app-id door een andere exe wordt in de praktijk getolereerd maar is niet officieel
  toegestaan; ontwikkelen kan op Valve's test-app 480. Geen juridisch advies.
- Opnieuw verbinden *tijdens* een potje bestaat niet in deze engine (lockstep zonder state-overdracht);
  realistisch is: verbreking voorkomen (relay, keep-alive), duidelijk melden wie hapert, en snel rematchen.

---

## 7. Multiplayer-interface

**Hoe het nu is:** schermen zijn tekstbestanden (`.wnd`, in `WindowZH.big`) met C++-callbacks. Het
LAN-speloptiescherm heeft al slots, factie, kleur, team, startpositie, map, startgeld, ready, chat en
aftellen. Eigen `.wnd`-bestanden kunnen we in de exe meeleveren zodra punt 1 (override-laag) er is.

**Route:** browser (stap 6.3) → bestaand speloptiescherm uitbreiden met "vriend uitnodigen", Steam-namen
en -avatars, kick, slots open/dicht → ping per speler, netwerkstatistiek, desync-melding, rematch.
ImGui alleen eventueel voor een debug-overlay.

**Oordeel:** haalbaar; vooral veel nauwkeurig handwerk aan schermen.

---

## Voorgestelde volgorde

1. **Fundament** (~2–3 weken): beslissing retail-modus → bouwinstellingen (LAA, `/MT`, retail uit) →
   eigen exe (installatie zoeken, profielmap, ingebouwd archief, schrijfbewaking) → testscript →
   meetpunten + eigen baseline-replays.
2. **Stabiliteit** (~1–2 weken): crash-pijplijn + watchdog, desync-testbank.
3. **Fps/resolutie basis** (~2–3 weken): logica 30 Hz overal, fps-instelling, randloos, d3d8to9.
4. **Steam-multiplayer** (~3–5 weken): transport → join/uitnodigen → browser.
5. **Map-ticks** (~3–6 weken): pathfinder en de rest op basis van metingen.
6. **Afwerking** (doorlopend): breedbeeld-interface, vloeiende beweging, multiplayer-interface.

Totaal ruwweg **4–6 maanden** werk voor alles, maar na stap 1–3 heb je al een stabielere, moderne exe.

## Beslissingen voor jou

1. **Retail-modus uitzetten?** Alle ~500 fixes aan (crash, desync, AI, pathfinding), maar een deel
   verandert ook gameplay/balans (bijv. supply-bonus, power plants). Alternatief: alleen crash- en
   desync-fixes aan, gameplay vanilla laten. Dat kan, maar kost meer werk (elke fix apart beoordelen).
2. **App-id:** Steam-functies onder EA's app-id 2732960 (zoals Generals Online), ontwikkelen op test-app
   480?
3. **Profielmap:** `Documenten\<Modnaam> Data` of `%LOCALAPPDATA%` (buiten OneDrive)? En de modnaam?
4. **GitHub:** de code is GPL-3; deel je de exe ooit met vrienden, dan moet de broncode voor hen
   beschikbaar zijn. Privé-repo nu, openbaar later?
