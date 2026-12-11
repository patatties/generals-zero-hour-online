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

// TileData.cpp
// Class to handle tile data.
// Author: John Ahlquist, April 2001

#include "W3DDevice/GameClient/TileData.h"
#include "W3DDevice/GameClient/WorldHeightMap.h"
#include "Win32Device/Common/ZhoPak.h"
#include "WW3D2/dx8wrapper.h"
#include "Lib/ZhoLog.h"


//
// TileData - create a new texture tile.
//
TileData::TileData(Int extent)
{
	if (extent <= 0) extent = TILE_PIXEL_EXTENT;
	if (extent > TILE_PIXEL_EXTENT_MAX) extent = TILE_PIXEL_EXTENT_MAX;
	m_extent = extent;
	m_wangPos = -1;
	Int total = 0;
	Int w;
	m_numLevels = 0;
	for (w = extent; w >= 1 && m_numLevels < MAX_LEVELS; w /= 2) {
		total += w*w*TILE_BYTES_PER_PIXEL;
		m_numLevels++;
	}
	m_tileData = new UnsignedByte[total];
	memset(m_tileData, 0, total);
	Int offset = 0;
	Int level;
	for (level = 0; level < MAX_LEVELS; level++) {
		if (level < m_numLevels) {
			w = extent >> level;
			m_level[level] = m_tileData + offset;
			offset += w*w*TILE_BYTES_PER_PIXEL;
		} else {
			m_level[level] = nullptr;
		}
	}
	m_tileLocationInTexture.x = 0;
	m_tileLocationInTexture.y = 0;
}

TileData::~TileData()
{
	delete [] m_tileData;
	m_tileData = nullptr;
}

Bool TileData::hasRGBDataForWidth(Int width)
{
	Int level;
	for (level = 0; level < m_numLevels; level++) {
		if (width == (m_extent >> level)) return(true);
	}
	return(false);
}

UnsignedByte * TileData::getRGBDataForWidth(Int width)
{
	Int level;
	for (level = 1; level < m_numLevels; level++) {
		if (width == (m_extent >> level)) return(m_level[level]);
	}
	// default
	return(m_tileData);
}

void TileData::updateMips()
{
	Int level;
	for (level = 1; level < m_numLevels; level++) {
		doMip(m_level[level-1], m_extent >> (level-1), m_level[level]);
	}
}

static Int s_extent = 0; ///< TileData::pixelExtent, once decided

Bool TileData::lowerPixelExtent(const char *why)
{
	const Int was = pixelExtent();
	if (was <= TILE_PIXEL_EXTENT_SD) return false;
	s_extent = was/2;
	ZhoPak::log("HD terrain: %s; now %d texels per tile, terrain atlas %d wide", why, s_extent, 32*s_extent);
	ZHO_LOG(ZHO_LOG_NORMAL, ("terrain: %s; now %d texels per tile", why, s_extent));
	return true;
}

Int TileData::pixelExtent()
{
	if (s_extent) return s_extent;
	s_extent = TILE_PIXEL_EXTENT_SD;
	Int hd = ZhoPak::hdTerrainCount();
	if (hd > 0) {
		// the atlas is 32 tiles wide (4096 at 128, 8192 at 256) and up to as high; the device must take that.
		// Tiles bigger than the extent used are scaled down when read (WorldHeightMap::readTiles).
		Int want = TILE_PIXEL_EXTENT_SD*ZhoPak::hdTerrainScale();
		if (want > TILE_PIXEL_EXTENT_MAX) want = TILE_PIXEL_EXTENT_MAX;
		// GZHO: ZHO_TERRAIN_TEXELS=64/128/256 caps the texels per tile (64: EA's look with HD terrain installed)
		const char *cap = getenv("ZHO_TERRAIN_TEXELS");
		if (cap && atoi(cap) >= TILE_PIXEL_EXTENT_SD) {
			while (want > atoi(cap) && want > TILE_PIXEL_EXTENT_SD) want /= 2;
		}
		if (DX8Wrapper::Is_Initted() && DX8Wrapper::_Get_D3D_Device8()) {
			const D3DCAPS8 &caps = DX8Wrapper::Get_Current_Caps()->Get_DX8_Caps();
			Int ext;
			for (ext = want; ext > TILE_PIXEL_EXTENT_SD; ext /= 2) {
				const Int need = 32*ext;
				if ((Int)caps.MaxTextureWidth >= need && (Int)caps.MaxTextureHeight >= need) {
					s_extent = ext;
					break;
				}
			}
			ZhoPak::log("HD terrain: device %s, largest texture %ux%u, aspect %u", DX8Wrapper::Get_Current_Caps()->Get_Driver_Name().str(), (unsigned)caps.MaxTextureWidth, (unsigned)caps.MaxTextureHeight, (unsigned)caps.MaxTextureAspectRatio);
			if (s_extent != want) {
				ZhoPak::log("HD terrain: %d texels per tile wanted, the device's largest texture is %ux%u (needs %d)", want, (unsigned)caps.MaxTextureWidth, (unsigned)caps.MaxTextureHeight, 32*want);
			}
		} else {
			ZhoPak::log("HD terrain: not used, no 3D device");
		}
	}
	if (hd > 0 || s_extent != TILE_PIXEL_EXTENT_SD) {
		ZhoPak::log("HD terrain: %d texels per tile, terrain atlas %d wide (%d HD tiles in use)", s_extent, 32*s_extent, hd);
	}
	ZHO_LOG(ZHO_LOG_NORMAL, ("terrain: %d texels per tile (%d HD terrain files)", s_extent, hd));
	return s_extent;
}


Int TileData::atlasMipLevels()
{
	Int levels = 3;
	Int ext;
	for (ext = pixelExtent(); ext > TILE_PIXEL_EXTENT_SD; ext /= 2)
		levels++;
	return levels;
}


void TileData::doMip(UnsignedByte *pHiRes, Int hiRow, UnsignedByte *pLoRes)
{
	Int i, j;
	for (i=0; i<hiRow; i+=2) {
		for (j=0; j<hiRow; j+=2) {
			Int pxl;
			Int ndx = (j*hiRow+i)*TILE_BYTES_PER_PIXEL;
			Int loNdx = (j/2)*(hiRow/2) + (i/2);
			loNdx *= TILE_BYTES_PER_PIXEL;
			Int p;
			for (p=0; p<TILE_BYTES_PER_PIXEL; p++,ndx++,loNdx++) {
				pxl = pHiRes[ndx] + pHiRes[ndx+TILE_BYTES_PER_PIXEL] + pHiRes[ndx+TILE_BYTES_PER_PIXEL*hiRow] + pHiRes[ndx+TILE_BYTES_PER_PIXEL*hiRow+TILE_BYTES_PER_PIXEL] +2;
				pxl /= 4;
				pLoRes[loNdx] = pxl;
			}
		}
	}

}
