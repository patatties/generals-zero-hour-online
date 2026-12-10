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

// ZhoPak.cpp - Zero Hour Online: the game's files read straight from generals.exe. See ZhoPak.h.

#include <windows.h>
#include <stdio.h>
#include <stdarg.h>
#include <ctype.h>
#include <string>
#include <vector>
#include <unordered_map>

#include "Common/AsciiString.h"
#include "Common/GameMemory.h"
#include "Common/File.h"
#include "Common/RAMFile.h"
#include "Win32Device/Common/ZhoPak.h"
#include "Common/ZhoRealUnits.h"
#include "Compression.h"

#include "zhopak.h"   // mod/pak: the format, shared with the launcher

//-------------------------------------------------------------------------------------------------
// the mounted paks
//-------------------------------------------------------------------------------------------------

namespace
{
	struct Source
	{
		HANDLE handle;
		FILETIME time;
	};

	struct Entry
	{
		Int source;
		UnsignedInt64 offset;
		UnsignedInt64 size;
		std::string name;       ///< as packed (original case), relative to the game folder
		Bool compressed;        ///< an HD texture packed as <name>.zl: CompressionManager data ("ZL9" + size + zlib)
	};

	std::vector<Source> s_sources;
	std::unordered_map<std::string, Entry> s_entries;   ///< key: lower case name
	std::string s_cwd;                                    ///< lower case, ends with '\'
	Bool s_initialized = FALSE;
	FILE *s_log = nullptr;
	CRITICAL_SECTION s_logLock;

	std::string lower(const std::string &s)
	{
		std::string r = s;
		for (size_t i = 0; i < r.size(); ++i)
			r[i] = (char)tolower((unsigned char)r[i]);
		return r;
	}

	/// the pak key of a path: lower case, backslashes, relative to the game folder. FALSE: not inside the game folder
	Bool normalize(const char *path, std::string &key)
	{
		std::string p = path ? path : "";
		for (size_t i = 0; i < p.size(); ++i)
			if (p[i] == '/')
				p[i] = '\\';
		p = lower(p);
		Bool absolute = (p.size() >= 2 && p[1] == ':') || (p.size() >= 2 && p[0] == '\\' && p[1] == '\\');
		if (absolute)
		{
			if (s_cwd.empty() || p.compare(0, s_cwd.size(), s_cwd) != 0)
				return FALSE;
			p.erase(0, s_cwd.size());
		}
		// ".\" and doubled separators
		std::string out;
		out.reserve(p.size());
		size_t i = 0;
		while (i < p.size())
		{
			if (p[i] == '\\' && (out.empty() || out[out.size() - 1] == '\\')) { ++i; continue; }
			if (p[i] == '.' && (out.empty() || out[out.size() - 1] == '\\') && (i + 1 == p.size() || p[i + 1] == '\\')) { i += 2; continue; }
			out += p[i++];
		}
		key = out;
		return TRUE;
	}

	const Entry *lookup(const char *path)
	{
		if (!s_initialized)
			ZhoPak::init();
		if (s_entries.empty())
			return nullptr;
		std::string key;
		if (!normalize(path, key) || key.empty())
			return nullptr;
		std::unordered_map<std::string, Entry>::const_iterator it = s_entries.find(key);
		return it == s_entries.end() ? nullptr : &it->second;
	}

	Bool readAt(HANDLE h, UnsignedInt64 offset, void *buffer, DWORD bytes)
	{
		OVERLAPPED ov;
		memset(&ov, 0, sizeof(ov));
		ov.Offset = (DWORD)offset;
		ov.OffsetHigh = (DWORD)(offset >> 32);
		DWORD got = 0;
		return ReadFile(h, buffer, bytes, &got, &ov) && got == bytes;
	}

