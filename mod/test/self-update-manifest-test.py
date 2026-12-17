#!/usr/bin/env python3
"""Regression test: a self-update must keep the full file manifest of generals.exe.

The launcher rewrites generals.exe in place with the update pak's files over its own. The manifest of an
update pak (zho-manifest.txt) only lists the update's own files, so the launcher has to rebuild the manifest
over every file of the new exe (EA's data files included). Copying the update pak's manifest makes the exe's
manifest shrink to the update's files, and the next incremental update no longer has a baseline to compare
against.

This test packs a small fake game (EA-like data files plus mod files) with zhopack, serves two update paks
as a GitHub releases API on localhost, runs `generals.exe --update-only` twice (0.9.9 -> 0.9.10 -> 0.9.11)
with an isolated profile (ZHO_SAVES) and checks:
  1. after the update the exe's manifest has one line per file of the exe (not only the update's files) and
     every line's SHA-256 and size match the bytes in the exe;
  2. the next update uses that exe as its baseline: unchanged files are kept and only the changed ones come
     from the server (no full download of the update pak);
  3. an exe whose manifest was shrunk by an older launcher (only the update's files listed, the state 0.9.9
     leaves behind) gets a complete manifest again on its next update: the missing hashes are computed from
     the exe's own bytes.
No game is started.

Usage: python self-update-manifest-test.py --tools <dir with launcher.exe and zhopack.exe> [--work <dir>]
  Build the tools with mod/tools.ps1: Build-ZhoTools -Repo <repo> -Version <x.y.z> -OutDir <dir>
  --work: scratch folder (default: a new temp folder, removed afterwards).
"""
import argparse
import hashlib
import http.server
import json
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import threading

MAGIC = b"ZHOPAK01"
FOOTER = struct.Struct("<8sQIIQ32s")   # zho_pak_footer (64 bytes)
ENTRY = struct.Struct("<QQQII")        # zho_pak_entry (32 bytes)
MANIFEST = "zho-manifest.txt"
EXTRACT, MOD, LAUNCHER = 1, 2, 4       # zhopak.h entry flags


# ---------------------------------------------------------------------------------------------- pak reader

class Pak:
    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            self.data = f.read()
        magic, entries, count, flags, stub, ver = FOOTER.unpack(self.data[-FOOTER.size:])
        assert magic == MAGIC, f"{path}: not a zho pak"
        self.version = ver.split(b"\0", 1)[0].decode()
        self.flags, self.stub = flags, stub
        self.entries = []
        for i in range(count):
            doff, size, noff, nlen, eflags = ENTRY.unpack(self.data[entries + i * ENTRY.size:entries + (i + 1) * ENTRY.size])
            name = self.data[noff:noff + nlen].decode()
            self.entries.append({"name": name, "off": doff, "size": size, "flags": eflags})
        assert entries + count * ENTRY.size + FOOTER.size == len(self.data), f"{path}: bad entry table"

    def names(self):
        return [e["name"] for e in self.entries]

    def get(self, name):
        for e in self.entries:
            if e["name"].lower() == name.lower():
                return self.data[e["off"]:e["off"] + e["size"]]
        raise KeyError(name)

    def manifest(self):
        """{name: (sha256 hex, size)} of the manifest entry"""
        out = {}
        for line in self.get(MANIFEST).decode().splitlines():
            hexdigest, size, name = line.split("\t")
            out[name] = (hexdigest, int(size))
        return out


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------------------------- test server

class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        srv = self.server.owner
        if self.path.startswith("/releases"):
            body = json.dumps(srv.releases).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
            srv.log.append(("releases", None, len(body)))
            return
        name = self.path.rsplit("/", 1)[1]
        path = os.path.join(srv.assets, name)
        if not self.path.startswith("/assets/") or not os.path.exists(path):
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            return
        total = os.path.getsize(path)
        rng = self.headers.get("Range")
        with open(path, "rb") as f:
            if rng and rng.startswith("bytes="):
                a, b = rng[6:].split("-")
                a, b = int(a), (int(b) if b else total - 1)
                b = min(b, total - 1)
                f.seek(a)
                body = f.read(b - a + 1)
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {a}-{b}/{total}")
            else:
                a, body = 0, f.read()
                self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
        srv.log.append((name, rng, len(body)))


