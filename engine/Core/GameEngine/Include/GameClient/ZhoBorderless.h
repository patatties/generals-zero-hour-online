// Zero Hour Online: borderless fullscreen.
//
// The launcher starts "Borderless" as a windowed game (-win -xres -yres of the monitor) with ZHO_BORDERLESS=1; the
// renderer then drops the window frame and covers the monitor (dx8wrapper.cpp ZhoBorderless). D3D stays windowed,
// so TheDisplay->getWindowed() is TRUE, but for the player it is fullscreen. Mouse capture and screen edge scrolling
// pick their rules from windowed/fullscreen; with this they use the fullscreen rules in borderless, so the cursor
// is confined to the game's monitor (also with more monitors) and touching the screen edge scrolls the map.

#pragma once

#include "Common/GlobalData.h"
#include "GameClient/Display.h"

// TRUE when the game runs as a borderless fullscreen window: treat it as fullscreen for input rules.
inline Bool ZhoIsBorderlessFullscreen()
{
	if (TheDisplay == nullptr || !TheDisplay->getWindowed())
		return FALSE;
	// -background test runs are off-screen and must never confine the user's cursor
	if (TheGlobalData && TheGlobalData->m_background)
		return FALSE;

	// Once set it stays set (the fullscreen fallback in dx8wrapper.cpp sets it at run time).
	static Bool s_on = FALSE;
	if (!s_on)
	{
		char v[8] = "";
		s_on = (::GetEnvironmentVariableA("ZHO_BORDERLESS", v, sizeof(v)) > 0 && v[0] == '1');
	}
	return s_on;
}

// TRUE when input should follow the fullscreen rules: real fullscreen or borderless fullscreen.
inline Bool ZhoIsFullscreenForInput()
{
	return (TheDisplay && !TheDisplay->getWindowed()) || ZhoIsBorderlessFullscreen();
}
