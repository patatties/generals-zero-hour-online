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

// MapDownloadsCore.cpp - Zero Hour Online: fetches missing bundled maps from their sources. See MapDownloadsCore.h.
//
// Everything here runs on a background thread and touches nothing of the engine: plain Win32 (WinINet for HTTP with
// the system's proxy settings, BCrypt for SHA-256), zlib for zip and the LZMA SDK for 7z. All files are written
// below the user data folder only.

#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "Common/MapDownloadsCore.h"

#include <windows.h>
#include <wininet.h>
#include <bcrypt.h>
#include <stdio.h>
#include <string.h>
#include <stdarg.h>

#include "zlib.h"

#include "7z.h"
#include "7zAlloc.h"
#include "7zCrc.h"

namespace ZhoMaps
{

//-------------------------------------------------------------------------------------------------
// small helpers
//-------------------------------------------------------------------------------------------------

namespace
{
	const char *const ALLOWED_TYPES[] = { ".map", ".tga", ".ini", ".str", ".txt", ".wak" };

	std::string lower(std::string s)
	{
		for (size_t i = 0; i < s.size(); ++i)
			if (s[i] >= 'A' && s[i] <= 'Z')
				s[i] = (char)(s[i] - 'A' + 'a');
		return s;
	}

	std::string trim(const std::string &s)
	{
		size_t b = 0, e = s.size();
		while (b < e && (s[b] == ' ' || s[b] == '\t' || s[b] == '\r' || s[b] == '\n'))
			++b;
		while (e > b && (s[e - 1] == ' ' || s[e - 1] == '\t' || s[e - 1] == '\r' || s[e - 1] == '\n'))
			--e;
		return s.substr(b, e - b);
	}

	std::string backslashes(std::string s)
	{
		for (size_t i = 0; i < s.size(); ++i)
			if (s[i] == '/')
				s[i] = '\\';
		while (!s.empty() && s[s.size() - 1] == '\\')
			s.erase(s.size() - 1);
		return s;
	}

	std::wstring widen(const std::string &s, UINT codePage)
	{
		if (s.empty())
			return std::wstring();
		int n = MultiByteToWideChar(codePage, 0, s.c_str(), (int)s.size(), nullptr, 0);
		std::wstring w(n, L'\0');
		MultiByteToWideChar(codePage, 0, s.c_str(), (int)s.size(), &w[0], n);
		return w;
	}

	std::string utf8(const wchar_t *w, size_t length)
	{
		if (length == 0)
			return std::string();
		int n = WideCharToMultiByte(CP_UTF8, 0, w, (int)length, nullptr, 0, nullptr, nullptr);
		std::string s(n, '\0');
		WideCharToMultiByte(CP_UTF8, 0, w, (int)length, &s[0], n, nullptr, nullptr);
		return s;
	}

	/// A plain file name we are willing to create: no path parts, no reserved characters.
	bool isSafeName(const std::string &name)
	{
		if (name.empty() || name == "." || name == ".." || name.size() > 200)
			return false;
		for (size_t i = 0; i < name.size(); ++i)
		{
			unsigned char c = (unsigned char)name[i];
			if (c < 32 || strchr("\\/:*?\"<>|", c) != nullptr)
				return false;
		}
		return name[name.size() - 1] != '.' && name[name.size() - 1] != ' ';
	}

	bool isAllowedType(const std::string &fileName)
	{
		std::string l = lower(fileName);
		for (size_t i = 0; i < sizeof(ALLOWED_TYPES) / sizeof(ALLOWED_TYPES[0]); ++i)
		{
			size_t n = strlen(ALLOWED_TYPES[i]);
			if (l.size() > n && l.compare(l.size() - n, n, ALLOWED_TYPES[i]) == 0)
				return true;
		}
		return false;
	}

	bool exists(const std::wstring &path)
	{
		return GetFileAttributesW(path.c_str()) != INVALID_FILE_ATTRIBUTES;
	}

	/// Deletes a folder and everything in it (used for our own cache folder only).
	void removeTree(const std::wstring &dir)
	{
		WIN32_FIND_DATAW fd;
		HANDLE h = FindFirstFileW((dir + L"\\*").c_str(), &fd);
		if (h != INVALID_HANDLE_VALUE)
		{
			do
			{
				if (wcscmp(fd.cFileName, L".") == 0 || wcscmp(fd.cFileName, L"..") == 0)
					continue;
				std::wstring p = dir + L"\\" + fd.cFileName;
				if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)
					removeTree(p);
				else
				{
					SetFileAttributesW(p.c_str(), FILE_ATTRIBUTE_NORMAL);
					DeleteFileW(p.c_str());
				}
			} while (FindNextFileW(h, &fd));
			FindClose(h);
		}
		RemoveDirectoryW(dir.c_str());
	}

