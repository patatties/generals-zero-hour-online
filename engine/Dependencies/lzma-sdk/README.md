# LZMA SDK (7z decoder only)

From LZMA SDK 26.06 by Igor Pavlov, which is in the public domain (see `lzma-sdk.txt`).
Source: `lzma2606.7z`, linked from https://www.7-zip.org/sdk.html and published at
https://github.com/ip7z/7zip/releases/tag/26.06 (sha256
`1d9da340870b12712e9068be178a4436fbad785486b62aed6e2aa88ea1e3bb65`, matching GitHub's digest for the release asset).

Only the C files the SDK's own `C/Util/7z` decoder uses are kept, unchanged, plus the SDK's headers. Zero Hour
Online uses them to unpack the GenPatcher map packs (7z) that the game downloads at run time
(`GeneralsMD/Code/GameEngine/Source/Common/System/MapDownloads.cpp`).
