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

////////////////////////////////////////////////////////////////////////////////
//																																						//
//  (c) 2001-2003 Electronic Arts Inc.																				//
//																																						//
////////////////////////////////////////////////////////////////////////////////

///////////////////////////////////////////////////////////////////////////////////////
// FILE: LanLobbyMenu.cpp
// Author: Chris Huybregts, October 2001
// Description: Lan Lobby Menu
///////////////////////////////////////////////////////////////////////////////////////

// INCLUDES ///////////////////////////////////////////////////////////////////////////////////////
#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "Lib/ZhoLog.h"

#include "Common/crc.h"
#include "Common/GameEngine.h"
#include "Common/GlobalData.h"
#include "Common/MultiplayerSettings.h"
#include "Common/NameKeyGenerator.h"
#include "Common/Player.h"
#include "Common/PlayerTemplate.h"
#include "Common/QuotedPrintable.h"
#include "Common/OptionPreferences.h"
#include "GameClient/AnimateWindowManager.h"
#include "GameClient/ClientInstance.h"
#include "GameClient/GameText.h"
#include "GameClient/MapUtil.h"
#include "GameClient/Mouse.h"
#include "GameClient/WindowLayout.h"
#include "GameClient/Gadget.h"
#include "GameClient/Shell.h"
#include "GameClient/ShellHooks.h"
#include "GameClient/KeyDefs.h"
#include "GameClient/GameInfoWindow.h"
#include "GameClient/GameWindowManager.h"
#include "GameClient/GadgetListBox.h"
#include "GameClient/GadgetPushButton.h"
#include "GameClient/GadgetTextEntry.h"
#include "GameClient/GadgetStaticText.h"
#include "GameClient/MessageBox.h"
#include "GameClient/GameWindowTransitions.h"
#include "GameLogic/GameLogic.h"
#include "GameNetwork/IPEnumeration.h"
#include "GameNetwork/LANAPICallbacks.h"
#include "GameNetwork/NetTest.h"
#include "GameNetwork/ZhoQuickPlay.h"
#include "GameNetwork/LANGameInfo.h"
#include "GameNetwork/Steam/SteamService.h"
#include "GameNetwork/Steam/SteamSocket.h"

Bool LANisShuttingDown = false;
Bool LANbuttonPushed = false;
Bool LANSocketErrorDetected = FALSE;
char *LANnextScreen = nullptr;

static Int	initialGadgetDelay = 2;
static Bool justEntered = FALSE;



LANPreferences::LANPreferences()
{
	loadFromIniFile();
}

LANPreferences::~LANPreferences()
{
}

Bool LANPreferences::loadFromIniFile()
{
	if (rts::ClientInstance::getInstanceId() > 1u)
	{
		AsciiString fname;
		fname.format("Network_Instance%.2u.ini", rts::ClientInstance::getInstanceId());
		return load(fname);
	}

	return load("Network.ini");
}

UnicodeString LANPreferences::getUserName()
{
	UnicodeString ret;

	LANPreferences::const_iterator it = find("UserName");
	if (it != end())
	{
		// Found an user name. Use it if valid.
		ret = QuotedPrintableToUnicodeString(it->second);
		ret.trim();
		if (!ret.isEmpty())
		{
			return ret;
		}
	}

	if (rts::ClientInstance::getInstanceId() > 1u)
	{
		// TheSuperHackers @feature Use the instance id as default user name
		// to avoid duplicate names for multiple client instances.
		ret.format(L"Instance%.2d", rts::ClientInstance::getInstanceId());
		return ret;
	}

	// Use machine name as default user name.
	IPEnumeration IPs;
	ret.translate(IPs.getMachineName());
	return ret;
}

Int LANPreferences::getPreferredColor()
{
	Int ret;
	LANPreferences::const_iterator it = find("Color");
	if (it == end())
	{
		return -1;
	}

	ret = atoi(it->second.str());
	if (ret < -1 || ret >= TheMultiplayerSettings->getNumColors())
		ret = -1;

	return ret;
}

Int LANPreferences::getPreferredFaction()
{
	Int ret;
	LANPreferences::const_iterator it = find("PlayerTemplate");
	if (it == end())
	{
		return PLAYERTEMPLATE_RANDOM;
	}

	ret = atoi(it->second.str());
	if (ret == PLAYERTEMPLATE_OBSERVER || ret < PLAYERTEMPLATE_MIN || ret >= ThePlayerTemplateStore->getPlayerTemplateCount())
		ret = PLAYERTEMPLATE_RANDOM;

	if (ret >= 0)
	{
		const PlayerTemplate *fac = ThePlayerTemplateStore->getNthPlayerTemplate(ret);
		if (!fac)
			ret = PLAYERTEMPLATE_RANDOM;
		else if (fac->getStartingBuilding().isEmpty())
			ret = PLAYERTEMPLATE_RANDOM;
	}

	return ret;
}

Bool LANPreferences::usesSystemMapDir()
{
	OptionPreferences::const_iterator it = find("UseSystemMapDir");
	if (it == end())
		return TRUE;

	if (stricmp(it->second.str(), "yes") == 0) {
		return TRUE;
	}
	return FALSE;
}

AsciiString LANPreferences::getPreferredMap()
{
	AsciiString ret;
	LANPreferences::const_iterator it = find("Map");
	if (it == end())
	{
		ret = getDefaultMap(TRUE);
		return ret;
	}

	ret = QuotedPrintableToAsciiString(it->second);
	ret.trim();
	if (ret.isEmpty() || !isValidMap(ret, TRUE))
	{
		ret = getDefaultMap(TRUE);
		return ret;
	}

	return ret;
}

Int LANPreferences::getNumRemoteIPs()
{
	Int ret;
	LANPreferences::const_iterator it = find("NumRemoteIPs");
	if (it == end())
	{
		ret = 0;
		return ret;
	}

	ret = atoi(it->second.str());
	return ret;
}

UnicodeString LANPreferences::getRemoteIPEntry(Int i)
{
	UnicodeString ret;
	AsciiString key;
	key.format("RemoteIP%d", i);

	AsciiString ipstr;
	AsciiString asciientry;

	LANPreferences::const_iterator it = find(key.str());
	if (it == end())
	{
		asciientry = "";
		return ret;
	}

	asciientry = it->second;

	asciientry.nextToken(&ipstr, ":");
	asciientry.set(asciientry.str() + 1); // skip the ':'

	ret.translate(ipstr);
	if (!asciientry.isEmpty())
	{
		ret.concat(L"(");
		ret.concat(QuotedPrintableToUnicodeString(asciientry));
		ret.concat(L")");
	}

	return ret;
}

static const char superweaponRestrictionKey[] = "SuperweaponRestrict";

Bool LANPreferences::getSuperweaponRestricted() const
{
  LANPreferences::const_iterator it = find(superweaponRestrictionKey);
  if (it == end())
  {
    return false;
  }

  return ( it->second.compareNoCase( "yes" ) == 0 );
}

void LANPreferences::setSuperweaponRestricted( Bool superweaponRestricted )
{
  (*this)[superweaponRestrictionKey] = superweaponRestricted ? "Yes" : "No";
}

static const char startingCashKey[] = "StartingCash";
Money LANPreferences::getStartingCash() const
{
  LANPreferences::const_iterator it = find(startingCashKey);
  if (it == end())
  {
    return TheMultiplayerSettings->getDefaultStartingMoney();
  }

  Money money;
  money.deposit( strtoul( it->second.str(), nullptr, 10 ), FALSE, FALSE );

  return money;
}

void LANPreferences::setStartingCash( const Money & startingCash )
{
  AsciiString option;

  option.format( "%d", startingCash.countMoney() );

  (*this)[startingCashKey] = option;
}

// PRIVATE DATA ///////////////////////////////////////////////////////////////////////////////////


// window ids ------------------------------------------------------------------------------
static NameKeyType parentLanLobbyID = NAMEKEY_INVALID;
static NameKeyType buttonBackID = NAMEKEY_INVALID;
static NameKeyType buttonClearID = NAMEKEY_INVALID;
static NameKeyType buttonHostID = NAMEKEY_INVALID;
static NameKeyType buttonJoinID = NAMEKEY_INVALID;
static NameKeyType buttonDirectConnectID = NAMEKEY_INVALID;
static NameKeyType buttonChatID = NAMEKEY_INVALID;
static NameKeyType staticToolTipID = NAMEKEY_INVALID;
static NameKeyType textEntryPlayerNameID = NAMEKEY_INVALID;
static NameKeyType textEntryChatID = NAMEKEY_INVALID;
static NameKeyType listboxPlayersID = NAMEKEY_INVALID;
static NameKeyType staticTextGameInfoID = NAMEKEY_INVALID;


// Window Pointers ------------------------------------------------------------------------
static GameWindow *parentLanLobby = nullptr;
static GameWindow *buttonBack = nullptr;
static GameWindow *buttonClear = nullptr;
static GameWindow *buttonHost = nullptr;
static GameWindow *buttonJoin = nullptr;
static GameWindow *buttonDirectConnect = nullptr;
static GameWindow *buttonChat = nullptr;
static GameWindow *staticToolTip = nullptr;
static GameWindow *textEntryPlayerName = nullptr;
static GameWindow *textEntryChat = nullptr;
static GameWindow *staticTextGameInfo = nullptr;

//external declarations of the Gadgets the callbacks can use
NameKeyType listboxChatWindowID = NAMEKEY_INVALID;
GameWindow *listboxChatWindow = nullptr;
GameWindow *listboxPlayers = nullptr;
NameKeyType listboxGamesID = NAMEKEY_INVALID;
GameWindow *listboxGames = nullptr;

// hack to disable framerate limiter in LAN games
//static Bool shellmapOn;
static Bool useFpsLimit;
static UnicodeString defaultName;

