"""Real-units names and cameos: from the unit table of build.ps1 to the data the realism pak carries.

    python realunits.py <units.json> <INIZH.big> <out dir>

<units.json>: build.ps1's table, one entry per unit: {"key": "abrams", "models": ["avpaladin", ...],
"realName": "M1A2 Abrams", "templates": [...] (optional, added to the derived ones), "labels": {...} (optional,
extra label -> text), "images": [...] (optional, images to replace although other buttons use them too, e.g. a
general's science button that shows this unit), "keepImages": true (optional: rename only, EA's pictures stay),
"cameo": {"name": "Abrams", ...camera..., "models": {"avaurorasw": "F16SW"} (optional), "views": {"avaurorasw":
{...camera...}} (optional: the camera keys of that model's own cameo, which shows another EA picture)},
"templateNames": true (optional: every template of the unit shows the real name itself, also where its DisplayName
label is shared with units that keep theirs; list that label as null in labels)}.

Reads EA's INI (Object, CommandButton, Science) from INIZH.big, never copies it. A unit's object templates are those
that draw with one of its models (first Model of the object, ObjectReskin included; not KindOf IGNORED_IN_GUI objects
such as the Avenger's separate laser turret, whose name and images never show) plus any listed. From them:

* names: every label that names such a unit: the object's DisplayName, the TextLabel of a command button that builds
  it (UNIT_BUILD, DOZER_CONSTRUCT) and the DisplayName of the science a PURCHASE_SCIENCE button for it buys. Not the
  descriptions (DescriptLabel): the unit works the same, so its text stays.
* images: the object's SelectPortrait and ButtonImage and the ButtonImage of every command button for it.

A label or image that some other object or button also uses would rename that one too: that is an error, the entry
must then list the template or drop the label (labels: {"X": null}).

Writes into <out dir>:
  Data\\ZHO\\RealUnitNames.txt                        LABEL = real name (engine GameText.cpp, Real-units only)
  Data\\ZHO\\RealUnitTemplateNames.txt                Template = real name, for units with templateNames (engine
                                                     ThingFactory.cpp: set after the INI is loaded, client-side)
  Data\\INI\\MappedImages\\HandCreated\\RM_Cameos.ini   the images again, now on RM_Cameo_<name>.tga (loaded after
                                                     EA's TextureSize_512 files, so they replace them)
  cameo-jobs.json                                    what cameo.py renders: one texture per (unit, model), with EA's
                                                     pictures it replaces (texture and coordinates, from EA's MappedImage
                                                     INI) for cameo.py's match mode
  realunits-report.txt                               which templates, labels and images, for the build log

Cameo texture layout (cameo.py draws it): 512 x 256 pixels, declared as 256 x 128 in the INI so the coordinates are
the originals' (selection portrait 120 x 96 at 0,0, build button 60 x 48 at 128,0): the engine takes the UVs from
TextureWidth/Height, the picture has twice the pixels (like the HD texture pack), and getImageWidth() stays 60 / 120.
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bigtool  # noqa: E402

PORTRAIT = (0, 0, 120, 96)
BUTTON = (128, 0, 188, 48)
TEX_W, TEX_H = 256, 128          # declared size (the file is 2x)


def read_big_texts(path, prefixes):
    out = {}
    with open(path, "rb") as f:
        for name, off, size in bigtool.read_index(path):
            low = name.lower()
            if any(low.startswith(p) for p in prefixes):
                f.seek(off)
                out[name] = f.read(size).decode("latin-1")
    return out


def strip(line):
    return re.split(r";|//", line, 1)[0].strip()


def parse_objects(texts):
    """{template: {display, portrait, button, model, reskinOf}} from Data\\INI\\Object\\*.ini"""
    objs = {}
    for name, txt in texts.items():
        cur = None
        for raw in txt.splitlines():
            s = strip(raw)
            if not s:
                continue
            m = re.match(r"^(Object|ObjectReskin)\s+(\S+)(?:\s+(\S+))?", s)
            if m and not raw[:1].isspace():
                cur = objs.setdefault(m.group(2), {"file": name})
                if m.group(1) == "ObjectReskin" and m.group(3):
                    cur["reskinOf"] = m.group(3)
                continue
            if cur is None:
                continue
            for key, field in (("DisplayName", "display"), ("SelectPortrait", "portrait"), ("ButtonImage", "button"), ("Model", "model")):
                mm = re.match(key + r"\s*=\s*(\S+)", s, re.I)
                if mm and field not in cur:
                    cur[field] = mm.group(1)
            if re.match(r"KindOf\s*=.*\bIGNORED_IN_GUI\b", s, re.I):
                cur["hidden"] = True    # never shown in the GUI (the Avenger's separate laser turret object)
    # reskins take what they don't set from the object they reskin
    for t, o in objs.items():
        base, seen = o.get("reskinOf"), set()
        while base and base in objs and base not in seen:
            seen.add(base)
            for f in ("display", "portrait", "button", "model"):
                o.setdefault(f, objs[base].get(f))
            base = objs[base].get("reskinOf")
    return objs


def parse_mapped(texts):
    """{image (lower case): {"texture": file, "coords": [l, t, r, b], "size": [w, h]}} from EA's MappedImage INI"""
    out = {}
    for txt in texts.values():
        cur = None
        for raw in txt.splitlines():
            s = strip(raw)
            m = re.match(r"^MappedImage\s+(\S+)", s, re.I)
            if m:
                cur = out[m.group(1).lower()] = {}
                continue
            if cur is None:
                continue
            m = re.match(r"Texture\s*=\s*(\S+)", s, re.I)
            if m:
                cur["texture"] = m.group(1)
            m = re.match(r"Texture(Width|Height)\s*=\s*(\d+)", s, re.I)
            if m:
                cur.setdefault("size", [512, 512])[0 if m.group(1).lower() == "width" else 1] = int(m.group(2))
            m = re.match(r"Coords\s*=\s*Left:\s*(\d+)\s*Top:\s*(\d+)\s*Right:\s*(\d+)\s*Bottom:\s*(\d+)", s, re.I)
            if m:
                cur["coords"] = [int(v) for v in m.groups()]
    return {k: v for k, v in out.items() if "texture" in v and "coords" in v}


