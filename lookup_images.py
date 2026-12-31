#!/usr/bin/env python3
"""Look up the picture of every card linked in the descriptions, and save them in card-images.json.

Every link in precons/descriptions/, constructed/descriptions/ and explanations.md that looks like
https://scryfall.com/card/<set>/<number>/<slug> is matched, with the set and the collector number in
lower case, to the English printing in scryfall.printings in the cards database (~/cards). A printing
with an image_uri has that one picture, its front. One without takes its pictures from
data->'card_faces': face 0 is the front and face 1 the back. Only the "normal" size is used.

card-images.json is rebuilt completely from the descriptions every run. Its keys are "set/number" in
lower case, sorted; each value is {"front": "<address>", "back": "<address or null>"}. build.py reads
that file and never talks to the database. Run this before building, whenever a description gains
or loses a card link:

    python3 lookup_images.py

If one set and number matches printings with different pictures, it stops and says so without writing.

The database login is cards_ro, the read-only one. No password is stored here or anywhere in this
repository: the script runs psql inside the cards database's own container (cards-db), where that
login is accepted on the container's local socket, the same way ~/cards/docs/step-1-mcp-server.md
section 9 does it by hand. The cards app must be running (docker compose up -d in ~/cards).

Usage: python3 lookup_images.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DESCRIPTIONS = ("precons/descriptions", "constructed/descriptions")
EXPLANATIONS = ROOT / "explanations.md"  # the Custom Decks page's explanations, which can link to cards too
OUT = ROOT / "card-images.json"
CONTAINER = "cards-db"
PSQL = ["docker", "exec", "-i", CONTAINER, "psql", "-X", "-q", "-U", "cards_ro", "-d", "cards", "-At"]

# build.py reads the same links the same way (its CARD_LINK); the key is "set/number" in lower case.
CARD_LINK = re.compile(r"https://scryfall\.com/card/([^/\s()?#]+)/([^/\s()?#]+)/[^\s()?#]*")
SAFE = re.compile(r"[a-z0-9-]+")  # all a set or a collector number may hold (plst has M11-103)


def find_links():
    """Every card link in the description files and explanations.md, as 'set/number', one entry for each time it appears."""
    paths = [path for folder in DESCRIPTIONS for path in sorted((ROOT / folder).glob("*.md"))]
    if EXPLANATIONS.exists():
        paths.append(EXPLANATIONS)
    keys = []
    for path in paths:
        for m in CARD_LINK.finditer(path.read_text(encoding="utf-8-sig")):
            keys.append(f"{m.group(1)}/{m.group(2)}".lower())
    return keys


def pictures(row):
    """(front, back) for one printing row, or None if it has no picture on file."""
    image_uri, faces = row["image_uri"], row["faces"] or []
    if image_uri:
        return image_uri, None
    normal = [(f.get("image_uris") or {}).get("normal") for f in faces[:2]]
    if not normal or not normal[0]:
        return None
    return normal[0], (normal[1] if len(normal) > 1 and normal[1] else None)


def query(unique):
    """The English printings for each (set, number): rows of image_uri and card_faces."""
    pairs = [k.split("/", 1) for k in unique]
    for s, n in pairs:
        if not (SAFE.fullmatch(s) and SAFE.fullmatch(n)):
            sys.exit(f"Nothing written. A card link has a set or number I won't put in a query: {s}/{n}")
    values = ", ".join(f"('{s}', '{n}')" for s, n in pairs)
    sql = f"""
select coalesce(json_agg(json_build_object(
  'key', lower(p.set_code) || '/' || lower(p.collector_number),
  'image_uri', nullif(p.image_uri, ''),
  'faces', p.data->'card_faces')), '[]'::json)
from scryfall.printings p
join (values {values}) as w(s, n) on lower(p.set_code) = w.s and lower(p.collector_number) = w.n
where p.lang = 'en';
"""
    try:
        done = subprocess.run(PSQL, input=sql, capture_output=True, text=True, encoding="utf-8", timeout=120)
    except (OSError, subprocess.TimeoutExpired) as err:
        sys.exit(f"Nothing written. Could not run psql in the {CONTAINER} container: {err}")
    if done.returncode:
        sys.exit(f"Nothing written. The cards database said:\n{done.stderr.strip()}")
    return json.loads(done.stdout)


def main():
    links = find_links()
    unique = sorted(set(links))
    found = {}
    for row in query(unique):
        pics = pictures(row)
        if pics:
            found.setdefault(row["key"], set()).add(pics)
    clashes = {k: v for k, v in found.items() if len(v) > 1}
    if clashes:
        sys.exit("Nothing written. One set and number matches printings with different pictures:\n"
                 + "\n".join(f"  {k}: " + " | ".join(f"{f} / {b}" for f, b in sorted(v, key=str))
                             for k, v in sorted(clashes.items())))
    images = {k: {"front": next(iter(v))[0], "back": next(iter(v))[1]} for k, v in found.items()}
    missing = [k for k in unique if k not in images]
    OUT.write_text(json.dumps(images, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"links found:           {len(links)}")
    print(f"unique cards:          {len(unique)}")
    print(f"cards with a picture:  {len(images)}")
    print(f"cards missing:         {len(missing)}" + (": " + ", ".join(missing) if missing else ""))
    backs = sorted(k for k, v in images.items() if v["back"])
    print(f"cards with a back:     {len(backs)}" + (": " + ", ".join(backs) if backs else ""))
    print(f"written: {OUT.name}")


if __name__ == "__main__":
    main()
