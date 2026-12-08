/*
**	Command & Conquer Generals Zero Hour(tm)
**
**	This program is free software: you can redistribute it and/or modify
**	it under the terms of the GNU General Public License as published by
**	the Free Software Foundation, either version 3 of the License, or
**	(at your option) any later version.
**
**	This program is distributed in the hope that it will be useful,
**	but WITHOUT ANY WARRANTY; without even the implied warranty of
**	MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
**	GNU General Public License for more details.
**
**	You should have received a copy of the GNU General Public License
**	along with this program.  If not, see <http://www.gnu.org/licenses/>.
*/

// FILE: MatchStats.cpp ///////////////////////////////////////////////////////
// ZHO: detailed post-game statistics collector. See MatchStats.h: observation only, never logic state.
///////////////////////////////////////////////////////////////////////////////

#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "Common/MatchStats.h"

#include "Common/KindOf.h"
#include "Common/MessageStream.h"
#include "Common/Player.h"
#include "Common/PlayerList.h"
#include "Common/PlayerTemplate.h"
#include "Common/Science.h"
#include "Common/ScoreKeeper.h"
#include "Common/SpecialPower.h"
#include "Common/ThingTemplate.h"
#include "Common/Upgrade.h"
#include "GameClient/GameText.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"
#include "GameLogic/PartitionManager.h"
#include "GameLogic/VictoryConditions.h"
#include "Lib/ZhoLog.h"