	bool writeFile(const std::wstring &path, const void *data, size_t size)
	{
		HANDLE h = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
		if (h == INVALID_HANDLE_VALUE)
			return false;
		DWORD written = 0;
		bool ok = size == 0 || (WriteFile(h, data, (DWORD)size, &written, nullptr) && written == size);
		CloseHandle(h);
		if (!ok)
			DeleteFileW(path.c_str());
		return ok;
	}

	bool readWholeFile(const std::wstring &path, std::vector<unsigned char> &data)
	{
		HANDLE h = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
		if (h == INVALID_HANDLE_VALUE)
			return false;
		LARGE_INTEGER size;
		bool ok = GetFileSizeEx(h, &size) && size.QuadPart < 512 * 1024 * 1024;
		if (ok)
		{
			data.resize((size_t)size.QuadPart);
			DWORD got = 0;
			ok = data.empty() || (ReadFile(h, &data[0], (DWORD)data.size(), &got, nullptr) && got == data.size());
		}
		CloseHandle(h);
		return ok;
	}

	//---------------------------------------------------------------------------------------------
	// logging and cancelling
	//---------------------------------------------------------------------------------------------

	const Settings *s_settings = nullptr;
	HINTERNET volatile s_internet = nullptr;

	void log(const char *format, ...)
	{
		if (s_settings == nullptr || s_settings->log == nullptr)
			return;
		char line[1024];
		va_list args;
		va_start(args, format);
		_vsnprintf(line, sizeof(line) - 1, format, args);
		va_end(args);
		line[sizeof(line) - 1] = 0;
		s_settings->log(line);
	}

	bool aborted()
	{
		return s_settings != nullptr && s_settings->abort != nullptr && *s_settings->abort != 0;
	}

	//---------------------------------------------------------------------------------------------
	// SHA-256 (BCrypt)
	//---------------------------------------------------------------------------------------------

	class Sha256
	{
	public:
		Sha256() : m_alg(nullptr), m_hash(nullptr)
		{
			if (BCryptOpenAlgorithmProvider(&m_alg, BCRYPT_SHA256_ALGORITHM, nullptr, 0) == 0)
				BCryptCreateHash(m_alg, &m_hash, nullptr, 0, nullptr, 0, 0);
		}
		~Sha256()
		{
			if (m_hash) BCryptDestroyHash(m_hash);
			if (m_alg) BCryptCloseAlgorithmProvider(m_alg, 0);
		}
		bool ok() const { return m_hash != nullptr; }
		void add(const void *data, size_t size)
		{
			if (m_hash && size)
				BCryptHashData(m_hash, (PUCHAR)data, (ULONG)size, 0);
		}
		std::string hex()
		{
			unsigned char digest[32];
			if (!m_hash || BCryptFinishHash(m_hash, digest, sizeof(digest), 0) != 0)
				return std::string();
			static const char *digits = "0123456789abcdef";
			std::string s;
			for (int i = 0; i < 32; ++i)
			{
				s += digits[digest[i] >> 4];
				s += digits[digest[i] & 15];
			}
			return s;
		}
	private:
		BCRYPT_ALG_HANDLE m_alg;
		BCRYPT_HASH_HANDLE m_hash;
	};

	//---------------------------------------------------------------------------------------------
	// download (WinINet: the system's proxy settings, its certificate checks, redirects)
	//---------------------------------------------------------------------------------------------

	enum DownloadResult { DL_OK, DL_FAILED, DL_BAD_FILE };

