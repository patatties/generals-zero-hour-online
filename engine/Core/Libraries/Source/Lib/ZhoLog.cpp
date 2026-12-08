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

// GZHO @feature Release log, see Lib/ZhoLog.h.

#include <windows.h>
#include <shlobj.h>
#include <share.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <Lib/ZhoLog.h>

static volatile LONG s_level = -1;      // -1: not read yet
static INIT_ONCE s_once = INIT_ONCE_STATIC_INIT;
static CRITICAL_SECTION s_lock;
static FILE *s_file;
static char s_name[MAX_PATH];
static DWORD s_start;

static void makeDirs(const char *dir)
{
	char p[MAX_PATH];
	strncpy(p, dir, sizeof(p) - 1);
	p[sizeof(p) - 1] = 0;
	for (char *s = p + 3; *s; ++s)
	{
		if (*s == '\\' || *s == '/')
		{
			char c = *s;
			*s = 0;
			CreateDirectoryA(p, nullptr);
			*s = c;
		}
	}
	CreateDirectoryA(p, nullptr);
}

static void logDir(char *dir, size_t size)
{
	char v[MAX_PATH];
	DWORD n = GetEnvironmentVariableA("ZHO_LOG_DIR", v, sizeof(v));
	if (n && n < sizeof(v))
	{
		_snprintf(dir, size, "%s", v);
		dir[size - 1] = 0;
		return;
	}
	n = GetEnvironmentVariableA("ZHO_USERDATA", v, sizeof(v));
	if (n && n < sizeof(v))
	{
		size_t l = strlen(v);
		_snprintf(dir, size, "%s%sLogs", v, (l && v[l - 1] == '\\') ? "" : "\\");
		dir[size - 1] = 0;
		return;
	}
	char docs[MAX_PATH];
	if (SHGetFolderPathA(nullptr, CSIDL_PERSONAL, nullptr, 0, docs) == S_OK)
		_snprintf(dir, size, "%s\\My Games\\Command and Conquer Generals Zero Hour\\Logs", docs);
	else
		dir[0] = 0;
	dir[size - 1] = 0;
}

static BOOL CALLBACK initLog(PINIT_ONCE, PVOID, PVOID *)
{
	InitializeCriticalSection(&s_lock);
	s_start = GetTickCount();

	LONG level = ZHO_LOG_NORMAL;
	char v[16];
	DWORD n = GetEnvironmentVariableA("ZHO_LOG_LEVEL", v, sizeof(v));
	if (n && n < sizeof(v))
		level = atoi(v);
	if (level < ZHO_LOG_OFF) level = ZHO_LOG_OFF;
	if (level > ZHO_LOG_DETAIL) level = ZHO_LOG_DETAIL;

	if (level > ZHO_LOG_OFF)
	{
		char dir[MAX_PATH];
		logDir(dir, sizeof(dir));
		if (dir[0])
		{
			makeDirs(dir);
			char prev[MAX_PATH];
			_snprintf(s_name, sizeof(s_name), "%s\\game.log", dir);
			_snprintf(prev, sizeof(prev), "%s\\game-prev.log", dir);
			s_name[sizeof(s_name) - 1] = 0;
			prev[sizeof(prev) - 1] = 0;
			// keep the last run; another game running at the same time holds game.log, then this one gets its own
			FILE *probe = _fsopen(s_name, "a", _SH_DENYWR);
			if (probe)
			{
				fclose(probe);
				MoveFileExA(s_name, prev, MOVEFILE_REPLACE_EXISTING);
				s_file = _fsopen(s_name, "w", _SH_DENYWR);
			}
			if (!s_file)
			{
				_snprintf(s_name, sizeof(s_name), "%s\\game-%lu.log", dir, GetCurrentProcessId());
				s_name[sizeof(s_name) - 1] = 0;
				s_file = _fsopen(s_name, "w", _SH_DENYWR);
			}
			if (!s_file)
				s_name[0] = 0;
		}
	}
	if (!s_file)
		level = ZHO_LOG_OFF;
	InterlockedExchange(&s_level, level);

	if (s_file)
	{
		SYSTEMTIME t;
		GetLocalTime(&t);
		char comp[64] = "";
		DWORD cl = sizeof(comp);
		GetComputerNameA(comp, &cl);
		fprintf(s_file, "Zero Hour Online game log, level %ld, %04d-%02d-%02d, pc %s, pid %lu\n",
			level, t.wYear, t.wMonth, t.wDay, comp, GetCurrentProcessId());
		fflush(s_file);
	}
	return TRUE;
}

extern "C" int ZhoLogLevel(void)
{
	LONG level = s_level;
	if (level < 0)
	{
		InitOnceExecuteOnce(&s_once, initLog, nullptr, nullptr);
		level = s_level;
	}
	return (int)level;
}

extern "C" const char *ZhoLogFileName(void)
{
	ZhoLogLevel();
	return s_name;
}

extern "C" void ZhoLogWrite(const char *format, ...)
{
	if (ZhoLogLevel() <= ZHO_LOG_OFF || !s_file)
		return;
	char line[1024];
	va_list args;
	va_start(args, format);
	int n = _vsnprintf(line, sizeof(line) - 1, format, args);
	va_end(args);
	if (n < 0 || n >= (int)sizeof(line) - 1)
		n = (int)sizeof(line) - 2;
	line[n] = 0;
	while (n > 0 && (line[n - 1] == '\n' || line[n - 1] == '\r'))
		line[--n] = 0;

	SYSTEMTIME t;
	GetLocalTime(&t);
	EnterCriticalSection(&s_lock);
	fprintf(s_file, "%02d:%02d:%02d.%03d %7lu [%5lu] %s\n", t.wHour, t.wMinute, t.wSecond, t.wMilliseconds,
		GetTickCount() - s_start, GetCurrentThreadId(), line);
	fflush(s_file);
	LeaveCriticalSection(&s_lock);
}