class Server:
    def __init__(self, assets):
        self.assets = assets
        self.releases = []
        self.log = []
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.owner = self
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def set_releases(self, versions):
        """versions: [(version, pak file name)], newest first"""
        self.log.clear()
        self.releases = []
        for ver, pak in versions:
            self.releases.append({
                "tag_name": f"v{ver}", "prerelease": False,
                "assets": [{
                    "name": pak,
                    "digest": "sha256:" + sha256_file(os.path.join(self.assets, pak)),
                    "browser_download_url": f"http://127.0.0.1:{self.port}/assets/{pak}",
                }],
            })

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}/releases?per_page=20"

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


# ---------------------------------------------------------------------------------------------- fixtures

def blob(seed, size):
    return random.Random(seed).randbytes(size)


EA_FILES = {  # name -> (flags, bytes); EA's data, never in an update pak
    "INIZH.big": (0, blob("inizh", 60000)),
    "TexturesZH.big": (0, blob("tex", 40000)),
    "ZH_Generals\\INIZH.big": (0, blob("gen", 30000)),
    "Data\\Cursors\\arrow.ani": (EXTRACT, blob("cur", 800)),
    "mss32.dll": (EXTRACT, blob("mss", 12000)),
}

MOD_V1 = {  # name -> (flags, bytes) at 0.9.9
    "generalszh.exe": (EXTRACT | MOD, blob("game-099", 60000)),
    "Data\\INI\\FXList\\ZHO_Explosions.ini": (MOD, blob("fxlist-099", 20000)),
    "Data\\INI\\ParticleSystem\\ZHO_Explosions.ini": (MOD, blob("ps-099", 12000)),
    "Art\\Textures\\ZHOfx_Glow.tga": (MOD, blob("glow-099", 30000)),
    "Data\\Audio\\Sounds\\zho_whoosh_a.wav": (MOD, blob("wav-099", 24000)),
    "BundledMaps\\maps.sources": (MOD, blob("maps-099", 3000)),
}

LAUNCHER_0_9_10 = b""   # the update's zho-launcher.exe (the built launcher.exe; becomes the exe's stub)


def mod_at(version):
    """the mod files at a version: each release changes generalszh.exe and one mod file"""
    m = {k: list(v) for k, v in MOD_V1.items()}
    m["generalszh.exe"][1] = blob(f"game-{version}", 60000)
    if version >= (0, 9, 10):
        m["Data\\INI\\FXList\\ZHO_Explosions.ini"][1] = blob("fxlist-0910", 20000)
    if version >= (0, 9, 11):
        m["Art\\Textures\\ZHOfx_Glow.tga"][1] = blob("glow-0911", 30000)
    return m


