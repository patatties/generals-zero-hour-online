// Test stand-in for the engine's AsciiString (only what BundledMaps.cpp uses).
#pragma once
#include "PreRTS.h"
#include <string>
#include <string.h>
class AsciiString {
public:
	static const AsciiString TheEmptyString;
	AsciiString() {}
	AsciiString(const char *s) : m(s ? s : "") {}
	const char *str() const { return m.c_str(); }
	Int getLength() const { return (Int)m.size(); }
	Bool isEmpty() const { return m.empty(); }
	void concat(const char *s) { m += s; }
	void concat(char c) { m += c; }
	Bool endsWith(const char *s) const { size_t n = strlen(s); return m.size() >= n && m.compare(m.size() - n, n, s) == 0; }
	Bool startsWithNoCase(const char *s) const { return _strnicmp(m.c_str(), s, strlen(s)) == 0; }
	void trim() { size_t a = m.find_first_not_of(" \t"); size_t b = m.find_last_not_of(" \t"); m = a == std::string::npos ? "" : m.substr(a, b - a + 1); }
	bool operator<(const AsciiString &o) const { return _stricmp(str(), o.str()) < 0; }
private:
	std::string m;
};
inline Bool operator==(const AsciiString &a, const AsciiString &b) { return strcmp(a.str(), b.str()) == 0; }
