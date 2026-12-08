/*
**	Command & Conquer Generals Zero Hour(tm)
**	Copyright 2025 Electronic Arts Inc.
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

// TickProfile.h //////////////////////////////////////////////////////////////
// ZHO: wall-time split of the logic tick per subsystem and per update module type, for the headless
// replay benchmark (mod/bench.ps1). Only active during headless replay simulation; it measures time
// and never touches simulation state, so it cannot cause a mismatch.

#pragma once

#include "Lib/BaseType.h"

namespace TickProfile
{
	enum Section
	{
		SEC_SCRIPTS,
		SEC_TERRAIN,
		SEC_CRC,
		SEC_COMMANDS,
		SEC_OBJECT_UPDATES,
		SEC_AI,
		SEC_PATHFIND_QUEUE,	// part of SEC_AI
		SEC_PATHFIND_ZONES,	// part of SEC_PATHFIND_QUEUE: zone recalculation
		// pathfinder entry points, wherever they are called from (they can nest: closest/find call hier and build)
		SEC_PF_FIND,
		SEC_PF_CLOSEST,
		SEC_PF_ATTACK,
		SEC_PF_SAFE,
		SEC_PF_HIER,
		SEC_PF_BUILD,
		SEC_PF_OTHER,		// patchPath, getMoveAwayFromPath, findGroundPath
		SEC_PARTITION,
		SEC_PART_CELLS,			// part of SEC_PARTITION: moved objects update the cells they touch (shroud, threat, value)
		SEC_PART_COLLIDE,		// part of SEC_PARTITION: gather possible collisions
		SEC_PART_CONTACTS,		// part of SEC_PARTITION: collision test + callbacks
		SEC_CONTACT_TEST,		// part of SEC_PART_CONTACTS: exact geometry test per contact pair
		SEC_PART_SHROUD,		// part of SEC_PARTITION: pending shroud reveal undo
		SEC_PLAYERS,			// part of SEC_AI: player and AI player updates
		SEC_END_OF_FRAME,
		SEC_COUNT
	};

	enum Counter
	{
		CNT_QUEUED_PATHS,		// paths computed from the pathfind queue
		CNT_QUEUED_CELLS,		// cells examined by those paths
		CNT_ALL_CELLS,			// cells examined by every path search, queued or direct
		CNT_ZONE_CALCS,			// full zone recalculations
		CNT_LINE_CELLS,			// cells visited by the straight-line expansion towards the goal
		CNT_FOUND_PATHS,		// successful findPath searches
		CNT_FOUND_LENGTH,		// summed world length of those paths
		CNT_FOUND_STRAIGHT,		// summed straight-line distance start-goal of those paths
		CNT_FAILED_PATHS,		// findPath searches that found no path
		CNT_CONTACT_PAIRS,		// partition contact pairs tested
		CNT_COLLISIONS,			// pairs that really collide (onCollide called)
		CNT_PLACE_SPOTS,		// AI build spot tests
		CNT_FIND_CELLS,			// cells examined by findPath (incl. its hierarchical pre-pass)
		CNT_CLOSEST_CALLS,		// findClosestPath calls
		CNT_CLOSEST_CELLS,		// cells examined by findClosestPath (incl. hierarchical pre-pass)
		CNT_CLOSEST_BIG,		// findClosestPath calls that examined more than 4000 cells
		CNT_CLOSEST_NOHIER,		// findClosestPath calls without a hierarchical corridor (tunneling or no hier path)
		CNT_CLOSEST_REACHED,	// findClosestPath calls that reached the goal cell itself
		CNT_CLOSEST_FAILED,		// findClosestPath calls that returned no path
		CNT_CLOSEST_BLOCKED,	// findClosestPath calls with the blocked (stuck) flag
		CNT_CLOSEST_FALLBACK,	// findClosestPath calls made because findPath failed (AIUpdate::computePath)
		CNT_ATTACK_CELLS,		// cells examined by findAttackPath
		CNT_CLOSEST_TUNNEL,		// findClosestPath calls that started stuck (no corridor possible)
		CNT_CLOSEST_SNAPPED,	// unreachable goals moved to the nearest reachable cell before the search
		CNT_CLOSEST_CAPPED,		// findClosestPath searches stopped by the cell budget
		CNT_FIND_NOHIER,		// findPath calls whose hierarchical pre-pass found no corridor
		CNT_FIND_NOHIER_FOUND,	// findPath calls without corridor that still found a path
		CNT_FIND_NOHIER_CELLS,	// cells examined by findPath calls without corridor
		CNT_HIER_FAIL_ZONE,		// hierarchical searches refused up front: start and goal cell zones differ
		CNT_HIER_FAIL_SEARCH,	// hierarchical searches that exhausted the block graph
		CNT_HIER_START_OBST,	// ... of all hierarchical failures: start cell is an obstacle
		CNT_HIER_GOAL_OBST,		// ... of all hierarchical failures: goal cell is an obstacle
		CNT_FIND_HIER_RETRY,	// findPath corridors recovered by aiming the hierarchical pass next to an obstacle goal
		CNT_FIND_CAPPED,		// findPath searches stopped by the cell budget (caller falls back to findClosestPath)
		CNT_BLOCK_STILL,		// moving unit blocked by a unit that stands still (collision events)
		CNT_BLOCK_DEADLOCK,		// moving units blocking each other head-on
		CNT_BLOCK_STUCK,		// collisions that flag the unit as blocked-and-stuck (it repaths)
		CNT_BLOCK_SHOVE,		// idle allies asked to make way (local avoidance)
		CNT_SIDESTEP_START,		// sidestep episodes started (local avoidance)
		CNT_SIDESTEP_FRAMES,	// unit-frames spent sidestepping
		CNT_BLOCKED_REPATH,		// move-state repaths because the unit was blocked
		CNT_COUNT
	};

	extern Bool s_enabled;

	long long nowTicks();
	void addSection(Section s, long long ticks);
	void addModuleTime(Int moduleNameKey, long long ticks);
	void addCollideTime(Int moduleNameKey, long long ticks);	// onCollide per collide module type
	void addCount(Counter c, Int n);
	void noteQueuedPath(Int cells, long long ticks);	// one path from the queue: counts it and keeps the worst
	void beginTick();
	void endTick(UnsignedInt frame, float ms);	// a tick over 33 ms adds its split to the spike totals
	void resetAll();
	void printAll();	// to stdout, called by ReplaySimulation after each replay

	Int keyFor(const char* name);	// name key for addModuleTime (only call while s_enabled)

	/// Times a named piece of work into the module table (TickModules / TickWorst top items).
	class NamedScope
	{
	public:
		NamedScope(const char* name) : m_name(name), m_start(s_enabled ? nowTicks() : 0) {}
		~NamedScope() { if (s_enabled) addModuleTime(keyFor(m_name), nowTicks() - m_start); }
	private:
		const char* m_name;
		long long m_start;
	};

	class Scope
	{
	public:
		Scope(Section s) : m_section(s), m_start(s_enabled ? nowTicks() : 0) {}
		~Scope() { if (s_enabled) addSection(m_section, nowTicks() - m_start); }
	private:
		Section m_section;
		long long m_start;
	};
}

#define TICK_PROFILE(sec) TickProfile::Scope tickProfileScope_##sec(TickProfile::sec)