def parse_blocks(txt, kind):
    """{name: {field: value}} for top-level '<kind> <name> ... End' blocks (CommandButton, Science)"""
    out, cur = {}, None
    for raw in txt.splitlines():
        s = strip(raw)
        if not s:
            continue
        m = re.match(r"^" + kind + r"\s+(\S+)", s)
        if m:
            cur = out.setdefault(m.group(1), {})
            continue
        if cur is None:
            continue
        if s == "End":
            cur = None
            continue
        mm = re.match(r"(\w+)\s*=\s*(.*)$", s)
        if mm and mm.group(1) not in cur:
            cur[mm.group(1)] = mm.group(2).strip()
    return out


def camera_for(cam, model):
    """The camera keys of one model's cameo: the unit's, with views[model] (that model's own EA picture) on top."""
    out = {k: v for k, v in cam.items() if k not in ("name", "models", "views")}
    for m, keys in (cam.get("views") or {}).items():
        if m.lower() == model:
            out.update({k[:1].lower() + k[1:]: v for k, v in keys.items()})
    return out


def main(units_json, ini_big, out_dir):
    units = json.load(open(units_json, encoding="utf-8-sig"))
    if isinstance(units, dict):
        units = [units]
    texts = read_big_texts(ini_big, ["data\\ini\\object\\", "data\\ini\\commandbutton.ini", "data\\ini\\science.ini",
                                     "data\\ini\\mappedimages\\"])
    mapped = parse_mapped({k: v for k, v in texts.items() if k.lower().startswith("data\\ini\\mappedimages\\")})
    objs = parse_objects({k: v for k, v in texts.items() if k.lower().startswith("data\\ini\\object\\")})
    buttons = parse_blocks(next(v for k, v in texts.items() if k.lower() == "data\\ini\\commandbutton.ini"), "CommandButton")
    sciences = parse_blocks(next(v for k, v in texts.items() if k.lower() == "data\\ini\\science.ini"), "Science")

    # who uses which label and image (to find shared ones)
    label_users, image_users = {}, {}
    for t, o in objs.items():
        if o.get("display"):
            label_users.setdefault(o["display"].lower(), set()).add("object " + t)
        for f in ("portrait", "button"):
            if o.get(f):
                image_users.setdefault(o[f].lower(), set()).add("object " + t)
    for b, d in buttons.items():
        if d.get("TextLabel"):
            label_users.setdefault(d["TextLabel"].lower(), set()).add("button " + b)
        if d.get("ButtonImage"):
            image_users.setdefault(d["ButtonImage"].lower(), set()).add("button " + b)
    for sname, d in sciences.items():
        if d.get("DisplayName"):
            label_users.setdefault(d["DisplayName"].lower(), set()).add("science " + sname)

    names, images, jobs, report, errors = {}, {}, [], [], []
    tnames = {}     # template -> real name (templateNames)
    for u in units:
        key, real = u["key"], u.get("realName")     # none: the names stay EA's (infantry), only the cameos change
        models = [m.lower() for m in u["models"]]
        cam = dict(u.get("cameo") or {})
        temps = sorted(t for t, o in objs.items() if (o.get("model") or "").lower() in models and (o.get("display") or o.get("button"))
                       and not o.get("hidden"))
        temps += [t for t in (u.get("templates") or []) if t not in temps]
        missing = [t for t in temps if t not in objs]
        if missing:
            errors.append(f"{key}: unknown templates {missing}")
            continue
        mine_obj = {"object " + t for t in temps}
        my_buttons = sorted(b for b, d in buttons.items() if d.get("Object") in temps)
        mine = mine_obj | {"button " + b for b in my_buttons}
        labels, imgs = {}, {}   # label -> why ; image -> (kind, model)
        for t in temps:
            o = objs[t]
            model = (o.get("model") or models[0]).lower()
            if model not in models:
                model = models[0]
            if o.get("display"):
                labels[o["display"]] = f"DisplayName of {t}"
            if o.get("portrait"):
                imgs.setdefault(o["portrait"], ("portrait", model))
            if o.get("button"):
                imgs.setdefault(o["button"], ("button", model))
        for b in my_buttons:
            d = buttons[b]
            o = objs[d["Object"]]
            model = (o.get("model") or models[0]).lower()
            model = model if model in models else models[0]
            cmd = d.get("Command", "")
            if cmd in ("UNIT_BUILD", "DOZER_CONSTRUCT") and d.get("TextLabel"):
                labels[d["TextLabel"]] = f"TextLabel of {b}"
            if cmd == "PURCHASE_SCIENCE" and d.get("Science"):
                for sname in d["Science"].split():
                    sd = sciences.get(sname, {})
                    if sd.get("DisplayName"):
                        labels[sd["DisplayName"]] = f"DisplayName of {sname} ({b})"
                        mine = mine | {"science " + sname}
            if d.get("ButtonImage"):
                imgs.setdefault(d["ButtonImage"], ("button", model))
        if not real:
            labels = {}
        if u.get("keepImages"):   # renamed only: its pictures are shared with another unit and stay EA's
            imgs = {}
        for lab, text in (u.get("labels") or {}).items():
            if text is None:
                labels.pop(lab, None)
            else:
                labels[lab] = "listed"
        # shared with something that is not this unit?
        for lab in labels:
            other = label_users.get(lab.lower(), set()) - mine
            if other and lab not in (u.get("labels") or {}):
                errors.append(f"{key}: label {lab} is also used by {sorted(other)} (list it in labels to rename anyway, or null to keep)")
        for img in imgs:
            other = image_users.get(img.lower(), set()) - mine
            if other and img.lower() not in {i.lower() for i in (u.get("images") or [])}:
                errors.append(f"{key}: image {img} is also used by {sorted(other)} (list it in images if those show this unit too)")
        for lab, why in labels.items():
            text = (u.get("labels") or {}).get(lab) or real
            if lab in names and names[lab] != text:
                errors.append(f"{key}: label {lab} gets two names ({names[lab]!r}, {text!r})")
            names[lab] = text
        # one cameo texture per model that shows up in an image
        base = cam.get("name") or key.capitalize()
        per_model = cam.get("models") or {}
        tex_of = {}
        for m in sorted({m for _, m in imgs.values()}, key=models.index):
            suffix = m[len(models[0]):].upper() if m.startswith(models[0]) else m.upper()
            tex = "RM_Cameo_" + (per_model.get(m) or (base + suffix))
            tex_of[m] = tex
            # EA's pictures this texture replaces (the first portrait and button of that model): cameo.py takes their
            # composition and background (read from the player's own install at build time, never committed)
            orig = {}
            for img, (kind, mm) in imgs.items():
                if mm == m and kind not in orig and img.lower() in mapped:
                    orig[kind] = dict(mapped[img.lower()], image=img)
            jobs.append({"unit": key, "model": m, "texture": tex, "orig": orig,
                         "camera": camera_for(cam, m)})
        for img, (kind, m) in imgs.items():
            images[img] = (tex_of[m], kind)
        if u.get("templateNames") and real:
            for t in temps:
                tnames[t] = real
        report.append(f"[{key}] {real or '(names kept)'}")
        report.append("  templates: " + ", ".join(temps))
        report.append("  labels:    " + ", ".join(f"{lab} ({why})" for lab, why in labels.items()))
        if u.get("templateNames"):
            report.append("  template names: " + ", ".join(temps))
        report.append("  images:    " + ", ".join(f"{i} ({k}, {tex_of[m]})" for i, (k, m) in imgs.items()))
    if errors:
        for e in errors:
            print("realunits: " + e, file=sys.stderr)
        sys.exit(1)

    os.makedirs(os.path.join(out_dir, "Data", "ZHO"), exist_ok=True)
    with open(os.path.join(out_dir, "Data", "ZHO", "RealUnitNames.txt"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write("# Real-units names (tools/realism/realunits.py): LABEL = text. Read by the engine only with Real-units on.\n")
        f.write("# The hotkey of a label stays the original's (GameText.cpp).\n")
        for lab in sorted(names):
            f.write(f"{lab} = {names[lab]}\n")
    if tnames:
        with open(os.path.join(out_dir, "Data", "ZHO", "RealUnitTemplateNames.txt"), "w", encoding="utf-8", newline="\r\n") as f:
            f.write("# Real-units template names (tools/realism/realunits.py): Template = text. Read by the engine only with\n")
            f.write("# Real-units on (ThingFactory.cpp), for units whose DisplayName label other units share.\n")
            for t in sorted(tnames):
                f.write(f"{t} = {tnames[t]}\n")
    ini_dir = os.path.join(out_dir, "Data", "INI", "MappedImages", "HandCreated")
    os.makedirs(ini_dir, exist_ok=True)
    with open(os.path.join(ini_dir, "RM_Cameos.ini"), "w", encoding="latin-1", newline="\r\n") as f:
        f.write("; Real-units cameos (tools/realism/realunits.py): EA's images again, on the rendered RM_Cameo_* textures.\n")
        f.write("; Only in the realism pak, so only with Real-units on. Mapped images are client-side (not in the INI CRC).\n\n")
        for img in sorted(images):
            tex, kind = images[img]
            l, t, r, b = PORTRAIT if kind == "portrait" else BUTTON
            f.write(f"MappedImage {img}\n  Texture = {tex}.tga\n  TextureWidth = {TEX_W}\n  TextureHeight = {TEX_H}\n"
                    f"  Coords = Left:{l} Top:{t} Right:{r} Bottom:{b}\n  Status = NONE\nEnd\n\n")
    with open(os.path.join(out_dir, "cameo-jobs.json"), "w", encoding="utf-8") as f:
        json.dump(jobs, f, indent=1)
    with open(os.path.join(out_dir, "realunits-report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(report) + "\n")
    print("\n".join(report))
    print(f"realunits: {len(names)} names, {len(tnames)} template names, {len(images)} images, {len(jobs)} cameo textures")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
