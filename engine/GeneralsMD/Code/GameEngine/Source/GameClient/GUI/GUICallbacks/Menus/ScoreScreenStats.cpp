/*
**	Command & Conquer Generals Zero Hour(tm)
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

// FILE: ScoreScreenStats.cpp ////////////////////////////////////////////////
// ZHO: "Detailed statistics" on the score screen (in the spirit of AoE2 DE's end-of-game screens).
//
// A button in the bottom row of ScoreScreen.wnd opens a panel over the original screen with tabs:
//   Score (the original screen) | Summary | Military | Economy | Technology | Timeline | Charts
// The panel is drawn by this file from MatchStats (Common/MatchStats.h), which the logic fills by observation
// only. Buttons copy the look of the screen's own buttons; texts use the string table (ZHO:Stats* labels with
// English substitutes).
//
// Test aid: env ZHO_STATS_SHOTS=1 opens the panel by itself, takes a screenshot of every tab (and of every
// chart) into <user data>\Screenshots and quits. Used with -autoSkirmish (see GameEngine.cpp).
///////////////////////////////////////////////////////////////////////////////

#include "PreRTS.h"	// This must go first in EVERY cpp file in the GameEngine

#include "Common/GameEngine.h"
#include "Common/GlobalData.h"
#include "Common/MatchStats.h"
#include "Common/NameKeyGenerator.h"
#include "Common/Science.h"
#include "GameClient/Display.h"
#include "GameClient/DisplayString.h"
#include "GameClient/DisplayStringManager.h"
#include "GameClient/GameFont.h"
#include "GameClient/GameText.h"
#include "GameClient/GameWindow.h"
#include "GameClient/GameWindowManager.h"
#include "GameClient/Gadget.h"
#include "GameClient/GadgetPushButton.h"
#include "Lib/ZhoLog.h"

#include <algorithm>

using namespace MatchStats;

enum StatsTab { TAB_SCORE, TAB_SUMMARY, TAB_MILITARY, TAB_ECONOMY, TAB_TECH, TAB_TIMELINE, TAB_CHARTS, TAB_COUNT };
enum ChartMetric { CH_ARMY, CH_INCOME, CH_EARNED, CH_UNITS, CH_SCORE, CH_COUNT };

static GameWindow *s_parent = nullptr;
static GameWindow *s_panel = nullptr;
static GameWindow *s_toggle = nullptr;
static GameWindow *s_tabs[TAB_COUNT];
static GameWindow *s_charts[CH_COUNT];
static NameKeyType s_toggleID = NAMEKEY_INVALID;
static NameKeyType s_tabID[TAB_COUNT];
static NameKeyType s_chartID[CH_COUNT];
static Int s_tab = TAB_SCORE;
static Int s_chart = CH_ARMY;

// mapping from the 800x600 layout of ScoreScreen.wnd to the screen
static Real s_offX = 0, s_offY = 0, s_scX = 1, s_scY = 1;

static Int X(Real v) { return REAL_TO_INT_FLOOR(s_offX + v * s_scX + 0.5f); }
static Int Y(Real v) { return REAL_TO_INT_FLOOR(s_offY + v * s_scY + 0.5f); }
static Int W(Real v) { return REAL_TO_INT_FLOOR(v * s_scX + 0.5f); }
static Int H(Real v) { return REAL_TO_INT_FLOOR(v * s_scY + 0.5f); }

static UnicodeString T(const char *label, const WideChar *fallback)
{
	return TheGameText->FETCH_OR_SUBSTITUTE(label, fallback);
}

// ------------------------------------------------------------------------------------------------
// colours: the score screen's own (orange button text, gold hilite, dark see-through backdrop)
// ------------------------------------------------------------------------------------------------
static const Color C_BACK = GameMakeColor(6, 6, 8, 255);
static const Color C_FRAME = GameMakeColor(150, 118, 40, 255);
static const Color C_GOLD = GameMakeColor(255, 191, 0, 255);
static const Color C_ORANGE = GameMakeColor(226, 76, 23, 255);
static const Color C_TEXT = GameMakeColor(225, 225, 215, 255);
static const Color C_DIM = GameMakeColor(150, 150, 140, 255);
static const Color C_GRID = GameMakeColor(70, 64, 48, 255);
static const Color C_ROW = GameMakeColor(40, 36, 26, 150);
static const Color C_SHADOW = GameMakeColor(0, 0, 0, 255);
static const Color C_MIL = GameMakeColor(200, 60, 40, 255);
static const Color C_ECO = GameMakeColor(230, 180, 40, 255);
static const Color C_BLD = GameMakeColor(70, 130, 210, 255);
static const Color C_TECH = GameMakeColor(80, 190, 110, 255);

static Color opaque(UnsignedInt c) { return (Color)(c | 0xFF000000); }
static Color withAlpha(UnsignedInt c, Int a) { return (Color)((c & 0x00FFFFFF) | ((UnsignedInt)a << 24)); }

// ------------------------------------------------------------------------------------------------
// text: a pool of display strings reused every frame
// ------------------------------------------------------------------------------------------------
static std::vector<DisplayString *> s_pool;
static size_t s_poolUsed = 0;

enum FontKind { F_BODY, F_SMALL, F_HEAD, F_TITLE, F_COUNT };
static GameFont *s_fonts[F_COUNT];

static GameFont *font(Int kind)
{
	if (s_fonts[kind] == nullptr && TheFontLibrary)
	{
		static const Int sizes[F_COUNT] = { 11, 9, 11, 14 };
		static const Bool bold[F_COUNT] = { FALSE, FALSE, TRUE, TRUE };
		Int px = REAL_TO_INT_FLOOR(sizes[kind] * s_scY + 0.5f);
		if (px < 8) px = 8;
		if (px > 48) px = 48;
		s_fonts[kind] = TheFontLibrary->getFont(AsciiString("Arial"), px, bold[kind]);
	}
	return s_fonts[kind];
}

static DisplayString *textString(const UnicodeString &text, Int kind)
{
	if (s_poolUsed >= s_pool.size())
		s_pool.push_back(TheDisplayStringManager->newDisplayString());
	DisplayString *ds = s_pool[s_poolUsed++];
	GameFont *f = font(kind);
	if (ds->getFont() != f)
		ds->setFont(f);
	if (ds->getText().compare(text) != 0)
		ds->setText(text);
	return ds;
}

enum Align { AL_LEFT, AL_CENTER, AL_RIGHT };

/// draws text at a layout position (x = left/centre/right edge, y = top); returns its width in layout pixels
static Real text(Real x, Real y, const UnicodeString &str, Color color, Int kind = F_BODY, Int align = AL_LEFT, Real maxW = 0)
{
	if (str.isEmpty())
		return 0;
	UnicodeString s = str;
	DisplayString *ds = textString(s, kind);
	Int w = ds->getWidth();
	if (maxW > 0 && w > W(maxW))
	{
		// shorten with an ellipsis until it fits
		Int keep = s.getLength();
		while (keep > 1 && w > W(maxW))
		{
			keep = keep * 9 / 10;
			UnicodeString cut;
			cut.set(s.str());
			cut.truncateTo(keep);
			cut.concat(L"...");
			ds->setText(cut);
			w = ds->getWidth();
		}
	}
	Int px = X(x);
	if (align == AL_CENTER) px -= w / 2;
	else if (align == AL_RIGHT) px -= w;
	ds->draw(px, Y(y), color, C_SHADOW, 1, 1);
	return w / s_scX;
}

static UnicodeString num(Int n)
{
	UnicodeString s;
	Bool neg = n < 0;
	UnsignedInt v = neg ? (UnsignedInt)(-n) : (UnsignedInt)n;
	WideChar buf[32];
	Int pos = 31;
	buf[pos] = 0;
	Int digits = 0;
	do
	{
		if (digits > 0 && digits % 3 == 0)
			buf[--pos] = L',';
		buf[--pos] = (WideChar)(L'0' + v % 10);
		v /= 10;
		++digits;
	} while (v);
	if (neg)
		buf[--pos] = L'-';
	s.set(buf + pos);
	return s;
}

static UnicodeString money(Int n)
{
	UnicodeString s(L"$");
	s.concat(num(n));
	return s;
}

static void fill(Real x, Real y, Real w, Real h, Color c)
{
	TheDisplay->drawFillRect(X(x), Y(y), X(x + w) - X(x), Y(y + h) - Y(y), c);
}

static void frame(Real x, Real y, Real w, Real h, Color c)
{
	TheDisplay->drawOpenRect(X(x), Y(y), X(x + w) - X(x), Y(y + h) - Y(y), 1.0f, c);
}

static void line(Real x1, Real y1, Real x2, Real y2, Color c, Real width = 1.0f)
{
	TheDisplay->drawLine(X(x1), Y(y1), X(x2), Y(y2), width, c);
}

// ------------------------------------------------------------------------------------------------
// players
// ------------------------------------------------------------------------------------------------
static std::vector<const PlayerStats *> players()
{
	std::vector<const PlayerStats *> list;
	const Match &m = get();
	for (Int i = 0; i < MAX_PLAYER_COUNT && list.size() < 8; ++i)
		if (m.players[i].used)
			list.push_back(&m.players[i]);
	return list;
}

/// colour swatch + name, cut to the column width
static void playerCell(Real x, Real y, Real w, const PlayerStats *ps, Int kind = F_BODY)
{
	fill(x, y + 2, 8, 9, opaque(ps->color));
	frame(x, y + 2, 8, 9, C_SHADOW);
	text(x + 12, y, ps->name, opaque(ps->color), kind, AL_LEFT, w - 14);
}

static Real rowHeight(size_t n, Real room)
{
	if (n == 0)
		return 16;
	Real h = room / (Real)n;
	return h > 18 ? 18 : (h < 12 ? 12 : h);
}

struct Column
{
	const WideChar *fallback;
	const char *label;
	Real right;		///< right edge (numbers are right aligned)
};

static void sectionTitle(Real y, const UnicodeString &title)
{
	text(32, y, title, C_GOLD, F_HEAD);
	line(30, y + 16, 770, y + 16, C_FRAME);
}

static void headerRow(Real y, const Column *cols, Int n, Real firstLeft)
{
	text(firstLeft, y, T("ZHO:StatsPlayer", L"Player"), C_DIM, F_SMALL);
	for (Int i = 0; i < n; ++i)
		text(cols[i].right, y, T(cols[i].label, cols[i].fallback), C_DIM, F_SMALL, AL_RIGHT);
}

static void stripe(Real y, Real h, size_t row)
{
	if (row % 2 == 0)
		fill(30, y, 740, h, C_ROW);
}

// ------------------------------------------------------------------------------------------------
// tab: summary
// ------------------------------------------------------------------------------------------------
static void drawSummary()
{
	const Match &m = get();
	std::vector<const PlayerStats *> list = players();

	// game line
	UnicodeString info;
	UnicodeString winners;
	for (size_t i = 0; i < list.size(); ++i)
		if (list[i]->won)
		{
			if (!winners.isEmpty())
				winners.concat(L", ");
			winners.concat(list[i]->name);
		}
	info.format(L"%ls %ls", T("ZHO:StatsGameTime", L"Game time:").str(), formatTime(m.endFrame).str());
	text(32, 62, info, C_TEXT, F_HEAD);
	if (!winners.isEmpty())
	{
		UnicodeString w;
		w.format(L"%ls %ls", T("ZHO:StatsWinner", L"Winner:").str(), winners.str());
		text(768, 62, w, C_GOLD, F_HEAD, AL_RIGHT, 480);
	}

	static const Column cols[] = {
		{ L"Result", "ZHO:StatsResult", 290 },
		{ L"Score", "ZHO:StatsScore", 360 },
		{ L"Military", "ZHO:StatsMilitary", 430 },
		{ L"Economy", "ZHO:StatsEconomy", 500 },
		{ L"Buildings", "ZHO:StatsBuildings", 570 },
		{ L"Technology", "ZHO:StatsTechnology", 645 },
		{ L"APM avg", "ZHO:StatsApmAvg", 705 },
		{ L"APM peak", "ZHO:StatsApmPeak", 766 },
	};
	const Int ncols = sizeof(cols) / sizeof(cols[0]);
	sectionTitle(84, T("ZHO:StatsScores", L"Scores"));
	headerRow(104, cols, ncols, 34);
	Real rh = rowHeight(list.size(), 150);
	Real y = 120;
	Int best = 1;
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		best = std::max(best, ps->scoreMilitary + ps->scoreEconomy + ps->scoreBuildings + ps->scoreTech);
		stripe(y, rh, i);
		playerCell(34, y, 190, ps);
		UnicodeString result = ps->won ? T("ZHO:StatsVictory", L"Victory") : (ps->lost ? T("ZHO:StatsDefeat", L"Defeat") : UnicodeString(L"-"));
		text(cols[0].right, y, result, ps->won ? C_GOLD : C_TEXT, F_BODY, AL_RIGHT);
		text(cols[1].right, y, num(ps->score), C_GOLD, F_HEAD, AL_RIGHT);
		text(cols[2].right, y, num(ps->scoreMilitary), C_TEXT, F_BODY, AL_RIGHT);
		text(cols[3].right, y, num(ps->scoreEconomy), C_TEXT, F_BODY, AL_RIGHT);
		text(cols[4].right, y, num(ps->scoreBuildings), C_TEXT, F_BODY, AL_RIGHT);
		text(cols[5].right, y, num(ps->scoreTech), C_TEXT, F_BODY, AL_RIGHT);
		Bool hasApm = ps->human || ps->commands > 0;
		text(cols[6].right, y, hasApm ? num(ps->apmAverage(m.endFrame)) : T("ZHO:StatsAI", L"AI"), C_TEXT, F_BODY, AL_RIGHT);
		text(cols[7].right, y, hasApm ? num(ps->apmPeak()) : UnicodeString(L"-"), C_TEXT, F_BODY, AL_RIGHT);
		y += rh;
	}

	// build-up of the score, AoE2 style bars
	Real top = std::max(y + 14, (Real)280);
	sectionTitle(top, T("ZHO:StatsScoreBuildUp", L"Score build-up"));
	Real bh = rowHeight(list.size(), 170);
	y = top + 22;
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		playerCell(34, y, 150, ps);
		Real x = 190;
		const Real full = 560;
		Int parts[4] = { ps->scoreMilitary, ps->scoreEconomy, ps->scoreBuildings, ps->scoreTech };
		Color colors[4] = { C_MIL, C_ECO, C_BLD, C_TECH };
		for (Int p = 0; p < 4; ++p)
		{
			Real w = full * (Real)parts[p] / (Real)best;
			if (w > 0.5f)
				fill(x, y + 2, w, bh - 5, colors[p]);
			x += w;
		}
		y += bh;
	}
	// legend
	Real lx = 190;
	const WideChar *names[4] = { L"Military", L"Economy", L"Buildings", L"Technology" };
	const char *labels[4] = { "ZHO:StatsMilitary", "ZHO:StatsEconomy", "ZHO:StatsBuildings", "ZHO:StatsTechnology" };
	Color colors[4] = { C_MIL, C_ECO, C_BLD, C_TECH };
	for (Int p = 0; p < 4; ++p)
	{
		fill(lx, y + 6, 10, 10, colors[p]);
		lx += 14 + text(lx + 14, y + 4, T(labels[p], names[p]), C_TEXT, F_SMALL) + 18;
	}
	text(32, 522, T("ZHO:StatsScoreNote", L"Score = Military + Economy + Buildings. Technology: 100 per upgrade or power, 200 per rank, 300 per superweapon."),
		C_DIM, F_SMALL, AL_LEFT, 736);
}

// ------------------------------------------------------------------------------------------------
// tab: military
// ------------------------------------------------------------------------------------------------
static const ThingTemplate *topOf(const TemplateCount &map, Int *count)
{
	const ThingTemplate *best = nullptr;
	Int n = 0;
	for (TemplateCount::const_iterator it = map.begin(); it != map.end(); ++it)
		if (it->second > n)
		{
			n = it->second;
			best = it->first;
		}
	*count = n;
	return best;
}

static void drawMilitary()
{
	std::vector<const PlayerStats *> list = players();
	Real rh = rowHeight(list.size(), 118);

	// units: built / killed / lost per class
	sectionTitle(60, T("ZHO:StatsUnits", L"Units"));
	const WideChar *groups[3] = { L"Built", L"Killed", L"Lost" };
	const char *groupLabels[3] = { "ZHO:StatsBuilt", "ZHO:StatsKilled", "ZHO:StatsLost" };
	const Real groupLeft[3] = { 172, 322, 472 };
	for (Int g = 0; g < 3; ++g)
	{
		text(groupLeft[g] + 99, 79, T(groupLabels[g], groups[g]), C_GOLD, F_SMALL, AL_CENTER);
		line(groupLeft[g] + 52, 92, groupLeft[g] + 146, 92, C_GRID);
		for (Int c = 0; c < UC_COUNT; ++c)
			text(groupLeft[g] + 48 + c * 49, 93, unitClassName(c), C_DIM, F_SMALL, AL_RIGHT);
	}
	text(34, 93, T("ZHO:StatsPlayer", L"Player"), C_DIM, F_SMALL);
	text(680, 93, T("ZHO:StatsKD", L"K/D"), C_DIM, F_SMALL, AL_RIGHT);
	text(766, 93, T("ZHO:StatsPeakArmy", L"Peak army"), C_DIM, F_SMALL, AL_RIGHT);
	Real y = 108;
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		stripe(y, rh, i);
		playerCell(34, y, 160, ps);
		Int kills = 0, losses = 0;
		for (Int c = 0; c < UC_COUNT; ++c)
		{
			text(groupLeft[0] + 48 + c * 49, y, num(ps->built[c]), C_TEXT, F_BODY, AL_RIGHT);
			text(groupLeft[1] + 48 + c * 49, y, num(ps->killed[c]), C_TEXT, F_BODY, AL_RIGHT);
			text(groupLeft[2] + 48 + c * 49, y, num(ps->lost_[c]), C_TEXT, F_BODY, AL_RIGHT);
			kills += ps->killed[c];
			losses += ps->lost_[c];
		}
		UnicodeString kd;
		if (losses > 0)
			kd.format(L"%.2f", (Real)kills / (Real)losses);
		else
			kd = kills > 0 ? UnicodeString(L"-") : UnicodeString(L"0");
		if (losses == 0 && kills > 0)
			kd.format(L"%d : 0", kills);
		text(680, y, kd, C_GOLD, F_BODY, AL_RIGHT);
		text(766, y, money(ps->peakArmy), C_TEXT, F_BODY, AL_RIGHT);
		y += rh;
	}

	// buildings
	Real top = y + 10;
	sectionTitle(top, T("ZHO:StatsBuildingsTitle", L"Buildings and captures"));
	static const Column bcols[] = {
		{ L"Built", "ZHO:StatsBuilt", 300 },
		{ L"Destroyed", "ZHO:StatsDestroyed", 400 },
		{ L"Lost", "ZHO:StatsLost", 490 },
		{ L"Captured", "ZHO:StatsCaptured", 590 },
		{ L"Vehicles hijacked", "ZHO:StatsHijacked", 766 },
	};
	headerRow(top + 20, bcols, 5, 34);
	y = top + 35;
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		stripe(y, rh, i);
		playerCell(34, y, 200, ps);
		text(bcols[0].right, y, num(ps->buildingsBuilt), C_TEXT, F_BODY, AL_RIGHT);
		text(bcols[1].right, y, num(ps->buildingsDestroyed), C_TEXT, F_BODY, AL_RIGHT);
		text(bcols[2].right, y, num(ps->buildingsLost), C_TEXT, F_BODY, AL_RIGHT);
		text(bcols[3].right, y, num(ps->buildingsCaptured), C_TEXT, F_BODY, AL_RIGHT);
		text(bcols[4].right, y, num(ps->vehiclesCaptured), C_TEXT, F_BODY, AL_RIGHT);
		y += rh;
	}

	// top units
	top = y + 10;
	sectionTitle(top, T("ZHO:StatsTopUnits", L"Top units"));
	text(34, top + 20, T("ZHO:StatsPlayer", L"Player"), C_DIM, F_SMALL);
	text(240, top + 20, T("ZHO:StatsMostBuilt", L"Most built"), C_DIM, F_SMALL);
	text(510, top + 20, T("ZHO:StatsMostKills", L"Most kills"), C_DIM, F_SMALL);
	y = top + 35;
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		stripe(y, rh, i);
		playerCell(34, y, 200, ps);
		Int n = 0;
		const ThingTemplate *t = topOf(ps->builtBy, &n);
		UnicodeString s;
		if (t)
		{
			s.format(L"%ls  (%d)", templateName(t).str(), n);
			text(240, y, s, C_TEXT, F_BODY, AL_LEFT, 262);
		}
		t = topOf(ps->killsBy, &n);
		if (t)
		{
			s.format(L"%ls  (%d %ls)", templateName(t).str(), n, T("ZHO:StatsKillsWord", L"kills").str());
			text(510, y, s, C_TEXT, F_BODY, AL_LEFT, 258);
		}
		y += rh;
	}
}

// ------------------------------------------------------------------------------------------------
// tab: economy
// ------------------------------------------------------------------------------------------------
static const Color s_incomeColors[INC_COUNT] = {
	GameMakeColor(230, 180, 40, 255), GameMakeColor(150, 110, 60, 255), GameMakeColor(170, 80, 200, 255),
	GameMakeColor(60, 200, 220, 255), GameMakeColor(120, 200, 80, 255), GameMakeColor(160, 160, 160, 255) };

static void drawEconomy()
{
	std::vector<const PlayerStats *> list = players();
	Real rh = rowHeight(list.size(), 118);

	static const Column icols[] = {
		{ L"Total", "ZHO:StatsTotal", 300 },
		{ L"Supplies", "ZHO:StatsSupplies", 375 },
		{ L"Oil derricks", "ZHO:StatsDerricks", 455 },
		{ L"Black market etc.", "ZHO:StatsMoneyBuildings", 565 },
		{ L"Hackers", "ZHO:StatsHackers", 630 },
		{ L"Crates", "ZHO:StatsCrates", 690 },
		{ L"Other", "ZHO:StatsOther", 766 },
	};
	sectionTitle(60, T("ZHO:StatsMoneyEarned", L"Money earned"));
	headerRow(80, icols, 7, 34);
	Real y = 95;
	Int best = 1;
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		best = std::max(best, ps->totalIncome());
		stripe(y, rh, i);
		playerCell(34, y, 200, ps);
		text(icols[0].right, y, money(ps->totalIncome()), C_GOLD, F_HEAD, AL_RIGHT);
		const Int order[INC_COUNT] = { INC_SUPPLY, INC_DERRICK, INC_BUILDING, INC_HACKER, INC_CRATE, INC_OTHER };
		for (Int k = 0; k < INC_COUNT; ++k)
			text(icols[k + 1].right, y, money(ps->income[order[k]]), C_TEXT, F_BODY, AL_RIGHT);
		y += rh;
	}

	static const Column scols[] = {
		{ L"Total", "ZHO:StatsTotal", 300 },
		{ L"Units", "ZHO:StatsUnits", 380 },
		{ L"Buildings", "ZHO:StatsBuildings", 460 },
		{ L"Upgrades", "ZHO:StatsUpgrades", 540 },
		{ L"Peak collectors", "ZHO:StatsPeakCollectors", 650 },
		{ L"Crates picked up", "ZHO:StatsCratesPicked", 766 },
	};
	Real top = y + 10;
	sectionTitle(top, T("ZHO:StatsMoneySpent", L"Money spent"));
	headerRow(top + 20, scols, 6, 34);
	y = top + 35;
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		stripe(y, rh, i);
		playerCell(34, y, 200, ps);
		text(scols[0].right, y, money(ps->totalSpent()), C_GOLD, F_HEAD, AL_RIGHT);
		text(scols[1].right, y, money(ps->spent[SP_UNITS]), C_TEXT, F_BODY, AL_RIGHT);
		text(scols[2].right, y, money(ps->spent[SP_BUILDINGS]), C_TEXT, F_BODY, AL_RIGHT);
		text(scols[3].right, y, money(ps->spent[SP_UPGRADES]), C_TEXT, F_BODY, AL_RIGHT);
		text(scols[4].right, y, num(ps->peakCollectors), C_TEXT, F_BODY, AL_RIGHT);
		text(scols[5].right, y, num(ps->crates), C_TEXT, F_BODY, AL_RIGHT);
		y += rh;
	}

	// income by source as bars
	top = y + 10;
	sectionTitle(top, T("ZHO:StatsIncomeBySource", L"Income by source"));
	y = top + 22;
	Real bh = std::min(rh, (Real)((500 - y) / std::max((size_t)1, list.size())));
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		playerCell(34, y, 150, ps);
		Real x = 190;
		for (Int k = 0; k < INC_COUNT; ++k)
		{
			Real w = 560.0f * (Real)ps->income[k] / (Real)best;
			if (w > 0.5f)
				fill(x, y + 2, w, bh - 4, s_incomeColors[k]);
			x += w;
		}
		y += bh;
	}
	Real lx = 190;
	const Int order[INC_COUNT] = { INC_SUPPLY, INC_DERRICK, INC_BUILDING, INC_HACKER, INC_CRATE, INC_OTHER };
	for (Int k = 0; k < INC_COUNT; ++k)
	{
		fill(lx, y + 6, 10, 10, s_incomeColors[order[k]]);
		lx += 14 + text(lx + 14, y + 4, T(icols[k + 1].label, icols[k + 1].fallback), C_TEXT, F_SMALL) + 16;
	}
	text(32, 522, T("ZHO:StatsSpentNote", L"Spent counts finished units, buildings and upgrades at their price; cancelled work and repairs are not included."),
		C_DIM, F_SMALL, AL_LEFT, 736);
}

// ------------------------------------------------------------------------------------------------
// tab: technology
// ------------------------------------------------------------------------------------------------
static UnicodeString scienceName(Int science)
{
	UnicodeString name, desc;
	if (TheScienceStore && TheScienceStore->getNameAndDescription((ScienceType)science, name, desc) && !name.isEmpty())
		return name;
	return prettyName(TheScienceStore ? TheScienceStore->getInternalNameForScience((ScienceType)science) : AsciiString::TheEmptyString);
}

static UnicodeString upgradeName(const AsciiString &label)
{
	if (label.find(':') != nullptr)
	{
		Bool exists = FALSE;
		UnicodeString s = TheGameText->fetch(label, &exists);
		if (exists && !s.isEmpty())
			return s;
	}
	return prettyName(label);
}

static void drawTech()
{
	std::vector<const PlayerStats *> list = players();
	Real rh = rowHeight(list.size(), 118);

	static const Column cols[] = {
		{ L"Rank", "ZHO:StatsRank", 270 },
		{ L"Upgrades", "ZHO:StatsUpgrades", 345 },
		{ L"General's powers", "ZHO:StatsGeneralsPowers", 450 },
		{ L"Superweapons built", "ZHO:StatsSWBuilt", 565 },
		{ L"fired", "ZHO:StatsSWFired", 610 },
		{ L"Powers used", "ZHO:StatsPowersUsed", 690 },
		{ L"Map scouted", "ZHO:StatsScouted", 766 },
	};
	sectionTitle(60, T("ZHO:StatsTechnology", L"Technology"));
	headerRow(80, cols, 7, 34);
	Real y = 95;
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		stripe(y, rh, i);
		playerCell(34, y, 200, ps);
		text(cols[0].right, y, num(ps->rank), C_GOLD, F_HEAD, AL_RIGHT);
		text(cols[1].right, y, num(ps->upgrades), C_TEXT, F_BODY, AL_RIGHT);
		text(cols[2].right, y, num(ps->sciences), C_TEXT, F_BODY, AL_RIGHT);
		text(cols[3].right, y, num(ps->superweaponsBuilt), C_TEXT, F_BODY, AL_RIGHT);
		text(cols[4].right, y, num(ps->superweaponsFired), C_TEXT, F_BODY, AL_RIGHT);
		text(cols[5].right, y, num(ps->powersUsed), C_TEXT, F_BODY, AL_RIGHT);
		UnicodeString pct;
		pct.format(L"%d%%", ps->explored);
		text(cols[6].right, y, pct, C_TEXT, F_BODY, AL_RIGHT);
		y += rh;
	}

	// per player: promotions, chosen powers, upgrades, most used powers
	Real top = y + 10;
	sectionTitle(top, T("ZHO:StatsTechDetail", L"Promotions, general's powers and upgrades"));
	y = top + 22;
	Real room = 515 - y;
	Real lh = std::min((Real)14, room / (Real)std::max((size_t)1, list.size() * 3));
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		playerCell(34, y, 190, ps, F_HEAD);

		UnicodeString ranks, powers, upgrades;
		std::map<AsciiString, Int> upgradeCount;	// the same upgrade on several buildings (e.g. control rods)
		std::vector<AsciiString> upgradeOrder;
		for (size_t e = 0; e < ps->events.size(); ++e)
		{
			const Event &ev = ps->events[e];
			UnicodeString part;
			if (ev.type == EV_RANK)
			{
				part.format(L"%ls %d %ls", T("ZHO:StatsRankShort", L"Rank").str(), ev.value, formatTime(ev.frame).str());
				if (!ranks.isEmpty()) ranks.concat(L",  ");
				ranks.concat(part);
			}
			else if (ev.type == EV_SCIENCE)
			{
				if (!powers.isEmpty()) powers.concat(L", ");
				powers.concat(scienceName(ev.value));
			}
			else if (ev.type == EV_UPGRADE)
			{
				if (upgradeCount[ev.name]++ == 0)
					upgradeOrder.push_back(ev.name);
			}
		}
		for (size_t k = 0; k < upgradeOrder.size(); ++k)
		{
			if (!upgrades.isEmpty()) upgrades.concat(L", ");
			upgrades.concat(upgradeName(upgradeOrder[k]));
			Int n = upgradeCount[upgradeOrder[k]];
			if (n > 1)
			{
				UnicodeString times;
				times.format(L" x%d", n);
				upgrades.concat(times);
			}
		}
		// the three most used powers
		std::vector<std::pair<Int, AsciiString> > used;
		for (std::map<AsciiString, Int>::const_iterator it = ps->powerUses.begin(); it != ps->powerUses.end(); ++it)
			used.push_back(std::make_pair(-it->second, it->first));
		std::sort(used.begin(), used.end());
		UnicodeString mostUsed;
		for (size_t k = 0; k < used.size() && k < 3; ++k)
		{
			UnicodeString part;
			part.format(L"%ls x%d", prettyName(used[k].second).str(), -used[k].first);
			if (!mostUsed.isEmpty()) mostUsed.concat(L", ");
			mostUsed.concat(part);
		}

		UnicodeString l1, l2, l3;
		l1.format(L"%ls %ls", T("ZHO:StatsPromotions", L"Promotions:").str(), ranks.isEmpty() ? L"-" : ranks.str());
		l2.format(L"%ls %ls     %ls %ls", T("ZHO:StatsPowersChosen", L"Powers chosen:").str(), powers.isEmpty() ? L"-" : powers.str(),
			T("ZHO:StatsMostUsed", L"Most used:").str(), mostUsed.isEmpty() ? L"-" : mostUsed.str());
		l3.format(L"%ls %ls", T("ZHO:StatsUpgradesList", L"Upgrades:").str(), upgrades.isEmpty() ? L"-" : upgrades.str());
		text(230, y, l1, C_TEXT, F_SMALL, AL_LEFT, 538);
		text(230, y + lh, l2, C_TEXT, F_SMALL, AL_LEFT, 538);
		text(230, y + 2 * lh, l3, C_DIM, F_SMALL, AL_LEFT, 538);
		y += 3 * lh + 2;
	}
}

// ------------------------------------------------------------------------------------------------
// tab: timeline
// ------------------------------------------------------------------------------------------------
static void marker(Real x, Real y, Int type, Int value)
{
	switch (type)
	{
		case EV_RANK:
		{
			fill(x - 3, y - 3, 7, 7, C_GOLD);
			UnicodeString s;
			s.format(L"%d", value);
			text(x, y - 15, s, C_GOLD, F_SMALL, AL_CENTER);
			break;
		}
		case EV_SCIENCE:
			fill(x - 2, y - 2, 5, 5, C_TECH);
			break;
		case EV_SW_BUILT:
			fill(x - 4, y - 4, 9, 9, C_BLD);
			frame(x - 4, y - 4, 9, 9, C_TEXT);
			break;
		case EV_SW_FIRED:
			line(x, y - 7, x - 5, y + 4, C_MIL, 2);
			line(x, y - 7, x + 5, y + 4, C_MIL, 2);
			line(x - 5, y + 4, x + 5, y + 4, C_MIL, 2);
			break;
		case EV_CC_LOST:
			line(x - 5, y - 5, x + 5, y + 5, C_TEXT, 2);
			line(x - 5, y + 5, x + 5, y - 5, C_TEXT, 2);
			break;
		case EV_ELIMINATED:
			fill(x - 1, y - 9, 3, 18, C_MIL);
			break;
	}
}

static void timeAxis(Real left, Real right, Real top, Real bottom, UnsignedInt endFrame)
{
	UnsignedInt minutes = endFrame / (60 * LOGICFRAMES_PER_SECOND) + 1;
	UnsignedInt step = 1;
	while (minutes / step > 12)
		step = step < 5 ? 5 : (step < 10 ? 10 : step * 2);
	for (UnsignedInt m = 0; m * 60 * LOGICFRAMES_PER_SECOND <= endFrame; m += step)
	{
		Real x = left + (right - left) * (Real)(m * 60 * LOGICFRAMES_PER_SECOND) / (Real)std::max(endFrame, (UnsignedInt)1);
		line(x, top, x, bottom, C_GRID);
		UnicodeString s;
		s.format(L"%u:00", m);
		text(x, bottom + 5, s, C_DIM, F_SMALL, AL_CENTER);
	}
}

static void drawTimeline()
{
	const Match &m = get();
	std::vector<const PlayerStats *> list = players();
	const Real left = 200, right = 760, top = 64, bottom = 470;
	timeAxis(left, right, top, bottom, m.endFrame);
	Real rh = (bottom - top) / (Real)std::max((size_t)1, list.size());
	if (rh > 70) rh = 70;
	UnsignedInt endFrame = std::max(m.endFrame, (UnsignedInt)1);
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		Real y = top + rh * i + rh / 2;
		playerCell(34, y - 7, 160, ps);
		UnsignedInt last = ps->eliminatedFrame > 0 ? ps->eliminatedFrame : m.endFrame;
		Real xEnd = left + (right - left) * (Real)last / (Real)endFrame;
		fill(left, y - 4, xEnd - left, 8, withAlpha(ps->color, 150));
		for (size_t e = 0; e < ps->events.size(); ++e)
		{
			const Event &ev = ps->events[e];
			if (ev.type == EV_UPGRADE || ev.type == EV_POWER)
				continue;
			Real x = left + (right - left) * (Real)ev.frame / (Real)endFrame;
			marker(x, y, ev.type, ev.value);
		}
		if (ps->won)
			text(xEnd + 4, y - 7, T("ZHO:StatsVictory", L"Victory"), C_GOLD, F_SMALL);
	}

	// legend
	Real y = 500;
	Real x = 40;
	struct { Int type; const char *label; const WideChar *fallback; } legend[] = {
		{ EV_RANK, "ZHO:StatsLegendRank", L"Promotion (rank)" },
		{ EV_SCIENCE, "ZHO:StatsLegendPower", L"General's power chosen" },
		{ EV_SW_BUILT, "ZHO:StatsLegendSWBuilt", L"Superweapon built" },
		{ EV_SW_FIRED, "ZHO:StatsLegendSWFired", L"Superweapon launch" },
		{ EV_CC_LOST, "ZHO:StatsLegendCCLost", L"Command Center lost" },
		{ EV_ELIMINATED, "ZHO:StatsLegendEliminated", L"Eliminated" },
	};
	for (Int k = 0; k < 6; ++k)
	{
		marker(x + 6, y + 8, legend[k].type, legend[k].type == EV_RANK ? 2 : 0);
		x += 16 + text(x + 16, y + 1, T(legend[k].label, legend[k].fallback), C_TEXT, F_SMALL) + 22;
	}
}

// ------------------------------------------------------------------------------------------------
// tab: charts
// ------------------------------------------------------------------------------------------------
static Int metricValue(const Sample &s, Int metric)
{
	switch (metric)
	{
		case CH_ARMY: return s.army;
		case CH_INCOME: return s.income;
		case CH_EARNED: return s.earned;
		case CH_UNITS: return s.units;
		case CH_SCORE: return s.score;
	}
	return 0;
}

static Int niceStep(Int maxValue, Int ticks)
{
	Int raw = std::max(1, maxValue / ticks);
	Int mag = 1;
	while (mag * 10 <= raw)
		mag *= 10;
	if (raw <= mag) return mag;
	if (raw <= 2 * mag) return 2 * mag;
	if (raw <= 5 * mag) return 5 * mag;
	return 10 * mag;
}

static const WideChar *s_chartNames[CH_COUNT] = { L"Army value", L"Income per minute", L"Money earned", L"Units alive", L"Score" };
static const char *s_chartLabels[CH_COUNT] = { "ZHO:StatsChartArmy", "ZHO:StatsChartIncome", "ZHO:StatsChartEarned", "ZHO:StatsChartUnits", "ZHO:StatsChartScore" };

static void drawCharts()
{
	const Match &m = get();
	std::vector<const PlayerStats *> list = players();
	const Real left = 95, right = 620, top = 96, bottom = 486;

	Int maxV = 1;
	for (size_t i = 0; i < list.size(); ++i)
		for (size_t k = 0; k < list[i]->samples.size(); ++k)
			maxV = std::max(maxV, metricValue(list[i]->samples[k], s_chart));
	Int step = niceStep(maxV, 5);
	Int top_v = ((maxV + step - 1) / step) * step;

	frame(left, top, right - left, bottom - top, C_FRAME);
	Bool isMoney = s_chart != CH_UNITS && s_chart != CH_SCORE;
	for (Int v = 0; v <= top_v; v += step)
	{
		Real y = bottom - (bottom - top) * (Real)v / (Real)top_v;
		line(left, y, right, y, C_GRID);
		text(left - 6, y - 7, isMoney ? money(v) : num(v), C_DIM, F_SMALL, AL_RIGHT);
	}
	timeAxis(left, right, top, bottom, m.endFrame);

	UnsignedInt endFrame = std::max(m.endFrame, (UnsignedInt)1);
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		Color c = opaque(ps->color);
		for (size_t k = 1; k < ps->samples.size(); ++k)
		{
			const Sample &a = ps->samples[k - 1];
			const Sample &b = ps->samples[k];
			Real x1 = left + (right - left) * (Real)a.frame / (Real)endFrame;
			Real x2 = left + (right - left) * (Real)b.frame / (Real)endFrame;
			Real y1 = bottom - (bottom - top) * (Real)metricValue(a, s_chart) / (Real)top_v;
			Real y2 = bottom - (bottom - top) * (Real)metricValue(b, s_chart) / (Real)top_v;
			line(x1, y1, x2, y2, c, 2.0f * s_scY);
		}
	}

	// title + legend
	text((left + right) / 2, 80, T(s_chartLabels[s_chart], s_chartNames[s_chart]), C_GOLD, F_HEAD, AL_CENTER);
	Real y = top;
	for (size_t i = 0; i < list.size(); ++i)
	{
		const PlayerStats *ps = list[i];
		fill(636, y + 6, 18, 3, opaque(ps->color));
		text(660, y, ps->name, opaque(ps->color), F_BODY, AL_LEFT, 108);
		Int last = ps->samples.empty() ? 0 : metricValue(ps->samples.back(), s_chart);
		Int peak = 0;
		for (size_t k = 0; k < ps->samples.size(); ++k)
			peak = std::max(peak, metricValue(ps->samples[k], s_chart));
		UnicodeString s;
		s.format(L"%ls %ls", T("ZHO:StatsPeak", L"peak").str(), (isMoney ? money(peak) : num(peak)).str());
		text(660, y + 14, s, C_DIM, F_SMALL, AL_LEFT, 108);
		(void)last;
		y += 34;
	}
	text(32, 522, T("ZHO:StatsChartNote", L"Sampled every 10 seconds of game time. Army value = build cost of living combat units."), C_DIM, F_SMALL, AL_LEFT, 736);
}

// ------------------------------------------------------------------------------------------------
// the panel window
// ------------------------------------------------------------------------------------------------
static void drawPanel(GameWindow *window, WinInstanceData *)
{
	s_poolUsed = 0;
	fill(22, 26, 756, 520, C_BACK);
	frame(22, 26, 756, 520, C_FRAME);
	line(26, 56, 774, 56, C_FRAME);

	if (!get().valid)
	{
		text(400, 260, T("ZHO:StatsNone", L"No statistics were recorded for this game."), C_TEXT, F_HEAD, AL_CENTER);
		return;
	}
	switch (s_tab)
	{
		case TAB_SUMMARY: drawSummary(); break;
		case TAB_MILITARY: drawMilitary(); break;
		case TAB_ECONOMY: drawEconomy(); break;
		case TAB_TECH: drawTech(); break;
		case TAB_TIMELINE: drawTimeline(); break;
		case TAB_CHARTS: drawCharts(); break;
	}
}

static WindowMsgHandledType panelInput(GameWindow *, UnsignedInt msg, WindowMsgData, WindowMsgData)
{
	// the panel covers the original screen: it takes the mouse so nothing below reacts
	switch (msg)
	{
		case GWM_LEFT_DOWN: case GWM_LEFT_UP: case GWM_RIGHT_DOWN: case GWM_RIGHT_UP:
		case GWM_LEFT_DRAG: case GWM_RIGHT_DRAG: case GWM_WHEEL_UP: case GWM_WHEEL_DOWN:
			return MSG_HANDLED;
	}
	return MSG_IGNORED;
}

static WindowMsgHandledType panelSystem(GameWindow *, UnsignedInt, WindowMsgData, WindowMsgData)
{
	return MSG_IGNORED;
}

static void copyLook(WinInstanceData &to, WinInstanceData *from)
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

static NameKeyType key(const char *name)
{
	AsciiString full;
	full.format("ScoreScreen.wnd:%s", name);
	return TheNameKeyGenerator->nameToKey(full);
}

/// a push button that looks like templ, at a rectangle of the 800x600 layout
static GameWindow *makeButton(GameWindow *templ, const char *name, const UnicodeString &label, Real x1, Real y1, Real x2, Real y2, GameFont *f, Bool checkLike)
{
	NameKeyType id = key(name);
	GameWindow *win = TheWindowManager->winGetWindowFromId(nullptr, id);
	Int px = 0, py = 0;
	s_parent->winGetScreenPosition(&px, &py);
	if (win == nullptr)
	{
		WinInstanceData inst;
		inst.init();
		copyLook(inst, templ->winGetInstanceData());
		inst.m_id = id;
		inst.m_decoratedNameString.format("ScoreScreen.wnd:%s", name);
		inst.m_font = f;
		UnsignedInt status = (templ->winGetStatus() & ~(WIN_STATUS_HIDDEN | WIN_STATUS_CHECK_LIKE)) | WIN_STATUS_ENABLED;
		win = TheWindowManager->gogoGadgetPushButton(s_parent, status, X(x1) - px, Y(y1) - py, X(x2) - X(x1), Y(y2) - Y(y1), &inst, f, FALSE);
		if (win == nullptr)
			return nullptr;
		if (checkLike)
			GadgetButtonEnableCheckLike(win, TRUE, FALSE);
	}
	else
	{
		win->winSetPosition(X(x1) - px, Y(y1) - py);
		win->winSetSize(X(x2) - X(x1), Y(y2) - Y(y1));
	}
	GadgetButtonSetText(win, label);
	return win;
}

static Color s_btnText = 0, s_btnBorder = 0;

/// the chosen tab: gold text (the screen's own hilite colour), the others keep the button colours
static void markButton(GameWindow *win, Bool active)
{
	win->winSetEnabledTextColors(active ? C_GOLD : s_btnText, s_btnBorder);
}

static void showTab(Int tab)
{
	s_tab = tab;
	Bool open = tab != TAB_SCORE;
	if (s_panel)
		s_panel->winHide(!open);
	for (Int i = 0; i < TAB_COUNT; ++i)
		if (s_tabs[i])
		{
			s_tabs[i]->winHide(!open);
			markButton(s_tabs[i], i == tab);
			if (open)
				s_tabs[i]->winBringToTop();
		}
	for (Int i = 0; i < CH_COUNT; ++i)
		if (s_charts[i])
		{
			s_charts[i]->winHide(tab != TAB_CHARTS);
			markButton(s_charts[i], i == s_chart);
			if (tab == TAB_CHARTS)
				s_charts[i]->winBringToTop();
		}
	if (s_toggle)
		GadgetButtonSetText(s_toggle, open ? T("ZHO:StatsBackToScore", L"SCORE") : T("ZHO:StatsDetailed", L"DETAILED STATS"));
}

// ------------------------------------------------------------------------------------------------
// called by ScoreScreen.cpp
// ------------------------------------------------------------------------------------------------
static Int s_shotStep = -1;
static Int s_shotWait = 0;

void ScoreStatsInit(GameWindow *parent, GameWindow *buttonTemplate, GameWindow *buttonBuddy, GameWindow *topLeftRef)
{
	s_parent = parent;
	s_panel = s_toggle = nullptr;
	for (Int i = 0; i < TAB_COUNT; ++i) s_tabs[i] = nullptr;
	for (Int i = 0; i < CH_COUNT; ++i) s_charts[i] = nullptr;
	for (Int i = 0; i < F_COUNT; ++i) s_fonts[i] = nullptr;
	s_tab = TAB_SCORE;
	if (parent == nullptr || buttonTemplate == nullptr)
		return;

	// the layout mapping: the template button is ButtonOk (620,552)-(748,588), topLeftRef the header (63,34)
	{
		Int bx, by, bw, bh;
		buttonTemplate->winGetScreenPosition(&bx, &by);
		buttonTemplate->winGetSize(&bw, &bh);
		s_scX = (Real)bw / 128.0f;
		s_scY = (Real)bh / 36.0f;
		if (topLeftRef)
		{
			Int tx, ty;
			topLeftRef->winGetScreenPosition(&tx, &ty);
			if (bx + bw > tx + 10 && by + bh > ty + 10)
			{
				s_scX = (Real)(bx + bw - tx) / (748.0f - 63.0f);
				s_scY = (Real)(by + bh - ty) / (588.0f - 34.0f);
			}
		}
		if (s_scX < 0.2f) s_scX = 1;
		if (s_scY < 0.2f) s_scY = 1;
		s_offX = (bx + bw) - 748.0f * s_scX;
		s_offY = (by + bh) - 588.0f * s_scY;
	}

	s_btnText = buttonTemplate->winGetEnabledTextColor();
	s_btnBorder = buttonTemplate->winGetEnabledTextBorderColor();

	// the panel
	NameKeyType panelID = key("ZHOStatsPanel");
	s_panel = TheWindowManager->winGetWindowFromId(nullptr, panelID);
	Int px = 0, py = 0;
	parent->winGetScreenPosition(&px, &py);
	if (s_panel == nullptr)
	{
		WinInstanceData inst;
		inst.init();
		inst.m_id = panelID;
		inst.m_style = GWS_USER_WINDOW;
		inst.m_decoratedNameString = "ScoreScreen.wnd:ZHOStatsPanel";
		s_panel = TheWindowManager->winCreate(parent, WIN_STATUS_ENABLED, X(22) - px, Y(26) - py, W(756), H(520), panelSystem, &inst);
	}
	else
	{
		s_panel->winSetPosition(X(22) - px, Y(26) - py);
		s_panel->winSetSize(W(756), H(520));
	}
	if (s_panel)
	{
		s_panel->winSetDrawFunc(drawPanel);
		s_panel->winSetInputFunc(panelInput);
		s_panel->winBringToTop();
	}

	GameFont *bigFont = buttonTemplate->winGetFont();
	GameFont *tabFont = TheFontLibrary ? TheFontLibrary->getFont(AsciiString("Generals"), std::max((Int)8, (Int)REAL_TO_INT_FLOOR(12 * s_scY + 0.5f)), FALSE) : bigFont;
	GameFont *smallFont = TheFontLibrary ? TheFontLibrary->getFont(AsciiString("Generals"), std::max((Int)8, (Int)REAL_TO_INT_FLOOR(11 * s_scY + 0.5f)), FALSE) : bigFont;
	if (tabFont == nullptr) tabFont = bigFont;
	if (smallFont == nullptr) smallFont = bigFont;

	// tabs
	static const char *tabNames[TAB_COUNT] = { "ZHOStatsTabScore", "ZHOStatsTabSummary", "ZHOStatsTabMilitary", "ZHOStatsTabEconomy",
		"ZHOStatsTabTech", "ZHOStatsTabTimeline", "ZHOStatsTabCharts" };
	static const char *tabLabels[TAB_COUNT] = { "ZHO:StatsTabScore", "ZHO:StatsTabSummary", "ZHO:StatsTabMilitary", "ZHO:StatsTabEconomy",
		"ZHO:StatsTabTechnology", "ZHO:StatsTabTimeline", "ZHO:StatsTabCharts" };
	static const WideChar *tabText[TAB_COUNT] = { L"SCORE", L"SUMMARY", L"MILITARY", L"ECONOMY", L"TECHNOLOGY", L"TIMELINE", L"CHARTS" };
	const Real tabLeft = 28, tabRight = 772;
	const Real tabW = (tabRight - tabLeft) / TAB_COUNT;
	for (Int i = 0; i < TAB_COUNT; ++i)
	{
		s_tabs[i] = makeButton(buttonTemplate, tabNames[i], T(tabLabels[i], tabText[i]), tabLeft + i * tabW + 1, 30, tabLeft + (i + 1) * tabW - 1, 53, tabFont, FALSE);
		s_tabID[i] = key(tabNames[i]);
	}

	// chart choice
	static const char *chartNames[CH_COUNT] = { "ZHOStatsChartArmy", "ZHOStatsChartIncome", "ZHOStatsChartEarned", "ZHOStatsChartUnits", "ZHOStatsChartScore" };
	const Real cl = 40, cr = 620;
	const Real cw = (cr - cl) / CH_COUNT;
	for (Int i = 0; i < CH_COUNT; ++i)
	{
		s_charts[i] = makeButton(buttonTemplate, chartNames[i], T(s_chartLabels[i], s_chartNames[i]), cl + i * cw + 2, 58, cl + (i + 1) * cw - 2, 74, smallFont, FALSE);
		s_chartID[i] = key(chartNames[i]);
	}

	// the button in the bottom row, where the (GameSpy) buddy button was
	if (buttonBuddy)
		buttonBuddy->winHide(TRUE);
	s_toggle = makeButton(buttonTemplate, "ZHOStatsToggle", T("ZHO:StatsDetailed", L"DETAILED STATS"), 252, 552, 426, 588, bigFont, FALSE);
	s_toggleID = key("ZHOStatsToggle");
	if (s_toggle)
		s_toggle->winEnable(get().valid);

	showTab(TAB_SCORE);

	const char *shots = getenv("ZHO_STATS_SHOTS");
	s_shotStep = (shots && *shots && *shots != '0') ? 0 : -1;
	s_shotWait = 0;
	ZHO_LOG(ZHO_LOG_NORMAL, ("stats: score screen, %s, %u frames", get().valid ? "stats ready" : "no stats", get().endFrame));
}

Bool ScoreStatsButton(Int controlID)
{
	if (controlID == NAMEKEY_INVALID)
		return FALSE;
	if (controlID == s_toggleID)
	{
		showTab(s_tab == TAB_SCORE ? TAB_SUMMARY : TAB_SCORE);
		return TRUE;
	}
	for (Int i = 0; i < TAB_COUNT; ++i)
		if (controlID == s_tabID[i])
		{
			showTab(i);
			return TRUE;
		}
	for (Int i = 0; i < CH_COUNT; ++i)
		if (controlID == s_chartID[i])
		{
			s_chart = i;
			showTab(TAB_CHARTS);
			return TRUE;
		}
	return FALSE;
}

/// test aid (ZHO_STATS_SHOTS): one screenshot per tab and chart, then quit
void ScoreStatsUpdate()
{
	if (s_shotStep < 0 || TheDisplay == nullptr)
		return;
	const Int steps = 1 + (TAB_CHARTS - TAB_SUMMARY) + CH_COUNT;	// original, 5 tabs, 5 charts
	if (s_shotWait-- > 0)
		return;
	if (s_shotStep > 0)
		TheDisplay->takeScreenShot(SCREENSHOT_PNG);	// of the step set up last time
	if (s_shotStep >= steps)
	{
		ZHO_LOG(ZHO_LOG_NORMAL, ("stats: screenshots done"));
		s_shotStep = -1;
		TheGameEngine->setQuitting(TRUE);
		return;
	}
	if (s_shotStep == 0)
		showTab(TAB_SCORE);
	else if (s_shotStep <= TAB_CHARTS - TAB_SUMMARY)
		showTab(TAB_SUMMARY + s_shotStep - 1);
	else
	{
		s_chart = s_shotStep - (TAB_CHARTS - TAB_SUMMARY) - 1;
		showTab(TAB_CHARTS);
	}
	ZHO_LOG(ZHO_LOG_NORMAL, ("stats: screenshot step %d tab %d chart %d", s_shotStep, s_tab, s_chart));
	++s_shotStep;
	s_shotWait = 45;
}

void ScoreStatsShutdown()
{
	for (size_t i = 0; i < s_pool.size(); ++i)
		TheDisplayStringManager->freeDisplayString(s_pool[i]);
	s_pool.clear();
	s_poolUsed = 0;
	s_shotStep = -1;
}