static void playerTooltip(GameWindow *window,
													WinInstanceData *instData,
													UnsignedInt mouse)
{
	Int x, y, row, col;
	x = LOLONGTOSHORT(mouse);
	y = HILONGTOSHORT(mouse);

	GadgetListBoxGetEntryBasedOnXY(window, x, y, row, col);

	if (row == -1 || col == -1)
	{
		//TheMouse->setCursorTooltip( TheGameText->fetch("TOOLTIP:LobbyPlayers") );
		return;
	}

	UnsignedInt playerIP = (UnsignedInt)(uintptr_t)GadgetListBoxGetItemData( window, row, col );
	LANPlayer *player = TheLAN->LookupPlayer(playerIP);
	if (!player)
	{
		DEBUG_CRASH(("No player info in listbox!"));
		//TheMouse->setCursorTooltip( TheGameText->fetch("TOOLTIP:LobbyPlayers") );
		return;
	}

	setLANPlayerTooltip(player);
}


//-------------------------------------------------------------------------------------------------
// Mod: Online over Steam.
// The LAN lobby works unchanged; its "network" is a Steam room shared by everybody in the
// Online menu. The game list is the lobby browser. Direct Connect becomes "invite friends".
//-------------------------------------------------------------------------------------------------
static UnsignedInt steamPendingJoinSince = 0;
static const UnsignedInt STEAM_PENDING_JOIN_TIMEOUT_MS = 30 * 1000;
static UnsignedInt mpNextPendingJoinMove = 0;

static void steamChat(const WideChar *text)
{
	if (listboxChatWindow)
		GadgetListBoxAddEntryText(listboxChatWindow, UnicodeString(text), chatSystemColor, -1, 0);
}

static void initSteamLobby()
{
	if (!SteamLAN_IsActive())
		return;

	// Back in the lobby: nothing hosted; friends can still "Join game" to come to this lobby.
	TheSteam->setLobbyPresence();
	steamPendingJoinSince = 0;
	mpNextPendingJoinMove = 0;

	if (TheSteam->isInRoom())
	{
		UnicodeString text;
		{ Int n = TheSteam->getRoomMemberCount(); text.format(L"Online via Steam: %d %ls in the lobby.", n, n == 1 ? L"player" : L"players"); }
		steamChat(text.str());
	}
	else
	{
		steamChat(L"Online via Steam: joining the lobby...");
	}
}

static void updateSteamLobby()
{
	if (!SteamLAN_IsActive() || TheLAN == nullptr)
		return;

	if (TheSteam->consumeRoomEntered())
	{
		UnicodeString text;
		{ Int n = TheSteam->getRoomMemberCount(); text.format(L"Connected. %d %ls in the lobby.", n, n == 1 ? L"player" : L"players"); }
		steamChat(text.str());
		// Introduce ourselves to the room and ask who is hosting what.
		TheLAN->RequestSetName(TheLAN->GetMyName());
		TheLAN->RequestLocations();
	}

	// A friend's "Join game" from Steam: join his game as soon as it shows up in the list.
	UnsignedInt host = TheSteam->getPendingJoin();
	if (host != 0 && TheSteam->isInRoom() && !LANbuttonPushed)
	{
		UnsignedInt now = timeGetTime();
		if (steamPendingJoinSince == 0)
		{
			steamPendingJoinSince = now;
			steamChat(L"Joining your friend...");
		}
		// Not in the same lobby (yet): follow the friend to theirs.
		if (!TheSteam->isRoomMember(host) && (Int)(now - mpNextPendingJoinMove) >= 0)
		{
			mpNextPendingJoinMove = now + 3000;
			TheSteam->joinFriend(host);
		}
		LANGameInfo *game = TheLAN->LookupGameByHost(host);
		if (game != nullptr && !game->isGameInProgress())
		{
			TheSteam->clearPendingJoin();
			steamPendingJoinSince = 0;
			TheLAN->RequestGameJoin(game);
		}
		else if (now - steamPendingJoinSince > STEAM_PENDING_JOIN_TIMEOUT_MS)
		{
			TheSteam->clearPendingJoin();
			steamPendingJoinSince = 0;
			if (TheSteam->isRoomMember(host))
				steamChat(L"You are in the lobby with your friend. Your friend is not hosting a game right now.");
			else
				steamChat(L"Could not reach your friend's lobby.");
		}
	}
}

//-------------------------------------------------------------------------------------------------
// Mod: the multiplayer screen, after Age of Empires II: Definitive Edition.
// One screen for Online (Steam) and LAN: a server browser with columns, sorting and filters,
// a Steam friends panel (join, invite) and a friends-only host option. EA's LanLobbyMenu.wnd
// is not changed or shipped: its controls are moved, and the new ones are made here, with the
// look (images, colors, fonts) of the existing ones.
//-------------------------------------------------------------------------------------------------
enum MPColumn { MP_COL_GAME, MP_COL_MAP, MP_COL_PLAYERS, MP_COL_PING, MP_COL_STATUS, MP_NUM_COLUMNS };
static const Int mpColumnPercent[MP_NUM_COLUMNS] = { 25, 38, 13, 11, 13 };
static const WideChar *mpColumnTitle[MP_NUM_COLUMNS] = { L"Game", L"Map", L"Players", L"Ping", L"Status" };
static const Int MP_MAX_FRIENDS = 200;
static const Int MP_MAX_GAMES = 128;
static const UnsignedInt MP_REFRESH_MS = 2000;
static const char *MP_VISIBILITY_KEY = "vis";

static Bool mpHideFull = FALSE;
static Bool mpHideStarted = FALSE;
static Bool mpFriendsOnly = FALSE;
static Bool mpShowFriends = TRUE;
static Int mpSortColumn = MP_COL_PING;
static Bool mpSortDescending = FALSE;
static UnsignedInt mpNextRefresh = 0;
static UnicodeString mpDirectConnectText;

static NameKeyType mpButtonOnlineID = NAMEKEY_INVALID;
static NameKeyType mpButtonLanID = NAMEKEY_INVALID;
static NameKeyType mpButtonHideFullID = NAMEKEY_INVALID;
static NameKeyType mpButtonHideStartedID = NAMEKEY_INVALID;
static NameKeyType mpButtonRefreshID = NAMEKEY_INVALID;
static NameKeyType mpButtonFriendsOnlyID = NAMEKEY_INVALID;
static NameKeyType mpButtonTabLobbyID = NAMEKEY_INVALID;
static NameKeyType mpButtonTabFriendsID = NAMEKEY_INVALID;
static NameKeyType mpListboxFriendsID = NAMEKEY_INVALID;
static NameKeyType mpHeaderID[MP_NUM_COLUMNS] = { NAMEKEY_INVALID, NAMEKEY_INVALID, NAMEKEY_INVALID, NAMEKEY_INVALID, NAMEKEY_INVALID };

static GameWindow *mpButtonOnline = nullptr;
static GameWindow *mpButtonLan = nullptr;
static GameWindow *mpButtonHideFull = nullptr;
static GameWindow *mpButtonHideStarted = nullptr;
static GameWindow *mpButtonRefresh = nullptr;
static GameWindow *mpButtonFriendsOnly = nullptr;
static GameWindow *mpButtonTabLobby = nullptr;
static GameWindow *mpButtonTabFriends = nullptr;
static GameWindow *mpListboxFriends = nullptr;
static GameWindow *mpTitle = nullptr;
static GameWindow *mpHeader[MP_NUM_COLUMNS] = { nullptr, nullptr, nullptr, nullptr, nullptr };

static const Color mpColorOpen = GameMakeColor(255, 255, 255, 255);
static const Color mpColorFriend = GameMakeColor(186, 255, 12, 255);
static const Color mpColorGrey = GameMakeColor(150, 150, 150, 255);
static const Color mpColorPlaying = GameMakeColor(255, 214, 80, 255);

static Bool mpIsSteam() { return SteamLAN_IsActive() && TheSteam != nullptr && TheSteam->isAvailable(); }

static void mpChat(const UnicodeString &text)
{
	if (listboxChatWindow)
		GadgetListBoxAddEntryText(listboxChatWindow, text, chatSystemColor, -1, 0);
}

// --- preferences (Network.ini in the user's data folder) -----------------------------------------
static Bool mpPrefBool(LANPreferences &prefs, const char *key, Bool def)
{
	LANPreferences::const_iterator it = prefs.find(key);
	if (it == prefs.end())
		return def;
	return it->second.compareNoCase("yes") == 0;
}

static void mpLoadPrefs()
{
	LANPreferences prefs;
	mpHideFull = mpPrefBool(prefs, "BrowserHideFull", FALSE);
	mpHideStarted = mpPrefBool(prefs, "BrowserHideInGame", FALSE);
	mpFriendsOnly = mpPrefBool(prefs, "HostFriendsOnly", FALSE);
	mpShowFriends = mpPrefBool(prefs, "BrowserShowFriends", TRUE);
	mpSortDescending = mpPrefBool(prefs, "BrowserSortDescending", FALSE);
	LANPreferences::const_iterator it = prefs.find("BrowserSort");
	mpSortColumn = (it != prefs.end()) ? atoi(it->second.str()) : MP_COL_PING;
	if (mpSortColumn < 0 || mpSortColumn >= MP_NUM_COLUMNS)
		mpSortColumn = MP_COL_PING;
}

static void mpSavePrefs()
{
	LANPreferences prefs;
	prefs["BrowserHideFull"] = mpHideFull ? "Yes" : "No";
	prefs["BrowserHideInGame"] = mpHideStarted ? "Yes" : "No";
	prefs["HostFriendsOnly"] = mpFriendsOnly ? "Yes" : "No";
	prefs["BrowserShowFriends"] = mpShowFriends ? "Yes" : "No";
	prefs["BrowserSortDescending"] = mpSortDescending ? "Yes" : "No";
	AsciiString sort;
	sort.format("%d", mpSortColumn);
	prefs["BrowserSort"] = sort;
	prefs.write();
}

// --- layout: LanLobbyMenu.wnd was made for 800x600; map that onto the real screen -----------------
static Real mpScaleX = 1.0f, mpScaleY = 1.0f, mpOffsetX = 0.0f, mpOffsetY = 0.0f;