	/// adds one pak's entries; names already mounted (from the overlay) win
	void mount(const char *path, Bool modOnly)
	{
		HANDLE h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, FILE_FLAG_RANDOM_ACCESS, nullptr);
		if (h == INVALID_HANDLE_VALUE)
		{
			ZhoPak::log("cannot open pak %s (error %lu)", path, GetLastError());
			return;
		}
		LARGE_INTEGER size;
		zho_pak_footer ft;
		if (!GetFileSizeEx(h, &size) || (UnsignedInt64)size.QuadPart < sizeof(ft)
			|| !readAt(h, size.QuadPart - sizeof(ft), &ft, sizeof(ft)) || memcmp(ft.magic, ZHO_PAK_MAGIC, 8) != 0
			|| ft.entries + (UnsignedInt64)ft.count * sizeof(zho_pak_entry) + sizeof(ft) != (UnsignedInt64)size.QuadPart)
		{
			ZhoPak::log("%s is not a zho pak", path);
			CloseHandle(h);
			return;
		}
		std::vector<zho_pak_entry> table(ft.count);
		if (ft.count && !readAt(h, ft.entries, &table[0], (DWORD)(ft.count * sizeof(zho_pak_entry))))
		{
			ZhoPak::log("%s: cannot read the entry table", path);
			CloseHandle(h);
			return;
		}
		Source src;
		src.handle = h;
		GetFileTime(h, nullptr, nullptr, &src.time);
		Int index = (Int)s_sources.size();
		s_sources.push_back(src);
		ft.version[sizeof(ft.version) - 1] = 0;
		Int added = 0;
		for (UnsignedInt i = 0; i < ft.count; ++i)
		{
			const zho_pak_entry &e = table[i];
			if (modOnly && !(e.flags & ZHO_PAK_MOD))
				continue;
			if (e.name_len == 0 || e.name_len >= MAX_PATH || e.data_off + e.size > ft.entries)
				continue;
			char name[MAX_PATH];
			if (!readAt(h, e.name_off, name, e.name_len))
				continue;
			name[e.name_len] = 0;
			std::string key = lower(name);
			if (s_entries.find(key) != s_entries.end())
				continue;
			Entry entry;
			entry.source = index;
			entry.offset = e.data_off;
			entry.size = e.size;
			entry.name = name;
			entry.compressed = FALSE;
			s_entries[key] = entry;
			++added;
		}
		ZhoPak::log("mounted %s: version %s, %d of %u files", path, ft.version, added, ft.count);
	}

	/// case-insensitive * and ? match
	Bool wildMatch(const char *pattern, const char *name)
	{
		const char *star = nullptr, *resume = nullptr;
		while (*name)
		{
			if (*pattern == '*') { star = pattern++; resume = name; continue; }
			if (*pattern == '?' || tolower((unsigned char)*pattern) == tolower((unsigned char)*name)) { ++pattern; ++name; continue; }
			if (star) { pattern = star + 1; name = ++resume; continue; }
			return FALSE;
		}
		while (*pattern == '*')
			++pattern;
		return *pattern == 0;
	}

	/// The HD textures (mod/hdtex) are packed as HDTextures\Art\Textures\x.dds etc. Unless ZHO_HDTEX is "0" (the
	/// pre-launcher's "HD textures" switch), each is also found under its normal name, so the game loads it in
	/// place of EA's: a loose Art\Textures\x.dds wins over the one in the .big, and over x.tga (the texture loader
	/// tries .dds first). A loose file that is already there (a bundled map's own art) is left as it is.
	/// Aliases every key under prefix (lower case, ends with '\') to the same key without it, unless enabled is
	/// false or a file of that name is already there. packed: how many keys carry the prefix. Returns the aliases.
	Int aliasPrefix(const char *prefix, Bool enabled, Int *packed)
	{
		const size_t prefixLen = strlen(prefix);
		std::vector<std::pair<std::string, Entry> > aliases;
		*packed = 0;
		for (std::unordered_map<std::string, Entry>::const_iterator it = s_entries.begin(); it != s_entries.end(); ++it)
		{
			if (it->first.compare(0, prefixLen, prefix) != 0)
				continue;
			++*packed;
			std::string key = it->first.substr(prefixLen);
			Entry e = it->second;
			e.name = e.name.substr(prefixLen);
			// may be packed compressed like the HD textures (<name>.zl)
			if (key.size() > 3 && key.compare(key.size() - 3, 3, ".zl") == 0)
			{
				key.erase(key.size() - 3);
				e.name.erase(e.name.size() - 3);
				e.compressed = TRUE;
			}
			if (!enabled || key.empty() || s_entries.find(key) != s_entries.end())
				continue;
			aliases.push_back(std::make_pair(key, e));
		}
		for (size_t i = 0; i < aliases.size(); ++i)
			s_entries[aliases[i].first] = aliases[i].second;
		return (Int)aliases.size();
	}

	Int s_hdTerrainAliases = 0;
	Int s_hdTerrainScale = 0;

	/// HD terrain tiles (Art\Terrain\x.tga at twice EA's size) are packed as HDTerrain\Art\Terrain\x.tga. Like the
	/// HD textures, unless ZHO_HDTEX is "0" each is also found under its normal name, in place of EA's (a loose
	/// file that is already there is left as it is). The terrain renderer (W3DDevice TileData) then lays its tiles
	/// out at 128 texels per cell instead of 64 when at least one is in use (ZhoPak::hdTerrainCount).
	/// HDTerrain4\Art\Terrain\x.tga are the same tiles at four times EA's size (256 texels per cell); when a pak
	/// has those, they are used and HDTerrain\ is not (an exe that predates them ignores that prefix).
	void useHdTerrain()
	{
		char env[16] = "";
		GetEnvironmentVariableA("ZHO_HDTEX", env, sizeof(env));
		Bool enabled = !(env[0] == '0' && env[1] == 0);
		Int packed = 0;
		s_hdTerrainScale = 4;
		s_hdTerrainAliases = aliasPrefix("hdterrain4\\", enabled, &packed);
		if (packed == 0) {
			s_hdTerrainScale = 2;
			s_hdTerrainAliases = aliasPrefix("hdterrain\\", enabled, &packed);
		}
		if (packed)
			ZhoPak::log("HD terrain: %s, %d packed at %dx, %d in use (ZHO_HDTEX=%s)", enabled ? "on" : "off", packed, s_hdTerrainScale, s_hdTerrainAliases, env[0] ? env : "unset");
		if (s_hdTerrainAliases == 0)
			s_hdTerrainScale = 1;
	}

	void useHdTextures()
	{
		static const char prefix[] = "hdtextures\\";
		const size_t prefixLen = sizeof(prefix) - 1;
		char env[16] = "";
		GetEnvironmentVariableA("ZHO_HDTEX", env, sizeof(env));
		Bool enabled = !(env[0] == '0' && env[1] == 0);
		std::vector<std::pair<std::string, Entry> > aliases;
		Int packed = 0;
		for (std::unordered_map<std::string, Entry>::const_iterator it = s_entries.begin(); it != s_entries.end(); ++it)
		{
			if (it->first.compare(0, prefixLen, prefix) != 0)
				continue;
			++packed;
			std::string key = it->first.substr(prefixLen);
			Entry e = it->second;
			e.name = e.name.substr(prefixLen);
			// packed compressed (mod/hdtex: the one-file exe must stay under the 4 GB Windows runs)
			if (key.size() > 3 && key.compare(key.size() - 3, 3, ".zl") == 0)
			{
				key.erase(key.size() - 3);
				e.name.erase(e.name.size() - 3);
				e.compressed = TRUE;
			}
			if (!enabled || key.empty() || s_entries.find(key) != s_entries.end())
				continue;
			aliases.push_back(std::make_pair(key, e));
		}
		for (size_t i = 0; i < aliases.size(); ++i)
			s_entries[aliases[i].first] = aliases[i].second;
		ZhoPak::log("HD textures: %s, %d packed, %d in use (ZHO_HDTEX=%s)", enabled ? "on" : "off", packed, (Int)aliases.size(), env[0] ? env : "unset");
	}
}

