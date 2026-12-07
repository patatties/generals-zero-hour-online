// Test stand-in for the engine's File: a stdio-backed read-only file.
#pragma once
#include "Common/AsciiString.h"
#include <stdio.h>
class File {
public:
	enum { READ = 1, WRITE = 2, BINARY = 0x40, STREAMING = 0x100 };
	explicit File(FILE *f) : m_f(f) {}
	Int read(void *buf, Int bytes) { size_t n = fread(buf, 1, bytes, m_f); return ferror(m_f) ? -1 : (Int)n; }
	void close() { fclose(m_f); delete this; }
private:
	FILE *m_f;
};