static Bool mpInitMapping()
{
	// Two known corners of the original layout: Host button (54,507) and Back button (747,543),
	// and the name entry's top (81). Whatever the screen size or menu scaling, this maps onto it.
	if (buttonHost == nullptr || buttonBack == nullptr || textEntryPlayerName == nullptr)
		return FALSE;
	Int hx, hy, bx, by, bw, bh, tx, ty;
	buttonHost->winGetScreenPosition(&hx, &hy);
	buttonBack->winGetScreenPosition(&bx, &by);
	buttonBack->winGetSize(&bw, &bh);
	textEntryPlayerName->winGetScreenPosition(&tx, &ty);
	mpScaleX = (Real)(bx + bw - hx) / (747.0f - 54.0f);
	mpScaleY = (Real)(by + bh - ty) / (543.0f - 81.0f);
	if (mpScaleX < 0.2f || mpScaleY < 0.2f)
		return FALSE;
	mpOffsetX = hx - 54.0f * mpScaleX;
	mpOffsetY = ty - 81.0f * mpScaleY;
	return TRUE;
}

static Int mpScreenX(Int x) { return REAL_TO_INT_FLOOR(mpOffsetX + x * mpScaleX + 0.5f); }
static Int mpScreenY(Int y) { return REAL_TO_INT_FLOOR(mpOffsetY + y * mpScaleY + 0.5f); }

/// Moves and sizes a window to a rectangle of the original 800x600 layout.
static void mpPlace(GameWindow *win, Int x1, Int y1, Int x2, Int y2)
{
	if (win == nullptr)
		return;
	Int px = 0, py = 0;
	if (win->winGetParent())
		win->winGetParent()->winGetScreenPosition(&px, &py);
	win->winSetPosition(mpScreenX(x1) - px, mpScreenY(y1) - py);
	win->winSetSize(mpScreenX(x2) - mpScreenX(x1), mpScreenY(y2) - mpScreenY(y1));
}

static void mpCopyLook(WinInstanceData &to, WinInstanceData *from)
{
	to.m_style = from->m_style;
	for (Int i = 0; i < MAX_DRAW_DATA; ++i)
	{
		to.m_enabledDrawData[i] = from->m_enabledDrawData[i];
		to.m_disabledDrawData[i] = from->m_disabledDrawData[i];
		to.m_hiliteDrawData[i] = from->m_hiliteDrawData[i];
	}
	to.m_enabledText = from->m_enabledText;
	to.m_disabledText = from->m_disabledText;
	to.m_hiliteText = from->m_hiliteText;
	to.m_imeCompositeText = from->m_imeCompositeText;
	to.m_imageOffset = from->m_imageOffset;
}

static void mpCopyDrawData(GameWindow *to, GameWindow *from)
{
	if (to == nullptr || from == nullptr)
		return;
	WinInstanceData *t = to->winGetInstanceData();
	WinInstanceData *f = from->winGetInstanceData();
	for (Int i = 0; i < MAX_DRAW_DATA; ++i)
	{
		t->m_enabledDrawData[i] = f->m_enabledDrawData[i];
		t->m_disabledDrawData[i] = f->m_disabledDrawData[i];
		t->m_hiliteDrawData[i] = f->m_hiliteDrawData[i];
	}
}

static NameKeyType mpKey(const char *name)
{
	AsciiString full;
	full.format("LanLobbyMenu.wnd:%s", name);
	return TheNameKeyGenerator->nameToKey(full);
}

/// A push button that looks like templ, at a parent-relative pixel rectangle.
static GameWindow *mpMakeButtonPx(GameWindow *parent, GameWindow *templ, const char *name, const WideChar *text,
	Int x, Int y, Int w, Int h, GameFont *font, Bool checkLike)
{
	NameKeyType id = mpKey(name);
	GameWindow *win = TheWindowManager->winGetWindowFromId(nullptr, id);
	if (win == nullptr)
	{
		if (parent == nullptr || templ == nullptr)
			return nullptr;
		WinInstanceData inst;
		inst.init();
		mpCopyLook(inst, templ->winGetInstanceData());
		inst.m_id = id;
		inst.m_decoratedNameString.format("LanLobbyMenu.wnd:%s", name);
		inst.m_font = font;
		UnsignedInt status = (templ->winGetStatus() & ~(WIN_STATUS_HIDDEN | WIN_STATUS_CHECK_LIKE)) | WIN_STATUS_ENABLED;
		win = TheWindowManager->gogoGadgetPushButton(parent, status, x, y, w, h, &inst, font, FALSE);
		if (win == nullptr)
			return nullptr;
		if (checkLike)
			GadgetButtonEnableCheckLike(win, TRUE, FALSE);
	}
	else
	{
		Int px = 0, py = 0;
		if (win->winGetParent())
			win->winGetParent()->winGetScreenPosition(&px, &py);
		Int ppx = 0, ppy = 0;
		if (parent)
			parent->winGetScreenPosition(&ppx, &ppy);
		win->winSetPosition(x + ppx - px, y + ppy - py);
		win->winSetSize(w, h);
	}
	GadgetButtonSetText(win, UnicodeString(text));
	return win;
}

static GameWindow *mpMakeButton(GameWindow *parent, GameWindow *templ, const char *name, const WideChar *text,
	Int x1, Int y1, Int x2, Int y2, GameFont *font, Bool checkLike)
{
	Int px = 0, py = 0;
	if (parent)
		parent->winGetScreenPosition(&px, &py);
	return mpMakeButtonPx(parent, templ, name, text, mpScreenX(x1) - px, mpScreenY(y1) - py,
		mpScreenX(x2) - mpScreenX(x1), mpScreenY(y2) - mpScreenY(y1), font, checkLike);
}

/// Gives an empty listbox other columns (widths in percent of the width without the scroll bar).
static Bool mpSetListColumns(GameWindow *listbox, Int columns, const Int *percent)
{
	ListboxData *data = listbox ? (ListboxData *)listbox->winGetUserData() : nullptr;
	if (data == nullptr || columns < 1)
		return FALSE;
	GadgetListBoxReset(listbox);
	if (data->columns != columns || data->columnWidthPercentage == nullptr)
	{
		delete[] data->columnWidthPercentage;
		delete[] data->columnWidth;
		data->columns = columns;
		data->columnWidthPercentage = NEW Int[columns];
		data->columnWidth = NEW Int[columns];
	}
	for (Int i = 0; i < columns; ++i)
	{
		data->columnWidthPercentage[i] = percent[i];
		data->columnWidth[i] = 0;
	}
	Int w, h;
	listbox->winGetSize(&w, &h);
	listbox->winSetSize(w, h);	// recomputes the column widths
	return TRUE;
}

static GameWindow *mpMakeListBox(GameWindow *parent, GameWindow *templ, const char *name,
	Int x1, Int y1, Int x2, Int y2, Int columns, const Int *percent)
{
	NameKeyType id = mpKey(name);
	GameWindow *win = TheWindowManager->winGetWindowFromId(nullptr, id);
	if (win != nullptr)
	{
		mpPlace(win, x1, y1, x2, y2);
		return win;
	}
	if (parent == nullptr || templ == nullptr)
		return nullptr;

	WinInstanceData inst;
	inst.init();
	mpCopyLook(inst, templ->winGetInstanceData());
	inst.m_id = id;
	inst.m_decoratedNameString.format("LanLobbyMenu.wnd:%s", name);
	inst.m_font = templ->winGetFont();

	ListboxData data;
	memset(&data, 0, sizeof(data));
	data.listLength = MP_MAX_FRIENDS;
	data.columns = (Short)columns;
	if (columns > 1)
	{
		data.columnWidthPercentage = NEW Int[columns];	// owned by the listbox from here on
		for (Int i = 0; i < columns; ++i)
			data.columnWidthPercentage[i] = percent[i];
	}
	data.scrollBar = TRUE;
	data.audioFeedback = TRUE;

	Int px = 0, py = 0;
	parent->winGetScreenPosition(&px, &py);
	UnsignedInt status = (templ->winGetStatus() & ~WIN_STATUS_HIDDEN) | WIN_STATUS_ENABLED;
	win = TheWindowManager->gogoGadgetListBox(parent, status, mpScreenX(x1) - px, mpScreenY(y1) - py,
		mpScreenX(x2) - mpScreenX(x1), mpScreenY(y2) - mpScreenY(y1), &inst, &data, templ->winGetFont(), FALSE);
	if (win == nullptr)
		return nullptr;

	// The scroll bar parts get the look of the template's scroll bar.
	mpCopyDrawData(GadgetListBoxGetUpButton(win), GadgetListBoxGetUpButton(templ));
	mpCopyDrawData(GadgetListBoxGetDownButton(win), GadgetListBoxGetDownButton(templ));
	GameWindow *slider = GadgetListBoxGetSlider(win);
	GameWindow *templSlider = GadgetListBoxGetSlider(templ);
	mpCopyDrawData(slider, templSlider);
	if (slider && templSlider)
		mpCopyDrawData(slider->winGetChild(), templSlider->winGetChild());
	return win;
}

/// Hides the old "Players" and "Games" captions: the column headers and tabs replace them.
static void mpHideOldCaptions(GameWindow *window, Int depth)
{
	if (window == nullptr || depth > 4)
		return;
	for (GameWindow *child = window->winGetChild(); child; child = child->winGetNext())
	{
		if (BitIsSet(child->winGetStyle(), GWS_STATIC_TEXT) && child != staticTextGameInfo)
		{
			Int sx, sy;
			child->winGetScreenPosition(&sx, &sy);
			Real x = (sx - mpOffsetX) / mpScaleX;
			Real y = (sy - mpOffsetY) / mpScaleY;
			if (y >= 38.0f && y <= 60.0f && x < 120.0f && mpTitle == nullptr)
				mpTitle = child;	// "LAN LOBBY"
			else if (y >= 95.0f && y <= 125.0f && x < 500.0f)
			{
				GadgetStaticTextSetText(child, UnicodeString::TheEmptyString);
				child->winHide(TRUE);
			}
		}
		else if (!BitIsSet(child->winGetStyle(), GWS_PUSH_BUTTON | GWS_SCROLL_LISTBOX | GWS_ENTRY_FIELD))
		{
			mpHideOldCaptions(child, depth + 1);
		}
	}
}