//-------------------------------------------------------------------------------------------------
// ZhoPakFile: a read-only window on one pak entry
//-------------------------------------------------------------------------------------------------

class ZhoPakFile : public File
{
	MEMORY_POOL_GLUE_WITH_USERLOOKUP_CREATE(ZhoPakFile, "ZhoPakFile")

public:
	ZhoPakFile() : m_handle(INVALID_HANDLE_VALUE), m_base(0), m_size(0), m_pos(0), m_buf(nullptr), m_bufStart(0), m_bufLen(0), m_memory(FALSE) {}

	Bool openEntry(const Char *filename, HANDLE handle, UnsignedInt64 base, UnsignedInt64 size)
	{
		if (size > 0x7fffffff || !File::open(filename, File::READ | File::BINARY))
			return FALSE;
		m_handle = handle;
		m_base = base;
		m_size = (Int)size;
		m_pos = 0;
		return TRUE;
	}

	/// a compressed entry (HD textures): unpacked whole into the buffer, then read from memory
	Bool openCompressed(const Char *filename, HANDLE handle, UnsignedInt64 base, UnsignedInt64 size)
	{
		if (size < 8 || size > 0x7fffffff || !File::open(filename, File::READ | File::BINARY))
			return FALSE;
		std::vector<char> packed((size_t)size);
		Int original = 0;
		if (readAt(handle, base, &packed[0], (DWORD)size))
			original = CompressionManager::getUncompressedSize(&packed[0], (Int)size);
		if (original <= 0 || !CompressionManager::isDataCompressed(&packed[0], (Int)size))
		{
			File::close();
			return FALSE;
		}
		m_buf = NEW char[original];
		if (CompressionManager::decompressData(&packed[0], (Int)size, m_buf, original) != original)
		{
			freeBuffer();
			File::close();
			return FALSE;
		}
		m_handle = INVALID_HANDLE_VALUE;
		m_base = 0;
		m_size = original;
		m_pos = 0;
		m_bufStart = 0;
		m_bufLen = original;
		m_memory = TRUE;
		return TRUE;
	}

