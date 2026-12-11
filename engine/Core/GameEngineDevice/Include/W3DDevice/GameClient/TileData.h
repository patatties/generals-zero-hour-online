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

// TileData.h
// Class to hold 1 tile's data.
// Author: John Ahlquist, April 2001

#pragma once

#include "Lib/BaseType.h"
#include "WWLib/refcount.h"
#include "Common/AsciiString.h"

typedef struct {
	Int blendNdx;
	UnsignedByte horiz;
	UnsignedByte vert;
	UnsignedByte rightDiagonal;
	UnsignedByte leftDiagonal;
	UnsignedByte inverted;
	UnsignedByte longDiagonal;
	Int customBlendEdgeClass; // Class of texture for a blend edge.  -1 means use alpha.
} TBlendTileInfo;

#define INVERTED_MASK	0x1		//AND this with TBlendTileInfo.inverted to get actual inverted state
#define FLIPPED_MASK	0x2		//AND this with TBlendTileInfo.inverted to get forced flip state (for horizontal/vertical flips).

// Texels per terrain tile (a tile covers 2x2 height map cells). EA's tiles are 64; with HD terrain tiles
// (ZhoPak::hdTerrainCount, Art\Terrain\x.tga at twice or four times EA's size, ZhoPak::hdTerrainScale) the
// renderer uses 128 or 256, as far as the device takes the atlas (32 tiles wide). The value is decided
// once, when the first map loads (TileData::pixelExtent), and everything that derives from it (tile layout in
// the terrain texture atlas, its width, the tile borders, UVs, mips) follows it. Render only: the game logic
// never reads tile pixels.
#define TILE_PIXEL_EXTENT_SD 64
#define TILE_PIXEL_EXTENT_HD 128
#define TILE_PIXEL_EXTENT_UHD 256
#define TILE_PIXEL_EXTENT_MAX TILE_PIXEL_EXTENT_UHD
#define TILE_PIXEL_EXTENT (TileData::pixelExtent())
#define TILE_BYTES_PER_PIXEL 4
/// big enough for a tile of any extent (static buffers)
#define DATA_LEN_BYTES (TILE_PIXEL_EXTENT_MAX*TILE_PIXEL_EXTENT_MAX*TILE_BYTES_PER_PIXEL)
#define DATA_LEN_PIXELS (TILE_PIXEL_EXTENT_MAX*TILE_PIXEL_EXTENT_MAX)
/// Width of the terrain texture atlas: 2048 for EA's 64 texel tiles (was 1024 jba), 4096 for 128, 8192 for 256, so a
/// map's tiles fit exactly as before.
#define TEXTURE_WIDTH (TileData::atlasWidth())

/** This class holds the bitmap data from the .tga texture files.  It is used to
create the D3D texture in the game and 3d windows, and to create DIB data for the
2d window. */
class TileData : public RefCountClass
{
protected:
	enum { MAX_LEVELS = 9 };	///< 256, 128, ... 1

	Int m_extent;			///< texels per side of the full size tile
	Int m_numLevels;	///< m_extent and its mips down to 1x1
	// data is bgrabgrabgra to be compatible with windows blt. jba.
	// Also, first byte is lower left pixel, not upper left pixel.
	// so 0,0 is lower left, not upper left.
	UnsignedByte *m_tileData;	///< all levels, full size first
	/// m_level[0] is m_tileData, m_level[n] the mipped down copy of m_extent>>n texels.
	UnsignedByte *m_level[MAX_LEVELS];

public:
	ICoord2D	m_tileLocationInTexture;
	/// GZHO: place of the tile in its texture class when the class is a Wang tile set (terrain-wang.py), else -1.
	Short m_wangPos;


protected:
	/** doMip - generates the next mip level mipping pHiRes down to pLoRes.
				pLoRes is 1/2 the width of pHiRes, and both are square. */
	static void doMip(UnsignedByte *pHiRes, Int hiRow, UnsignedByte *pLoRes);



public:
	/// extent: texels per side; 0 means TILE_PIXEL_EXTENT (terrain tiles).
	TileData(Int extent = 0);
	virtual ~TileData() override;

public:
	UnsignedByte *getDataPtr() {return(m_tileData);};
	Int getExtent() const {return m_extent;}
	Int dataLen() const {return(m_extent*m_extent*TILE_BYTES_PER_PIXEL);};

	void updateMips();

	Bool hasRGBDataForWidth(Int width);
	UnsignedByte *getRGBDataForWidth(Int width);

	/// Texels per terrain tile: 64 x the HD terrain tiles' scale (TILE_PIXEL_EXTENT_HD or _UHD) when they are in
	/// use and the device takes a texture atlas of 32 tiles wide (else the next smaller size that it takes), else
	/// TILE_PIXEL_EXTENT_SD. Decided on the first call, then fixed.
	static Int pixelExtent();
	/// GZHO: halves pixelExtent (not below TILE_PIXEL_EXTENT_SD) when the device did not make the atlas at that
	/// size; tiles already read use their mips. False when it is EA's size already.
	static Bool lowerPixelExtent(const char *why);
	/// Width of the terrain texture atlas (and the blend edge texture): 32 tiles.
	static Int atlasWidth() {return 32*pixelExtent();}
	/// Mip levels of the terrain atlas: EA's 3 (64, 32, 16 texels a tile) plus one per doubling, so the smallest
	/// level is 16 texels a tile and the tile borders (TILE_OFFSET) still hold 2 texels there, as EA's did.
	static Int atlasMipLevels();
};
