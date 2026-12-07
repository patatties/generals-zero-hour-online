# LZMA SDK 26.06 by Igor Pavlov (public domain, https://www.7-zip.org/sdk.html), 7z decoder part only.
# Zero Hour Online uses it to unpack map packs downloaded at run time (GameEngine/Source/Common/System/MapDownloads.cpp).
add_library(deps_lzma_sdk STATIC
    C/7zAlloc.c C/7zArcIn.c C/7zBuf.c C/7zCrc.c C/7zCrcOpt.c C/7zDec.c C/7zStream.c
    C/Bcj2.c C/Bra.c C/Bra86.c C/BraIA64.c C/CpuArch.c C/Delta.c
    C/Lzma2Dec.c C/LzmaDec.c C/Ppmd7.c C/Ppmd7Dec.c
)
target_include_directories(deps_lzma_sdk PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/C)
target_compile_definitions(deps_lzma_sdk PUBLIC Z7_PPMD_SUPPORT Z7_EXTRACT_ONLY)
