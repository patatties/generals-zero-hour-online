#!/usr/bin/env python3
"""UI audit: find buttons and labels that show MISSING text or an empty image.

Reads the game's own .big archives (read only, nothing is copied) and the engine source of this repo:
  - every text label a .wnd layout or the engine fetches, checked against the string table (generals.csf)
  - every image a .wnd layout asks for, checked against the MappedImage INI definitions

Usage: python ui-audit.py <game folder> [<more folders with .big files> ...] [--src <repo>/engine]
Example: python mod/test/ui-audit.py "C:\\Program Files (x86)\\Steam\\steamapps\\common\\Command & Conquer Generals - Zero Hour" --src engine
Prints a report; exit code 0 always (it is a report, not a gate).
"""
import os, re, struct, sys

def read_big(path):
    """Yield (name, bytes) for each file of a BIG archive."""
    with open(path, 'rb') as f:
        data = f.read()
    if data[:4] not in (b'BIGF', b'BIG4'):
        return
    count = struct.unpack('>I', data[8:12])[0]
    pos = 16
    for _ in range(count):
        off, size = struct.unpack('>II', data[pos:pos + 8])
        end = data.index(b'\0', pos + 8)
        name = data[pos + 8:end].decode('latin-1')
        pos = end + 1
        yield name.replace('/', '\\'), data[off:off + size]

def csf_labels(blob):
    labels = set()
    if blob[:4] != b' FSC':
        return labels
    num_labels = struct.unpack('<I', blob[8:12])[0]
    pos = 24
    for _ in range(num_labels):
        if blob[pos:pos + 4] != b' LBL':
            break
        nstr, ln = struct.unpack('<II', blob[pos + 4:pos + 12])
        labels.add(blob[pos + 12:pos + 12 + ln].decode('latin-1').upper())
        pos += 12 + ln
        for _ in range(nstr):
            kind = blob[pos:pos + 4]
            sl = struct.unpack('<I', blob[pos + 4:pos + 8])[0]
            pos += 8 + sl * 2
            if kind == b'WRTS':
                el = struct.unpack('<I', blob[pos:pos + 4])[0]
                pos += 4 + el
    return labels

LABEL_RE = re.compile(r'^[A-Za-z0-9]+:[A-Za-z0-9_\-]+$')

def main():
    args = sys.argv[1:]
    src = None
    if '--src' in args:
        i = args.index('--src'); src = args[i + 1]; del args[i:i + 2]
    files = {}
    labels, images = set(), set()
    for folder in args:
        for root, _, names in os.walk(folder):
            for n in sorted(names):
                if n.lower().endswith('.big'):
                    for name, blob in read_big(os.path.join(root, n)):
                        key = name.lower()
                        # Strings and images of every archive count (Zero Hour reads both games' data);
                        # for the layouts the first archive wins, so pass the Zero Hour folder first.
                        if key.endswith('.csf') and 'english' in key:
                            labels |= csf_labels(blob)
                        if key.startswith('data\\ini\\mappedimages') and key.endswith('.ini'):
                            for m in re.finditer(r'^\s*MappedImage\s+(\S+)', blob.decode('latin-1'), re.M):
                                images.add(m.group(1).upper())
                        files.setdefault(key, (name, blob, n))
    print('string labels: %d, mapped images: %d, archives files: %d' % (len(labels), len(images), len(files)))

    missing_text, missing_img = {}, {}
    for key, (name, blob, big) in sorted(files.items()):
        if not key.endswith('.wnd'):
            continue
        text = blob.decode('latin-1')
        for m in re.finditer(r'(?:TEXT|TOOLTIPTEXT)\s*=\s*"([^"]*)"', text):
            lab = m.group(1)
            if LABEL_RE.match(lab) and lab.upper() not in labels:
                missing_text.setdefault(lab, set()).add(name)
        for m in re.finditer(r'IMAGE:\s*([^,\s]+)', text):
            img = m.group(1)
            if img != 'NoImage' and img.upper() not in images:
                missing_img.setdefault(img, set()).add(name)
    print('\n== .wnd text labels missing from the string table ==')
    for lab, where in sorted(missing_text.items()):
        print('  %-40s %s' % (lab, ', '.join(sorted(where))))
    print('\n== .wnd images missing from MappedImages ==')
    for img, where in sorted(missing_img.items()):
        print('  %-40s %s' % (img, ', '.join(sorted(where))))

    if src:
        fetch_re = re.compile(r'(fetch(?:OrSubstitute)?|FETCH_OR_SUBSTITUTE(?:_FORMAT)?)\s*\(\s*"([A-Za-z0-9]+:[A-Za-z0-9_\-]+)"')
        img_re = re.compile(r'findImageByName\s*\(\s*(?:AsciiString\s*\(\s*)?"([^"]+)"')
        eng_text, eng_img = {}, {}
        for root, _, names in os.walk(src):
            if 'Tools' in root.split(os.sep) or 'Generals' + os.sep + 'Code' in root and 'GeneralsMD' not in root:
                continue
            for n in names:
                if not n.endswith(('.cpp', '.h')):
                    continue
                p = os.path.join(root, n)
                # Lines that are commented out are not used.
                t = '\n'.join(l for l in open(p, encoding='latin-1').read().splitlines() if not l.lstrip().startswith('//'))
                for m in fetch_re.finditer(t):
                    if m.group(2).upper() not in labels:
                        eng_text.setdefault((m.group(2), m.group(1)), set()).add(os.path.relpath(p, src))
                for m in img_re.finditer(t):
                    if m.group(1).upper() not in images:
                        eng_img.setdefault(m.group(1), set()).add(os.path.relpath(p, src))
        print('\n== engine text labels missing from the string table (fetch = shows MISSING; OrSubstitute = has fallback) ==')
        for (lab, how), where in sorted(eng_text.items()):
            print('  %-40s %-22s %s' % (lab, how, ', '.join(sorted(where))))
        print('\n== engine images missing from MappedImages ==')
        for img, where in sorted(eng_img.items()):
            print('  %-40s %s' % (img, ', '.join(sorted(where))))

if __name__ == '__main__':
    main()