	/// Downloads url to path (replaced), at most maxSize bytes, and checks its SHA-256.
	DownloadResult download(const std::string &url, const std::wstring &path, unsigned long long maxSize, const std::string &sha256)
	{
		HINTERNET internet = s_internet;
		if (internet == nullptr)
			return DL_FAILED;
		const DWORD flags = INTERNET_FLAG_RELOAD | INTERNET_FLAG_NO_CACHE_WRITE | INTERNET_FLAG_NO_UI |
			INTERNET_FLAG_NO_COOKIES | INTERNET_FLAG_NO_AUTH | INTERNET_FLAG_KEEP_CONNECTION;
		HINTERNET request = InternetOpenUrlA(internet, url.c_str(), nullptr, 0, flags, 0);
		if (request == nullptr)
		{
			log("  %s: cannot connect (error %lu)", url.c_str(), GetLastError());
			return DL_FAILED;
		}

		DWORD status = 0, statusSize = sizeof(status);
		if (HttpQueryInfoA(request, HTTP_QUERY_STATUS_CODE | HTTP_QUERY_FLAG_NUMBER, &status, &statusSize, nullptr) && status != 200)
		{
			log("  %s: HTTP %lu", url.c_str(), status);
			InternetCloseHandle(request);
			return DL_FAILED;
		}

		DeleteFileW(path.c_str());
		HANDLE out = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
		if (out == INVALID_HANDLE_VALUE)
		{
			log("  cannot write the download (error %lu)", GetLastError());
			InternetCloseHandle(request);
			return DL_FAILED;
		}

		Sha256 hash;
		std::vector<char> buffer(64 * 1024);
		unsigned long long total = 0;
		DownloadResult result = DL_OK;
		for (;;)
		{
			if (aborted()) { result = DL_FAILED; break; }
			DWORD got = 0;
			if (!InternetReadFile(request, &buffer[0], (DWORD)buffer.size(), &got))
			{
				log("  %s: read failed after %llu bytes (error %lu)", url.c_str(), total, GetLastError());
				result = DL_FAILED;
				break;
			}
			if (got == 0)
				break;
			total += got;
			if (total > maxSize)
			{
				log("  %s: larger than the %llu bytes in the manifest", url.c_str(), maxSize);
				result = DL_BAD_FILE;
				break;
			}
			hash.add(&buffer[0], got);
			DWORD written = 0;
			if (!WriteFile(out, &buffer[0], got, &written, nullptr) || written != got)
			{
				log("  cannot write the download (error %lu)", GetLastError());
				result = DL_FAILED;
				break;
			}
		}
		CloseHandle(out);
		InternetCloseHandle(request);

		if (result == DL_OK)
		{
			std::string actual = hash.hex();
			if (actual != sha256)
			{
				log("  %s: sha256 %s does not match the manifest (%llu bytes)", url.c_str(), actual.c_str(), total);
				result = DL_BAD_FILE;
			}
		}
		if (result != DL_OK)
			DeleteFileW(path.c_str());
		return result;
	}

	//---------------------------------------------------------------------------------------------
	// archives: the files of the wanted map folders, in memory
	//---------------------------------------------------------------------------------------------

	struct WantedFile
	{
		size_t map;                       ///< index into the source's maps
		std::string name;                 ///< file name inside the folder
		std::vector<unsigned char> data;
	};

	/// The map (index) a file at path (archive path, '\' separators) belongs to, if it is directly inside a
	/// wanted folder and of an allowed type; -1 otherwise. name receives the file name.
	int wantedMap(const Source &source, const std::string &path, std::string &name)
	{
		size_t slash = path.find_last_of('\\');
		std::string folder = slash == std::string::npos ? std::string() : path.substr(0, slash);
		name = slash == std::string::npos ? path : path.substr(slash + 1);
		if (!isSafeName(name) || !isAllowedType(name))
			return -1;
		std::string lf = lower(folder);
		for (size_t i = 0; i < source.maps.size(); ++i)
			if (lower(backslashes(source.maps[i].folder)) == lf)
				return (int)i;
		return -1;
	}

	// ---- zip (stored and deflate; enough for map downloads)

	unsigned rd16(const unsigned char *p) { return p[0] | (p[1] << 8); }
	unsigned long rd32(const unsigned char *p) { return (unsigned long)p[0] | ((unsigned long)p[1] << 8) | ((unsigned long)p[2] << 16) | ((unsigned long)p[3] << 24); }

	bool inflateRaw(const unsigned char *in, size_t inSize, std::vector<unsigned char> &out, size_t outSize)
	{
		// zlib 1.1.x wants one extra byte after a raw deflate stream
		std::vector<unsigned char> input(in, in + inSize);
		input.push_back(0);
		out.resize(outSize);
		z_stream zs;
		memset(&zs, 0, sizeof(zs));
		if (inflateInit2(&zs, -MAX_WBITS) != Z_OK)
			return false;
		zs.next_in = &input[0];
		zs.avail_in = (uInt)input.size();
		zs.next_out = out.empty() ? nullptr : &out[0];
		zs.avail_out = (uInt)out.size();
		int r = inflate(&zs, Z_FINISH);
		bool ok = (r == Z_STREAM_END || r == Z_OK || r == Z_BUF_ERROR) && zs.total_out == outSize;
		inflateEnd(&zs);
		return ok;
	}

