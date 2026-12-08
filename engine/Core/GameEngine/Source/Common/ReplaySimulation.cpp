/*
**	Command & Conquer Generals Zero Hour(tm)
**	Copyright 2025 TheSuperHackers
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

#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "Common/ReplaySimulation.h"

#include "Common/CRCDebug.h"
#include "Common/GameEngine.h"
#include "Common/LocalFileSystem.h"
#include "Common/Recorder.h"
#include "Common/WorkerProcess.h"
#include "Common/TickProfile.h"
#include "Common/NameKeyGenerator.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"
#include "GameLogic/Module/AIUpdate.h"
#include "GameClient/GameClient.h"

#include <algorithm>
#include <map>
#include <vector>


namespace TickProfile
{
	Bool s_enabled = FALSE;
	static long long s_section[SEC_COUNT];
	static long long s_tickSection[SEC_COUNT];
	static long long s_spikeSection[SEC_COUNT];
	static long long s_count[CNT_COUNT];
	static long long s_tickCount[CNT_COUNT];
	static long long s_spikeCount[CNT_COUNT];
	static Int s_spikeTicks = 0;
	static Int s_worstPathCells = 0;
	static long long s_worstPathTicks = 0;
	static std::map<Int, long long> s_module;
	static std::map<Int, long long> s_tickModule;
	static std::map<Int, long long> s_spikeModule;
	static std::map<Int, long long> s_collide;

	// the worst ticks, with their split
	struct WorstTick
	{
		float ms;
		UnsignedInt frame;
		long long section[SEC_COUNT];
		long long count[CNT_COUNT];
		std::pair<long long, Int> top[3];
		bool operator<(const WorstTick& o) const { return ms > o.ms; }
	};
	static std::vector<WorstTick> s_worst;
	enum { WORST_KEPT = 12 };

	static const char* s_sectionNames[SEC_COUNT] = { "scripts", "terrain", "crc", "commands", "object_updates", "ai", "pathfind_queue", "pathfind_zones", "pf_find", "pf_closest", "pf_attack", "pf_safe", "pf_hier", "pf_build", "pf_other", "partition", "part_cells", "part_collide", "part_contacts", "contact_test", "part_shroud", "players", "end_of_frame" };
	static const char* s_countNames[CNT_COUNT] = { "queued_paths", "queued_cells", "all_cells", "zone_calcs", "line_cells", "found_paths", "found_length", "found_straight", "failed_paths", "contact_pairs", "collisions", "place_spots", "find_cells", "closest_calls", "closest_cells", "closest_big", "closest_nohier", "closest_reached", "closest_failed", "closest_blocked", "closest_fallback", "attack_cells", "closest_tunnel", "closest_snapped", "closest_capped", "find_nohier", "find_nohier_found", "find_nohier_cells", "hier_fail_zone", "hier_fail_search", "hier_start_obst", "hier_goal_obst", "find_hier_retry", "find_capped", "block_still", "block_deadlock", "block_stuck", "block_shove", "sidestep_start", "sidestep_frames", "blocked_repath" };

	Int keyFor(const char* name) { return (Int)TheNameKeyGenerator->nameToKey(name); }

	long long nowTicks()
	{
		LARGE_INTEGER t;
		QueryPerformanceCounter(&t);
		return t.QuadPart;
	}

	void addSection(Section s, long long ticks) { s_section[s] += ticks; s_tickSection[s] += ticks; }
	void addModuleTime(Int moduleNameKey, long long ticks) { s_module[moduleNameKey] += ticks; s_tickModule[moduleNameKey] += ticks; }
	void addCollideTime(Int moduleNameKey, long long ticks) { s_collide[moduleNameKey] += ticks; }
	void addCount(Counter c, Int n) { s_count[c] += n; s_tickCount[c] += n; }

	void noteQueuedPath(Int cells, long long ticks)
	{
		addCount(CNT_QUEUED_PATHS, 1);
		addCount(CNT_QUEUED_CELLS, cells);
		if (ticks > s_worstPathTicks)
		{
			s_worstPathTicks = ticks;
			s_worstPathCells = cells;
		}
	}

	void beginTick()
	{
		for (Int i = 0; i < SEC_COUNT; ++i)
			s_tickSection[i] = 0;
		for (Int i = 0; i < CNT_COUNT; ++i)
			s_tickCount[i] = 0;
		s_tickModule.clear();
	}

	void endTick(UnsignedInt frame, float ms)
	{
		if (ms > 1000.0f / LOGICFRAMES_PER_SECOND)
		{
			++s_spikeTicks;
			for (Int i = 0; i < SEC_COUNT; ++i)
				s_spikeSection[i] += s_tickSection[i];
			for (Int i = 0; i < CNT_COUNT; ++i)
				s_spikeCount[i] += s_tickCount[i];
			for (std::map<Int, long long>::const_iterator it = s_tickModule.begin(); it != s_tickModule.end(); ++it)
				s_spikeModule[it->first] += it->second;
		}
		if (s_worst.size() < WORST_KEPT || ms > s_worst.back().ms)
		{
			WorstTick w;
			w.ms = ms;
			w.frame = frame;
			for (Int i = 0; i < SEC_COUNT; ++i)
				w.section[i] = s_tickSection[i];
			for (Int i = 0; i < CNT_COUNT; ++i)
				w.count[i] = s_tickCount[i];
			for (Int t = 0; t < 3; ++t)
				w.top[t] = std::make_pair(0LL, 0);
			for (std::map<Int, long long>::const_iterator it = s_tickModule.begin(); it != s_tickModule.end(); ++it)
			{
				for (Int t = 0; t < 3; ++t)
				{
					if (it->second > w.top[t].first)
					{
						for (Int m = 2; m > t; --m)
							w.top[m] = w.top[m - 1];
						w.top[t] = std::make_pair(it->second, it->first);
						break;
					}
				}
			}
			s_worst.push_back(w);
			std::sort(s_worst.begin(), s_worst.end());
			if (s_worst.size() > WORST_KEPT)
				s_worst.pop_back();
		}
	}

	void resetAll()
	{
		for (Int i = 0; i < SEC_COUNT; ++i)
			s_section[i] = s_tickSection[i] = s_spikeSection[i] = 0;
		for (Int i = 0; i < CNT_COUNT; ++i)
			s_count[i] = s_tickCount[i] = s_spikeCount[i] = 0;
		s_spikeTicks = 0;
		s_worstPathCells = 0;
		s_worstPathTicks = 0;
		s_module.clear();
		s_tickModule.clear();
		s_spikeModule.clear();
		s_collide.clear();
		s_worst.clear();
	}

	static void printModules(const char* label, const std::map<Int, long long>& modules, double toMs)
	{
		// update modules by total time, top 15
		std::vector< std::pair<long long, Int> > byTime;
		for (std::map<Int, long long>::const_iterator it = modules.begin(); it != modules.end(); ++it)
			byTime.push_back(std::make_pair(it->second, it->first));
		std::sort(byTime.begin(), byTime.end());
		printf("%s", label);
		Int shown = 0;
		for (Int i = (Int)byTime.size() - 1; i >= 0 && shown < 15; --i, ++shown)
			printf(" %s=%.0f", TheNameKeyGenerator->keyToName((NameKeyType)byTime[i].second).str(), byTime[i].first * toMs);
		printf("\n");
	}

	void printAll()
	{
		LARGE_INTEGER freq;
		QueryPerformanceFrequency(&freq);
		const double toMs = 1000.0 / double(freq.QuadPart);
		printf("TickSections");
		for (Int i = 0; i < SEC_COUNT; ++i)
			printf(" %s=%.0f", s_sectionNames[i], s_section[i] * toMs);
		for (Int i = 0; i < CNT_COUNT; ++i)
			printf(" %s=%lld", s_countNames[i], s_count[i]);
		printf(" worst_path_ms=%.1f worst_path_cells=%d\n", s_worstPathTicks * toMs, s_worstPathCells);

		printf("TickSpikeSections ticks=%d", s_spikeTicks);
		for (Int i = 0; i < SEC_COUNT; ++i)
			printf(" %s=%.0f", s_sectionNames[i], s_spikeSection[i] * toMs);
		for (Int i = 0; i < CNT_COUNT; ++i)
			printf(" %s=%lld", s_countNames[i], s_spikeCount[i]);
		printf("\n");

		printModules("TickModules", s_module, toMs);
		printModules("TickSpikeModules", s_spikeModule, toMs);
		printModules("TickCollideModules", s_collide, toMs);

		for (size_t w = 0; w < s_worst.size(); ++w)
		{
			printf("TickWorst frame=%u ms=%.1f", s_worst[w].frame, s_worst[w].ms);
			for (Int i = 0; i < SEC_COUNT; ++i)
				printf(" %s=%.1f", s_sectionNames[i], s_worst[w].section[i] * toMs);
			for (Int i = 0; i < CNT_COUNT; ++i)
				printf(" %s=%lld", s_countNames[i], s_worst[w].count[i]);
			for (Int t = 0; t < 3; ++t)
				if (s_worst[w].top[t].first > 0)
					printf(" top%d=%s:%.1f", t + 1, TheNameKeyGenerator->keyToName((NameKeyType)s_worst[w].top[t].second).str(), s_worst[w].top[t].first * toMs);
			printf("\n");
		}
		fflush(stdout);
	}
}

// ZHO: movement quality for the benchmark. Every second it looks at every ground unit that follows a route
// (has a path and is not firing); a unit that moved less than 10 world units in the last 10 seconds while
// following a route counts as stuck. Read-only: it never touches simulation state.
namespace BehaviorStats
{
	struct Track { Coord3D pos; UnsignedInt sinceFrame; Bool stuck; };
	static std::map<ObjectID, Track> s_track;
	static long long s_stuckEpisodes = 0;
	static long long s_stuckUnitSeconds = 0;
	static long long s_orderedUnitSeconds = 0;
	static Int s_maxUnits = 0;

	static void reset()
	{
		s_track.clear();
		s_stuckEpisodes = s_stuckUnitSeconds = s_orderedUnitSeconds = 0;
		s_maxUnits = 0;
	}

	static void sample(UnsignedInt frame)
	{
		if (frame % LOGICFRAMES_PER_SECOND != 0)
			return;
		const UnsignedInt window = 10 * LOGICFRAMES_PER_SECOND;
		Int units = 0;
		std::map<ObjectID, Track> next;
		for (Object *obj = TheGameLogic->getFirstObject(); obj; obj = obj->getNextObject())
		{
			if (obj->isEffectivelyDead() || obj->getContainedBy() != nullptr)
				continue;
			if (!(obj->isKindOf(KINDOF_INFANTRY) || obj->isKindOf(KINDOF_VEHICLE)) || obj->isKindOf(KINDOF_AIRCRAFT)
				|| obj->isKindOf(KINDOF_DOZER) || obj->isKindOf(KINDOF_HARVESTER) || obj->isKindOf(KINDOF_STRUCTURE))
				continue;
			const AIUpdateInterface *ai = obj->getAIUpdateInterface();
			if (!ai)
				continue;
			++units;
			if (ai->getPath() == nullptr || ai->isAttacking())
				continue;	// no route to follow (idle, guarding, firing): standing still is fine
			++s_orderedUnitSeconds;
			const Coord3D& pos = *obj->getPosition();
			std::map<ObjectID, Track>::iterator it = s_track.find(obj->getID());
			Track t;
			if (it == s_track.end())
			{
				t.pos = pos; t.sinceFrame = frame; t.stuck = false;
			}
			else
			{
				t = it->second;
				const Real dx = pos.x - t.pos.x, dy = pos.y - t.pos.y;
				if (dx*dx + dy*dy > 10.0f * 10.0f)
				{
					t.pos = pos; t.sinceFrame = frame; t.stuck = false;
				}
				else if (frame - t.sinceFrame >= window)
				{
					if (!t.stuck)
						++s_stuckEpisodes;
					t.stuck = true;
					++s_stuckUnitSeconds;
				}
			}
			next[obj->getID()] = t;
		}
		s_track.swap(next);
		if (units > s_maxUnits)
			s_maxUnits = units;
	}

	static void print()
	{
		printf("TickBehavior max_ground_units=%d routed_unit_seconds=%lld stuck_episodes=%lld stuck_unit_seconds=%lld\n",
			s_maxUnits, s_orderedUnitSeconds, s_stuckEpisodes, s_stuckUnitSeconds);
		fflush(stdout);
	}
}

Bool ReplaySimulation::s_isRunning = false;
UnsignedInt ReplaySimulation::s_replayIndex = 0;
UnsignedInt ReplaySimulation::s_replayCount = 0;

namespace
{
int countProcessesRunning(const std::vector<WorkerProcess>& processes)
{
	int numProcessesRunning = 0;
	size_t i = 0;
	for (; i < processes.size(); ++i)
	{
		if (processes[i].isRunning())
			++numProcessesRunning;
	}
	return numProcessesRunning;
}

// Mod: logic tick timing for the headless benchmark (mod/bench.ps1). Measures wall time of each
// GameLogic::UPDATE call; does not touch the simulation itself.
struct TickTimer
{
	LARGE_INTEGER freq;
	std::vector<float> ms;
	// Thread CPU time per tick (QueryThreadCycleTime): not inflated when other processes compete for the
	// CPU, so runs on a busy machine stay comparable.  Cycles are turned into ms with a rate calibrated by
	// spinning (best of 3 x 50 ms).
	std::vector<float> cpuMs;
	double cyclesPerMs;
	TickTimer() : cyclesPerMs(0.0)
	{
		QueryPerformanceFrequency(&freq);
		ms.reserve(60 * 60 * LOGICFRAMES_PER_SECOND);
		cpuMs.reserve(60 * 60 * LOGICFRAMES_PER_SECOND);
		for (int k = 0; k < 3; ++k)
		{
			LARGE_INTEGER a, b;
			ULONG64 ca = 0, cb = 0;
			QueryPerformanceCounter(&a);
			QueryThreadCycleTime(GetCurrentThread(), &ca);
			do { QueryPerformanceCounter(&b); } while (double(b.QuadPart - a.QuadPart) * 1000.0 / double(freq.QuadPart) < 50.0);
			QueryThreadCycleTime(GetCurrentThread(), &cb);
			const double wallMs = double(b.QuadPart - a.QuadPart) * 1000.0 / double(freq.QuadPart);
			const double rate = double(cb - ca) / wallMs;
			if (rate > cyclesPerMs)
				cyclesPerMs = rate;
		}
		if (cyclesPerMs <= 0.0)
			cyclesPerMs = 1.0;
	}

	static void printStats(const char* tag, const char* filename, const std::vector<float>& values)
	{
		std::vector<float> sorted(values);
		std::sort(sorted.begin(), sorted.end());
		double total = 0.0;
		size_t over33 = 0;
		for (size_t i = 0; i < values.size(); ++i)
		{
			total += values[i];
			if (values[i] > 1000.0f / LOGICFRAMES_PER_SECOND)
				++over33;
		}
		const size_t n = sorted.size();
		printf("%s replay=\"%s\" ticks=%u total_ms=%.0f mean_ms=%.3f p50_ms=%.3f p95_ms=%.3f p99_ms=%.3f max_ms=%.3f over33ms=%u\n",
			tag, filename, (unsigned)n, total, total / n, sorted[n / 2], sorted[(n * 95) / 100], sorted[(n * 99) / 100], sorted[n - 1], (unsigned)over33);
	}

	void printSummary(const char* filename)
	{
		if (ms.empty())
			return;
		if (cpuMs.size() == ms.size())
		{
			printStats("TickCpuStats", filename, cpuMs);
			printf("TickCpuRate mcycles_per_ms=%.1f\n", cyclesPerMs / 1000.0);
		}
		std::vector<float> sorted(ms);
		std::sort(sorted.begin(), sorted.end());
		double total = 0.0;
		size_t over33 = 0;
		for (size_t i = 0; i < ms.size(); ++i)
		{
			total += ms[i];
			if (ms[i] > 1000.0f / LOGICFRAMES_PER_SECOND)
				++over33;
		}
		const size_t n = sorted.size();
		printf("TickStats replay=\"%s\" ticks=%u total_ms=%.0f mean_ms=%.3f p50_ms=%.3f p95_ms=%.3f p99_ms=%.3f max_ms=%.3f over33ms=%u\n",
			filename, (unsigned)n, total, total / n, sorted[n / 2], sorted[(n * 95) / 100], sorted[(n * 99) / 100], sorted[n - 1], (unsigned)over33);
		// Mean tick time per game minute, to see how ticks grow towards late game.
		const size_t perMinute = 60 * LOGICFRAMES_PER_SECOND;
		printf("TickMinutes");
		for (size_t start = 0; start < n; start += perMinute)
		{
			const size_t end = (start + perMinute < ms.size()) ? start + perMinute : ms.size();
			double sum = 0.0;
			for (size_t i = start; i < end; ++i)
				sum += ms[i];
			printf(" %.2f", sum / (end - start));
		}
		printf("\n");
		fflush(stdout);
	}
};
} // namespace

int ReplaySimulation::simulateReplaysInThisProcess(const std::vector<AsciiString> &filenames)
{
	int numErrors = 0;

	if (!TheGlobalData->m_headless)
	{
		s_isRunning = true;
		s_replayIndex = 0;
		s_replayCount = static_cast<UnsignedInt>(filenames.size());

		// If we are not in headless mode, we need to run the replay in the engine.
		for (; s_replayIndex < s_replayCount; ++s_replayIndex)
		{
			TheRecorder->playbackFile(filenames[s_replayIndex]);
			TheGameEngine->execute();
			if (TheRecorder->sawCRCMismatch())
				numErrors++;
			if (!s_isRunning)
				break;
			TheGameEngine->setQuitting(FALSE);
		}
		s_isRunning = false;
		s_replayIndex = 0;
		s_replayCount = 0;
		return numErrors != 0 ? 1 : 0;
	}
	// Note that we use printf here because this is run from cmd.
	DWORD totalStartTimeMillis = GetTickCount();
	for (size_t i = 0; i < filenames.size(); i++)
	{
		const AsciiString &filename = filenames[i];
		printf("Simulating Replay \"%s\"\n", filename.str());
		fflush(stdout);
		DWORD startTimeMillis = GetTickCount();
		if (TheRecorder->simulateReplay(filename))
		{
			UnsignedInt totalTimeSec = TheRecorder->getPlaybackFrameCount() / LOGICFRAMES_PER_SECOND;
			TickTimer tickTimer;
			TickProfile::resetAll();
			BehaviorStats::reset();
			TickProfile::s_enabled = TRUE;
			while (TheRecorder->isPlaybackInProgress())
			{
				const int progressFrameInterval = 10*60*LOGICFRAMES_PER_SECOND;
				if (TheGameLogic->getFrame() != 0 && TheGameLogic->getFrame() % progressFrameInterval == 0)
				{
					// Print progress report
					UnsignedInt gameTimeSec = TheGameLogic->getFrame() / LOGICFRAMES_PER_SECOND;
					UnsignedInt realTimeSec = (GetTickCount()-startTimeMillis) / 1000;
					printf("Elapsed Time: %02d:%02d Game Time: %02d:%02d/%02d:%02d\n",
							realTimeSec/60, realTimeSec%60, gameTimeSec/60, gameTimeSec%60, totalTimeSec/60, totalTimeSec%60);
					fflush(stdout);
				}
				LARGE_INTEGER tickStart, tickEnd;
				const UnsignedInt tickFrame = TheGameLogic->getFrame();
				ULONG64 cyclesStart = 0, cyclesEnd = 0;
				TickProfile::beginTick();
				QueryThreadCycleTime(GetCurrentThread(), &cyclesStart);
				QueryPerformanceCounter(&tickStart);
				TheGameLogic->UPDATE();
				QueryPerformanceCounter(&tickEnd);
				QueryThreadCycleTime(GetCurrentThread(), &cyclesEnd);
				const float tickMs = static_cast<float>(double(tickEnd.QuadPart - tickStart.QuadPart) * 1000.0 / double(tickTimer.freq.QuadPart));
				tickTimer.ms.push_back(tickMs);
				tickTimer.cpuMs.push_back(static_cast<float>(double(cyclesEnd - cyclesStart) / tickTimer.cyclesPerMs));
				TickProfile::endTick(tickFrame, tickMs);
				BehaviorStats::sample(tickFrame);
				if (TheRecorder->sawCRCMismatch())
				{
					numErrors++;
					break;
				}
			}
			TickProfile::s_enabled = FALSE;
			tickTimer.printSummary(filename.str());
			TickProfile::printAll();
			BehaviorStats::print();
			UnsignedInt gameTimeSec = TheGameLogic->getFrame() / LOGICFRAMES_PER_SECOND;
			UnsignedInt realTimeSec = (GetTickCount()-startTimeMillis) / 1000;
			printf("Elapsed Time: %02d:%02d Game Time: %02d:%02d/%02d:%02d\n",
					realTimeSec/60, realTimeSec%60, gameTimeSec/60, gameTimeSec%60, totalTimeSec/60, totalTimeSec%60);
			fflush(stdout);
		}
		else
		{
			printf("Cannot open replay\n");
			numErrors++;
		}
	}
	if (filenames.size() > 1)
	{
		printf("Simulation of all replays completed. Errors occurred: %d\n", numErrors);

		UnsignedInt realTime = (GetTickCount()-totalStartTimeMillis) / 1000;
		printf("Total Time: %d:%02d:%02d\n", realTime/60/60, realTime/60%60, realTime%60);
		fflush(stdout);
	}

	return numErrors != 0 ? 1 : 0;
}

int ReplaySimulation::simulateReplaysInWorkerProcesses(const std::vector<AsciiString> &filenames, int maxProcesses)
{
	DWORD totalStartTimeMillis = GetTickCount();

	WideChar exePath[1024];
	GetModuleFileNameW(nullptr, exePath, ARRAY_SIZE(exePath));

	std::vector<WorkerProcess> processes;
	int filenamePositionStarted = 0;
	int filenamePositionDone = 0;
	int numErrors = 0;

	while (true)
	{
		int i;
		for (i = 0; i < processes.size(); i++)
			processes[i].update();

		// Get result of finished processes and print output in order
		while (!processes.empty())
		{
			if (!processes[0].isDone())
				break;
			AsciiString stdOutput = processes[0].getStdOutput();
			printf("%d/%d %s", filenamePositionDone+1, (int)filenames.size(), stdOutput.str());
			DWORD exitcode = processes[0].getExitCode();
			if (exitcode != 0)
				printf("Error!\n");
			fflush(stdout);
			numErrors += exitcode == 0 ? 0 : 1;
			processes.erase(processes.begin());
			filenamePositionDone++;
		}

		int numProcessesRunning = countProcessesRunning(processes);

		// Add new processes when we are below the limit and there are replays left
		while (numProcessesRunning < maxProcesses && filenamePositionStarted < filenames.size())
		{
			UnicodeString filenameWide;
			filenameWide.translate(filenames[filenamePositionStarted]);
			UnicodeString command;
			// Pass -useCwd, so that the worker keeps the working directory that it inherits from this process.
			command.format(L"\"%s\"%s%s%s -useCwd -replay \"%s\"",
				exePath,
				TheGlobalData->m_windowed ? L" -win" : L"",
				TheGlobalData->m_headless ? L" -headless" : L"",
				TheDebugIgnoreReplaySyncErrors ? L" -ignoreReplaySyncErrors" : L"",
				filenameWide.str());

			processes.push_back(WorkerProcess());
			processes.back().startProcess(command);

			filenamePositionStarted++;
			numProcessesRunning++;
		}

		if (processes.empty())
			break;

		// Don't waste CPU here, our workers need every bit of CPU time they can get
		Sleep(100);
	}

	DEBUG_ASSERTCRASH(filenamePositionStarted == filenames.size(), ("inconsistent file position 1"));
	DEBUG_ASSERTCRASH(filenamePositionDone == filenames.size(), ("inconsistent file position 2"));

	printf("Simulation of all replays completed. Errors occurred: %d\n", numErrors);

	UnsignedInt realTime = (GetTickCount()-totalStartTimeMillis) / 1000;
	printf("Total Wall Time: %d:%02d:%02d\n", realTime/60/60, realTime/60%60, realTime%60);
	fflush(stdout);

	return numErrors != 0 ? 1 : 0;
}

std::vector<AsciiString> ReplaySimulation::resolveFilenameWildcards(const std::vector<AsciiString> &filenames)
{
	// If some filename contains wildcards, search for actual filenames.
	// Note that we cannot do this in parseReplay because we require TheLocalFileSystem initialized.
	std::vector<AsciiString> filenamesResolved;
	for (std::vector<AsciiString>::const_iterator filename = filenames.begin(); filename != filenames.end(); ++filename)
	{
		if (filename->find('*') || filename->find('?'))
		{
			// An absolute path is searched as is, a relative path is searched in the replay directory.
			AsciiString dir1 = isAbsolutePath(filename->str()) ? AsciiString::TheEmptyString : TheRecorder->getReplayDir();
			AsciiString dir2 = *filename;
			AsciiString wildcard = *filename;
			{
				int len = dir2.getLength();
				while (len)
				{
					char c = dir2.getCharAt(len-1);
					if (isPathSeparator(c))
					{
						wildcard.set(wildcard.str()+dir2.getLength());
						break;
					}
					dir2.removeLastChar();
					len--;
				}
			}

			FilenameList files;
			TheLocalFileSystem->getFileListInDirectory(dir2.str(), dir1.str(), wildcard, files, FALSE);
			for (FilenameList::iterator it = files.begin(); it != files.end(); ++it)
			{
				AsciiString file;
				file.set(it->str() + dir1.getLength());
				filenamesResolved.push_back(file);
			}
		}
		else
			filenamesResolved.push_back(*filename);
	}
	return filenamesResolved;
}

int ReplaySimulation::simulateReplays(const std::vector<AsciiString> &filenames, int maxProcesses)
{
	std::vector<AsciiString> filenamesResolved = resolveFilenameWildcards(filenames);
	if (maxProcesses == SIMULATE_REPLAYS_SEQUENTIAL)
		return simulateReplaysInThisProcess(filenamesResolved);
	else
		return simulateReplaysInWorkerProcesses(filenamesResolved, maxProcesses);
}
