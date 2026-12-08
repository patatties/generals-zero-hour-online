// ZhoRealUnits.h: the pre-launcher's "Real-units" switch (ZHO mod).
//
// The realism models (tools/realism: generated look-alikes of real vehicles, same bones, no INI) are used only
// when the game runs with ZHO_REALISM=1 (set by the pre-launcher) or with -realUnits on the command line. Off,
// zh-content-realism*.pak (one-file exe) and RealismMod.big (a normal install) are not mounted at all, so the
// game reads exactly the files it read before. Visual only either way: the simulation never sees models.

#pragma once

#include <windows.h>
#include <string.h>
#include <ctype.h>

inline bool zhoRealUnits()
{
	static int s_on = -1;
	if (s_on < 0)
	{
		char env[8] = "";
		GetEnvironmentVariableA("ZHO_REALISM", env, sizeof(env));
		s_on = (env[0] == '1' && env[1] == 0) ? 1 : 0;
		const char *cmd = GetCommandLineA();
		static const char flag[] = "-realunits";
		const size_t n = sizeof(flag) - 1;
		for (const char *p = cmd; !s_on && p && *p; ++p)
		{
			if ((p != cmd && p[-1] != ' ' && p[-1] != '\t') || _strnicmp(p, flag, n) != 0)
				continue;
			const char c = p[n];
			if (c == 0 || c == ' ' || c == '\t' || c == '"')
				s_on = 1;
		}
	}
	return s_on == 1;
}

/// a realism content pak of the one-file exe: zh-content-realism*.pak (any folder)
inline bool zhoIsRealUnitsPak(const char *path)
{
	const char *leaf = path;
	for (const char *p = path; *p; ++p)
		if (*p == '\\' || *p == '/')
			leaf = p + 1;
	return _strnicmp(leaf, "zh-content-realism", 18) == 0;
}