	bool readZip(const std::vector<unsigned char> &zip, const Source &source, std::vector<WantedFile> &files)
	{
		const size_t n = zip.size();
		if (n < 22)
			return false;
		size_t eocd = n - 22;
		for (;;)
		{
			if (rd32(&zip[eocd]) == 0x06054b50)
				break;
			if (eocd == 0 || n - eocd > 22 + 65535)
				return false;
			--eocd;
		}
		const unsigned count = rd16(&zip[eocd + 10]);
		size_t p = rd32(&zip[eocd + 16]);
		for (unsigned i = 0; i < count; ++i)
		{
			if (p + 46 > n || rd32(&zip[p]) != 0x02014b50)
				return false;
			const unsigned flags = rd16(&zip[p + 8]);
			const unsigned method = rd16(&zip[p + 10]);
			const unsigned long compSize = rd32(&zip[p + 20]);
			const unsigned long size = rd32(&zip[p + 24]);
			const unsigned nameLen = rd16(&zip[p + 28]);
			const unsigned extraLen = rd16(&zip[p + 30]);
			const unsigned commentLen = rd16(&zip[p + 32]);
			const unsigned long local = rd32(&zip[p + 42]);
			if (p + 46 + nameLen > n)
				return false;
			std::string path = backslashes(std::string((const char *)&zip[p + 46], nameLen));
			p += 46 + nameLen + extraLen + commentLen;

			std::string name;
			int map = wantedMap(source, path, name);
			if (map < 0)
				continue;
			if ((flags & 1) || (method != 0 && method != 8) || size > 256 * 1024 * 1024)
			{
				log("  %s: cannot unpack %s (encrypted or unsupported method %u)", source.id.c_str(), path.c_str(), method);
				return false;
			}
			if ((size_t)local + 30 > n || rd32(&zip[local]) != 0x04034b50)
				return false;
			size_t data = local + 30 + rd16(&zip[local + 26]) + rd16(&zip[local + 28]);
			if (data + compSize > n)
				return false;
			WantedFile f;
			f.map = (size_t)map;
			f.name = name;
			if (method == 0)
			{
				if (compSize != size)
					return false;
				f.data.assign(zip.begin() + data, zip.begin() + data + size);
			}
			else if (!inflateRaw(&zip[data], compSize, f.data, size))
			{
				log("  %s: %s is damaged", source.id.c_str(), path.c_str());
				return false;
			}
			files.push_back(f);
		}
		return true;
	}

	// ---- rar: there is no GPL-compatible RAR decoder small enough to carry, but Windows 10 (1803) and later ship
	// libarchive as %SystemRoot%\System32\tar.exe, which reads RAR 4 and 5. The archive's sha256 was checked before;
	// tar unpacks into an empty folder of ours (it refuses absolute paths and "..") and we pick the wanted files.