// --- the game list ------------------------------------------------------------------------------
struct MPGameRow
{
	LANGameInfo *game;
	UnsignedInt host;
	UnicodeString name;
	UnicodeString map;
	Int players;
	Int maxPlayers;
	Int ping;	///< -1 unknown
	Int state;	///< 0 open, 1 full, 2 in game
	Bool friendHost;
};

static UnicodeString mpMapName(LANGameInfo *game)
{
	UnicodeString map;
	const MapMetaData *mapData = TheMapCache ? TheMapCache->findMap(game->getMap()) : nullptr;
	if (mapData != nullptr)
	{
		map = mapData->m_displayName;
	}
	else
	{
		// Not on this PC (yet): the map will be transferred. Show its file name.
		AsciiString path = game->getMap();
		const char *leaf = path.str();
		const char *slash = strrchr(leaf, '\\');
		if (slash)
			leaf = slash + 1;
		AsciiString name = leaf;
		if (name.endsWithNoCase(".map"))
			name.truncateBy(4);
		map.translate(name);
	}
	return map;
}

static Int mpCompare(const MPGameRow &a, const MPGameRow &b)
{
	// Games in progress always sink to the bottom; then the chosen column.
	if ((a.state == 2) != (b.state == 2))
		return (a.state == 2) ? 1 : -1;
	Int result = 0;
	switch (mpSortColumn)
	{
	case MP_COL_GAME:		result = a.name.compareNoCase(b.name); break;
	case MP_COL_MAP:		result = a.map.compareNoCase(b.map); break;
	case MP_COL_PLAYERS:	result = a.players - b.players; break;
	case MP_COL_STATUS:		result = a.state - b.state; break;
	case MP_COL_PING:
	default:
		{
			Int pa = a.ping < 0 ? 100000 : a.ping;
			Int pb = b.ping < 0 ? 100000 : b.ping;
			result = pa - pb;
			break;
		}
	}
	if (mpSortDescending)
		result = -result;
	if (result == 0)
		result = a.name.compareNoCase(b.name);
	return result;
}

static void mpDisplayGameList(GameWindow *listbox, LANGameInfo *gameList)
{
	if (listbox == nullptr)
		return;
	if (GadgetListBoxGetNumColumns(listbox) < MP_NUM_COLUMNS)
	{
		LANDisplayGameList(listbox, gameList);	// the browser could not be set up: classic list
		return;
	}

	// Keep the selection and the scroll position.
	Int selectedIndex = -1;
	GadgetListBoxGetSelected(listbox, &selectedIndex);
	UnsignedInt selectedHost = (selectedIndex >= 0) ? (UnsignedInt)(uintptr_t)GadgetListBoxGetItemData(listbox, selectedIndex, 0) : 0;
	Int topEntry = GadgetListBoxGetTopVisibleEntry(listbox);

	static MPGameRow rows[MP_MAX_GAMES];
	Int numRows = 0;
	Int numGames = 0;
	Bool steam = mpIsSteam();
	UnsignedInt localIP = TheLAN ? TheLAN->GetLocalIP() : 0;
	for (LANGameInfo *game = gameList; game != nullptr; game = game->getNext())
	{
		++numGames;
		MPGameRow &row = rows[numRows];
		row.game = game;
		row.host = game->getIP(0);
		// the host's name for its game (-gameName) when it gave one, else the host's player name
		row.name = game->getZhoTitle().isEmpty() ? game->getPlayerName(0) : game->getZhoTitle();
		if (game->isZhoLocked())
			row.name.concat(L" [password]");
		row.map = mpMapName(game);
		row.players = game->getNumPlayers();
		row.maxPlayers = game->getMaxPlayers();
		row.state = game->isGameInProgress() ? 2 : (row.maxPlayers > 0 && row.players >= row.maxPlayers) ? 1 : 0;
		row.ping = steam ? TheSteam->getPingToIP(row.host) : -1;
		row.friendHost = steam && TheSteam->isFriend(row.host);

		if (mpHideFull && row.state == 1)
			continue;
		if (mpHideStarted && row.state == 2)
			continue;
		// A friends-only host is hidden from everybody else.
		if (steam && row.host != localIP && !row.friendHost && TheSteam->getMemberData(row.host, MP_VISIBILITY_KEY) == "friends")
			continue;
		if (numRows < MP_MAX_GAMES - 1)
			++numRows;
	}

	// Insertion sort: the list is short.
	for (Int i = 1; i < numRows; ++i)
	{
		for (Int j = i; j > 0 && mpCompare(rows[j - 1], rows[j]) > 0; --j)
		{
			MPGameRow tmp = rows[j - 1];
			rows[j - 1] = rows[j];
			rows[j] = tmp;
		}
	}

	GadgetListBoxReset(listbox);
	Int indexToSelect = -1;
	for (Int i = 0; i < numRows; ++i)
	{
		const MPGameRow &row = rows[i];
		Color color = (row.state == 2) ? gameInProgressColor : (row.state == 1) ? mpColorGrey : (row.friendHost ? mpColorFriend : gameColor);

		UnicodeString name = row.name;
		if (row.friendHost)
			name.concat(L" *");
		Int added = GadgetListBoxAddEntryText(listbox, name, color, -1, MP_COL_GAME);
		if (added < 0)
			break;
		GadgetListBoxSetItemData(listbox, (void *)(uintptr_t)row.host, added, 0);
		GadgetListBoxAddEntryText(listbox, row.map, color, added, MP_COL_MAP);

		UnicodeString text;
		text.format(L"%d/%d", row.players, row.maxPlayers);
		GadgetListBoxAddEntryText(listbox, text, color, added, MP_COL_PLAYERS);

		if (!steam)
			text = L"LAN";
		else if (row.host == localIP)
			text = L"-";
		else if (row.ping < 0)
			text = L"?";
		else
			text.format(L"%d", row.ping);
		GadgetListBoxAddEntryText(listbox, text, color, added, MP_COL_PING);

		text = (row.state == 2) ? L"In game" : (row.state == 1) ? L"Full" : L"Open";
		GadgetListBoxAddEntryText(listbox, text, color, added, MP_COL_STATUS);

		if (row.host == selectedHost && selectedHost != 0)
			indexToSelect = added;
	}

	if (topEntry > 0 && topEntry < numRows)
		GadgetListBoxSetTopVisibleEntry(listbox, topEntry);
	if (indexToSelect >= 0)
		GadgetListBoxSetSelected(listbox, indexToSelect);
	else
		HideGameInfoWindow(TRUE);

	if (mpButtonRefresh)
	{
		UnicodeString text;
		if (numRows == numGames)
			text.format(L"Refresh (%d)", numGames);
		else
			text.format(L"Refresh (%d/%d)", numRows, numGames);
		GadgetButtonSetText(mpButtonRefresh, text);
	}
}

static void mpRefreshGameList()
{
	if (TheLAN && listboxGames && !LANbuttonPushed)
		mpDisplayGameList(listboxGames, TheLAN->GetGameList());
}

/// The game in a row of the browser (rows are sorted and filtered, so not the list offset).
static LANGameInfo *mpGameFromRow(Int row)
{
	if (TheLAN == nullptr || listboxGames == nullptr || row < 0)
		return nullptr;
	if (GadgetListBoxGetNumColumns(listboxGames) < MP_NUM_COLUMNS)
		return TheLAN->LookupGameByListOffset(row);
	UnsignedInt host = (UnsignedInt)(uintptr_t)GadgetListBoxGetItemData(listboxGames, row, 0);
	return host ? TheLAN->LookupGameByHost(host) : nullptr;
}

static void mpUpdateHeaders()
{
	for (Int i = 0; i < MP_NUM_COLUMNS; ++i)
	{
		if (mpHeader[i] == nullptr)
			continue;
		UnicodeString text = mpColumnTitle[i];
		if (i == mpSortColumn)
			text.concat(mpSortDescending ? L" v" : L" ^");
		GadgetButtonSetText(mpHeader[i], text);
	}
}

// --- the friends panel ----------------------------------------------------------------------------
static UnicodeString mpFriendStatus(const SteamService::FriendInfo &f, Color &color)
{
	switch (f.state)
	{
	case SteamService::FRIEND_IN_ROOM:
		if (TheLAN && TheLAN->LookupGameByHost(f.ip))
		{
			color = mpColorFriend;
			return UnicodeString(L"Hosting");
		}
		color = mpColorFriend;
		return UnicodeString(L"In lobby");
	case SteamService::FRIEND_IN_GAME:
		color = mpColorPlaying;
		return UnicodeString(L"In Zero Hour");
	case SteamService::FRIEND_PLAYING_OTHER:
		color = mpColorGrey;
		return UnicodeString(L"In other game");
	case SteamService::FRIEND_AWAY:
		color = mpColorGrey;
		return UnicodeString(L"Away");
	case SteamService::FRIEND_ONLINE:
	default:
		color = mpColorOpen;
		return UnicodeString(L"Online");
	}
}

