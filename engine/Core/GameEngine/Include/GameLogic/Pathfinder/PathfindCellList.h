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

#pragma once

#include "Common/GameDefines.h"
#include <vector>

class PathfindCell;
class PathfindCellInfo;

// ZHO: with the fixed pathfinder the open list is a binary heap instead of a sorted linked list. Insert and
// remove cost O(log n) instead of O(n). The heap orders by the same rule as the sorted list (total cost,
// then greater cost so far, then insertion order), so the pathfinder pops cells in exactly the same order
// and finds the same paths: the simulation does not change.
#define PATHFIND_OPEN_HEAP (!RETAIL_COMPATIBLE_PATHFINDING)

// TheSuperHackers @info The PathfindCellList class acts as a new management class for the pathfindcell open and closed lists
class PathfindCellList
{
	friend class PathfindCell;

public:
	PathfindCellList() : m_head(nullptr), m_tail(nullptr), m_heapSeq(0) {}

#if RETAIL_COMPATIBLE_PATHFINDING
	void reset(PathfindCell* newHead = nullptr) { m_head = newHead; m_tail = nullptr; }
#else
	void reset() { m_head = nullptr; m_tail = nullptr; m_heap.clear(); m_heapSeq = 0; }
#endif

	PathfindCell* getHead() const { return m_head; }

	Bool empty() const { return m_head == nullptr; }

	Bool canReverseSort(PathfindCell& currentCell) const;

private:
	PathfindCell* m_head;
	PathfindCell* m_tail;

	// open list heap (PATHFIND_OPEN_HEAP); m_head always points at the heap top
	std::vector<PathfindCellInfo*> m_heap;
	UnsignedInt m_heapSeq;
};