	void collectFiles(const std::wstring &root, const std::wstring &dir, const Source &source, std::vector<WantedFile> &files, int depth)
	{
		if (depth > 8)
			return;
		WIN32_FIND_DATAW fd;
		HANDLE h = FindFirstFileW((dir + L"\\*").c_str(), &fd);
		if (h == INVALID_HANDLE_VALUE)
			return;
		do
		{
			if (wcscmp(fd.cFileName, L".") == 0 || wcscmp(fd.cFileName, L"..") == 0)
				continue;
			const std::wstring p = dir + L"\\" + fd.cFileName;
			if (fd.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT)
				continue;
			if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)
			{
				collectFiles(root, p, source, files, depth + 1);
				continue;
			}
			const std::wstring rel = p.substr(root.size() + 1);
			std::string name;
			int map = wantedMap(source, utf8(rel.c_str(), rel.size()), name);
			if (map < 0)
				continue;
			WantedFile f;
			f.map = (size_t)map;
			f.name = name;
			if (readWholeFile(p, f.data))
				files.push_back(f);
		} while (FindNextFileW(h, &fd));
		FindClose(h);
	}

	bool readRarWithSystemTar(const std::wstring &archive, const std::wstring &outDir, const Source &source, std::vector<WantedFile> &files)
	{
		wchar_t system[MAX_PATH];
		if (!GetSystemDirectoryW(system, MAX_PATH))
			return false;
		const std::wstring tar = std::wstring(system) + L"\\tar.exe";
		if (!exists(tar))
		{
			log("  %s: rar needs Windows' tar.exe (Windows 10 1803 or later), which is missing", source.id.c_str());
			return false;
		}
		removeTree(outDir);
		CreateDirectoryW(outDir.c_str(), nullptr);
		std::wstring cmd = L"\"" + tar + L"\" -x -f \"" + archive + L"\" -C \"" + outDir + L"\"";
		std::vector<wchar_t> cmdBuf(cmd.begin(), cmd.end());
		cmdBuf.push_back(0);
		STARTUPINFOW si;
		memset(&si, 0, sizeof(si));
		si.cb = sizeof(si);
		PROCESS_INFORMATION pi;
		if (!CreateProcessW(tar.c_str(), &cmdBuf[0], nullptr, nullptr, FALSE, CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS,
			nullptr, outDir.c_str(), &si, &pi))
		{
			log("  %s: cannot run tar.exe (error %lu)", source.id.c_str(), GetLastError());
			return false;
		}
		DWORD code = 1;
		bool ok = false;
		for (int waited = 0; waited < 120000; waited += 250)
		{
			if (WaitForSingleObject(pi.hProcess, 250) == WAIT_OBJECT_0)
			{
				ok = GetExitCodeProcess(pi.hProcess, &code) && code == 0;
				break;
			}
			if (aborted())
				break;
		}
		if (WaitForSingleObject(pi.hProcess, 0) != WAIT_OBJECT_0)
			TerminateProcess(pi.hProcess, 1);
		CloseHandle(pi.hThread);
		CloseHandle(pi.hProcess);
		if (ok)
			collectFiles(outDir, outDir, source, files, 0);
		else
			log("  %s: tar.exe could not unpack the rar (exit code %lu)", source.id.c_str(), code);
		removeTree(outDir);
		return ok;
	}

	// ---- 7z (LZMA SDK)

	struct MemInStream
	{
		ISeekInStream vt;
		const unsigned char *data;
		size_t size;
		size_t pos;
	};

	SRes memRead(ISeekInStreamPtr p, void *buf, size_t *size)
	{
		MemInStream *s = (MemInStream *)(void *)p;
		size_t left = s->size - s->pos;
		if (*size > left)
			*size = left;
		memcpy(buf, s->data + s->pos, *size);
		s->pos += *size;
		return SZ_OK;
	}

	SRes memSeek(ISeekInStreamPtr p, Int64 *pos, ESzSeek origin)
	{
		MemInStream *s = (MemInStream *)(void *)p;
		Int64 base = origin == SZ_SEEK_SET ? 0 : origin == SZ_SEEK_CUR ? (Int64)s->pos : (Int64)s->size;
		Int64 target = base + *pos;
		if (target < 0 || target > (Int64)s->size)
			return SZ_ERROR_PARAM;
		s->pos = (size_t)target;
		*pos = target;
		return SZ_OK;
	}

	bool read7z(const std::vector<unsigned char> &archive, const Source &source, std::vector<WantedFile> &files)
	{
		static bool crcReady = false;
		if (!crcReady)
		{
			CrcGenerateTable();
			crcReady = true;
		}
		ISzAlloc alloc = { SzAlloc, SzFree };

		MemInStream mem;
		mem.vt.Read = memRead;
		mem.vt.Seek = memSeek;
		mem.data = archive.empty() ? nullptr : &archive[0];
		mem.size = archive.size();
		mem.pos = 0;

		CLookToRead2 look;
		LookToRead2_CreateVTable(&look, False);
		look.buf = (Byte *)ISzAlloc_Alloc(&alloc, 1 << 18);
		if (look.buf == nullptr)
			return false;
		look.bufSize = 1 << 18;
		look.realStream = &mem.vt;
		LookToRead2_INIT(&look)

		CSzArEx db;
		SzArEx_Init(&db);
		bool ok = SzArEx_Open(&db, &look.vt, &alloc, &alloc) == SZ_OK;
		if (!ok)
			log("  %s: not a 7z archive, or damaged", source.id.c_str());

		UInt32 blockIndex = 0xFFFFFFFF;
		Byte *outBuffer = nullptr;
		size_t outBufferSize = 0;
		std::vector<UInt16> name16;
		for (UInt32 i = 0; ok && i < db.NumFiles; ++i)
		{
			if (aborted()) { ok = false; break; }
			if (SzArEx_IsDir(&db, i))
				continue;
			size_t len = SzArEx_GetFileNameUtf16(&db, i, nullptr);
			name16.resize(len + 1);
			SzArEx_GetFileNameUtf16(&db, i, &name16[0]);
			std::string path = backslashes(utf8((const wchar_t *)&name16[0], len > 0 ? len - 1 : 0));

			std::string name;
			int map = wantedMap(source, path, name);
			if (map < 0)
				continue;
			size_t offset = 0, processed = 0;
			if (SzArEx_Extract(&db, &look.vt, i, &blockIndex, &outBuffer, &outBufferSize, &offset, &processed, &alloc, &alloc) != SZ_OK)
			{
				log("  %s: cannot unpack %s", source.id.c_str(), path.c_str());
				ok = false;
				break;
			}
			WantedFile f;
			f.map = (size_t)map;
			f.name = name;
			f.data.assign(outBuffer + offset, outBuffer + offset + processed);
			files.push_back(f);
		}
		ISzAlloc_Free(&alloc, outBuffer);
		SzArEx_Free(&db, &alloc);
		ISzAlloc_Free(&alloc, look.buf);
		return ok;
	}

	//---------------------------------------------------------------------------------------------
	// installing
	//---------------------------------------------------------------------------------------------

	/// Installs one map from its files: writes them to <stage>\<name>\ (files named after the archive's .map get the
	/// install name), then moves that folder to Maps\<name> in one step, or, when Maps\<name> exists already, moves
	/// only the files it does not have. Never replaces anything.
	bool installMap(const MapEntry &map, const std::vector<WantedFile> &files, size_t mapIndex,
		const std::wstring &stageRoot, const std::wstring &mapsDir)
	{
		const std::wstring stage = stageRoot + L"\\" + widen(map.name, CP_UTF8);
		removeTree(stage);
		CreateDirectoryW(stage.c_str(), nullptr);
		bool hasMap = false;
		const std::string base = lower(map.base);
		for (size_t i = 0; i < files.size(); ++i)
		{
			if (files[i].map != mapIndex)
				continue;
			std::string name = files[i].name;
			size_t dot = name.find_last_of('.');
			std::string stem = lower(name.substr(0, dot));
			std::string ext = lower(name.substr(dot));
			if (stem == base)
				name = map.name + ext;
			if (lower(name) == lower(map.name) + ".map")
				hasMap = true;
			if (!writeFile(stage + L"\\" + widen(name, CP_UTF8), files[i].data.empty() ? nullptr : &files[i].data[0], files[i].data.size()))
			{
				log("  %s: cannot write %s (error %lu)", map.name.c_str(), name.c_str(), GetLastError());
				return false;
			}
		}
		if (!hasMap)
		{
			log("  %s: %s.map is not in the download", map.name.c_str(), map.base.c_str());
			return false;
		}

		const std::wstring dest = mapsDir + L"\\" + widen(map.name, CP_UTF8);
		if (!exists(dest))
		{
			if (MoveFileExW(stage.c_str(), dest.c_str(), MOVEFILE_WRITE_THROUGH))
				return true;
			if (!exists(dest))
			{
				log("  %s: cannot move it into Maps (error %lu)", map.name.c_str(), GetLastError());
				return false;
			}
		}
		// the folder is there (a player's own files?): add only what is missing
		WIN32_FIND_DATAW fd;
		HANDLE h = FindFirstFileW((stage + L"\\*").c_str(), &fd);
		if (h != INVALID_HANDLE_VALUE)
		{
			do
			{
				if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)
					continue;
				std::wstring target = dest + L"\\" + fd.cFileName;
				if (!exists(target))
					MoveFileExW((stage + L"\\" + fd.cFileName).c_str(), target.c_str(), MOVEFILE_WRITE_THROUGH);
			} while (FindNextFileW(h, &fd));
			FindClose(h);
		}
		return exists(dest + L"\\" + widen(map.name, CP_UTF8) + L".map");
	}

	bool hasMap(const std::wstring &mapsDir, const MapEntry &map)
	{
		const std::wstring name = widen(map.name, CP_UTF8);
		return exists(mapsDir + L"\\" + name + L"\\" + name + L".map");
	}
}