static void mpRefreshFriends()
{
	if (mpListboxFriends == nullptr || !mpIsSteam())
		return;

	static SteamService::FriendInfo friends[MP_MAX_FRIENDS];
	Int count = TheSteam->getFriends(friends, MP_MAX_FRIENDS - 1);

	Int selected = -1;
	GadgetListBoxGetSelected(mpListboxFriends, &selected);
	UnsignedInt selectedIP = (selected >= 0) ? (UnsignedInt)(uintptr_t)GadgetListBoxGetItemData(mpListboxFriends, selected, 0) : 0;
	Int topEntry = GadgetListBoxGetTopVisibleEntry(mpListboxFriends);

	GadgetListBoxReset(mpListboxFriends);
	Int indexToSelect = -1;
	for (Int i = 0; i < count; ++i)
	{
		Color color;
		UnicodeString status = mpFriendStatus(friends[i], color);
		Int added = GadgetListBoxAddEntryText(mpListboxFriends, friends[i].name, color, -1, 0);
		if (added < 0)
			break;
		GadgetListBoxAddEntryText(mpListboxFriends, status, color, added, 1);
		GadgetListBoxSetItemData(mpListboxFriends, (void *)(uintptr_t)friends[i].ip, added, 0);
		if (friends[i].ip == selectedIP)
			indexToSelect = added;
	}
	if (topEntry > 0 && topEntry < count)
		GadgetListBoxSetTopVisibleEntry(mpListboxFriends, topEntry);
	if (indexToSelect >= 0)
		GadgetListBoxSetSelected(mpListboxFriends, indexToSelect);

	if (mpButtonTabFriends)
	{
		UnicodeString text;
		text.format(L"Friends (%d)", count);
		GadgetButtonSetText(mpButtonTabFriends, text);
	}
}

static void mpUpdateLobbyTab()
{
	if (mpButtonTabLobby && listboxPlayers)
	{
		UnicodeString text;
		text.format(L"Lobby (%d)", GadgetListBoxGetNumEntries(listboxPlayers));
		GadgetButtonSetText(mpButtonTabLobby, text);
	}
}

/// Join a friend's game, go to his lobby, or invite him: whatever brings you together.
static void mpFriendAction(UnsignedInt ip)
{
	if (!mpIsSteam() || ip == 0 || TheLAN == nullptr)
		return;
	UnicodeString name = TheSteam->getNameForIP(ip);
	UnicodeString text;

	LANGameInfo *game = TheLAN->LookupGameByHost(ip);
	if (game != nullptr && !game->isGameInProgress())
	{
		text.format(L"Joining %ls's game...", name.str());
		mpChat(text);
		TheLAN->RequestGameJoin(game);
		return;
	}

	unsigned __int64 lobby = TheSteam->getFriendLobby(ip);
	if (lobby != 0 && lobby != TheSteam->getRoomID() && !TheSteam->isRoomMember(ip))
	{
		text.format(L"Going to %ls's lobby...", name.str());
		mpChat(text);
		TheSteam->joinFriend(ip);
		return;
	}

	if (TheSteam->inviteFriend(ip))
		text.format(L"Invited %ls. They get a Steam invite and land here, in your game if you host one.", name.str());
	else
		text.format(L"Could not invite %ls.", name.str());
	mpChat(text);
}

static UnsignedInt mpSelectedFriend()
{
	if (mpListboxFriends == nullptr || mpListboxFriends->winIsHidden())
		return 0;
	Int selected = -1;
	GadgetListBoxGetSelected(mpListboxFriends, &selected);
	return (selected >= 0) ? (UnsignedInt)(uintptr_t)GadgetListBoxGetItemData(mpListboxFriends, selected, 0) : 0;
}

// --- showing the right parts for Online or LAN -------------------------------------------------------
/// Shows on/off on a button. The template's "pushed" images are not drawn for a held-down state,
/// so a choice that is on gets the highlight text color, and a toggle gets [X] / [ ].
static void mpShowChoice(GameWindow *button, Bool on)
{
	if (button == nullptr)
		return;
	WinInstanceData *inst = button->winGetInstanceData();
	button->winSetEnabledTextColors(on ? mpColorFriend : mpColorOpen, inst->m_enabledText.borderColor);
}

static void mpShowToggle(GameWindow *button, Bool on, const WideChar *label)
{
	if (button == nullptr)
		return;
	UnicodeString text;
	text.format(L"%ls %ls", on ? L"[X]" : L"[  ]", label);
	GadgetButtonSetText(button, text);
	mpShowChoice(button, on);
}

static void mpApplySource()
{
	Bool steam = mpIsSteam();
	mpShowChoice(mpButtonOnline, steam);
	mpShowChoice(mpButtonLan, !steam);
	if (mpButtonFriendsOnly)
		mpButtonFriendsOnly->winHide(!steam);
	mpShowToggle(mpButtonFriendsOnly, mpFriendsOnly, L"Friends only");
	mpShowToggle(mpButtonHideFull, mpHideFull, L"Hide full");
	mpShowToggle(mpButtonHideStarted, mpHideStarted, L"Hide in game");

	Bool friends = steam && mpShowFriends && mpListboxFriends != nullptr;
	if (mpButtonTabFriends)
		mpButtonTabFriends->winHide(!steam);
	mpShowChoice(mpButtonTabFriends, friends);
	mpShowChoice(mpButtonTabLobby, !friends);
	if (mpListboxFriends)
		mpListboxFriends->winHide(!friends);
	if (listboxPlayers)
		listboxPlayers->winHide(friends);

	if (steam)
		TheSteam->setMemberData(MP_VISIBILITY_KEY, mpFriendsOnly ? "friends" : "public");
	if (mpTitle)
		GadgetStaticTextSetText(mpTitle, steam ? UnicodeString(L"MULTIPLAYER - ONLINE") : UnicodeString(L"MULTIPLAYER - LAN"));
	if (buttonDirectConnect)
		GadgetButtonSetText(buttonDirectConnect, steam ? UnicodeString(L"INVITE FRIEND") : mpDirectConnectText);

	mpUpdateLobbyTab();
	mpRefreshFriends();
	mpUpdateHeaders();
}

/// Builds the browser: moves the .wnd controls and makes the new ones.
static void mpBuildScreen()
{
	if (!mpInitMapping() || listboxGames == nullptr)
		return;

	mpLoadPrefs();
	GameWindow *parent = listboxGames->winGetParent();
	GameWindow *smallTemplate = buttonClear ? buttonClear : buttonHost;
	GameFont *smallFont = smallTemplate ? smallTemplate->winGetFont() : nullptr;
	GameFont *listFont = listboxGames->winGetFont();

	mpTitle = nullptr;
	mpHideOldCaptions(parentLanLobby ? parentLanLobby : parent, 0);

	// Row 1, right: where to play.
	mpButtonOnline = mpMakeButton(parent, smallTemplate, "ZHOButtonOnline", L"Online", 540, 79, 643, 101, smallFont, FALSE);
	mpButtonLan = mpMakeButton(parent, smallTemplate, "ZHOButtonLAN", L"LAN", 647, 79, 751, 101, smallFont, FALSE);

	// Row 2: filters and the host option.
	mpButtonHideFull = mpMakeButton(parent, smallTemplate, "ZHOButtonHideFull", L"Hide full", 53, 108, 148, 127, listFont, FALSE);
	mpButtonHideStarted = mpMakeButton(parent, smallTemplate, "ZHOButtonHideInGame", L"Hide in game", 151, 108, 266, 127, listFont, FALSE);
	mpButtonRefresh = mpMakeButton(parent, smallTemplate, "ZHOButtonRefresh", L"Refresh", 269, 108, 354, 127, listFont, FALSE);
	mpButtonFriendsOnly = mpMakeButton(parent, smallTemplate, "ZHOButtonFriendsOnly", L"Friends only", 357, 108, 516, 127, listFont, FALSE);

	// The browser: wide, with columns.
	mpPlace(listboxGames, 53, 148, 516, 311);
	mpSetListColumns(listboxGames, MP_NUM_COLUMNS, mpColumnPercent);
	{
		Int lx, ly, lw, lh, px = 0, py = 0;
		listboxGames->winGetScreenPosition(&lx, &ly);
		listboxGames->winGetSize(&lw, &lh);
		parent->winGetScreenPosition(&px, &py);
		Int top = mpScreenY(130) - py;
		Int height = (ly - py) - top - 1;
		Int x = lx - px;
		for (Int i = 0; i < MP_NUM_COLUMNS; ++i)
		{
			Int width = GadgetListBoxGetColumnWidth(listboxGames, i);
			if (i == MP_NUM_COLUMNS - 1 || width <= 0)
				width = (lx - px + lw) - x;	// the last header also covers the scroll bar
			AsciiString name;
			name.format("ZHOHeader%d", i);
			mpHeader[i] = mpMakeButtonPx(parent, smallTemplate, name.str(), mpColumnTitle[i], x, top, width - 3, height, listFont, FALSE);
			mpHeaderID[i] = mpKey(name.str());
			x += width;
		}
	}

	// Bottom: chat on the left, lobby players / Steam friends on the right.
	mpPlace(listboxChatWindow, 52, 315, 516, 462);
	mpButtonTabLobby = mpMakeButton(parent, smallTemplate, "ZHOButtonTabLobby", L"Lobby", 521, 315, 634, 333, listFont, FALSE);
	mpButtonTabFriends = mpMakeButton(parent, smallTemplate, "ZHOButtonTabFriends", L"Friends", 637, 315, 751, 333, listFont, FALSE);
	mpPlace(listboxPlayers, 521, 336, 751, 462);
	static const Int friendColumns[2] = { 58, 42 };
	mpListboxFriends = mpMakeListBox(parent, listboxPlayers, "ZHOListboxFriends", 521, 336, 751, 462, 2, friendColumns);

	mpButtonOnlineID = mpKey("ZHOButtonOnline");
	mpButtonLanID = mpKey("ZHOButtonLAN");
	mpButtonHideFullID = mpKey("ZHOButtonHideFull");
	mpButtonHideStartedID = mpKey("ZHOButtonHideInGame");
	mpButtonRefreshID = mpKey("ZHOButtonRefresh");
	mpButtonFriendsOnlyID = mpKey("ZHOButtonFriendsOnly");
	mpButtonTabLobbyID = mpKey("ZHOButtonTabLobby");
	mpButtonTabFriendsID = mpKey("ZHOButtonTabFriends");
	mpListboxFriendsID = mpKey("ZHOListboxFriends");
}