def write_pak(zhopack, out, items, version, stub=None):
    """items: [(flags, bytes, name)] -> pak file via zhopack"""
    src_dir = out + ".src"
    os.makedirs(src_dir, exist_ok=True)
    lines = []
    for i, (flags, data, name) in enumerate(items):
        src = os.path.join(src_dir, f"{i}.bin")
        with open(src, "wb") as f:
            f.write(data)
        lines.append(f"{flags}\t{src}\t{name}")
    lst = out + ".list"
    with open(lst, "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    cmd = [zhopack, "pack", out, lst, "--version", version]
    if stub:
        cmd += ["--stub", stub]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    shutil.rmtree(src_dir, ignore_errors=True)
    os.remove(lst)


def write_legacy_exe(path, stub, items, manifest_text, version):
    """A pak as an old launcher's rewrite left it: every file is there, but the manifest only lists the
    update's own files (the regression this test guards against)"""
    data = bytearray(stub)
    ents = []
    for flags, content, name in items:
        ents.append((len(data), len(content), name, flags))
        data += content
    man = manifest_text.encode()
    ents.append((len(data), len(man), MANIFEST, MOD))
    data += man
    name_pos = []
    for off, size, name, flags in ents:
        name_pos.append((len(data), len(name.encode())))
        data += name.encode()
    entries_at = len(data)
    for (off, size, name, flags), (noff, nlen) in zip(ents, name_pos):
        data += ENTRY.pack(off, size, noff, nlen, flags)
    data += FOOTER.pack(MAGIC, entries_at, len(ents), 0, len(stub), version.encode())
    with open(path, "wb") as f:
        f.write(data)


def check_manifest(pak, version, expect_names):
    assert pak.version == version, f"version {pak.version} != {version}"
    others = [e for e in pak.entries if e["name"] != MANIFEST]
    assert len(others) == len(expect_names), f"{len(others)} files in the exe, expected {len(expect_names)}: {pak.names()}"
    assert sorted(e["name"] for e in others) == sorted(expect_names), f"files differ: {pak.names()}"
    man = pak.manifest()
    assert sorted(man) == sorted(expect_names), (
        f"manifest lists {len(man)} files, the exe has {len(others)}: missing {sorted(set(expect_names) - set(man))[:8]}")
    for e in others:
        hexdigest, size = man[e["name"]]
        assert size == e["size"], f"{e['name']}: manifest size {size} != {e['size']}"
        got = hashlib.sha256(pak.get(e["name"])).hexdigest()
        assert hexdigest == got, f"{e['name']}: manifest hash {hexdigest} != {got}"


def run_update(exe, work, saves, url):
    env = dict(os.environ)
    for k in ("ZHO_NOUPDATE", "ZHO_CONTENT_URL", "ZHO_PAK", "ZHO_PAK_OVERLAY", "ZHO_PAK_EXTRA", "ZHO_UPDATE_INPLACE"):
        env.pop(k, None)
    env.update({"ZHO_TEST": "1", "ZHO_UPDATE_URL": url, "ZHO_SAVES": saves, "ZHO_LOCALCOPY": "0"})
    log_path = os.path.join(saves, "launcher.log")
    if os.path.exists(log_path):
        os.remove(log_path)
    r = subprocess.run([exe, "--update-only", "-background"], cwd=work, env=env, timeout=300)
    with open(log_path, encoding="utf-8", errors="replace") as f:
        return r.returncode, f.read()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tools", default=os.environ.get("ZHO_TOOLS", ""), help="folder with launcher.exe and zhopack.exe")
    ap.add_argument("--work", default="", help="scratch folder (default: a new temp folder)")
    ap.add_argument("--keep", action="store_true", help="keep the work folder")
    a = ap.parse_args()
    if not a.tools or not os.path.isfile(os.path.join(a.tools, "launcher.exe")) or not os.path.isfile(os.path.join(a.tools, "zhopack.exe")):
        ap.error("--tools <dir> must hold launcher.exe and zhopack.exe (build them with mod/tools.ps1)")
    launcher = os.path.join(a.tools, "launcher.exe")
    zhopack = os.path.join(a.tools, "zhopack.exe")
    with open(launcher, "rb") as f:
        global LAUNCHER_0_9_10
        LAUNCHER_0_9_10 = f.read()

    tmp = not a.work
    work = a.work or tempfile.mkdtemp(prefix="zho-manifest-test-")
    os.makedirs(work, exist_ok=True)
    assets = os.path.join(work, "assets")
    os.makedirs(assets, exist_ok=True)
    try:
        # ---- 0.9.9 exe: stub launcher + EA's files + the mod files
        shutil.rmtree(os.path.join(work, "saves"), ignore_errors=True)
        shutil.rmtree(os.path.join(work, "legacy", "saves"), ignore_errors=True)
        full = [(f, d, n) for n, (f, d) in EA_FILES.items()] + [(f, d, n) for n, (f, d) in mod_at((0, 9, 9)).items()]
        exe = os.path.join(work, "generals.exe")
        write_pak(zhopack, exe, full, "0.9.9", stub=launcher)
        old = Pak(exe)
        assert old.version == "0.9.9" and len(old.entries) == len(full) + 1
        assert len(old.manifest()) == len(full), "fixture: the 0.9.9 exe has no complete manifest"

        # ---- update paks: mod files only + zho-launcher.exe (flag MOD|LAUNCHER)
        paks = {}
        for ver in ("0.9.10", "0.9.11"):
            items = [(f, d, n) for n, (f, d) in mod_at(tuple(int(x) for x in ver.split("."))).items()]
            items.append((MOD | LAUNCHER, LAUNCHER_0_9_10, "zho-launcher.exe"))
            paks[ver] = os.path.join(assets, f"zh-online-{ver}.pak")
            write_pak(zhopack, paks[ver], items, ver)
            assert len(Pak(paks[ver]).manifest()) == len(items), f"fixture: {ver} update pak manifest incomplete"

        saves = os.path.join(work, "saves")
        server = Server(assets)
        try:
            # ---- step 1: 0.9.9 -> 0.9.10 (update pak rebuilt from the exe, then the exe rewritten in place)
            server.set_releases([("0.9.10", "zh-online-0.9.10.pak")])
            code, log = run_update(exe, work, saves, server.url)
            assert code == 0, f"update 0.9.10 exited {code}\n{log}"
            assert "update: kept" in log and "downloading it all" not in log, f"0.9.10 was not an incremental update\n{log}"
            new = Pak(exe)
            expect = [n for n in EA_FILES] + [n for n in mod_at((0, 9, 10))]
            check_manifest(new, "0.9.10", expect)
            assert new.stub == len(LAUNCHER_0_9_10), "the exe's stub is not the update's launcher"
            assert "rewrite: manifest of %d files" % len(expect) in log, f"log lacks the merged manifest line\n{log}"
            print(f"ok  0.9.10: exe manifest lists all {len(expect)} files ({len(new.get(MANIFEST))} bytes), every hash matches")

            # ---- step 2: 0.9.10 -> 0.9.11 (the rewritten exe is the baseline; only changed files are fetched)
            server.set_releases([("0.9.11", "zh-online-0.9.11.pak"), ("0.9.10", "zh-online-0.9.10.pak")])
            code, log = run_update(exe, work, saves, server.url)
            assert code == 0, f"update 0.9.11 exited {code}\n{log}"
            assert "downloading it all" not in log and "does not match" not in log, f"0.9.11 fell back to a full download\n{log}"
            kept, fetched = 0, 0
            for line in log.splitlines():
                if "update:" in line and "files kept" in line:
                    part = line.split("update:", 1)[1].split()
                    kept, fetched = int(part[0]), int(part[3])
            # mod files unchanged between 0.9.10 and 0.9.11: the four others; zho-launcher.exe is never in an
            # exe's manifest (it becomes the stub), so it is fetched again
            assert kept == 4 and fetched == 3, f"baseline not used: kept {kept}, fetched {fetched}\n{log}"
            full_size = os.path.getsize(paks["0.9.11"])
            sent = sum(n for name, rng, n in server.log if name.endswith("0.9.11.pak"))
            kept_bytes = sum(len(mod_at((0, 9, 10))[n][1]) for n in ("Data\\INI\\FXList\\ZHO_Explosions.ini",
                             "Data\\INI\\ParticleSystem\\ZHO_Explosions.ini", "Data\\Audio\\Sounds\\zho_whoosh_a.wav",
                             "BundledMaps\\maps.sources"))
            assert sent < full_size - kept_bytes + 4096, (
                f"0.9.11 fetched {sent} of {full_size} bytes: the {kept_bytes} bytes of unchanged files came from the server")
            new = Pak(exe)
            expect = [n for n in EA_FILES] + [n for n in mod_at((0, 9, 11))]
            check_manifest(new, "0.9.11", expect)
            print(f"ok  0.9.11: baseline kept {kept} files, fetched {fetched}; {sent} of {full_size} bytes from the server")
            print(f"ok  0.9.11: exe manifest lists all {len(expect)} files ({len(new.get(MANIFEST))} bytes), every hash matches")
        finally:
            server.close()

        # ---- step 3: an exe an older launcher rewrote (its manifest holds only the update's files, as after
        # 0.9.9 -> 0.9.10) gets its full manifest back on the next update
        legacy = os.path.join(work, "legacy")
        os.makedirs(legacy, exist_ok=True)
        lexe = os.path.join(legacy, "generals.exe")
        mod10 = mod_at((0, 9, 10))
        lines = [f"{hashlib.sha256(d).hexdigest()}\t{len(d)}\t{n}\n" for n, (f, d) in mod10.items()]
        lines.append(f"{hashlib.sha256(LAUNCHER_0_9_10).hexdigest()}\t{len(LAUNCHER_0_9_10)}\tzho-launcher.exe\n")
        # the mod files first, so the EA files sit behind a file that grows in 0.9.11: their offsets in the new
        # exe differ from the old one (a hash taken from the wrong offset would show)
        items = [(f, d, n) for n, (f, d) in mod10.items()] + [(f, d, n) for n, (f, d) in EA_FILES.items()]
        write_legacy_exe(lexe, LAUNCHER_0_9_10, items, "".join(lines), "0.9.10")
        assert len(Pak(lexe).manifest()) == len(mod10) + 1, "fixture: legacy manifest"
        saves = os.path.join(legacy, "saves")
        server = Server(assets)
        try:
            server.set_releases([("0.9.11", "zh-online-0.9.11.pak")])
            code, log = run_update(lexe, legacy, saves, server.url)
            assert code == 0, f"legacy update exited {code}\n{log}"
            assert "downloading it all" not in log, f"legacy exe fell back to a full download\n{log}"
            fixed = Pak(lexe)
            expect = [n for n in EA_FILES] + [n for n in mod_at((0, 9, 11))]
            check_manifest(fixed, "0.9.11", expect)
            assert "were not in the manifest, hashed them" in log, f"the missing manifest lines were not hashed\n{log}"
            print(f"ok  legacy exe (shrunk manifest): repaired to all {len(expect)} files on the 0.9.11 update")
        finally:
            server.close()
        print(f"PASS self-update manifest test ({work})")
        return 0
    finally:
        if tmp and not a.keep:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