	virtual void close() override
	{
		freeBuffer();
		m_memory = FALSE;
		File::close();
	}

	virtual Int read(void *buffer, Int bytes) override
	{
		if (!m_open || bytes < 0)
			return -1;
		if (buffer == nullptr)
		{
			m_pos += bytes;
			return bytes;
		}
		if (m_pos >= m_size)
			return 0;
		if (bytes > m_size - m_pos)
			bytes = m_size - m_pos;
		if (bytes == 0)
			return 0;

		// big reads straight from the pak; small ones (BIG headers are read byte by byte) through a buffer,
		// which matters a lot when generals.exe is on a network share
		if (m_memory)
		{
			memcpy(buffer, m_buf + m_pos, bytes);
			m_pos += bytes;
			return bytes;
		}
		if (bytes >= BUFFER_SIZE / 2)
		{
			if (!readAt(m_handle, m_base + m_pos, buffer, (DWORD)bytes))
				return -1;
			m_pos += bytes;
			return bytes;
		}
		Int done = 0;
		char *out = (char *)buffer;
		while (done < bytes)
		{
			if (m_buf == nullptr || m_pos < m_bufStart || m_pos >= m_bufStart + m_bufLen)
			{
				if (m_buf == nullptr)
					m_buf = NEW char[BUFFER_SIZE];
				m_bufStart = m_pos;
				m_bufLen = m_size - m_pos < BUFFER_SIZE ? m_size - m_pos : BUFFER_SIZE;
				if (!readAt(m_handle, m_base + m_bufStart, m_buf, (DWORD)m_bufLen))
				{
					m_bufLen = 0;
					return done ? done : -1;
				}
			}
			Int n = bytes - done;
			if (n > m_bufStart + m_bufLen - m_pos)
				n = m_bufStart + m_bufLen - m_pos;
			memcpy(out + done, m_buf + (m_pos - m_bufStart), n);
			done += n;
			m_pos += n;
		}
		return done;
	}

	virtual Int readChar() override
	{
		Char c = 0;
		return read(&c, 1) == 1 ? (Int)c : EOF;
	}

	virtual Int readWideChar() override
	{
		WideChar c = 0;
		return read(&c, sizeof(c)) == sizeof(c) ? (Int)c : WEOF;
	}