//-------------------------------------------------------------------------------------------------
/** Starts the lobby network: LAN, or Online over Steam. Also used to switch between them. */
//-------------------------------------------------------------------------------------------------
static void mpStartNetwork()
{
	// Init LAN API Singleton
	if (!TheLAN)
	{
		TheLAN = NEW LANAPI();	/// @todo clh delete TheLAN and
		useFpsLimit = TheGlobalData->m_useFpsLimit;
	}
	else
	{
		TheWritableGlobalData->m_useFpsLimit = useFpsLimit;
		TheLAN->reset();
	}

	// Choose an IP address, then initialize the LAN singleton
	UnsignedInt IP = TheGlobalData->m_defaultIP;
	if (TheNetTest.localIP != 0)
		IP = TheNetTest.localIP; // ZHO: several test instances on one PC, each on its own loopback address (-netTestIP, also without -netTest)
	IPEnumeration IPs;
	const WideChar* IPSource;
	if (SteamLAN_IsActive())
	{
		// Mod: Online over Steam. Our address is our Steam account ID.
		IPSource = L"Steam";
		IP = TheSteam->getLocalIP();
	}
	else if (!IP)
	{
		EnumeratedIP *IPlist = IPs.getAddresses();
		/*
		while (IPlist && IPlist->getNext())
		{
			IPlist = IPlist->getNext();
		}
		*/
		DEBUG_ASSERTCRASH(IPlist, ("No IP addresses found!"));
		if (!IPlist)
		{
			/// @todo: display error and exit lan lobby if no IPs are found
		}

		IPSource = L"Local IP chosen";
		IP = IPlist->getIP();
	}
	else
	{
		IPSource = L"Default local IP";
	}
#if defined(RTS_DEBUG)
	UnicodeString str;
	str.format(L"%s: %d.%d.%d.%d", IPSource, PRINTF_IP_AS_4_INTS(IP));
	GadgetListBoxAddEntryText(listboxChatWindow, str, chatSystemColor, -1, 0);
#endif

	// TheLAN->init() sets us to be in a LAN menu screen automatically.
	TheLAN->init();
	if (TheLAN->SetLocalIP(IP) == FALSE) {
		LANSocketErrorDetected = TRUE;
	}

	//Initialize the gadgets on the window
	//UnicodeString	txtInput;
	//txtInput.translate(IPs.getMachineName());
	LANPreferences prefs;
	defaultName = prefs.getUserName();
	if (SteamLAN_IsActive())
	{
		// Online: start with the Steam name, so friends recognize each other.
		UnicodeString steamName = TheSteam->getPersonaName();
		if (!steamName.isEmpty())
			defaultName = steamName;
	}
	defaultName.truncateTo(g_lanPlayerNameLength);

	GadgetTextEntrySetText( textEntryPlayerName, defaultName);
	// Clear the text entry line
	GadgetTextEntrySetText(textEntryChat, UnicodeString::TheEmptyString);

	GadgetListBoxReset(listboxPlayers);
	GadgetListBoxReset(listboxGames);

	defaultName.truncateTo(g_lanPlayerNameLength);
	TheLAN->RequestSetName(defaultName);
	TheLAN->RequestLocations();
}

//-------------------------------------------------------------------------------------------------
/** Mod: switches the multiplayer screen between Online (Steam) and LAN. */
//-------------------------------------------------------------------------------------------------
static void mpSwitchSource(Bool steam)
{
	if (steam == SteamLAN_IsActive() || LANbuttonPushed)
	{
		mpApplySource();
		return;
	}
	if (steam && (TheSteam == nullptr || !TheSteam->isAvailable()))
	{
		UnicodeString text;
		text.format(L"Online play needs Steam: %hs.", TheSteam ? TheSteam->getLastError().str() : "Steam is not available");
		mpChat(text);
		mpApplySource();
		return;
	}

	// Keep a name the player typed for LAN; online starts with the Steam name.
	LANPreferences prefs;
	prefs["UserName"] = UnicodeStringToQuotedPrintable(GadgetTextEntryGetText(textEntryPlayerName));
	prefs.write();

	if (TheLAN)
	{
		TheLAN->RequestLobbyLeave(true);
		delete TheLAN;
		TheLAN = nullptr;
	}
	SteamLAN_SetActive(steam);
	HideGameInfoWindow(TRUE);
	GadgetListBoxReset(listboxGames);
	GadgetListBoxReset(listboxPlayers);
	mpStartNetwork();
	mpChat(steam ? UnicodeString(L"Switched to Online (Steam).") : UnicodeString(L"Switched to LAN."));
	initSteamLobby();
	mpApplySource();
	mpRefreshGameList();
}

//-------------------------------------------------------------------------------------------------
/** Initialize the Lan Lobby Menu */
//-------------------------------------------------------------------------------------------------
void LanLobbyMenuInit( WindowLayout *layout, void *userData )
{
	ZHO_LOG(ZHO_LOG_NORMAL, ("lobby: init (%s)", SteamLAN_IsActive() ? "Online" : "LAN"));
	LANnextScreen = nullptr;
	LANbuttonPushed = false;
	LANisShuttingDown = false;

	// get the ids for our controls
	parentLanLobbyID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:LanLobbyMenuParent" );
	buttonBackID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:ButtonBack" );
	buttonClearID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:ButtonClear" );
	buttonHostID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:ButtonHost" );
	buttonJoinID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:ButtonJoin" );
	buttonDirectConnectID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:ButtonDirectConnect" );
	buttonChatID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:ButtonEmote" ); // TODO Rename ButtonEmote to ButtonChat in .wnd file
	staticToolTipID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:StaticToolTip" );
	textEntryPlayerNameID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:TextEntryPlayerName" );
	textEntryChatID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:TextEntryChat" );
	listboxPlayersID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:ListboxPlayers" );
	listboxChatWindowID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:ListboxChatWindowLanLobby" );
	listboxGamesID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:ListboxGames" );
	staticTextGameInfoID = TheNameKeyGenerator->nameToKey( "LanLobbyMenu.wnd:StaticTextGameInfo" );


	// Get pointers to the window buttons
	parentLanLobby = TheWindowManager->winGetWindowFromId( nullptr, parentLanLobbyID );
	buttonBack = TheWindowManager->winGetWindowFromId( nullptr,  buttonBackID);
	buttonClear = TheWindowManager->winGetWindowFromId( nullptr,  buttonClearID);
	buttonHost = TheWindowManager->winGetWindowFromId( nullptr, buttonHostID );
	buttonJoin = TheWindowManager->winGetWindowFromId( nullptr, buttonJoinID );
	buttonDirectConnect = TheWindowManager->winGetWindowFromId( nullptr, buttonDirectConnectID );
	buttonChat = TheWindowManager->winGetWindowFromId( nullptr,buttonChatID  );
	staticToolTip = TheWindowManager->winGetWindowFromId( nullptr, staticToolTipID );
	textEntryPlayerName = TheWindowManager->winGetWindowFromId( nullptr, textEntryPlayerNameID );
	textEntryChat = TheWindowManager->winGetWindowFromId( nullptr, textEntryChatID );
	listboxPlayers = TheWindowManager->winGetWindowFromId( nullptr, listboxPlayersID );
	listboxChatWindow = TheWindowManager->winGetWindowFromId( nullptr, listboxChatWindowID );
	listboxGames = TheWindowManager->winGetWindowFromId( nullptr, listboxGamesID );
	staticTextGameInfo = TheWindowManager->winGetWindowFromId( nullptr, staticTextGameInfoID );
	listboxPlayers->winSetTooltipFunc(playerTooltip);

	// Mod: the AoE2-style multiplayer screen (server browser, friends, Online/LAN).
	if (mpDirectConnectText.isEmpty() && buttonDirectConnect)
		mpDirectConnectText = buttonDirectConnect->winGetText();
	mpBuildScreen();
	TheLANGameListDisplayHook = mpDisplayGameList;
	mpNextRefresh = 0;

	// Show Menu
	layout->hide( FALSE );

	mpStartNetwork();

	/*
	UnicodeString unicodeChat;

	unicodeChat = L"Local IP list:";
	GadgetListBoxAddEntryText(listboxChatWindow, unicodeChat, chatSystemColor, -1, 0);

	IPlist = IPs.getAddresses();
	while (IPlist)
	{
		unicodeChat.translate(IPlist->getIPstring());
		GadgetListBoxAddEntryText(listboxChatWindow, unicodeChat, chatSystemColor, -1, 0);
		IPlist = IPlist->getNext();
	}
	*/

	// Set Keyboard to Main Parent
	//TheWindowManager->winSetFocus( parentLanLobby );
	TheWindowManager->winSetFocus( textEntryChat );
	CreateLANGameInfoWindow(staticTextGameInfo);

	//TheShell->showShellMap(FALSE);
	//shellmapOn = FALSE;
	// coming out of a game, re-load the shell map
	TheShell->showShellMap(TRUE);

	// check for MOTD
	TheLAN->checkMOTD();

	initSteamLobby();
	mpApplySource();
	ZHO_LOG(ZHO_LOG_NORMAL, ("lobby: ready, browser %s", GadgetListBoxGetNumColumns(listboxGames) >= MP_NUM_COLUMNS ? "on" : "classic"));
	layout->hide(FALSE);
	layout->bringForward();

	justEntered = TRUE;
	initialGadgetDelay = 2;
	GameWindow *win = TheWindowManager->winGetWindowFromId(nullptr, TheNameKeyGenerator->nameToKey("LanLobbyMenu.wnd:GadgetParent"));
	if(win)
		win->winHide(TRUE);


	// animate controls
	//TheShell->registerWithAnimateManager(parentLanLobby, WIN_ANIMATION_SLIDE_TOP, TRUE);
//	TheShell->registerWithAnimateManager(buttonHost, WIN_ANIMATION_SLIDE_LEFT, TRUE, 600);
//	TheShell->registerWithAnimateManager(buttonJoin, WIN_ANIMATION_SLIDE_LEFT, TRUE, 400);
//	TheShell->registerWithAnimateManager(buttonDirectConnect, WIN_ANIMATION_SLIDE_LEFT, TRUE, 200);
//	//TheShell->registerWithAnimateManager(buttonOptions, WIN_ANIMATION_SLIDE_LEFT, TRUE, 1);
//	TheShell->registerWithAnimateManager(buttonBack, WIN_ANIMATION_SLIDE_RIGHT, TRUE, 1);

}

