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

// FILE: MatchStats.h /////////////////////////////////////////////////////////
// ZHO: detailed post-game statistics (the "Detailed statistics" panel of the score screen).
//
// A pure observer. The hooks below sit next to the ScoreKeeper calls and a few other logic events; they only
// READ logic state and write into this module's own memory, which is never xfer'd, CRC'd, saved or sent over
// the network. Nothing here uses the logic random generator or changes an object, player or message, so the
// simulation is the same with or without it (all builds keep playing together, replays keep working).
// Stats are reset when a new game starts (also a loaded savegame: then only what happens after the load counts).
///////////////////////////////////////////////////////////////////////////////

#pragma once

#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include "Common/GameCommon.h"

#include <map>
#include <vector>

class Object;
class Player;
class ThingTemplate;
class UpgradeTemplate;
class SpecialPowerTemplate;
class GameMessage;

namespace MatchStats
{
	enum UnitClass { UC_INFANTRY, UC_VEHICLE, UC_AIRCRAFT, UC_COUNT };

	enum IncomeSource
	{
		INC_SUPPLY,			///< supply docks (harvesting, supply drop zone)
		INC_DERRICK,		///< oil derricks and other money-making tech buildings
		INC_BUILDING,		///< own money buildings (black market and similar)
		INC_HACKER,			///< hackers
		INC_CRATE,			///< money / salvage crates
		INC_OTHER,			///< bounty, cash hack, sabotage, prisoners, ...
		INC_COUNT
	};

	enum SpendCategory { SP_UNITS, SP_BUILDINGS, SP_UPGRADES, SP_COUNT };

	enum EventType
	{
		EV_RANK,				///< value = new rank level
		EV_SCIENCE,			///< name = science internal name
		EV_UPGRADE,			///< name = upgrade display label
		EV_SW_BUILT,		///< name = structure template name
		EV_SW_FIRED,		///< name = special power name
		EV_POWER,				///< name = special power name (not a superweapon)
		EV_CC_LOST,			///< a command center was destroyed
		EV_ELIMINATED,	///< the player is out
		EV_COUNT
	};

	struct Event
	{
		UnsignedInt frame;
		Int type;
		Int value;
		AsciiString name;
	};

	struct Sample
	{
		UnsignedInt frame;
		Int army;				///< build cost of living combat units
		Int earned;			///< cumulative money earned
		Int income;			///< money earned in the last minute
		Int units;			///< living infantry + vehicles + aircraft
		Int score;			///< the original score at that moment
	};

	typedef std::map<const ThingTemplate *, Int> TemplateCount;

	struct PlayerStats
	{
		Bool used;						///< a real (playable, non-observer) player of this game
		Bool human;
		Int playerIndex;
		UnicodeString name;
		UnicodeString sideName;
		AsciiString side;
		UnsignedInt color;
		Int team;							///< alliance group for display (-1 = none)
		Bool won;
		Bool lost;

		// military
		Int built[UC_COUNT];
		Int killed[UC_COUNT];
		Int lost_[UC_COUNT];
		Int buildingsBuilt;
		Int buildingsDestroyed;
		Int buildingsLost;
		Int buildingsCaptured;
		Int vehiclesCaptured;
		TemplateCount builtBy;		///< units built by type
		TemplateCount killsBy;		///< kills scored by unit type
		Int peakArmy;

		// economy
		Int income[INC_COUNT];
		Int spent[SP_COUNT];
		Int peakCollectors;
		Int crates;

		// technology
		Int upgrades;
		Int sciences;
		Int superweaponsBuilt;
		Int superweaponsFired;
		Int powersUsed;
		std::map<AsciiString, Int> powerUses;
		Int explored;					///< percent of the map seen at least once
		Int rank;

		// actions
		Int commands;
		std::vector<Int> commandsPerMinute;

		// final (copied from the ScoreKeeper when the game ends)
		Int score;
		Int scoreMilitary;
		Int scoreEconomy;
		Int scoreBuildings;
		Int scoreTech;
		Int origUnitsBuilt, origUnitsLost, origUnitsKilled, origBuildingsBuilt, origBuildingsLost, origBuildingsKilled, origEarned;

		std::vector<Event> events;
		std::vector<Sample> samples;
		UnsignedInt eliminatedFrame;

		void clear();
		Int totalIncome() const;
		Int totalSpent() const;
		Int apmAverage(UnsignedInt endFrame) const;
		Int apmPeak() const;
	};

	struct Match
	{
		Bool valid;					///< there is a finished game to show
		Bool replay;
		Bool campaign;
		UnsignedInt endFrame;
		AsciiString mapName;
		Int localPlayer;
		PlayerStats players[MAX_PLAYER_COUNT];
	};

	enum { SAMPLE_FRAMES = LOGICFRAMES_PER_SECOND * 10 };

	// ---- hooks from the logic (read-only observation) ----
	void onNewGame();
	void onLogicFrame(UnsignedInt frame);
	void onCommand(const GameMessage *msg);
	void onUnitBuilt(const Player *player, const Object *unit);
	void onStructureBuilt(const Player *player, const Object *structure);
	void onKill(const Object *killer, const Object *victim);	///< called for every scored kill (killer may be null)
	void onLost(const Object *victim);
	void onCaptured(const Object *obj, const Player *oldOwner, const Player *newOwner);
	void onMoneyEarned(const Player *player, Int amount, IncomeSource source);
	IncomeSource autoDepositSource(const Object *building);
	void onUpgradeDone(const Player *player, const UpgradeTemplate *upgrade);
	void onScience(const Player *player, Int science);
	void onSpecialPower(const Object *source, const SpecialPowerTemplate *power);
	void onCrate(const Object *collector);
	void onGameEnd();		///< called before the game data is cleared: takes the final numbers

	// ---- for the score screen ----
	const Match &get();
	UnicodeString formatTime(UnsignedInt frame);
	UnicodeString unitClassName(Int c);
	UnicodeString prettyName(const AsciiString &internalName);
	UnicodeString templateName(const ThingTemplate *t);
}
