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
		SEC_PARTITION,
		SEC_END_OF_FRAME,
		SEC_COUNT
	};

	extern Bool s_enabled;

	long long nowTicks();
	void addSection(Section s, long long ticks);
	void addModuleTime(Int moduleNameKey, long long ticks);
	void resetAll();
	void printAll();	// to stdout, called by ReplaySimulation after each replay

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