//-------------------------------------------------------------------------------------------------
/** This is called when a shutdown is complete for this menu */
//-------------------------------------------------------------------------------------------------
static void shutdownComplete( WindowLayout *layout )
{

	LANisShuttingDown = false;

	// hide the layout
	layout->hide( TRUE );

	// our shutdown is complete
	TheShell->shutdownComplete( layout, (LANnextScreen != nullptr) );

	if (LANnextScreen != nullptr)
	{
		TheShell->push(LANnextScreen);
	}

	LANnextScreen = nullptr;

}

//-------------------------------------------------------------------------------------------------
/** Lan Lobby menu shutdown method */
//-------------------------------------------------------------------------------------------------
void LanLobbyMenuShutdown( WindowLayout *layout, void *userData )
{
	ZHO_LOG(ZHO_LOG_NORMAL, ("lobby: shutdown"));
	LANPreferences prefs;
	prefs["UserName"] = UnicodeStringToQuotedPrintable(GadgetTextEntryGetText( textEntryPlayerName ));
	prefs.write();

	DestroyGameInfoWindow();
	TheLANGameListDisplayHook = nullptr;
	// hide menu
	//layout->hide( TRUE );

	TheLAN->RequestLobbyLeave( true );

	// Reset the LAN singleton
	//TheLAN->reset();

	// our shutdown is complete
	//TheShell->shutdownComplete( layout );
	TheWritableGlobalData->m_useFpsLimit = useFpsLimit;

	LANisShuttingDown = true;

	// if we are shutting down for an immediate pop, skip the animations
	Bool popImmediate = *(Bool *)userData;

	LANSocketErrorDetected = FALSE;

	if( popImmediate )
	{

		shutdownComplete( layout );
		return;

	}

	TheShell->reverseAnimatewindow();
	TheTransitionHandler->reverse("LanLobbyFade");
	//if(	shellmapOn)
//		TheShell->showShellMap(TRUE);
}


//-------------------------------------------------------------------------------------------------
// Mod: -join / -host from the command line (TwoFly), see GameNetwork/ZhoQuickPlay.h.
// Join: the host's game as soon as it is listed (else a direct connect to the address), retried every
// 3 s for 20 s; then the player stays here. Host: create the game once the screen is up (Online: once
// in the Steam lobby); the game setup screen then applies map, players, money and superweapons.
//-------------------------------------------------------------------------------------------------
static const UnsignedInt QUICK_JOIN_TIMEOUT_MS = 20 * 1000;
static const UnsignedInt QUICK_ONLINE_TIMEOUT_MS = 30 * 1000;
static UnsignedInt quickSince = 0;
static UnsignedInt quickNextTry = 0;
static Bool quickHostCreated = FALSE;

static void quickStop(const char *why, const WideChar *chat)
{
	ZhoQuickPlay_Cancel(why);
	if (chat)
		steamChat(chat);
}

static void updateQuickPlay()
{
	ZhoQuickMode mode = ZhoQuickPlay_GetMode();
	if (mode == ZHOQUICK_OFF || TheLAN == nullptr || LANbuttonPushed || TheLAN->GetMyGame() != nullptr)
		return;
	UnsignedInt now = timeGetTime();
	if (quickSince == 0)
	{
		quickSince = now;
		quickNextTry = now + 1500;	// let the lobby come up and hear the games around
		if (mode == ZHOQUICK_JOIN)
			steamChat(L"Joining the game from the command line...");
	}

	if (mode == ZHOQUICK_JOIN)
	{
		UnsignedInt ip = ZhoQuickPlay_GetJoinIP();
		if (ip == 0)
		{
			steamChat(L"The address to join (-join) cannot be found.");
			return;
		}
		if (now - quickSince > QUICK_JOIN_TIMEOUT_MS)
		{
			UnicodeString text;
			text.format(L"No game found at %d.%d.%d.%d. Pick a game from the list.", PRINTF_IP_AS_4_INTS(ip));
			AsciiString why;
			why.format("-join: no game at %d.%d.%d.%d within 20 s; staying in the multiplayer screen", PRINTF_IP_AS_4_INTS(ip));
			quickStop(why.str(), text.str());
			return;
		}
		if ((Int)(now - quickNextTry) < 0 || TheLAN->IsActionPending())
			return;
		quickNextTry = now + 3000;
		LANGameInfo *game = TheLAN->LookupGameByHost(ip);
		if (game != nullptr && !game->isGameInProgress())
			TheLAN->RequestGameJoin(game);
		else
			TheLAN->RequestGameJoinDirectConnect(ip);	// not listed (yet, or another network): ask the host itself
		return;
	}

	// host
	if (quickHostCreated)
		return;
	if (mode == ZHOQUICK_HOST_ONLINE)
	{
		if (!mpIsSteam() || !TheSteam->isInRoom())
		{
			if (now - quickSince > QUICK_ONLINE_TIMEOUT_MS)
				quickStop("-host online: the Steam lobby was not reached within 30 s", L"Could not reach the online lobby to host the game.");
			return;
		}
		Int who = ZhoQuickPlay_GetWho();
		if (who >= 0 && mpFriendsOnly != (who == 1))
		{
			mpFriendsOnly = (who == 1);
			mpApplySource();
		}
	}
	if ((Int)(now - quickNextTry) < 0 || TheLAN->IsActionPending())
		return;
	quickHostCreated = TRUE;
	TheLAN->RequestGameCreate(UnicodeString::TheEmptyString, FALSE);
	LANGameInfo *game = TheLAN->GetMyGame();
	if (game != nullptr)
		ZhoQuickPlay_SetHostedGame(game->getName());
	else
		quickStop("-host: the game could not be created", nullptr);
}

//-------------------------------------------------------------------------------------------------
/** Lan Lobby menu update method */
//-------------------------------------------------------------------------------------------------
void LanLobbyMenuUpdate( WindowLayout * layout, void *userData)
{
	if (TheGameLogic->isInShellGame() && TheGameLogic->getFrame() == 1)
	{
		SignalUIInteraction(SHELL_SCRIPT_HOOK_LAN_ENTERED_FROM_GAME);
	}

	if(justEntered)
	{
		if(initialGadgetDelay == 1)
		{
			TheTransitionHandler->setGroup("LanLobbyFade");
			initialGadgetDelay = 2;
			justEntered = FALSE;
		}
		else
			initialGadgetDelay--;
	}

	if(LANisShuttingDown && TheShell->isAnimFinished() && TheTransitionHandler->isFinished())
		shutdownComplete(layout);

	if (TheShell->isAnimFinished() && !LANbuttonPushed && TheLAN)
		TheLAN->update();
		NetTest_LanLobbyUpdate();

	if (TheShell->isAnimFinished())
		updateSteamLobby();

	if (TheShell->isAnimFinished())
		updateQuickPlay();

	// Mod: keep ping, friends and the lobby count fresh.
	if (TheShell->isAnimFinished() && TheLAN && !LANbuttonPushed)
	{
		UnsignedInt now = timeGetTime();
		if ((Int)(now - mpNextRefresh) >= 0)
		{
			mpNextRefresh = now + MP_REFRESH_MS;
			if (mpIsSteam())
				mpRefreshGameList();
			mpRefreshFriends();
			mpUpdateLobbyTab();
		}
	}

	if (LANSocketErrorDetected == TRUE) {
		LANSocketErrorDetected = FALSE;
		DEBUG_LOG(("SOCKET ERROR!  BAILING!"));
		MessageBoxOk(TheGameText->fetch("GUI:NetworkError"), TheGameText->fetch("GUI:SocketError"), nullptr);

		// we have a socket problem, back out to the main menu.
		TheWindowManager->winSendSystemMsg(buttonBack->winGetParent(), GBM_SELECTED,
																			 (WindowMsgData)buttonBack, buttonBackID);
	}


}

//-------------------------------------------------------------------------------------------------
/** Lan Lobby menu input callback */
//-------------------------------------------------------------------------------------------------
WindowMsgHandledType LanLobbyMenuInput( GameWindow *window, UnsignedInt msg,
																			 WindowMsgData mData1, WindowMsgData mData2 )
{
	switch( msg )
	{

		// --------------------------------------------------------------------------------------------
		case GWM_CHAR:
		{
			UnsignedByte key = mData1;
			UnsignedByte state = mData2;
			if (LANbuttonPushed)
				break;

			switch( key )
			{

				// ----------------------------------------------------------------------------------------
				case KEY_ESC:
				{

					//
					// send a simulated selected event to the parent window of the
					// back/exit button
					//
					if( BitIsSet( state, KEY_STATE_UP ) )
					{
						TheWindowManager->winSendSystemMsg( window, GBM_SELECTED,
																							(WindowMsgData)buttonBack, buttonBackID );

					}

					// don't let key fall through anywhere else
					return MSG_HANDLED;

				}

			}

		}

	}

	return MSG_IGNORED;
}

