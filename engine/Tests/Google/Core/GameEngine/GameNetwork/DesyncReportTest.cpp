/*
**	Command & Conquer Generals Zero Hour(tm)
**	Copyright 2026 generals-zero-hour-online contributors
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


#include <gtest/gtest.h>

#include "GameNetwork/DesyncReport.h"

namespace
{
DesyncAnalysis analyze( std::initializer_list<std::pair<const Int, UnsignedInt> > crcs )
{
	return DesyncReport_Analyze(std::map<Int, UnsignedInt>(crcs));
}
} // namespace

TEST(DesyncReport, OneOddPlayerOfThree)
{
	const DesyncAnalysis a = analyze({ {0, 0x11}, {1, 0x11}, {2, 0x22} });
	EXPECT_TRUE(a.hasStrictMajority);
	EXPECT_EQ(a.majorityCRC, 0x11u);
	EXPECT_EQ(a.majorityCount, 2);
	EXPECT_EQ(a.playerCount, 3);
}

TEST(DesyncReport, TwoPlayersHaveNoMajority)
{
	EXPECT_FALSE(analyze({ {0, 0x11}, {1, 0x22} }).hasStrictMajority);
}

TEST(DesyncReport, TieHasNoMajority)
{
	EXPECT_FALSE(analyze({ {0, 0x11}, {1, 0x11}, {2, 0x22}, {3, 0x22} }).hasStrictMajority);
}

TEST(DesyncReport, PluralityWithoutHalfIsNoMajority)
{
	// 2 of 5 agree, the other 3 all differ: the largest group is not more than half.
	EXPECT_FALSE(analyze({ {0, 1}, {1, 1}, {2, 2}, {3, 3}, {4, 4} }).hasStrictMajority);
}

TEST(DesyncReport, SevenAgainstOne)
{
	const DesyncAnalysis a = analyze({ {0, 5}, {1, 5}, {2, 5}, {3, 5}, {4, 5}, {5, 5}, {6, 5}, {7, 9} });
	EXPECT_TRUE(a.hasStrictMajority);
	EXPECT_EQ(a.majorityCRC, 5u);
	EXPECT_EQ(a.majorityCount, 7);
}

TEST(DesyncReport, EmptyHasNoMajority)
{
	EXPECT_FALSE(analyze({}).hasStrictMajority);
}