	virtual Int write(const void *, Int) override { return -1; }
	virtual Int writeFormat(const Char *, ...) override { return -1; }
	virtual Int writeFormat(const WideChar *, ...) override { return -1; }
	virtual Int writeChar(const Char *) override { return EOF; }
	virtual Int writeChar(const WideChar *) override { return WEOF; }

	virtual Int seek(Int pos, seekMode mode = CURRENT) override
	{
		Int to;
		switch (mode)
		{
			case START: to = pos; break;
			case CURRENT: to = m_pos + pos; break;
			case END: to = m_size + pos; break;
			default: return -1;
		}
		if (to < 0)
			return -1;
		m_pos = to;
		return m_pos;
	}

	virtual Int size() override { return m_size; }
	virtual Int position() override { return m_pos; }
	virtual Bool flush() override { return TRUE; }

	virtual void nextLine(Char *buf = nullptr, Int bufSize = 0) override
	{
		Int i = 0;
		Int c;
		do
		{
			c = readChar();
			if (c == EOF)
				break;
			if (buf != nullptr && i < bufSize - 1)
				buf[i] = (Char)c;
			++i;
		} while (c != '\n');
		if (buf != nullptr && bufSize > 0)
			buf[i < bufSize - 1 ? i : bufSize - 1] = 0;
	}

	virtual Bool scanInt(Int &newInt) override
	{
		AsciiString s;
		if (!scan(s, FALSE))
		{
			newInt = 0;
			return FALSE;
		}
		newInt = atoi(s.str());
		return TRUE;
	}

	virtual Bool scanReal(Real &newReal) override
	{
		AsciiString s;
		if (!scan(s, TRUE))
		{
			newReal = 0.0f;
			return FALSE;
		}
		newReal = (Real)atof(s.str());
		return TRUE;
	}

	virtual Bool scanString(AsciiString &newString) override
	{
		newString.clear();
		Int c;
		do { c = readChar(); } while (c != EOF && isspace((unsigned char)c));
		if (c == EOF)
			return FALSE;
		do
		{
			newString.concat((Char)c);
			c = readChar();
		} while (c != EOF && !isspace((unsigned char)c));
		if (c != EOF)
			seek(-1, CURRENT);
		return TRUE;
	}

	virtual char *readEntireAndClose() override
	{
		Int n = m_size;
		char *buffer = NEW char[n > 0 ? n : 1];
		seek(0, START);
		read(buffer, n);
		close();
		return buffer;
	}

	virtual File *convertToRAMFile() override
	{
		RAMFile *ramFile = newInstance(RAMFile);
		if (ramFile->open(this))
		{
			if (m_deleteOnClose)
				ramFile->deleteOnClose();
			deleteInstance(this);
			return ramFile;
		}
		deleteInstance(ramFile);
		return this;
	}

protected:
	enum { BUFFER_SIZE = 64 * 1024 };

	/// like LocalFile::scanInt/scanReal: skips to a digit or a character of `start`, then reads digits
	/// (and one '.', when real)
	Bool scan(AsciiString &s, Bool real)
	{
		Int c;
		do { c = readChar(); } while (c != EOF && !isdigit(c) && c != '-' && !(real && c == '.'));
		if (c == EOF)
			return FALSE;
		Bool sawDot = FALSE;
		do
		{
			if (c == '.')
				sawDot = TRUE;
			s.concat((Char)c);
			c = readChar();
		} while (c != EOF && (isdigit(c) || (real && c == '.' && !sawDot)));
		if (c != EOF)
			seek(-1, CURRENT);
		return TRUE;
	}

	void freeBuffer()
	{
		delete[] m_buf;
		m_buf = nullptr;
		m_bufLen = 0;
	}

	HANDLE m_handle;              ///< shared by all files of the pak; owned by ZhoPak
	UnsignedInt64 m_base;
	Int m_size;
	Int m_pos;
	char *m_buf;
	Int m_bufStart;
	Int m_bufLen;
	Bool m_memory;                ///< openCompressed: m_buf holds the whole unpacked file
};

ZhoPakFile::~ZhoPakFile()
{
	freeBuffer();
}