//-------------------------------------------------------------------------------------------------
// public
//-------------------------------------------------------------------------------------------------

bool parseManifest(const char *text, size_t length, Manifest &manifest, std::string &error)
{
	manifest = Manifest();
	std::string all(text, length);
	if (all.size() >= 3 && (unsigned char)all[0] == 0xEF && (unsigned char)all[1] == 0xBB && (unsigned char)all[2] == 0xBF)
		all.erase(0, 3);
	bool header = false, inSource = false;
	size_t pos = 0;
	int lineNo = 0;
	while (pos < all.size())
	{
		size_t end = all.find('\n', pos);
		if (end == std::string::npos)
			end = all.size();
		std::string line = trim(all.substr(pos, end - pos));
		pos = end + 1;
		++lineNo;
		if (line.empty() || line[0] == '#')
			continue;
		size_t sp = line.find(' ');
		std::string key = line.substr(0, sp);
		std::string rest = sp == std::string::npos ? std::string() : trim(line.substr(sp + 1));
		char buf[64];
		sprintf(buf, "line %d: ", lineNo);

		if (!header)
		{
			if (key != "zho-map-sources" || rest != "1") { error = std::string(buf) + "not a zho-map-sources 1 file"; return false; }
			header = true;
		}
		else if (key == "mapset" && !inSource)
			manifest.mapset = rest;
		else if (key == "source" && !inSource)
		{
			Source s;
			char id[128], format[16], sha[80];
			unsigned long long size = 0;
			if (sscanf(rest.c_str(), "%127s %15s %llu %79s", id, format, &size, sha) != 4) { error = std::string(buf) + "bad source line"; return false; }
			s.id = id;
			s.format = lower(format);
			s.size = size;
			s.sha256 = lower(sha);
			if ((s.format != "7z" && s.format != "zip" && s.format != "rar" && s.format != "map") || s.sha256.size() != 64 || size == 0)
			{ error = std::string(buf) + "bad source line"; return false; }
			manifest.sources.push_back(s);
			inSource = true;
		}
		else if (key == "url" && inSource && !rest.empty())
			manifest.sources.back().urls.push_back(rest);
		else if (key == "map" && inSource)
		{
			size_t a = rest.find('|'), b = a == std::string::npos ? a : rest.find('|', a + 1);
			if (b == std::string::npos) { error = std::string(buf) + "bad map line"; return false; }
			MapEntry m;
			m.name = trim(rest.substr(0, a));
			m.folder = backslashes(trim(rest.substr(a + 1, b - a - 1)));
			m.base = trim(rest.substr(b + 1));
			if (!isSafeName(m.name) || !isSafeName(m.base)) { error = std::string(buf) + "bad map name"; return false; }
			manifest.sources.back().maps.push_back(m);
		}
		else if (key == "end" && inSource)
		{
			if (manifest.sources.back().urls.empty()) { error = std::string(buf) + "source without url"; return false; }
			inSource = false;
		}
		else
		{
			error = std::string(buf) + "unexpected '" + key + "'";
			return false;
		}
	}
	if (!header || inSource || manifest.mapset.empty())
	{
		error = "incomplete manifest";
		return false;
	}
	return true;
}

