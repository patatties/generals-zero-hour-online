// Test stand-in for TheLocalFileSystem: reads the real disk the way Win32LocalFileSystem does,
// including its FindFirstFile("*.") subfolder search (folders with a dot in their name are skipped).
#pragma once
#include "Common/FileSystem.h"
#include "Common/file.h"
class LocalFileSystem {
public:
	File *openFile(const Char *name, Int access) { FILE *f = fopen(name, "rb"); return f ? new File(f) : nullptr; }
	void getFileListInDirectory(const AsciiString &current, const AsciiString &original, const AsciiString &search, FilenameList &list, Bool subdirs) const
	{
		AsciiString dir = original; dir.concat(current.str());
		AsciiString pattern = dir; pattern.concat(search.str());
		WIN32_FIND_DATAA fd; HANDLE h = FindFirstFileA(pattern.str(), &fd);
		for (Bool done = h == INVALID_HANDLE_VALUE; !done; done = !FindNextFileA(h, &fd))
			if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) { AsciiString n = dir; n.concat(fd.cFileName); list.insert(n); }
		if (h != INVALID_HANDLE_VALUE) FindClose(h);
		if (!subdirs) return;
		AsciiString sub = dir; sub.concat("*.");
		h = FindFirstFileA(sub.str(), &fd);
		for (Bool done = h == INVALID_HANDLE_VALUE; !done; done = !FindNextFileA(h, &fd))
			if ((fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) && strcmp(fd.cFileName, ".") && strcmp(fd.cFileName, ".."))
			{ AsciiString c = current; c.concat(fd.cFileName); c.concat('\\'); getFileListInDirectory(c, original, search, list, subdirs); }
		if (h != INVALID_HANDLE_VALUE) FindClose(h);
	}
};
extern LocalFileSystem *TheLocalFileSystem;