//-------------------------------------------------------------------------------------------------
// ZhoPak
//-------------------------------------------------------------------------------------------------

void ZhoPak::log(const char *format, ...)
{
	if (s_log == nullptr)
		return;
	char text[1024];
	va_list args;
	va_start(args, format);
	vsnprintf(text, sizeof(text), format, args);
	va_end(args);
	SYSTEMTIME t;
	GetLocalTime(&t);
	EnterCriticalSection(&s_logLock);
	fprintf(s_log, "%02d:%02d:%02d.%03d %s\n", t.wHour, t.wMinute, t.wSecond, t.wMilliseconds, text);
	fflush(s_log);
	LeaveCriticalSection(&s_logLock);
}

void ZhoPak::init()
{
	if (s_initialized)
		return;
	s_initialized = TRUE;

	char pak[MAX_PATH] = "", overlay[MAX_PATH] = "", userData[MAX_PATH] = "";
	GetEnvironmentVariableA("ZHO_PAK", pak, sizeof(pak));
	GetEnvironmentVariableA("ZHO_PAK_OVERLAY", overlay, sizeof(overlay));
	GetEnvironmentVariableA("ZHO_USERDATA", userData, sizeof(userData));

	if (userData[0])
	{
		InitializeCriticalSection(&s_logLock);
		std::string logPath = userData;
		if (logPath[logPath.size() - 1] != '\\')
			logPath += '\\';
		logPath += "zho-files.log";
		s_log = fopen(logPath.c_str(), "w");
	}

	char cwd[MAX_PATH] = "";
	if (GetCurrentDirectoryA(sizeof(cwd), cwd))
	{
		s_cwd = lower(cwd);
		if (!s_cwd.empty() && s_cwd[s_cwd.size() - 1] != '\\')
			s_cwd += '\\';
	}
	log("game folder %s", cwd);

	if (pak[0] == 0)
	{
		log("no ZHO_PAK: files come from the game folder only");
		return;
	}
	if (overlay[0])
		mount(overlay, TRUE);
	mount(pak, FALSE);

	// content paks (launcher: zh-content-*.pak kept in the profile, e.g. the HD textures), ';'-separated.
	// They come after the exe's own files, so they add files and never replace the game's.
	char extra[4096] = "";
	if (GetEnvironmentVariableA("ZHO_PAK_EXTRA", extra, sizeof(extra)) < sizeof(extra))
	{
		for (char *p = extra; *p; )
		{
			char *end = strchr(p, ';');
			if (end)
				*end = 0;
			if (*p && zhoIsRealUnitsPak(p) && !zhoRealUnits())
				log("Real-units off (ZHO_REALISM/-realUnits): %s not mounted", p);
			else if (*p)
				mount(p, FALSE);
			if (!end)
				break;
			p = end + 1;
		}
	}
	useHdTextures();
	useHdTerrain();
	log("Real-units: %s", zhoRealUnits() ? "on" : "off");
}

Bool ZhoPak::isActive()
{
	return !s_entries.empty();
}

Int ZhoPak::hdTerrainCount()
{
	return s_hdTerrainAliases;
}

Int ZhoPak::hdTerrainScale()
{
	return s_hdTerrainScale > 0 ? s_hdTerrainScale : 1;
}

File *ZhoPak::openFile(const Char *filename)
{
	const Entry *e = lookup(filename);
	if (e == nullptr)
		return nullptr;
	ZhoPakFile *file = newInstance(ZhoPakFile);
	if (e->compressed)
	{
		if (!file->openCompressed(filename, s_sources[e->source].handle, e->offset, e->size))
		{
			deleteInstance(file);
			log("cannot unpack %s from the pak", filename);
			return nullptr;
		}
		file->deleteOnClose();
		return file;
	}
	if (!file->openEntry(filename, s_sources[e->source].handle, e->offset, e->size))
	{
		deleteInstance(file);
		log("cannot open %s from the pak", filename);
		return nullptr;
	}
	file->deleteOnClose();
	return file;
}

