// Test stand-in for the engine's precompiled header: just the types BundledMaps.cpp uses.
#pragma once
#include <windows.h>
typedef int Int;
typedef bool Bool;
typedef char Char;
#ifndef TRUE
#define TRUE true
#define FALSE false
#endif
#define DEBUG_LOG(x) ((void)0)