//-------------------------------------------------------------------------------------------------
/** Lan Lobby menu window system callback */
//-------------------------------------------------------------------------------------------------
WindowMsgHandledType LanLobbyMenuSystem( GameWindow *window, UnsignedInt msg,
														 WindowMsgData mData1, WindowMsgData mData2 )
{
	UnicodeString txtInput;

	switch( msg )
	{


		case GWM_CREATE:
			{
				SignalUIInteraction(SHELL_SCRIPT_HOOK_LAN_OPENED);
				break;
			}

		case GWM_DESTROY:
			{
				SignalUIInteraction(SHELL_SCRIPT_HOOK_LAN_CLOSED);
				break;
			}

		case GWM_INPUT_FOCUS:
			{
				// if we're givin the opportunity to take the keyboard focus we must say we want it
				if( mData1 == TRUE )
					*(Bool *)mData2 = TRUE;

				return MSG_HANDLED;
			}
		case GLM_DOUBLE_CLICKED:
			{
				if (LANbuttonPushed)
					break;
				GameWindow *control = (GameWindow *)mData1;
				Int controlID = control->winGetWindowId();
				if( controlID == listboxGamesID )
				{
					int rowSelected = mData2;

					if (rowSelected >= 0)
					{
						LANGameInfo * theGame = mpGameFromRow(rowSelected);
						if (theGame)
						{
							TheLAN->RequestGameJoin(theGame);
						}
					}
				}
				else if ( controlID == mpListboxFriendsID && mpListboxFriends )
				{
					Int rowSelected = mData2;
					if (rowSelected >= 0)
						mpFriendAction((UnsignedInt)(uintptr_t)GadgetListBoxGetItemData(mpListboxFriends, rowSelected, 0));
				}
				break;
			}
		case GLM_SELECTED:
			{
				if (LANbuttonPushed)
					break;
				GameWindow *control = (GameWindow *)mData1;
				Int controlID = control->winGetWindowId();
				if( controlID == listboxGamesID )
				{
					int rowSelected = mData2;
					if( rowSelected < 0 )
					{
						HideGameInfoWindow(TRUE);
						break;
					}
					LANGameInfo * theGame = mpGameFromRow(rowSelected);
					if (theGame)
						RefreshGameInfoWindow(theGame, theGame->getName());
					else
						HideGameInfoWindow(TRUE);

				}
				break;
			}
		case GBM_SELECTED:
			{
				if (LANbuttonPushed)
					break;
				GameWindow *control = (GameWindow *)mData1;
				Int controlID = control->winGetWindowId();

				if ( controlID == buttonBackID )
				{
					//shellmapOn = TRUE;
					LANbuttonPushed = true;
					DEBUG_LOG(("Back was hit - popping to main menu"));
					ZhoQuickPlay_Cancel("the player left the multiplayer screen");
					TheShell->pop();
					delete TheLAN;
					TheLAN = nullptr;
					SteamLAN_SetActive(FALSE);
					//TheTransitionHandler->reverse("LanLobbyFade");

				}
				else if ( controlID == buttonHostID )
				{
					TheLAN->RequestGameCreate( L"", FALSE);

				}
				else if ( controlID == buttonClearID )
				{
					GadgetTextEntrySetText(textEntryPlayerName, UnicodeString::TheEmptyString);
					TheWindowManager->winSendSystemMsg( window,
																						GEM_UPDATE_TEXT,
																						(WindowMsgData)textEntryPlayerName,
																						0 );

				}
				else if ( controlID == buttonJoinID )
				{

					//TheShell->push( "Menus/LanGameOptionsMenu.wnd" );

					int rowSelected = -1;
					GadgetListBoxGetSelected( listboxGames, &rowSelected );

					if (rowSelected >= 0)
					{
						LANGameInfo * theGame = mpGameFromRow(rowSelected);
						if (theGame)
						{
							TheLAN->RequestGameJoin(theGame);
						}
					}
					else if (mpSelectedFriend() != 0)
					{
						mpFriendAction(mpSelectedFriend());
					}
					else
					{
						GadgetListBoxAddEntryText(listboxChatWindow, TheGameText->fetch("LAN:ErrorNoGameSelected") , chatSystemColor, -1, 0);
					}

				}
				else if ( controlID == buttonChatID )
				{
					// read the user's input
					txtInput.set(GadgetTextEntryGetText( textEntryChat ));
					// Clear the text entry line
					GadgetTextEntrySetText(textEntryChat, UnicodeString::TheEmptyString);
					// Clean up the text (remove leading/trailing chars, etc)
					txtInput.trim();
					// Echo the user's input to the chat window
					if (!txtInput.isEmpty()) {
						TheLAN->RequestPlayerChat(txtInput);
					}
				}
				else if (controlID == buttonDirectConnectID && SteamLAN_IsActive())
				{
					// Online: invite the friend selected in the friends panel, or pick one in Steam.
					UnsignedInt friendIP = mpSelectedFriend();
					if (friendIP != 0)
					{
						mpFriendAction(friendIP);
					}
					else
					{
						TheSteam->openFriendsOverlay();
						steamChat(L"Pick a friend in the Friends panel (double-click: join or invite), or invite one from the Steam overlay.");
					}
				}
				else if (controlID == mpButtonOnlineID)
				{
					mpSwitchSource(TRUE);
				}
				else if (controlID == mpButtonLanID)
				{
					mpSwitchSource(FALSE);
				}
				else if (controlID == mpButtonHideFullID)
				{
					mpHideFull = !mpHideFull;
					mpSavePrefs();
					mpApplySource();
					mpRefreshGameList();
				}
				else if (controlID == mpButtonHideStartedID)
				{
					mpHideStarted = !mpHideStarted;
					mpSavePrefs();
					mpApplySource();
					mpRefreshGameList();
				}
				else if (controlID == mpButtonFriendsOnlyID)
				{
					mpFriendsOnly = !mpFriendsOnly;
					mpSavePrefs();
					mpApplySource();
					mpChat(mpFriendsOnly ? UnicodeString(L"Games you host are shown to your Steam friends only (Friends only).")
						: UnicodeString(L"Games you host are shown to everybody."));
				}
				else if (controlID == mpButtonRefreshID)
				{
					TheLAN->RequestLocations();
					mpRefreshGameList();
					mpRefreshFriends();
				}
				else if (controlID == mpButtonTabLobbyID || controlID == mpButtonTabFriendsID)
				{
					mpShowFriends = (controlID == mpButtonTabFriendsID);
					mpSavePrefs();
					mpApplySource();
				}
				else if (mpHeaderID[0] != NAMEKEY_INVALID && (controlID == mpHeaderID[0] || controlID == mpHeaderID[1]
					|| controlID == mpHeaderID[2] || controlID == mpHeaderID[3] || controlID == mpHeaderID[4]))
				{
					Int column = 0;
					while (column < MP_NUM_COLUMNS - 1 && mpHeaderID[column] != controlID)
						++column;
					if (column == mpSortColumn)
						mpSortDescending = !mpSortDescending;
					else
					{
						mpSortColumn = column;
						mpSortDescending = (column == MP_COL_PLAYERS);	// most players first
					}
					mpSavePrefs();
					mpUpdateHeaders();
					mpRefreshGameList();
				}
				else if (controlID == buttonDirectConnectID)
				{
					TheLAN->RequestLobbyLeave( false );
					TheShell->push("Menus/NetworkDirectConnect.wnd");
				}

				break;
			}

		case GEM_UPDATE_TEXT:
			{
				if (LANbuttonPushed)
					break;
				GameWindow *control = (GameWindow *)mData1;
				Int controlID = control->winGetWindowId();

				if ( controlID == textEntryPlayerNameID )
				{
					// grab the user's name
					txtInput.set(GadgetTextEntryGetText( textEntryPlayerName ));

					// Clean up the text (remove leading/trailing chars, etc)
					const WideChar *c = txtInput.str();
					while (c && (iswspace(*c)))
						c++;

					if (c)
						txtInput = UnicodeString(c);
					else
						txtInput = UnicodeString::TheEmptyString;

					txtInput.truncateTo(g_lanPlayerNameLength);

					if (!txtInput.isEmpty() && txtInput.getCharAt(txtInput.getLength()-1) == L',')
						txtInput.removeLastChar(); // we use , for strtok's so we can't allow them in names.  :(

					if (!txtInput.isEmpty() && txtInput.getCharAt(txtInput.getLength()-1) == L':')
						txtInput.removeLastChar(); // we use : for strtok's so we can't allow them in names.  :(

					if (!txtInput.isEmpty() && txtInput.getCharAt(txtInput.getLength()-1) == L';')
						txtInput.removeLastChar(); // we use ; for strtok's so we can't allow them in names.  :(

					// send it over the network
					if (!txtInput.isEmpty())
						TheLAN->RequestSetName(txtInput);
					else
						{
							TheLAN->RequestSetName(defaultName);
						}

					// Put the whitespace-free version in the box
					GadgetTextEntrySetText( textEntryPlayerName, txtInput );

				}
				break;
			}
		case GEM_EDIT_DONE:
			{
				if (LANbuttonPushed)
					break;
				GameWindow *control = (GameWindow *)mData1;
				Int controlID = control->winGetWindowId();

				// Take the user's input and echo it into the chat window as well as
				// send it to the other clients on the lan
				if ( controlID == textEntryChatID )
				{

					// read the user's input
					txtInput.set(GadgetTextEntryGetText( textEntryChat ));
					// Clear the text entry line
					GadgetTextEntrySetText(textEntryChat, UnicodeString::TheEmptyString);
					// Clean up the text (remove leading/trailing chars, etc)
					while (!txtInput.isEmpty() && iswspace(txtInput.getCharAt(0)))
						txtInput = UnicodeString(txtInput.str()+1);

					// Echo the user's input to the chat window
					if (!txtInput.isEmpty())
					{
						TheLAN->RequestPlayerChat(txtInput);
					}

				}
				/*
				else if ( controlID == textEntryPlayerNameID )
				{
					// grab the user's name
					txtInput.set(GadgetTextEntryGetText( textEntryPlayerName ));

					// Clean up the text (remove leading/trailing chars, etc)
					txtInput.trim();

					// send it over the network
					if (!txtInput.isEmpty())
						TheLAN->RequestSetName(txtInput);

					// Put the whitespace-free version in the box
					GadgetTextEntrySetText( textEntryPlayerName, txtInput );

				}
				*/
				break;
			}
		default:
			return MSG_IGNORED;

	}

	return MSG_HANDLED;
}