Bool ZhoPak::doesFileExist(const Char *filename)
{
	return lookup(filename) != nullptr;
}

Bool ZhoPak::getFileInfo(const AsciiString &filename, FileInfo *fileInfo)
{
	const Entry *e = lookup(filename.str());
	if (e == nullptr)
		return FALSE;
	UnsignedInt64 size = e->size;
	if (e->compressed)
	{
		Int original = 0;   // the size after unpacking, stored after the "ZL9" tag
		size = (e->size >= 8 && readAt(s_sources[e->source].handle, e->offset + 4, &original, 4) && original > 0) ? (UnsignedInt64)original : 0;
	}
	fileInfo->sizeHigh = (Int)(size >> 32);
	fileInfo->sizeLow = (Int)(size & 0xffffffff);
	fileInfo->timestampHigh = (Int)s_sources[e->source].time.dwHighDateTime;
	fileInfo->timestampLow = (Int)s_sources[e->source].time.dwLowDateTime;
	return TRUE;
}

void ZhoPak::addFilesInDirectory(const AsciiString &directory, const AsciiString &searchName, FilenameList &filenameList, Bool searchSubdirectories)
{
	if (s_entries.empty())
		return;
	std::string dir;
	if (!normalize(directory.str(), dir))
		return;
	if (!dir.empty() && dir[dir.size() - 1] != '\\')
		dir += '\\';
	for (std::unordered_map<std::string, Entry>::const_iterator it = s_entries.begin(); it != s_entries.end(); ++it)
	{
		const std::string &key = it->first;
		if (key.size() <= dir.size() || key.compare(0, dir.size(), dir) != 0)
			continue;
		const char *rest = it->second.name.c_str() + dir.size();
		const char *leaf = strrchr(rest, '\\');
		if (leaf != nullptr && !searchSubdirectories)
			continue;
		if (!wildMatch(searchName.str(), leaf ? leaf + 1 : rest))
			continue;
		AsciiString name = directory;
		if (!name.isEmpty() && !name.endsWith("\\") && !name.endsWith("/"))
			name.concat('\\');
		name.concat(rest);
		if (filenameList.find(name) == filenameList.end())
			filenameList.insert(name);
	}
}

Bool ZhoPak::materialize(const Char *filename)
{
	if (GetFileAttributesA(filename) != INVALID_FILE_ATTRIBUTES)
		return TRUE;
	const Entry *e = lookup(filename);
	if (e == nullptr || e->compressed)
		return FALSE;
	// write next to the game (the run folder, inside the user's profile folder), then rename into place
	std::string path = filename;
	for (size_t i = 0; i < path.size(); ++i)
		if (path[i] == '/')
			path[i] = '\\';
	for (size_t i = 3; i < path.size(); ++i)
		if (path[i] == '\\')
			CreateDirectoryA(path.substr(0, i).c_str(), nullptr);
	char tmp[MAX_PATH + 32];
	snprintf(tmp, sizeof(tmp), "%s.%lu.tmp", path.c_str(), GetCurrentProcessId());
	HANDLE out = CreateFileA(tmp, GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
	if (out == INVALID_HANDLE_VALUE)
	{
		log("materialize %s: cannot write (error %lu)", filename, GetLastError());
		return FALSE;
	}
	std::vector<char> buf(1 << 20);
	UnsignedInt64 offset = e->offset, left = e->size;
	Bool ok = TRUE;
	while (ok && left)
	{
		DWORD n = left > buf.size() ? (DWORD)buf.size() : (DWORD)left, w = 0;
		ok = readAt(s_sources[e->source].handle, offset, &buf[0], n) && WriteFile(out, &buf[0], n, &w, nullptr) && w == n;
		offset += n;
		left -= n;
	}
	CloseHandle(out);
	if (!ok || !MoveFileExA(tmp, path.c_str(), MOVEFILE_REPLACE_EXISTING))
	{
		log("materialize %s: failed (error %lu)", filename, GetLastError());
		DeleteFileA(tmp);
		return FALSE;
	}
	log("materialized %s (%llu bytes)", filename, (unsigned long long)e->size);
	return TRUE;
}
