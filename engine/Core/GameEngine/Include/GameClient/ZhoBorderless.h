// Zero Hour Online: display modes and mouse rules.
//
// Exclusive fullscreen is gone (Peter, 2026-12-08): the game is always a D3D window. "Borderless" (the default)
// is a frameless window that covers its monitor (ZHO_BORDERLESS=1, dx8wrapper.cpp ZhoBorderless); "Window" is a
// normal framed window. In both the cursor is confined to the game window (Mouse::canCapture) and touching the
// edge of the window scrolls the map (LookAtTranslator::canScrollAtScreenEdge), also with more monitors.

#pragma once

#include "Common/GlobalData.h"
#include "GameClient/Display.h"

// TRUE when the game runs as a borderless fullscreen window.
inline Bool ZhoIsBorderlessFullscreen()
{
	if (TheDisplay == nullptr || !TheDisplay->getWindowed())
		return FALSE;
	if (TheGlobalData && TheGlobalData->m_background)
		return FALSE;

	// Once set it stays set (WinMain and the fullscreen fallback in dx8wrapper.cpp may set it at run time).
	static Bool s_on = FALSE;
	if (!s_on)
	{
		char v[8] = "";
		s_on = (::GetEnvironmentVariableA("ZHO_BORDERLESS", v, sizeof(v)) > 0 && v[0] == '1');
	}
	return s_on;
}

// TRUE when input follows the fullscreen rules (edge scrolling on): in every display mode. Only -background test
// runs, which never get the user's mouse, keep the window rules.
inline Bool ZhoIsFullscreenForInput()
{
	return !(TheGlobalData && TheGlobalData->m_background);
}
