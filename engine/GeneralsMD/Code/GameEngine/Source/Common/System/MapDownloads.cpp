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

// MapDownloads.cpp - Zero Hour Online: starts and stops the background map download. See MapDownloads.h.

#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "Common/MapDownloads.h"
#include "Common/MapDownloadsCore.h"
#include "Common/LocalFileSystem.h"
#include "Common/GlobalData.h"
#include "Common/file.h"

#include <windows.h>
#include <stdio.h>
#include <string.h>
#include <string>
#include <vector>

namespace
{
	struct Job
	{
		ZhoMaps::Manifest manifest;
		ZhoMaps::Settings settings;
		std::string versionPath;
	};

	HANDLE s_thread = nullptr;
	volatile long s_abort = 0;
	CRITICAL_SECTION s_logLock;
	std::string s_logPath;

	/// Appends a line to <user data>bundled-maps.log (Win32 only: also used on the download thread).
	void logLine(const char *line)
	{
		EnterCriticalSection(&s_logLock);
		HANDLE h = CreateFileA(s_logPath.c_str(), FILE_APPEND_DATA, FILE_SHARE_READ, nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
		if (h != INVALID_HANDLE_VALUE)
		{
			SYSTEMTIME t;
			GetLocalTime(&t);
			char text[1200];
			int n = _snprintf(text, sizeof(text) - 3, "%04d-%02d-%02d %02d:%02d:%02d %s", t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond, line);
			if (n < 0)
				n = (int)sizeof(text) - 3;
			text[n++] = '\r';
			text[n++] = '\n';
			DWORD written = 0;
			WriteFile(h, text, (DWORD)n, &written, nullptr);
			CloseHandle(h);
		}
		LeaveCriticalSection(&s_logLock);
	}

	std::string readDiskVersion(const std::string &path)
	{
		char buf[128] = "";
		HANDLE h = CreateFileA(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
		if (h == INVALID_HANDLE_VALUE)
			return std::string();
		DWORD got = 0;
		ReadFile(h, buf, sizeof(buf) - 1, &got, nullptr);
		CloseHandle(h);
		buf[got] = 0;
		std::string v(buf);
		size_t end = v.find_first_of("\r\n");
		if (end != std::string::npos)
			v.erase(end);
		while (!v.empty() && v[v.size() - 1] == ' ')
			v.erase(v.size() - 1);
		return v;
	}

	/// A file from the game's file system (pak or disk) as text; empty if there is none.
	std::string readGameFile(const AsciiString &path)
	{
		File *file = TheLocalFileSystem->openFile(path.str(), File::READ | File::BINARY);
		if (!file)
			return std::string();
		std::string text;
		char buf[4096];
		for (;;)
		{
			Int n = file->read(buf, sizeof(buf));
			if (n <= 0)
				break;
			text.append(buf, n);
			if (text.size() > 4 * 1024 * 1024)
				break;
		}
		file->close();
		return text;
	}

	DWORD WINAPI downloadThread(LPVOID param)
	{
		Job *job = (Job *)param;
		if (ZhoMaps::fetchMissingMaps(job->manifest, job->settings) && s_abort == 0)
		{
			// every map of the mapset is there: remember the version (written aside, then moved over the old one)
			std::string part = job->versionPath + ".part";
			HANDLE h = CreateFileA(part.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
			if (h != INVALID_HANDLE_VALUE)
			{
				DWORD written = 0;
				BOOL ok = WriteFile(h, job->manifest.mapset.c_str(), (DWORD)job->manifest.mapset.size(), &written, nullptr);
				CloseHandle(h);
				if (ok && MoveFileExA(part.c_str(), job->versionPath.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
				{
					std::string line = "mapset " + job->manifest.mapset + " complete";
					logLine(line.c_str());
				}
				else
					DeleteFileA(part.c_str());
			}
		}
		delete job;
		return 0;
	}
}

void StartMapDownloads(const AsciiString &sourceDirIn, const AsciiString &userDataDirIn)
{
	if (s_thread != nullptr || TheLocalFileSystem == nullptr || userDataDirIn.isEmpty())
		return;

	char env[16] = "";
	if (GetEnvironmentVariableA("ZHO_NO_MAP_DOWNLOAD", env, sizeof(env)) && strcmp(env, "0") != 0)
		return;
	// headless runs (replay benchmarks, often many processes at once) never download, except in our own tests
	if (TheGlobalData != nullptr && TheGlobalData->m_headless && !GetEnvironmentVariableA("ZHO_TEST", env, sizeof(env)))
		return;

	std::string sourceDir = sourceDirIn.str();
	if (!sourceDir.empty() && sourceDir[sourceDir.size() - 1] != '\\')
		sourceDir += '\\';
	std::string userDataDir = userDataDirIn.str();
	if (!userDataDir.empty() && userDataDir[userDataDir.size() - 1] != '\\' && userDataDir[userDataDir.size() - 1] != '/')
		userDataDir += '\\';

	const std::string text = readGameFile(AsciiString((sourceDir + "maps.sources").c_str()));
	if (text.empty())
		return;   // this build carries no map sources

	static bool logReady = false;
	if (!logReady)
	{
		InitializeCriticalSection(&s_logLock);
		logReady = true;
	}
	s_logPath = userDataDir + "bundled-maps.log";

	Job *job = new Job;
	std::string error;
	if (!ZhoMaps::parseManifest(text.data(), text.size(), job->manifest, error))
	{
		logLine(("maps.sources: " + error + "; no downloads").c_str());
		delete job;
		return;
	}

	job->versionPath = userDataDir + "bundled-maps.version";
	const std::string installed = readDiskVersion(job->versionPath);
	if (ZhoMaps::compareVersions(job->manifest.mapset, installed) <= 0)
	{
		delete job;
		return;   // up to date
	}
	// The maps inside this exe come first: when their install did not finish (InstallBundledMaps retries next
	// start), wait with downloads too.
	const std::string exeMapset = readGameFile(AsciiString((sourceDir + "bundled-maps.version").c_str()));
	if (!exeMapset.empty() && ZhoMaps::compareVersions(installed, exeMapset.substr(0, exeMapset.find_first_of("\r\n"))) < 0)
	{
		delete job;
		return;
	}

	job->settings.userDataDir = userDataDir;
	job->settings.log = logLine;
	job->settings.abort = &s_abort;
	job->settings.timeoutMs = 30000;
	job->settings.attemptsPerUrl = 2;

	logLine(("mapset " + job->manifest.mapset + " is newer than the installed " + (installed.empty() ? std::string("none") : installed) +
		": checking for missing maps in the background").c_str());
	s_abort = 0;
	s_thread = CreateThread(nullptr, 0, downloadThread, job, 0, nullptr);
	if (s_thread == nullptr)
		delete job;
	else
		SetThreadPriority(s_thread, THREAD_PRIORITY_BELOW_NORMAL);
}

void StopMapDownloads()
{
	if (s_thread == nullptr)
		return;
	InterlockedExchange(&s_abort, 1);
	ZhoMaps::cancelDownloads();
	WaitForSingleObject(s_thread, 10000);
	CloseHandle(s_thread);
	s_thread = nullptr;
}