namespace MatchStats
{

static Match s_match;
static Bool s_inGame = FALSE;
static Bool s_playersKnown = FALSE;

// ------------------------------------------------------------------------------------------------
void PlayerStats::clear()
{
	used = FALSE;
	human = FALSE;
	playerIndex = -1;
	name.clear();
	sideName.clear();
	side.clear();
	color = 0;
	team = -1;
	won = lost = FALSE;
	for (Int i = 0; i < UC_COUNT; ++i)
		built[i] = killed[i] = lost_[i] = 0;
	buildingsBuilt = buildingsDestroyed = buildingsLost = buildingsCaptured = vehiclesCaptured = 0;
	builtBy.clear();
	killsBy.clear();
	peakArmy = 0;
	for (Int i = 0; i < INC_COUNT; ++i)
		income[i] = 0;
	for (Int i = 0; i < SP_COUNT; ++i)
		spent[i] = 0;
	peakCollectors = crates = 0;
	upgrades = sciences = superweaponsBuilt = superweaponsFired = powersUsed = 0;
	powerUses.clear();
	explored = 0;
	rank = 0;
	commands = 0;
	commandsPerMinute.clear();
	score = scoreMilitary = scoreEconomy = scoreBuildings = scoreTech = 0;
	origUnitsBuilt = origUnitsLost = origUnitsKilled = origBuildingsBuilt = origBuildingsLost = origBuildingsKilled = origEarned = 0;
	events.clear();
	samples.clear();
	eliminatedFrame = 0;
}

Int PlayerStats::totalIncome() const
{
	Int sum = 0;
	for (Int i = 0; i < INC_COUNT; ++i)
		sum += income[i];
	return sum;
}

Int PlayerStats::totalSpent() const
{
	Int sum = 0;
	for (Int i = 0; i < SP_COUNT; ++i)
		sum += spent[i];
	return sum;
}

Int PlayerStats::apmAverage(UnsignedInt endFrame) const
{
	UnsignedInt last = (eliminatedFrame > 0 && eliminatedFrame < endFrame) ? eliminatedFrame : endFrame;
	if (last < LOGICFRAMES_PER_SECOND * 10)
		return 0;
	return (Int)((Real)commands * (60.0f * LOGICFRAMES_PER_SECOND) / (Real)last + 0.5f);
}

Int PlayerStats::apmPeak() const
{
	Int best = 0;
	for (size_t i = 0; i < commandsPerMinute.size(); ++i)
		if (commandsPerMinute[i] > best)
			best = commandsPerMinute[i];
	return best;
}

// ------------------------------------------------------------------------------------------------
// helpers (read-only)
// ------------------------------------------------------------------------------------------------
static PlayerStats *statsFor(const Player *player)
{
	if (!s_inGame || player == nullptr)
		return nullptr;
	Int idx = player->getPlayerIndex();
	if (idx < 0 || idx >= MAX_PLAYER_COUNT)
		return nullptr;
	return &s_match.players[idx];
}

static UnsignedInt nowFrame()
{
	return TheGameLogic ? TheGameLogic->getFrame() : 0;
}

static void addEvent(PlayerStats *ps, Int type, Int value, const AsciiString &name)
{
	if (ps == nullptr || ps->events.size() > 2000)
		return;
	Event e;
	e.frame = nowFrame();
	e.type = type;
	e.value = value;
	e.name = name;
	ps->events.push_back(e);
}

/// infantry / vehicle / aircraft, or -1 for anything that is not a unit
static Int unitClassOf(const ThingTemplate *t)
{
	if (t == nullptr)
		return -1;
	if (t->isKindOf(KINDOF_STRUCTURE) || t->isKindOf(KINDOF_PROJECTILE))
		return -1;
	if (t->isKindOf(KINDOF_AIRCRAFT))
		return UC_AIRCRAFT;
	if (t->isKindOf(KINDOF_INFANTRY))
		return UC_INFANTRY;
	if (t->isKindOf(KINDOF_VEHICLE))
		return UC_VEHICLE;
	return -1;
}

/// same rules as the ScoreKeeper, so the detailed numbers add up to the original columns
static Bool scoredForCreate(const ThingTemplate *t)
{
	return t->isKindOf(KINDOF_SCORE) || t->isKindOf(KINDOF_SCORE_CREATE);
}

static Bool scoredForDestroy(const ThingTemplate *t)
{
	return t->isKindOf(KINDOF_SCORE) || t->isKindOf(KINDOF_SCORE_DESTROY);
}

static Bool isSuperweaponPower(const SpecialPowerTemplate *power)
{
	switch (power->getSpecialPowerType())
	{
		case SPECIAL_NEUTRON_MISSILE:
		case SPECIAL_SCUD_STORM:
		case SPECIAL_PARTICLE_UPLINK_CANNON:
		case SUPW_SPECIAL_PARTICLE_UPLINK_CANNON:
		case NUKE_SPECIAL_NEUTRON_MISSILE:
		case LAZR_SPECIAL_PARTICLE_UPLINK_CANNON:
		case SUPW_SPECIAL_NEUTRON_MISSILE:
			return TRUE;
		default:
			return FALSE;
	}
}

/// the original score, computed without ScoreKeeper::calculateScore (that one stores the result)
static Int originalScore(Player *p, Int *military, Int *economy, Int *buildings)
{
	ScoreKeeper *sk = p->getScoreKeeper();
	Int mil = sk->getTotalUnitsBuilt() * 100;
	mil += sk->getTotalUnitsDestroyed() * 100 + sk->getTotalBuildingsDestroyed() * 100;
	Int eco = sk->getTotalMoneyEarned();
	Int bld = sk->getTotalBuildingsBuilt() * 100;
	if (military) *military = mil;
	if (economy) *economy = eco;
	if (buildings) *buildings = bld;
	return mil + eco + bld;
}

struct ArmyCount
{
	const Player *player;
	Int army;
	Int units;
	Int collectors;
};

static void countArmy(Object *obj, void *userData)
{
	ArmyCount *ac = (ArmyCount *)userData;
	if (obj == nullptr || obj->isEffectivelyDead())
		return;
	const ThingTemplate *t = obj->getTemplate();
	if (unitClassOf(t) < 0 || !scoredForCreate(t))
		return;
	if (obj->testStatus(OBJECT_STATUS_UNDER_CONSTRUCTION))
		return;
	++ac->units;
	if (t->isKindOf(KINDOF_HARVESTER))
		++ac->collectors;
	if (t->isKindOf(KINDOF_DOZER) || t->isKindOf(KINDOF_HARVESTER))
		return;
	ac->army += t->calcCostToBuild(ac->player);
}

static std::vector<UnsignedByte> s_seen[MAX_PLAYER_COUNT];	// cells the player has had in sight

/// Zero Hour reveals the map (as fog) at the start of skirmish and multiplayer games, so "not shrouded" says
/// nothing. This counts the cells the player actually had in view at one of the samples (every 10 s).
static Int exploredPercent(Int playerIndex)
{
	if (ThePartitionManager == nullptr || playerIndex < 0 || playerIndex >= MAX_PLAYER_COUNT)
		return 0;
	Int cx = ThePartitionManager->getCellCountX();
	Int cy = ThePartitionManager->getCellCountY();
	if (cx <= 0 || cy <= 0)
		return 0;
	std::vector<UnsignedByte> &seenMap = s_seen[playerIndex];
	if (seenMap.size() != (size_t)(cx * cy))
		seenMap.assign(cx * cy, 0);
	Int seen = 0;
	for (Int y = 0; y < cy; ++y)
		for (Int x = 0; x < cx; ++x)
		{
			UnsignedByte &cell = seenMap[y * cx + x];
			if (!cell && ThePartitionManager->getShroudStatusForPlayer(playerIndex, x, y) == CELLSHROUD_CLEAR)
				cell = 1;
			seen += cell;
		}
	return (Int)((Real)seen * 100.0f / (Real)(cx * cy) + 0.5f);
}

static void refreshPlayerInfo(Player *p, PlayerStats &ps)
{
	ps.playerIndex = p->getPlayerIndex();
	ps.name = p->getPlayerDisplayName();
	ps.side = p->getSide();
	const PlayerTemplate *pt = p->getPlayerTemplate();
	ps.sideName = pt ? pt->getDisplayName() : UnicodeString::TheEmptyString;
	if (ps.name.isEmpty())
	{
		ps.name = ps.sideName;
		if (ps.name.isEmpty())
			ps.name.translate(ps.side);
	}
	ps.color = p->getPlayerColor();
	if (p->getPlayerType() == PLAYER_HUMAN)
		ps.human = TRUE;
}

static void findPlayers()
{
	if (ThePlayerList == nullptr)
		return;
	for (Int i = 0; i < ThePlayerList->getPlayerCount(); ++i)
	{
		Player *p = ThePlayerList->getNthPlayer(i);
		if (p == nullptr)
			continue;
		Int idx = p->getPlayerIndex();
		if (idx < 0 || idx >= MAX_PLAYER_COUNT)
			continue;
		PlayerStats &ps = s_match.players[idx];
		ps.used = p->isPlayableSide() && !p->isPlayerObserver();
		refreshPlayerInfo(p, ps);
		ps.rank = p->getRankLevel();
	}
	s_playersKnown = TRUE;
}

static void takeSample(UnsignedInt frame, Bool withExplore)
{
	for (Int i = 0; i < ThePlayerList->getPlayerCount(); ++i)
	{
		Player *p = ThePlayerList->getNthPlayer(i);
		if (p == nullptr)
			continue;
		PlayerStats *ps = statsFor(p);
		if (ps == nullptr || !ps->used)
			continue;

		ArmyCount ac;
		ac.player = p;
		ac.army = ac.units = ac.collectors = 0;
		p->iterateObjects(countArmy, &ac);

		if (!ps->samples.empty() && ps->samples.back().frame == frame)
			ps->samples.pop_back();	// the game ended on a sample frame

		Sample s;
		s.frame = frame;
		s.army = ac.army;
		s.units = ac.units;
		s.earned = ps->totalIncome();
		s.score = originalScore(p, nullptr, nullptr, nullptr);
		// income over the last minute (6 samples of 10 s)
		const size_t back = 60 * LOGICFRAMES_PER_SECOND / SAMPLE_FRAMES;
		Int before = 0;
		if (ps->samples.size() >= back)
			before = ps->samples[ps->samples.size() - back].earned;
		s.income = s.earned - before;
		if (ps->samples.size() < 4000)
			ps->samples.push_back(s);

		if (ac.army > ps->peakArmy)
			ps->peakArmy = ac.army;
		if (ac.collectors > ps->peakCollectors)
			ps->peakCollectors = ac.collectors;
		if (withExplore)
			ps->explored = exploredPercent(p->getPlayerIndex());
	}
}

// ------------------------------------------------------------------------------------------------
// hooks
// ------------------------------------------------------------------------------------------------
void onNewGame()
{
	// the shell map behind the menus is a game too: keep the last real game for the score screen
	if (TheGameLogic && TheGameLogic->isInShellGame())
	{
		s_inGame = FALSE;
		return;
	}
	s_match.valid = FALSE;
	s_match.replay = FALSE;
	s_match.campaign = FALSE;
	s_match.endFrame = 0;
	s_match.mapName.clear();
	s_match.localPlayer = -1;
	for (Int i = 0; i < MAX_PLAYER_COUNT; ++i)
	{
		s_match.players[i].clear();
		s_seen[i].clear();
	}
	s_inGame = TRUE;
	s_playersKnown = FALSE;
}

void onLogicFrame(UnsignedInt frame)
{
	if (!s_inGame || ThePlayerList == nullptr || TheGameLogic == nullptr || TheGameLogic->isInShellGame())
		return;
	if (!s_playersKnown)
	{
		findPlayers();
		takeSample(frame, TRUE);
		for (Int i = 0; i < MAX_PLAYER_COUNT; ++i)
			if (s_match.players[i].used)
				ZHO_LOG(ZHO_LOG_NORMAL, ("stats: player %d at start, map seen %d%%", i, s_match.players[i].explored));
	}

	if ((frame % 15) == 0)
	{
		for (Int i = 0; i < ThePlayerList->getPlayerCount(); ++i)
		{
			Player *p = ThePlayerList->getNthPlayer(i);
			PlayerStats *ps = statsFor(p);
			if (ps == nullptr || !ps->used)
				continue;
			Int rank = p->getRankLevel();
			if (rank > ps->rank)
			{
				for (Int r = ps->rank + 1; r <= rank; ++r)
					addEvent(ps, EV_RANK, r, AsciiString::TheEmptyString);
				ps->rank = rank;
			}
			if (ps->eliminatedFrame == 0 && (frame % 30) == 0)
			{
				if (p->isPlayerDead() || (TheVictoryConditions && TheVictoryConditions->hasSinglePlayerBeenDefeated(p)))
				{
					ps->eliminatedFrame = frame;
					addEvent(ps, EV_ELIMINATED, 0, AsciiString::TheEmptyString);
				}
			}
		}
	}

	if ((frame % SAMPLE_FRAMES) == 0)
		takeSample(frame, TRUE);
}

void onCommand(const GameMessage *msg)
{
	if (!s_inGame || msg == nullptr || TheGameLogic == nullptr)
		return;
	Int type = (Int)msg->getType();
	if (type <= GameMessage::MSG_BEGIN_NETWORK_MESSAGES || type >= GameMessage::MSG_BEGIN_DEBUG_NETWORK_MESSAGES)
		return;
	switch (type)
	{
		case GameMessage::MSG_LOGIC_CRC:
		case GameMessage::MSG_SET_REPLAY_CAMERA:
		case GameMessage::MSG_CLEAR_INGAME_POPUP_MESSAGE:
		case GameMessage::MSG_ZHO_STRESS_SPAWN:
		case GameMessage::MSG_SELECTED_GROUP_COMMAND:
			return;
		default:
			break;
	}
	Int idx = msg->getPlayerIndex();
	if (idx < 0 || idx >= MAX_PLAYER_COUNT)
		return;
	PlayerStats &ps = s_match.players[idx];
	++ps.commands;
	size_t minute = TheGameLogic->getFrame() / (60 * LOGICFRAMES_PER_SECOND);
	if (minute < 600)
	{
		if (ps.commandsPerMinute.size() <= minute)
			ps.commandsPerMinute.resize(minute + 1, 0);
		++ps.commandsPerMinute[minute];
	}
}

void onUnitBuilt(const Player *player, const Object *unit)
{
	PlayerStats *ps = statsFor(player);
	if (ps == nullptr || unit == nullptr)
		return;
	const ThingTemplate *t = unit->getTemplate();
	Int c = unitClassOf(t);
	if (c < 0 || !scoredForCreate(t))
		return;
	++ps->built[c];
	++ps->builtBy[t];
	ps->spent[SP_UNITS] += t->calcCostToBuild(player);
}

void onStructureBuilt(const Player *player, const Object *structure)
{
	PlayerStats *ps = statsFor(player);
	if (ps == nullptr || structure == nullptr)
		return;
	const ThingTemplate *t = structure->getTemplate();
	if (t->isKindOf(KINDOF_STRUCTURE) && scoredForCreate(t))
		++ps->buildingsBuilt;
	ps->spent[SP_BUILDINGS] += t->calcCostToBuild(player);
	if (t->isKindOf(KINDOF_FS_SUPERWEAPON))
	{
		++ps->superweaponsBuilt;
		addEvent(ps, EV_SW_BUILT, 0, t->getName());
	}
}

void onKill(const Object *killer, const Object *victim)
{
	if (killer == nullptr || victim == nullptr)
		return;
	PlayerStats *ps = statsFor(killer->getControllingPlayer());
	if (ps == nullptr)
		return;
	const ThingTemplate *t = victim->getTemplate();
	if (victim->testStatus(OBJECT_STATUS_UNDER_CONSTRUCTION))
		return;
	if (t->isKindOf(KINDOF_STRUCTURE))
	{
		if (scoredForDestroy(t))
			++ps->buildingsDestroyed;
		return;
	}
	Int c = unitClassOf(t);
	if (c < 0 || !scoredForDestroy(t))
		return;
	++ps->killed[c];
	++ps->killsBy[killer->getTemplate()];
}

void onLost(const Object *victim)
{
	if (victim == nullptr)
		return;
	PlayerStats *ps = statsFor(victim->getControllingPlayer());
	if (ps == nullptr)
		return;
	const ThingTemplate *t = victim->getTemplate();
	if (victim->testStatus(OBJECT_STATUS_UNDER_CONSTRUCTION))
		return;
	if (t->isKindOf(KINDOF_STRUCTURE))
	{
		if (scoredForDestroy(t))
			++ps->buildingsLost;
		if (t->isKindOf(KINDOF_COMMANDCENTER))
			addEvent(ps, EV_CC_LOST, 0, t->getName());
		return;
	}
	Int c = unitClassOf(t);
	if (c < 0 || !scoredForDestroy(t))
		return;
	++ps->lost_[c];
}

void onCaptured(const Object *obj, const Player *oldOwner, const Player *newOwner)
{
	if (obj == nullptr || oldOwner == newOwner)
		return;
	PlayerStats *ps = statsFor(newOwner);
	if (ps == nullptr)
		return;
	const ThingTemplate *t = obj->getTemplate();
	if (t->isKindOf(KINDOF_STRUCTURE))
		++ps->buildingsCaptured;
	else if (t->isKindOf(KINDOF_VEHICLE))
		++ps->vehiclesCaptured;
}

void onMoneyEarned(const Player *player, Int amount, IncomeSource source)
{
	PlayerStats *ps = statsFor(player);
	if (ps == nullptr || source < 0 || source >= INC_COUNT)
		return;
	ps->income[source] += amount;
}

IncomeSource autoDepositSource(const Object *building)
{
	if (building && building->getTemplate()->isKindOf(KINDOF_TECH_BUILDING))
		return INC_DERRICK;
	return INC_BUILDING;
}

void onUpgradeDone(const Player *player, const UpgradeTemplate *upgrade)
{
	PlayerStats *ps = statsFor(player);
	if (ps == nullptr || upgrade == nullptr)
		return;
	++ps->upgrades;
	ps->spent[SP_UPGRADES] += upgrade->calcCostToBuild(const_cast<Player *>(player));
	AsciiString label = upgrade->getDisplayNameLabel();
	addEvent(ps, EV_UPGRADE, 0, label.isEmpty() ? upgrade->getUpgradeName() : label);
}

void onScience(const Player *player, Int science)
{
	PlayerStats *ps = statsFor(player);
	if (ps == nullptr || TheScienceStore == nullptr || nowFrame() == 0)
		return;
	if (TheScienceStore->getSciencePurchaseCost((ScienceType)science) <= 0)
		return;	// rank sciences and other free grants
	++ps->sciences;
	addEvent(ps, EV_SCIENCE, science, TheScienceStore->getInternalNameForScience((ScienceType)science));
}

void onSpecialPower(const Object *source, const SpecialPowerTemplate *power)
{
	if (source == nullptr || power == nullptr)
		return;
	PlayerStats *ps = statsFor(source->getControllingPlayer());
	if (ps == nullptr)
		return;
	++ps->powersUsed;
	++ps->powerUses[power->getName()];
	if (isSuperweaponPower(power))
	{
		++ps->superweaponsFired;
		addEvent(ps, EV_SW_FIRED, 0, power->getName());
	}
	else
	{
		addEvent(ps, EV_POWER, 0, power->getName());
	}
}

void onCrate(const Object *collector)
{
	if (collector == nullptr)
		return;
	PlayerStats *ps = statsFor(collector->getControllingPlayer());
	if (ps)
		++ps->crates;
}

void onGameEnd()
{
	if (!s_inGame || ThePlayerList == nullptr || TheGameLogic == nullptr)
		return;
	s_inGame = FALSE;
	if (TheGameLogic->isInShellGame())
		return;
	if (!s_playersKnown)
		findPlayers();

	UnsignedInt frame = TheGameLogic->getFrame();
	s_inGame = TRUE;	// statsFor() wants it while we take the last sample
	takeSample(frame, TRUE);

	s_match.endFrame = frame;
	s_match.replay = TheGameLogic->isInReplayGame();
	s_match.campaign = TheGameLogic->isInSinglePlayerGame();
	s_match.mapName = TheGlobalData ? TheGlobalData->m_mapName : AsciiString::TheEmptyString;
	Player *local = ThePlayerList->getLocalPlayer();
	s_match.localPlayer = local ? local->getPlayerIndex() : -1;

	Int count = 0;
	for (Int i = 0; i < ThePlayerList->getPlayerCount(); ++i)
	{
		Player *p = ThePlayerList->getNthPlayer(i);
		if (p == nullptr)
			continue;
		Int idx = p->getPlayerIndex();
		if (idx < 0 || idx >= MAX_PLAYER_COUNT)
			continue;
		PlayerStats &ps = s_match.players[idx];
		if (!ps.used)
			continue;
		refreshPlayerInfo(p, ps);
		ps.won = TheVictoryConditions ? TheVictoryConditions->hasAchievedVictory(p) : FALSE;
		ps.lost = ps.eliminatedFrame > 0 || (TheVictoryConditions && TheVictoryConditions->hasBeenDefeated(p));

		ScoreKeeper *sk = p->getScoreKeeper();
		ps.score = originalScore(p, &ps.scoreMilitary, &ps.scoreEconomy, &ps.scoreBuildings);
		ps.scoreTech = 100 * (ps.upgrades + ps.sciences) + 200 * (ps.rank > 1 ? ps.rank - 1 : 0) + 300 * ps.superweaponsBuilt;
		ps.origUnitsBuilt = sk->getTotalUnitsBuilt();
		ps.origUnitsLost = sk->getTotalUnitsLost();
		ps.origUnitsKilled = sk->getTotalUnitsDestroyed();
		ps.origBuildingsBuilt = sk->getTotalBuildingsBuilt();
		ps.origBuildingsLost = sk->getTotalBuildingsLost();
		ps.origBuildingsKilled = sk->getTotalBuildingsDestroyed();
		ps.origEarned = sk->getTotalMoneyEarned();
		++count;
	}
	s_match.valid = count > 0;
	s_inGame = FALSE;
}

// ------------------------------------------------------------------------------------------------
// for the score screen
// ------------------------------------------------------------------------------------------------
const Match &get()
{
	return s_match;
}

UnicodeString formatTime(UnsignedInt frame)
{
	UnsignedInt sec = frame / LOGICFRAMES_PER_SECOND;
	UnicodeString s;
	if (sec >= 3600)
		s.format(L"%u:%02u:%02u", sec / 3600, (sec / 60) % 60, sec % 60);
	else
		s.format(L"%u:%02u", sec / 60, sec % 60);
	return s;
}

UnicodeString unitClassName(Int c)
{
	switch (c)
	{
		case UC_INFANTRY: return TheGameText->FETCH_OR_SUBSTITUTE("ZHO:StatsInfantry", L"Infantry");
		case UC_VEHICLE: return TheGameText->FETCH_OR_SUBSTITUTE("ZHO:StatsVehicles", L"Vehicles");
		case UC_AIRCRAFT: return TheGameText->FETCH_OR_SUBSTITUTE("ZHO:StatsAircraft", L"Aircraft");
	}
	return UnicodeString::TheEmptyString;
}

static Bool startsNoCase(const char *s, const char *prefix)
{
	for (; *prefix; ++s, ++prefix)
		if (tolower((unsigned char)*s) != tolower((unsigned char)*prefix))
			return FALSE;
	return TRUE;
}

/// "SuperweaponDaisyCutter" -> "Daisy Cutter", "AirF_SpecialPowerSpectreGunship" -> "Spectre Gunship"
UnicodeString prettyName(const AsciiString &internalName)
{
	AsciiString n = internalName;
	const char *prefixes[] = { "Early_", "Lazr_", "Nuke_", "SupW_", "AirF_", "Demo_", "Slth_", "Chem_", "Tank_", "Infa_", "Boss_",
		"SuperweaponCIA", "Superweapon", "SpecialPower", "SpecialAbility", "SCIENCE_", "Upgrade_", "Command_", nullptr };
	Bool again = TRUE;
	while (again)
	{
		again = FALSE;
		for (Int i = 0; prefixes[i]; ++i)
		{
			if (startsNoCase(n.str(), prefixes[i]) && n.getLength() > (Int)strlen(prefixes[i]))
			{
				n = AsciiString(n.str() + strlen(prefixes[i]));
				again = TRUE;
			}
		}
	}
	UnicodeString out;
	const char *s = n.str();
	for (Int i = 0; s[i]; ++i)
	{
		char ch = s[i];
		if (ch == '_')
		{
			out.concat(L' ');
			continue;
		}
		if (i > 0 && isupper((unsigned char)ch) && islower((unsigned char)s[i - 1]))
			out.concat(L' ');
		else if (i > 0 && isdigit((unsigned char)ch) && isalpha((unsigned char)s[i - 1]))
			out.concat(L' ');
		out.concat((WideChar)ch);
	}
	return out;
}

UnicodeString templateName(const ThingTemplate *t)
{
	if (t == nullptr)
		return UnicodeString::TheEmptyString;
	UnicodeString n = t->getDisplayName();
	if (n.isEmpty())
		n = prettyName(t->getName());
	return n;
}

} // namespace MatchStats