void cancelDownloads()
{
	HINTERNET internet = (HINTERNET)InterlockedExchangePointer((PVOID volatile *)&s_internet, nullptr);
	if (internet != nullptr)
		InternetCloseHandle(internet);   // ends a blocked InternetOpenUrl/InternetReadFile at once
}

bool fetchMissingMaps(const Manifest &manifest, const Settings &settings)
{
	s_settings = &settings;
	const std::wstring userData = widen(settings.userDataDir, CP_ACP);
	const std::wstring mapsDir = userData + L"Maps";
	const std::wstring cacheDir = userData + L"cache\\maps";

	// which sources are needed at all
	std::vector<size_t> needed;
	size_t missingMaps = 0;
	for (size_t s = 0; s < manifest.sources.size(); ++s)
	{
		size_t missing = 0;
		for (size_t m = 0; m < manifest.sources[s].maps.size(); ++m)
			if (!hasMap(mapsDir, manifest.sources[s].maps[m]))
				++missing;
		if (missing)
		{
			needed.push_back(s);
			missingMaps += missing;
		}
	}
	removeTree(cacheDir);
	if (needed.empty())
	{
		s_settings = nullptr;
		return true;
	}
	log("mapset %s: %u maps missing, from %u sources; downloading", manifest.mapset.c_str(), (unsigned)missingMaps, (unsigned)needed.size());

	CreateDirectoryW(userData.c_str(), nullptr);
	CreateDirectoryW(mapsDir.c_str(), nullptr);
	CreateDirectoryW((userData + L"cache").c_str(), nullptr);
	CreateDirectoryW(cacheDir.c_str(), nullptr);

	HINTERNET internet = InternetOpenA("zh-online-maps/1", INTERNET_OPEN_TYPE_PRECONFIG, nullptr, nullptr, 0);
	if (internet != nullptr)
	{
		DWORD timeout = settings.timeoutMs;
		InternetSetOptionA(internet, INTERNET_OPTION_CONNECT_TIMEOUT, &timeout, sizeof(timeout));
		InternetSetOptionA(internet, INTERNET_OPTION_RECEIVE_TIMEOUT, &timeout, sizeof(timeout));
		InternetSetOptionA(internet, INTERNET_OPTION_SEND_TIMEOUT, &timeout, sizeof(timeout));
		s_internet = internet;
	}
	else
		log("no internet access (error %lu)", GetLastError());

	size_t installed = 0, failedSources = 0;
	for (size_t n = 0; n < needed.size() && s_internet != nullptr && !aborted(); ++n)
	{
		const Source &source = manifest.sources[needed[n]];
		const std::wstring file = cacheDir + L"\\" + widen(source.id, CP_UTF8) + L".download";

		bool got = false;
		for (size_t u = 0; u < source.urls.size() && !got && !aborted(); ++u)
		{
			for (int attempt = 0; attempt < settings.attemptsPerUrl && !aborted(); ++attempt)
			{
				log("%s: downloading %s", source.id.c_str(), source.urls[u].c_str());
				DownloadResult r = download(source.urls[u], file, source.size, source.sha256);
				if (r == DL_OK) { got = true; break; }
				if (r == DL_BAD_FILE) break;   // this url serves something else: try the next one
			}
		}
		if (!got)
		{
			log("%s: no source gave the file; will retry next start", source.id.c_str());
			++failedSources;
			continue;
		}

		std::vector<unsigned char> archive;
		std::vector<WantedFile> files;
		bool ok;
		if (source.format == "rar")
		{
			ok = readRarWithSystemTar(file, cacheDir + L"\\x-" + widen(source.id, CP_UTF8), source, files);
			DeleteFileW(file.c_str());
		}
		else
		{
			ok = readWholeFile(file, archive);
			DeleteFileW(file.c_str());
		}
		if (ok && source.format != "rar")
		{
			if (source.format == "zip")
				ok = readZip(archive, source, files);
			else if (source.format == "7z")
				ok = read7z(archive, source, files);
			else
			{
				WantedFile f;
				f.map = 0;
				f.name = source.maps.empty() ? std::string() : source.maps[0].base + ".map";
				f.data.swap(archive);
				ok = !source.maps.empty();
				files.push_back(f);
			}
		}
		archive.clear();

		const std::wstring stageRoot = cacheDir + L"\\stage-" + widen(source.id, CP_UTF8);
		CreateDirectoryW(stageRoot.c_str(), nullptr);
		size_t done = 0;
		for (size_t m = 0; ok && m < source.maps.size() && !aborted(); ++m)
		{
			if (hasMap(mapsDir, source.maps[m]))
				continue;
			if (installMap(source.maps[m], files, m, stageRoot, mapsDir))
			{
				++done;
				log("  installed %s", source.maps[m].name.c_str());
			}
			else
				ok = false;
		}
		removeTree(stageRoot);
		installed += done;
		if (!ok)
		{
			log("%s: not every map could be installed; will retry next start", source.id.c_str());
			++failedSources;
		}
	}

	HINTERNET mine = (HINTERNET)InterlockedExchangePointer((PVOID volatile *)&s_internet, nullptr);
	if (mine != nullptr)
		InternetCloseHandle(mine);
	removeTree(cacheDir);
	RemoveDirectoryW((userData + L"cache").c_str());   // only if empty

	bool complete = !aborted() && failedSources == 0;
	if (complete)
		for (size_t s = 0; s < manifest.sources.size() && complete; ++s)
			for (size_t m = 0; m < manifest.sources[s].maps.size() && complete; ++m)
				complete = hasMap(mapsDir, manifest.sources[s].maps[m]);
	log("mapset %s: %u maps downloaded%s", manifest.mapset.c_str(), (unsigned)installed,
		complete ? "" : aborted() ? "; stopped (game closed), will continue next start" : "; incomplete, will retry next start");
	s_settings = nullptr;
	return complete;
}

}
