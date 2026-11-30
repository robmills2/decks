#!/usr/bin/env python3
"""Build a page of decks from a TSV of decks and their description files.

Three pages are built with this script, and they share its look:

    python3 build.py precons/decks.tsv precons/index.html          the precon page
    python3 build.py constructed/decks.tsv constructed/index.html  the constructed decks
    python3 build.py --home index.html                             the top page, linking both

A TSV with a set_code column makes the precon page; one with a bracket
column makes the constructed decks page. The rest of this note is about
the precon page; the constructed decks page is described above
DECK_SECTIONS below, and the top page above HOME_CSS.

Real: deck names, commanders, colors, each commander's card image (linked
from Scryfall, filled in by images.py), the Archidekt links in REAL_LINKS
below, and the description of every deck that has a file in descriptions/.
Placeholder: every other description, and every other Archidekt link.

Every link in a description to a Scryfall card page carries that card's picture
addresses, read from card-images.json (written by lookup_images.py, which runs
before this); see CARD_LINK below.

A deck's description file is precons/descriptions/<name>.md, where <name>
is the deck's name in lower case with hyphens between the words, such as
precons/descriptions/federation-fleet.md. It has a Themes line, then the page's
three headings, each with its text under it:

    Themes: First theme, Second theme, Third theme

    ## What it wants to do

    A paragraph. A blank line starts a new one.

    ## The commander

    - Bullets go one per line, starting with a dash.

    ## Standout mechanic

    Links are written [the words to show](https://the.address).
    **Two asterisks** make bold, and *one asterisk* makes italics.

A precon that lets you choose among several commanders, or that has two
partner commanders, may also have "## Choosing a commander", which shows
after "The commander" (see CHOOSING below). Other precons leave it out.

Nothing else in Markdown is understood; it shows on the page as typed.
The build stops without writing anything, and names the file, if a file
matches no deck, has a heading it doesn't know, leaves a part out, has
a link it can't read, or has an asterisk that doesn't open and close
bold or italics.

Usage: python3 build.py <decks TSV> <page to write>
       python3 build.py --home <page to write>
"""
import csv
import html
import json
import re
import sys
import unicodedata
from itertools import groupby
from pathlib import Path
from urllib.parse import quote

REAL_LINKS = {
    "Chaos Incarnate": "https://archidekt.com/decks/3437089/chaos_incarnate_starter_commander_decks",
    "Draconic Destruction": "https://archidekt.com/decks/3437086/draconic_destruction_starter_commander_decks",
    "First Flight": "https://archidekt.com/decks/3437083/first_flight_starter_commander_decks",
    "Grave Danger": "https://archidekt.com/decks/3437080/grave_danger_starter_commander_decks",
    "Token Triumph": "https://archidekt.com/decks/3437073/token_triumph_starter_commander_decks",
    "Ahoy Mateys": "https://archidekt.com/decks/5775210/ahoy_mateys_the_lost_caverns_of_ixalan_commander",
    "Blood Rites": "https://archidekt.com/decks/5775225/blood_rites_the_lost_caverns_of_ixalan_commander",
    "Explorers of the Deep": "https://archidekt.com/decks/5775230/explorers_of_the_deep_the_lost_caverns_of_ixalan_commander",
    "Veloci-Ramp-Tor": "https://archidekt.com/decks/5775250/velociramptor_the_lost_caverns_of_ixalan_commander",
    "Blame Game": "https://archidekt.com/decks/6527429/blame_game_murders_at_karlov_manor_commander",
    "Deadly Disguise": "https://archidekt.com/decks/6527467/deadly_disguise_murders_at_karlov_manor_commander",
    "Deep Clue Sea": "https://archidekt.com/decks/6527442/deep_clue_sea_murders_at_karlov_manor_commander",
    "Revenant Recon": "https://archidekt.com/decks/6527454/revenant_recon_murders_at_karlov_manor_commander",
    "Odds and Ends": "https://archidekt.com/decks/26879126/odds_and_ends_secret_lair_commander",
    "Hail, Caesar": "https://archidekt.com/decks/6821707/hail_caesar_fallout",
    "Mutant Menace": "https://archidekt.com/decks/6834477/mutant_menace_fallout",
    "Science!": "https://archidekt.com/decks/6846971/science_fallout",
    "Scrappy Survivors": "https://archidekt.com/decks/6810925/scrappy_survivors_fallout",
    "Most Wanted": "https://archidekt.com/decks/7261488/most_wanted_outlaws_of_thunder_junction_commander",
    "Animated Army": "https://archidekt.com/decks/8497473/animated_army_bloomburrow_commander",
    "Family Matters": "https://archidekt.com/decks/8460543/family_matters_bloomburrow_commander",
    "Peace Offering": "https://archidekt.com/decks/8460469/peace_offering_bloomburrow_commander",
    "Death Toll": "https://archidekt.com/decks/9189676/death_toll_duskmourn_house_of_horror_commander",
    "Endless Punishment": "https://archidekt.com/decks/9189744/endless_punishment_duskmourn_house_of_horror_commander",
    "Jump Scare!": "https://archidekt.com/decks/9150668/jump_scare_duskmourn_house_of_horror_commander",
    "Miracle Worker": "https://archidekt.com/decks/9166525/miracle_worker_duskmourn_house_of_horror_commander",
    "Calling All Angels": "https://archidekt.com/decks/26549829/calling_all_angels_foundations_commander",
    "Keen Engineering": "https://archidekt.com/decks/26549969/keen_engineering_foundations_commander",
    "Reign of Dragons": "https://archidekt.com/decks/26550173/reign_of_dragons_foundations_commander",
    "Tramplesaurus Rex": "https://archidekt.com/decks/26550215/tramplesaurus_rex_foundations_commander",
    "Wretched Ranks": "https://archidekt.com/decks/26550043/wretched_ranks_foundations_commander",
    "Eternal Might": "https://archidekt.com/decks/11054763/eternal_might_aetherdrift_commander",
    "Living Energy": "https://archidekt.com/decks/11035094/living_energy_aetherdrift_commander",
    "Abzan Armor": "https://archidekt.com/decks/12124776/abzan_armor_tarkir_dragonstorm_commander",
    "Mardu Surge": "https://archidekt.com/decks/12020252/mardu_surge_tarkir_dragonstorm_commander",
    "Sultai Arisen": "https://archidekt.com/decks/12028998/sultai_arisen_tarkir_dragonstorm_commander",
    "Temur Roar": "https://archidekt.com/decks/12124803/temur_roar_tarkir_dragonstorm_commander",
    "Turtle Power!": "https://archidekt.com/decks/20105223/turtle_power_teenage_mutant_ninja_turtles_commander_deck",
    "Federation Fleet": "https://archidekt.com/decks/27859380/federation_fleet_star_trek_commander",
    "Klingon Fury": "https://archidekt.com/decks/27883780/klingon_fury_star_trek_commander",
    "Landing Party": "https://archidekt.com/decks/28009052/landing_party_star_trek_commander",
    "We Are the Borg": "https://archidekt.com/decks/27814567/we_are_the_borg_star_trek_commander",
    "Multiverse Reforged": "https://archidekt.com/decks/26484365/multiverse_reforged_reality_fracture",
    "Avengers Assemble": "https://archidekt.com/decks/23342365/avengers_assemble_marvel_super_heroes",
    "Doom Prevails": "https://archidekt.com/decks/23394508/doom_prevails_marvel_super_heroes",
    "The Fantastic Four": "https://archidekt.com/decks/23366791/the_fantastic_four_marvel_super_heroes",
    "Wakanda Forever": "https://archidekt.com/decks/23426916/wakanda_forever_marvel_super_heroes",
    "Lorehold Spirit": "https://archidekt.com/decks/21319610/lorehold_spirit_secrets_of_strixhaven",
    "Prismari Artistry": "https://archidekt.com/decks/21319431/prismari_artistry_secrets_of_strixhaven",
    "Quandrix Unlimited": "https://archidekt.com/decks/21319716/quandrix_unlimited_secrets_of_strixhaven",
    "Silverquill Influence": "https://archidekt.com/decks/21319304/silverquill_influence_secrets_of_strixhaven",
    "Dance of the Elements": "https://archidekt.com/decks/18744843/dance_of_the_elements_lorwyn_eclipsed_commander_deck",
    "Counter Intelligence": "https://archidekt.com/decks/14420275/counter_intelligence_edge_of_eternities_commander_deck",
    "Creative Energy": "https://archidekt.com/decks/7858224/creative_energy_modern_horizons_3_commander",
    "Eldrazi Incursion": "https://archidekt.com/decks/7858209/eldrazi_incursion_modern_horizons_3_commander",
    "Graveyard Overdrive": "https://archidekt.com/decks/7869831/graveyard_overdrive_modern_horizons_3_commander",
    "Tricky Terrain": "https://archidekt.com/decks/7858153/tricky_terrain_modern_horizons_3_commander",
    "Elven Council": "https://archidekt.com/decks/4694003/elven_council_tales_of_middleearth_commander",
    "Food and Fellowship": "https://archidekt.com/decks/4693977/food_and_fellowship_tales_of_middleearth_commander",
    "Riders of Rohan": "https://archidekt.com/decks/4693939/riders_of_rohan_tales_of_middleearth_commander",
    "The Hosts of Mordor": "https://archidekt.com/decks/4693965/hosts_of_mordor_tales_of_middleearth_commander",
}
PLACEHOLDER_LINK = "https://archidekt.com/commander-precons"
SITE = "REM&#8217;s Commander Decks"  # the top page's title, the name in every footer, and the back link
SITE_URL = "https://robmills2.github.io/decks/"
# Each deck page's title (the <title> and the big heading) and the one-line description in its preview tags.
PRECONS_TITLE = "Preconstructed Decks"
PRECONS_DESCRIPTION = "Preconstructed Commander decks grouped by set"
CONSTRUCTED_TITLE = "Custom-built Decks"
CONSTRUCTED_DESCRIPTION = "Custom-built Commander decks grouped by bracket"
SECTIONS = ("What it wants to do", "The commander", "Standout mechanic")
# A precon whose box offers a choice of commanders, as The Fantastic Four does, or a pair of partners, as
# Turtle Power! does, may also have this section, shown after "The commander": a sentence on each choice.
# The other precons leave it out (Rob, 2026-11-28).
CHOOSING = "Choosing a commander"
LINK = re.compile(r"\[([^\[\]]+)\]\(([^()\s]+)\)")

# A link to a card's page on Scryfall: https://scryfall.com/card/<set>/<number>/<slug>. lookup_images.py reads
# the same links the same way, and card-images.json, which it writes, is keyed by "set/number" in lower case.
# A card with an entry gets its picture addresses on the link as data-front (and data-back, for a two-faced
# card), and the page's script shows them in the overlay on an ordinary click; the real href stays. A card with
# no entry stays a plain link, opening Scryfall in the same tab. Nothing here is fetched when the page loads.
CARD_LINK = re.compile(r"https://scryfall\.com/card/([^/\s()?#]+)/([^/\s()?#]+)/[^\s()?#]*")
CARD_IMAGES_FILE = Path(__file__).resolve().parent / "card-images.json"
card_images = None  # card-images.json's entries, or None if there is no such file
picture_stats = {"with": 0, "without": []}  # the card links built with and without a picture, this run

COLOR_WORD = {"W": "white", "U": "blue", "B": "black", "R": "red", "G": "green"}
GROUP_NAME = {
    "WU": "Azorius", "WB": "Orzhov", "UB": "Dimir", "UR": "Izzet", "BR": "Rakdos",
    "BG": "Golgari", "RG": "Gruul", "WG": "Selesnya", "WR": "Boros", "UG": "Simic",
    "WUB": "Esper", "UBR": "Grixis", "BRG": "Jund", "WRG": "Naya", "WUG": "Bant",
    "WBG": "Abzan", "WUR": "Jeskai", "UBG": "Sultai", "WBR": "Mardu", "URG": "Temur",
}

# The card overlay's two extra buttons: View on Scryfall above the picture and, on a two-faced card, Flip below
# it. The commander pictures' overlay has neither, and only the two deck pages have an overlay to style, so this
# is not in CSS.
CARD_CSS = """
.zoom-scry[hidden] { display: none; }
.zoom-flip, .zoom-scry {
  display: inline-flex; align-items: center; justify-content: center; min-height: 44px; padding: 0 1.5rem;
  border: 1px solid var(--line); border-radius: 8px; cursor: pointer; background: var(--surface); color: var(--ink);
  font: 700 1rem/1 var(--body); text-decoration: none;
}
.zoom-flip:focus-visible, .zoom-scry:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.zoom-flip { border-color: #fff; margin-bottom: .5rem; }  /* more room above Close, whose outline and Flip's focus outline would nearly touch */
.zoom-scry { border-color: #8c8c8c; }
"""

# The constructed decks page: constructed/decks.tsv makes constructed/index.html.
#
# constructed/decks.tsv has a row for each deck: its name, its bracket (1 to 5,
# 3.5, or empty if none is set yet), its Archidekt number, its commanders, its colors,
# and each commander's printing and card images (filled in by images.py).
# The page groups the decks by bracket, lowest first, with the decks that have
# no bracket last; Bracket 3.5, Spicy, is not one of Wizards' brackets but Rob's
# own group, for decks at the top of Bracket 3 that are close to Bracket 4 (see
# SPICY, below); within a bracket they go in alphabetical order. Each deck
# links to its list on Archidekt and to its combos on Commander Spellbook.
#
# A deck's explanation is constructed/descriptions/<name>.md, named as on the precon
# page. It has a Themes line and a Difficulty line, then the six headings in
# DECK_SECTIONS, each with its text under it, in the same Markdown as the
# precon page's descriptions:
#
#     Themes: First theme, Second theme, Third theme
#     Difficulty: Medium
#
#     ## What it wants to do
#     ...
#     ## What beats it
#     ...
#
# A deck with a sideboard in the Cards app (the sideboard column of
# constructed/decks.tsv) also has a "## Sideboard" section, last, saying which cards
# to swap in and why; a deck without one has no such section. The build
# checks both ways.
#
# A deck with no file shows placeholder text. The build stops without writing
# anything, and names the file, on the same mistakes as on the precon page.
# A link to the page that ends in a deck's name, such as #splinter-group,
# opens that deck. A name with no letters or numbers gets its link name from
# SLUG_NAMES, below.
DECK_SECTIONS = ("What it wants to do", "The commander", "Opening hand", "Key cards", "How it wins",
                 "What beats it")
DECK_FIELDS = ("Themes", "Difficulty")
SIDEBOARD = "Sideboard"
BRACKET_NAME = {"1": "Exhibition", "2": "Core", "3": "Upgraded", "3.5": "Spicy", "4": "Optimized", "5": "cEDH"}
# Bracket 3.5, Spicy, is written 3.5 in the bracket column. Its group comes
# between Bracket 3 and Bracket 4, headed SPICY_HEADING, with SPICY_NOTE in
# italics under the heading. Each deck's Bracket line reads "3.5 (Spicy)".
SPICY = "3.5"
SPICY_HEADING = "Bracket 3.5: Spicy; or, Traversing the (Final) Fantasy"
SPICY_NOTE = ("These decks are high Bracket 3, close to Bracket 4, and are equal enough in strength"
              " that they could be played against one another.")
NO_BRACKET = "No bracket set yet"
ARCHIDEKT = "https://archidekt.com/decks/"
SPELLBOOK = "https://commanderspellbook.com/find-my-combos/?deckUrl="

e = html.escape


def words(ident):
    w = [COLOR_WORD[c] for c in ident]
    return w[0] if len(w) == 1 else ", ".join(w[:-1]) + " and " + w[-1]


def colors_line(ident):
    """The Colors line of an open deck's panel, as the value's one or two lines.

    Two and three colors: the group name, then the colors under it. One color: the color. Four colors:
    the colors, with no group name. Five colors: WUBRG. No colors: Colorless. The colors go in the order
    White, Blue, Black, Red, Green, whatever order the deck's data has them in.
    """
    ident = "".join(c for c in "WUBRG" if c in ident)
    if not ident:
        return "Colorless"
    if len(ident) == 5:
        return "WUBRG"
    names = ", ".join(COLOR_WORD[c].capitalize() for c in ident)
    if len(ident) in (2, 3):
        return f"{GROUP_NAME[ident]}<br>{names}"
    return names


def commanders_html(cmdrs):
    """The commanders' names for a deck's row, each in bold."""
    return " + ".join(f"<strong>{e(c)}</strong>" for c in cmdrs)


# Deck names with no letters or numbers to make a link from, and the name used
# for the deck's link and description file in their place.
SLUG_NAMES = {"( ͡° ͜ʖ ͡°)": "lenny-face"}


def slug(s):
    if s in SLUG_NAMES:
        return SLUG_NAMES[s]
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


class DescriptionError(Exception):
    pass


def emphasis(s, where):
    """Turn **words** into bold and *words* into italics in already-escaped text."""
    s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(?=\S)(.+?)(?<=\S)\*", r"<em>\1</em>", s)
    if "*" in s:
        raise DescriptionError(
            f"{where}: an asterisk that doesn't start and end bold (**words**) or italics (*words*)")
    return s


def card_link_attrs(url):
    """The extra attributes for a link to a Scryfall card page: its pictures, or none if it has none."""
    m = CARD_LINK.match(url)
    if not m or card_images is None:
        return ""
    entry = card_images.get(f"{m.group(1)}/{m.group(2)}".lower())
    if not entry or not entry.get("front"):
        picture_stats["without"].append(url)
        return ""
    picture_stats["with"] += 1
    attrs = f' data-front="{e(entry["front"])}"'
    if entry.get("back"):
        attrs += f' data-back="{e(entry["back"])}"'
    return attrs


def load_card_images():
    global card_images
    if CARD_IMAGES_FILE.exists():
        card_images = json.loads(CARD_IMAGES_FILE.read_text(encoding="utf-8"))
    else:
        print(f"No picture file found ({CARD_IMAGES_FILE.name}): card links are built without pictures."
              " Run lookup_images.py to make it.")


def report_pictures():
    if card_images is None:
        return
    without = picture_stats["without"]
    print(f"Scryfall card links with a picture: {picture_stats['with']}, without: {len(without)}")
    if without:
        print("  first without one: " + ", ".join(without[:10]))


def inline(text, where):
    """Escape a line of text for the page, with its links, bold and italics."""
    links = []

    def set_aside(m):
        label, url = m.group(1).strip(), m.group(2)
        if not url.startswith("https://"):
            raise DescriptionError(f"{where}: a link must start with https://, and {url} doesn't")
        links.append((label, url))
        return f"\x00{len(links) - 1}\x00"

    rest = LINK.sub(set_aside, text)
    if "](" in rest or re.search(r"\]\s+\(", rest):
        raise DescriptionError(f"{where}: a link isn't written as [words](https://address)")

    def put_back(m):
        label, url = links[int(m.group(1))]
        return f'<a href="{e(url)}"{card_link_attrs(url)}>{emphasis(e(label), where)}</a>'

    return re.sub(r"\x00(\d+)\x00", put_back, emphasis(e(rest), where))


def blocks_html(lines, where):
    """Turn one section's lines into paragraphs and bulleted lists."""
    out, para, items = [], [], []
    after_blank = False

    def end_para():
        if para:
            out.append(f"<p>{inline(' '.join(para), where)}</p>")
            para.clear()

    def end_list():
        if items:
            lis = "".join(f"\n            <li>{inline(' '.join(item), where)}</li>" for item in items)
            out.append(f"<ul>{lis}\n          </ul>")
            items.clear()

    for line in lines:
        if not line:
            end_para()
            after_blank = True
            continue
        bullet = re.match(r"[-*]\s+(.*)", line)
        if bullet:
            end_para()
            items.append([bullet.group(1)])
        elif items and not after_blank:
            items[-1].append(line)  # a bullet that runs on to the next line
        else:
            end_list()
            para.append(line)
        after_blank = False
    end_para()
    end_list()
    return "\n          ".join(out)


def read_description(path, sections=SECTIONS, fields=("Themes",), optional=()):
    """Read one description file: the lines before its first heading, and each section as HTML.

    fields names the lines allowed before the first heading, Themes first; every one is needed.
    sections are the headings every file needs; optional ones may be left out.
    """
    allowed = tuple(sections) + tuple(optional)
    headings = {s.lower(): s for s in allowed}
    found, lines, current = {}, {}, None
    for n, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        where = f"{path}, line {n}"
        if line.startswith("#"):
            name = headings.get(line[3:].strip().lower()) if line.startswith("## ") else None
            if name is None:
                raise DescriptionError(
                    f'{where}: "{line}" is not one of the headings '
                    + ", ".join(f'"## {s}"' for s in allowed))
            if name in lines:
                raise DescriptionError(f'{where}: "## {name}" is in the file twice')
            current = name
            lines[name] = []
        elif current is not None:
            lines[current].append(line)
        elif line:
            m = re.fullmatch(r"([^:]+):\s*(.*)", line)
            field = m.group(1).strip() if m else None
            if field not in fields or field in found:
                quoted = [f'"{f}: ..."' for f in fields]
                allowed = ("one line, " + quoted[0] if len(quoted) == 1
                           else "the lines " + ", ".join(quoted[:-1]) + " and " + quoted[-1])
                raise DescriptionError(f"{where}: before the first heading, the file can only have {allowed}")
            found[field] = m.group(2).strip()
    themes = [t.strip() for t in found.get("Themes", "").split(",") if t.strip()]
    if not themes:
        raise DescriptionError(f'{path}: no themes. Start the file with a line like "Themes: First, Second, Third"')
    for field in fields[1:]:
        if not found.get(field):
            raise DescriptionError(f'{path}: no "{field}: ..." line before the first heading')
    missing = [s for s in allowed if (s in sections or s in lines) and not any(lines.get(s, []))]
    if missing:
        raise DescriptionError(f"{path}: nothing under " + ", ".join(f'"## {s}"' for s in missing))
    return {"themes": themes, "fields": found,
            "sections": {s: blocks_html(lines[s], f"{path}, {s}") for s in allowed if s in lines}}


def load_descriptions(folder, decks, sections=SECTIONS, fields=("Themes",),
                      tsv="decks.tsv", example="federation-fleet.md", optional=()):
    """Read every description file, by deck name, checking each matches a deck."""
    by_slug = {slug(d["name"]): d["name"] for d in decks}
    found = {}
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        if path.stem not in by_slug:
            raise DescriptionError(
                f"{path}: matches no deck in {tsv}. The file's name must be the deck's name"
                f" in lower case with hyphens between the words, such as {example}")
        found[by_slug[path.stem]] = read_description(path, sections, fields, optional)
    return found


def pips_html(ident):
    """The deck's colors as small mana symbols, with their names for screen readers."""
    label = words(ident)
    pips = "".join(f'<span class="pip pip-{c.lower()}">{c}</span>' for c in ident)
    return f'<span class="pips" role="img" aria-label="{label[0].upper() + label[1:]}">{pips}</span>'


def cards_html(d, cmdrs):
    """The commanders' card images, or nothing if the deck has none yet.

    Each picture is a button that opens the larger image (commander_display) in the page's overlay;
    the larger address is only written down here, in data-big, and is not loaded until the overlay opens.
    """
    grids = [u for u in d.get("commander_grid", "").split(" + ") if u]
    displays = [u for u in d.get("commander_display", "").split(" + ") if u]
    sizes = "(min-width: 40rem) 13rem, " + ("4rem" if len(grids) > 1 else "5.5rem")
    imgs = "".join(
        f'<button type="button" class="enlarge" aria-label="Enlarge {e(c)}" data-big="{e(big)}">'
        f'<img src="{e(g)}" srcset="{e(g)} 488w, {e(big)} 672w" sizes="{sizes}" '
        f'width="488" height="680" alt="{e(c)}" loading="lazy" decoding="async"></button>'
        for g, big, c in zip(grids, displays, cmdrs)
    )
    return f'<div class="cards{" two" if len(grids) > 1 else ""}">{imgs}</div>' if imgs else ""


CHEVRON = ('<svg class="chev" viewBox="0 0 20 20" aria-hidden="true"><path d="M5 7.5l5 5 5-5" fill="none"'
           ' stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def row_tags(desc, label=True):
    """A closed row's Themes line, and its Difficulty line where the description has one, as plain text.

    A deck with no real description shows nothing extra. The precon descriptions have themes only.
    label=False leaves off the word "Themes:" (both deck pages now; Rob, 2026-11-28).
    """
    if not desc:
        return ""
    themes = e(', '.join(desc['themes']))
    lines = [f"Themes: {themes}" if label else themes]
    if "Difficulty" in desc["fields"]:
        lines.append(f"Difficulty: {e(desc['fields']['Difficulty'])}")
    return '\n            <span class="tags">' + "".join(f"<span>{line}</span>" for line in lines) + "</span>"


def deck_html(d, desc=None):
    name, ident = d["name"], d["identity"]
    cmdrs = d["commanders"].split(" + ")
    pips = pips_html(ident)
    href = REAL_LINKS.get(name, PLACEHOLDER_LINK)
    cmdr_sentence = (
        f"What {e(cmdrs[0])} does, and how the rest of the deck feeds it."
        if len(cmdrs) == 1
        else f"What {e(' and '.join(cmdrs))} do together, and how the rest of the deck feeds them."
    )
    cards = cards_html(d, cmdrs)
    if desc:
        wants, about, mechanic = (desc["sections"][s] for s in SECTIONS)
        if CHOOSING in desc["sections"]:
            about += f'\n          <h4>{CHOOSING}</h4>\n          {desc["sections"][CHOOSING]}'
    else:
        wants = ('<p class="ph">Two or three sentences on how this deck wins and what a good turn looks like,'
                 ' written for someone who has never played it.</p>')
        about = f'<p class="ph">{cmdr_sentence}</p>'
        mechanic = ('<p class="ph">The one mechanic that sets this deck apart, what it does,'
                    ' and the card that shows it off best.</p>')
    return f"""
      <details class="deck" name="deck" id="{slug(name)}">
        <summary>
          <span class="head">
            <h3>{e(name)}</h3>
            <span class="meta">{pips}<span>{commanders_html(cmdrs)}</span></span>{row_tags(desc, label=False)}
          </span>
          {CHEVRON}
        </summary>
        <div class="panel"><div class="panel-body">
          {cards}
          <div class="text">
          <dl class="facts">
            <div><dt>Colors</dt><dd>{colors_line(ident)}</dd></div>
          </dl>
          <h4>{SECTIONS[0]}</h4>
          {wants}
          <h4>{SECTIONS[1]}</h4>
          {about}
          <h4>{SECTIONS[2]}</h4>
          {mechanic}
          <a class="arch" href="{href}">See the full list on Archidekt<span aria-hidden="true">&nbsp;&#8599;</span></a>
          </div>
        </div></div>
      </details>"""


CSS = """
:root {
  /* Layout: one narrow column of deck boxes under shelf labels, one label per set. */
  --bg: #ECEFEB;
  --surface: #FAFBF9;
  --ink: #16201B;
  --muted: #56645D;
  --line: #D2D9D4;
  --deck-edge: #BCC6C0;
  --deck-glow: 0 1px 6px rgba(22, 32, 27, 0.08);
  --accent: #1C6A51;
  --m-w: #E3D294;
  --m-u: #3D83CA;
  --m-b: #564E4A;
  --m-r: #D3513A;
  --m-g: #3A9257;
  --display: "Hanken Grotesk", "Avenir Next", "Segoe UI", system-ui, sans-serif;
  --body: "Atkinson Hyperlegible", "Segoe UI", system-ui, -apple-system, sans-serif;
  color-scheme: light;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0E1412;
    --surface: #161F1B;
    --ink: #E6ECE8;
    --muted: #98A7A0;
    --line: #27332E;
    --deck-edge: #3A4842;
    --deck-glow: 0 0 10px rgba(230, 236, 232, 0.08);
    --accent: #69C7A0;
    --m-b: #9A8E87;
    color-scheme: dark;
  }
}
:root[data-theme="dark"] {
  --bg: #0E1412;
  --surface: #161F1B;
  --ink: #E6ECE8;
  --muted: #98A7A0;
  --line: #27332E;
  --deck-edge: #3A4842;
  --deck-glow: 0 0 10px rgba(230, 236, 232, 0.08);
  --accent: #69C7A0;
  --m-b: #9A8E87;
  color-scheme: dark;
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 400 1rem/1.55 var(--body); }
.wrap { max-width: 46rem; margin: 0 auto; padding: 2.5rem max(1rem, 4vw) 4rem; }
.top h1 {
  margin: 0; font-family: var(--display); font-weight: 760;
  font-size: clamp(2.5rem, 1.75rem + 3.5vw, 3.75rem); line-height: .95; letter-spacing: -0.025em; text-wrap: balance;
}
.back { margin: 0 0 .75rem; font-size: .875rem; line-height: 1.5; }
.back a {
  /* The padding makes the link a 44px-tall target; the negative margin gives the room back. */
  display: inline-block; padding: .75rem 0; margin: -.75rem 0; color: var(--muted); text-underline-offset: .15em;
}
.back a:focus-visible { outline: 2px solid var(--accent); outline-offset: -2px; border-radius: 4px; }
/* The header is as wide as the page's title, and the intro text wraps to that width, not a fixed measure
   (Rob, 2026-11-28): width 0 keeps the text from widening the header, min-width fills it. */
.top { width: fit-content; max-width: 100%; }
.lede { margin: .75rem 0 0; width: 0; min-width: 100%; font-size: 1.125rem; color: var(--muted); text-wrap: pretty; }
.lede .ai { font-size: .875em; font-style: italic; }
.also { margin: .5rem 0 0; color: var(--muted); }
.also a { color: var(--accent); text-underline-offset: .15em; }
.set { margin-top: 2.25rem; }
.set h2 {
  position: sticky; top: 0; z-index: 2; display: flex; justify-content: space-between; align-items: baseline; gap: 1rem;
  margin: 0 0 .75rem; padding: .75rem 0 .5rem; background: var(--bg); border-bottom: 1px solid var(--line);
  font-family: var(--display); font-weight: 700;
  font-size: .875rem; line-height: 1.3; letter-spacing: .09em; text-transform: uppercase;
}
/* The second line of the Spicy heading. letter-spacing is repeated so the em is this span's own. */
.set h2 .aka { display: block; font-size: .75rem; letter-spacing: .09em; }
.set-count { flex: none; font-family: var(--body); font-weight: 400; font-size: .8125rem; letter-spacing: 0; text-transform: none; color: var(--muted); font-variant-numeric: tabular-nums; }
.decks { display: grid; gap: .625rem; }
/* scroll-margin-top clears the pinned heading, which is 3.4rem tall when it has the Spicy heading's two lines
   (.75 + 1.1375 + .975 + .5 rem, and the border) and 4.4rem if that second line itself wraps on a very narrow screen. */
.deck { position: relative; scroll-margin-top: 4.75rem; background: var(--surface); border: 1px solid var(--deck-edge); box-shadow: var(--deck-glow); border-radius: 12px; overflow: hidden; }
.deck summary {
  display: grid; grid-template-columns: 1fr auto; align-items: center; gap: .75rem;
  padding: .875rem 1rem; cursor: pointer; list-style: none;
}
.deck summary::-webkit-details-marker { display: none; }
@media (hover: hover) {
  .deck summary:hover { background: color-mix(in srgb, var(--accent) 6%, transparent); }
}
.deck summary:focus-visible { outline: 2px solid var(--accent); outline-offset: -3px; border-radius: 12px; }
.deck h3 { margin: 0; font-family: var(--display); font-weight: 680; font-size: 1.1875rem; line-height: 1.2; letter-spacing: -0.005em; text-wrap: balance; }
.meta { display: flex; flex-wrap: wrap; align-items: center; gap: .25rem .5rem; margin-top: .3rem; font-size: .9375rem; line-height: 1.35; color: var(--muted); }
.tags { display: flex; flex-wrap: wrap; gap: 0 .875rem; margin-top: .25rem; font-size: .875rem; line-height: 1.4; color: var(--muted); text-wrap: pretty; }
.pips { display: inline-flex; gap: 3px; }
.pip {
  display: inline-grid; place-items: center; width: 18px; height: 18px; border-radius: 50%;
  font: 700 10px/1 var(--body); color: #1D1A17; box-shadow: inset 0 0 0 1px rgb(0 0 0 / .2);
}
.pip-w { background: #F8F6D8; }
.pip-u { background: #C1D7E9; }
.pip-b { background: #BAB1AB; }
.pip-r { background: #E49977; }
.pip-g { background: #A3C095; }
.chev { width: 20px; height: 20px; color: var(--muted); transition: transform .2s ease; }
.deck[open] .chev { transform: rotate(180deg); }
.panel { padding: 0 1rem 1.25rem; }
/* The phone layout: the commander picture is a thumbnail in the first column, beside the facts in the
   second, and the explanation runs the full width under them. .text is display: contents so that its
   facts can sit beside the picture while its headings and paragraphs go below; from 40rem it is a box again. */
.panel-body {
  display: grid; grid-template-columns: auto minmax(0, 1fr); column-gap: 1rem; align-items: start;
  margin-top: .25rem; padding-top: 1rem; border-top: 1px solid var(--line);
}
.text { display: contents; }
.text > * { grid-column: 1 / -1; }
.cards { grid-column: 1; grid-row: 1; display: flex; gap: .5rem; }
.cards ~ .text > .facts { grid-column: 2; grid-row: 1; }
/* Two commanders: side by side while the facts column keeps at least half the width (from 24rem), else stacked. */
.cards.two { flex-direction: column; }
@media (min-width: 24rem) {
  .cards.two { flex-direction: row; }
}
.cards button {
  display: block; margin: 0; padding: 0; border: 0; background: none; color: inherit; font: inherit;
  border-radius: 4.76% / 3.41%; cursor: zoom-in; -webkit-tap-highlight-color: transparent;
}
.cards button:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
.cards img {
  display: block; width: 5.5rem; max-width: 100%; height: auto; border-radius: 4.76% / 3.41%;
  background: var(--line); box-shadow: 0 1px 2px rgb(0 0 0 / .18), 0 6px 18px rgb(0 0 0 / .12);
}
.cards.two img { width: 4rem; }
@media (min-width: 40rem) {
  .panel-body { grid-template-columns: 13rem 1fr; gap: 1.5rem; }
  .text { display: block; }
  .cards, .cards.two { flex-direction: column; gap: .75rem; }
  .cards img, .cards.two img { width: 13rem; max-width: 100%; }
}
.facts { display: grid; gap: .5rem; margin: 0; }
.facts > div { display: grid; grid-template-columns: 5.5rem 1fr; gap: .75rem; align-items: baseline; }
.facts dt { font-size: .75rem; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); }
.facts dd { margin: 0; }
.panel h4 { margin: 1.75rem 0 .25rem; font-family: var(--display); font-weight: 680; font-size: 1.125rem; }
.panel p, .panel ul { margin: 0; max-width: 62ch; }
.panel p + p, .panel p + ul, .panel ul + p { margin-top: .5rem; }
.panel ul { display: grid; gap: .5rem; padding-left: 1.125rem; }
.panel p a, .panel li a { color: var(--accent); text-underline-offset: .15em; }
.ph { font-style: italic; color: var(--muted); }
.arch {
  display: inline-flex; align-items: center; min-height: 44px; margin-top: 1.25rem; padding: .55rem .9rem;
  border: 1px solid var(--accent); border-radius: 8px; color: var(--accent); font-weight: 700; text-decoration: none;
}
.text > .arch { justify-self: start; }
@media (hover: hover) {
  .arch:hover { background: var(--accent); color: var(--surface); }
}
.arch:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

/* The picture's overlay: one <dialog> per page, its image filled in when it opens. It fills the screen so
   that a tap anywhere that is not the image or its buttons lands on the dialog itself and closes it. From the
   top: View on Scryfall (a card only), the picture, Flip (a two-faced card only), Close. The box sits at the top
   of the screen, and --tools, which the script sets, is how many of those buttons are showing (1, 2 or 3); a
   third means Flip is showing, which has .5rem more room under it (see .zoom-flip). */
.zoom {
  --tools: 1;
  width: 100%; height: 100%; max-width: none; max-height: none; margin: 0; padding: 0; border: 0;
  background: none; overflow: auto; overscroll-behavior: contain;
}
.zoom[open] { display: flex; }
.zoom::backdrop { background: rgb(0 0 0 / .78); }
.zoom-box { display: grid; justify-items: center; gap: .75rem; margin: 0 auto auto; padding: .5rem 0; }
/* The picture is as wide as the screen allows (92vw, at most 30rem), but on a short screen it gets narrower, so
   that the picture and its buttons fit the visible height (dvh) with no scrolling. Its height follows its width
   (488 by 680), so it is never cropped or stretched. The second width is ignored where dvh is not understood. */
.zoom img {
  display: block; width: min(92vw, 30rem); height: auto; aspect-ratio: auto 488 / 680;
  width: min(92vw, 30rem, max(6rem, calc((100dvh - 1rem - var(--tools) * (44px + .75rem) - max(0, var(--tools) - 2) * .5rem) * 488 / 680)));
  border-radius: 4.76% / 3.41%; background: var(--line);
}
/* Close always has the green outline, not only while it has focus, so it still has it after Flip is pressed. */
.zoom-close {
  min-height: 44px; padding: 0 1.5rem; border: 1px solid var(--line); border-radius: 8px; cursor: pointer;
  background: var(--surface); color: var(--ink); font: 700 1rem/1 var(--body);
  outline: 2px solid var(--accent); outline-offset: 2px;
}
/* The page behind does not scroll while the overlay is open; the gutter keeps it from shifting sideways. */
html.zooming { overflow: hidden; scrollbar-gutter: stable; }
.foot { max-width: 60ch; margin-top: 3rem; padding-top: 1rem; border-top: 1px solid var(--line); font-size: .8125rem; color: var(--muted); }
.foot p { margin: 0 0 .5rem; }
.foot a { color: var(--accent); }
@media (max-width: 420px) {
  .facts > div { grid-template-columns: 1fr; gap: .1rem; }
}
@media (prefers-reduced-motion: reduce) {
  .chev { transition: none; }
}
"""


def page_html(title, header, parts, css=CSS, script="", preview=None):
    """The whole page: its title, what goes under the title, the shelves of decks, and the footer.

    preview is (description, address) on the two deck pages and None on the top page: it adds the
    link back to the top page above the title, and the tags that make a shared link show a preview.
    """
    back, tags = "", ""
    if preview:
        description, url = preview
        back = f'\n      <p class="back"><a href="../">{SITE}</a></p>'
        tags = "".join(f"\n<meta {attrs}>" for attrs in (
            f'name="description" content="{e(description)}"',
            f'property="og:title" content="{e(title)}"',
            f'property="og:description" content="{e(description)}"',
            'property="og:type" content="website"',
            f'property="og:site_name" content="{SITE}"',
            f'property="og:url" content="{url}"',
        ))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#ECEFEB" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0E1412" media="(prefers-color-scheme: dark)">
<title>{title}</title>{tags}
<link rel="icon" href="/decks/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/decks/favicon-32.png" type="image/png" sizes="32x32">
<link rel="apple-touch-icon" href="/decks/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:ital,wght@0,400;0,700;1,400&amp;family=Hanken+Grotesk:wght@400..800&amp;display=swap">
<style>{css}</style>
</head>
<body>
  <main class="wrap">
    <header class="top">{back}
      <h1>{title}</h1>{header}
    </header>{"".join(parts)}
    <footer class="foot">
      <p>{SITE} is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards. Portions of the materials used are property of Wizards of the Coast. &#169;Wizards of the Coast LLC.</p>
      <p>Card images come from <a href="https://scryfall.com">Scryfall</a>.</p>
    </footer>
  </main>{script}
</body>
</html>
"""


def shelf_html(anchor, label, items, note=""):
    """One shelf of decks under its label: a set on the precon page, a bracket on the other."""
    n = len(items)
    note_html = f'\n      <p class="shelf-note"><em>{e(note)}</em></p>' if note else ""
    return f"""
    <section class="set" aria-labelledby="{anchor}">
      <h2 id="{anchor}"><span>{label}</span><span class="set-count">{n} deck{"" if n == 1 else "s"}</span></h2>{note_html}
      <div class="decks">{"".join(items)}
      </div>
    </section>"""


def precons_page(src, out, decks):
    try:
        descriptions = load_descriptions(Path(src).parent / "descriptions", decks, optional=(CHOOSING,))
    except DescriptionError as err:
        sys.exit(f"Nothing written. {err}")
    sets = [(k, list(g)) for k, g in groupby(decks, key=lambda d: (d["set_code"], d["set_name"]))]
    parts = []
    for (code, set_name), group in sets:
        items = [deck_html(d, descriptions.get(d["name"])) for d in group]
        parts.append(shelf_html(f"set-{code}", e(set_name), items))
    header = ('\n      <p class="lede">Preconstructed Commander decks you can borrow, grouped by set.'
              " Tap one to see what it does."
              ' <span class="ai">These deck descriptions were written by AI.</span></p>'
              '\n      <p class="also">Looking for a constructed deck? <a href="../constructed/">Click Here</a></p>')
    page = page_html(PRECONS_TITLE, header, parts, CSS + CARD_CSS, DECK_SCRIPT,
                     (PRECONS_DESCRIPTION, SITE_URL + "precons/"))
    Path(out).write_text(page, encoding="utf-8")
    print(f"{len(decks)} decks in {len(sets)} sets, {len(descriptions)} with a real description"
          f" -> {out} ({len(page):,} characters)")
    report_pictures()


# ---- The constructed decks page ----

DECKS_CSS = """
.tags { flex-direction: column; }
.links { display: flex; flex-wrap: wrap; gap: .5rem; margin-top: 1.25rem; }
.links .arch { margin-top: 0; }
.nw { white-space: nowrap; }
.shelf-note { margin: -.25rem 0 .75rem; color: var(--muted); text-wrap: pretty; }
"""

# Browsers will break a line after the hyphen in -1/-1, leaving "-1/-" at the end of a line, so the
# explanations keep counters like -1/-1 and +1/+1 together.
SIGNED_PT = re.compile(r"[+-]\d+/[+-]\d+")


def keep_together(section_html):
    parts = re.split(r"(<[^>]+>)", section_html)
    return "".join(p if p.startswith("<") else SIGNED_PT.sub(r'<span class="nw">\g<0></span>', p)
                   for p in parts)

# What both deck pages end with: the overlay for a commander's picture, and the page's one script.
#
# Every deck's <details> has name="deck", so the browser keeps one open at a time. When one opens, the
# browser closes the one that was open, and fires a toggle for each; the script acts on the one that
# opened, and on a close only when that leaves no deck open. It changes the address with replaceState,
# which adds no history entry, does not scroll and does not fire hashchange, so it cannot set off
# openFromAddress, and openFromAddress opening a deck only makes the toggle script set the same address.
DECK_SCRIPT = """
  <dialog class="zoom" id="zoom">
    <div class="zoom-box">
      <a class="zoom-scry" target="_blank" rel="noopener" hidden>View on Scryfall</a>
      <img alt="">
      <button type="button" class="zoom-close" autofocus>Close</button>
    </div>
  </dialog>
  <script>
    (function () {
      var zoom = document.getElementById("zoom");
      var zoomImg = zoom.querySelector("img");
      var box = zoom.querySelector(".zoom-box");
      var scry = zoom.querySelector(".zoom-scry");
      var close = zoom.querySelector(".zoom-close");
      var flip = document.createElement("button");  // put above Close only while a two-faced card is on show
      flip.type = "button";
      flip.className = "zoom-flip";
      flip.textContent = "Flip";
      var opener = null;
      var card = null;  // the card on show, with its name, its pictures and which side is up; null for a commander

      // A link to this page that ends in a deck's name, such as #splinter-group, opens that deck.
      function openFromAddress() {
        var id;
        try { id = decodeURIComponent(location.hash.slice(1)); } catch (err) { return; }
        var deck = id && document.getElementById(id);
        if (deck && deck.tagName === "DETAILS") { deck.open = true; deck.scrollIntoView(); }
      }
      addEventListener("hashchange", openFromAddress);

      // The address follows the open deck.
      document.addEventListener("toggle", function (ev) {
        var deck = ev.target;
        if (!deck.matches || !deck.matches("details.deck")) return;
        if (deck.open) {
          if (location.hash !== "#" + deck.id) history.replaceState(history.state, "", "#" + deck.id);
        } else if (location.hash && !document.querySelector("details.deck[open]")) {
          history.replaceState(history.state, "", location.pathname + location.search);
        }
      }, true);

      // The one overlay shows a commander's picture or a card's. Neither is loaded until the overlay opens.
      function openZoom(from, name) {
        opener = from;
        zoom.setAttribute("aria-label", name);
        document.documentElement.classList.add("zooming");
        zoom.showModal();
      }
      // A card's picture, and its alt text: the card's name, with the side showing if it has two.
      function showSide() {
        zoomImg.alt = card.back ? card.name + " (" + (card.back_up ? "back" : "front") + " face)" : card.name;
        zoomImg.src = card.back_up ? card.back : card.front;
      }

      document.addEventListener("click", function (ev) {
        // A tap on a commander's picture shows the larger image.
        var button = ev.target.closest && ev.target.closest("button.enlarge");
        if (button) {
          var name = button.querySelector("img").alt;
          card = null;
          scry.hidden = true;
          flip.remove();
          zoom.style.setProperty("--tools", 1);
          zoomImg.alt = name;
          zoomImg.src = button.getAttribute("data-big");
          openZoom(button, name);
          return;
        }
        // An ordinary left click on a card's name, when the build found its picture, shows the card. Any
        // other click on it (with Ctrl, Cmd, Shift or Alt, or the middle button) goes to Scryfall as a link.
        var link = ev.target.closest && ev.target.closest("a[data-front]");
        if (!link || ev.defaultPrevented || ev.button !== 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
        ev.preventDefault();
        card = {
          name: link.textContent.replace(/\\s+/g, " ").trim(),
          front: link.getAttribute("data-front"),
          back: link.getAttribute("data-back"),
          back_up: false
        };
        scry.setAttribute("href", link.getAttribute("href"));
        scry.hidden = false;
        if (card.back) box.insertBefore(flip, close); else flip.remove();
        zoom.style.setProperty("--tools", card.back ? 3 : 2);
        showSide();
        openZoom(link, card.name);
      });
      flip.addEventListener("click", function () {
        card.back_up = !card.back_up;
        showSide();
      });
      // The Close button, or anywhere on the dialog that is not the picture or its buttons, closes it. So does Escape.
      zoom.addEventListener("click", function (ev) {
        if (!ev.target.closest("img, .zoom-scry, .zoom-flip")) zoom.close();
      });
      zoom.addEventListener("close", function () {
        document.documentElement.classList.remove("zooming");
        zoomImg.removeAttribute("src");
        scry.hidden = true;
        flip.remove();
        card = null;
        if (opener) { opener.focus({ preventScroll: true }); opener = null; }
      });

      openFromAddress();
    })();
  </script>"""


def placeholder_list(*items):
    lis = "".join(f"\n            <li>{item}</li>" for item in items)
    return f'<ul class="ph">{lis}\n          </ul>'


def deck_placeholders(cmdrs):
    """Placeholder text for each of the six sections, for a deck with no explanation yet."""
    them = (f"What {e(cmdrs[0])} does, when to cast it, and how the rest of the deck uses it."
            if len(cmdrs) == 1 else
            f"What {e(' and '.join(cmdrs))} do together, when to cast them, and how the rest of the deck uses them.")
    return {
        "What it wants to do": '<p class="ph">Two or three sentences on the plan, and what a good game looks like.</p>',
        "The commander": f'<p class="ph">{them}</p>',
        "Opening hand": placeholder_list("What a hand worth keeping has.", "When to send a hand back."),
        "Key cards": placeholder_list("A card worth knowing, and what to do with it.",
                                      "Another card worth knowing, and when to play it.",
                                      "Four to six cards in all, each linked to its card."),
        "How it wins": '<p class="ph">The usual ways this deck ends a game, and about how long that takes.</p>',
        "What beats it": placeholder_list("A card or situation that gives this deck trouble.",
                                          "How to play around it."),
    }


def own_deck_html(d, desc=None):
    name, ident = d["name"], d["identity"]
    cmdrs = d["commanders"].split(" + ")
    archidekt = ARCHIDEKT + d["archidekt_id"].strip()
    spellbook = SPELLBOOK + quote(archidekt, safe="")
    bracket = d["bracket"].strip()
    bracket_text = f"{bracket} ({BRACKET_NAME[bracket]})" if bracket else '<span class="ph">Not set yet</span>'
    if desc:
        sections = {s: keep_together(h) for s, h in desc["sections"].items()}
    else:
        sections = deck_placeholders(cmdrs)
    if d.get("sideboard", "").strip():
        sections = dict(sections)
        sections.setdefault(SIDEBOARD, '<p class="ph">Which sideboard cards to swap in, and what changes'
                                       ' when you do.</p>')
    body = "".join(f"\n          <h4>{s}</h4>\n          {sections[s]}"
                   for s in DECK_SECTIONS + (SIDEBOARD,) if s in sections)
    arrow = '<span aria-hidden="true">&nbsp;&#8599;</span>'
    return f"""
      <details class="deck" name="deck" id="{slug(name)}">
        <summary>
          <span class="head">
            <h3>{e(name)}</h3>
            <span class="meta">{pips_html(ident)}<span>{commanders_html(cmdrs)}</span></span>{row_tags(desc, label=False)}
          </span>
          {CHEVRON}
        </summary>
        <div class="panel"><div class="panel-body">
          {cards_html(d, cmdrs)}
          <div class="text">
          <dl class="facts">
            <div><dt>Colors</dt><dd>{colors_line(ident)}</dd></div>
            <div><dt>Bracket</dt><dd>{bracket_text}</dd></div>
          </dl>{body}
          <div class="links"><a class="arch" href="{e(archidekt)}">See the full list on Archidekt{arrow}</a><a class="arch" href="{e(spellbook)}">Combos on Commander Spellbook{arrow}</a></div>
          </div>
        </div></div>
      </details>"""


def own_decks_page(src, out, decks):
    try:
        descriptions = load_descriptions(Path(src).parent / "descriptions", decks, DECK_SECTIONS, DECK_FIELDS,
                                         tsv=src, example="splinter-group.md", optional=(SIDEBOARD,))
    except DescriptionError as err:
        sys.exit(f"Nothing written. {err}")
    for d in decks:
        desc = descriptions.get(d["name"])
        if not desc:
            continue
        where = Path(src).parent / "descriptions" / f"{slug(d['name'])}.md"
        cards = d.get("sideboard", "").strip()
        if SIDEBOARD in desc["sections"] and not cards:
            sys.exit(f'Nothing written. {where} has a "## Sideboard" section, but {src} lists no sideboard'
                     f" for {d['name']}. Only a deck with a sideboard has that section.")
        if cards and SIDEBOARD not in desc["sections"]:
            sys.exit(f"Nothing written. {d['name']} has a sideboard ({cards}), so {where} needs a"
                     ' "## Sideboard" section, last.')
    groups, slugs = {}, {}
    for d in decks:
        bracket = d["bracket"].strip()
        if bracket and bracket not in BRACKET_NAME:
            sys.exit(f"Nothing written. {src}: {d['name']} has bracket {bracket}."
                     f" A bracket is 1 to 5, {SPICY}, or empty if none is set yet.")
        if not d["archidekt_id"].strip().isdigit():
            sys.exit(f"Nothing written. {src}: {d['name']} has no Archidekt number.")
        if slug(d["name"]) in slugs:
            sys.exit(f"Nothing written. {src}: {d['name']} and {slugs[slug(d['name'])]} would have the same link.")
        slugs[slug(d["name"])] = d["name"]
        groups.setdefault(bracket, []).append(d)
    order = sorted((b for b in groups if b), key=float) + ([""] if "" in groups else [])
    parts = []
    for bracket in order:
        items = [own_deck_html(d, descriptions.get(d["name"]))
                 for d in sorted(groups[bracket], key=lambda d: d["name"].lower())]
        label = f"Bracket {bracket}: {BRACKET_NAME[bracket]}" if bracket else NO_BRACKET
        if bracket == SPICY:
            # The heading's characters stay exactly SPICY_HEADING; only the part from "or, " on is
            # set on a second line of its own, by styling.
            first_line, or_, rest = SPICY_HEADING.partition("or, ")
            label = f'{e(first_line)}<span class="aka">{e(or_ + rest)}</span>'
        parts.append(shelf_html(f"bracket-{bracket.replace('.', '-') or 'none'}", label, items,
                                SPICY_NOTE if bracket == SPICY else ""))
    header = ('\n      <p class="lede">Custom-built Commander decks, grouped by bracket from most casual to most'
              " powerful. Tap one to see how it plays.</p>"
              '\n      <p class="also">Looking for a precon? <a href="../precons/">Click Here</a></p>')
    page = page_html(CONSTRUCTED_TITLE, header, parts, CSS + CARD_CSS + DECKS_CSS, DECK_SCRIPT,
                     (CONSTRUCTED_DESCRIPTION, SITE_URL + "constructed/"))
    Path(out).write_text(page, encoding="utf-8")
    print(f"{len(decks)} decks in {len(order)} brackets, {len(descriptions)} with a real explanation"
          f" -> {out} ({len(page):,} characters)")
    report_pictures()


# ---- The top page, linking both ----
#
# python3 build.py --home index.html makes the page at the top of the site,
# robmills2.github.io/decks/, with one link to each of the other two pages.
# It reads no deck list, so it changes only when this script does.

HOME_CSS = """
.sites { display: grid; gap: .625rem; margin-top: 2.25rem; }
.site {
  position: relative; display: grid; grid-template-columns: 1fr auto; align-items: center; gap: .75rem;
  padding: 1rem 1rem 1rem 1.5rem; background: var(--surface); border: 1px solid var(--line); border-radius: 12px;
  color: var(--ink); text-decoration: none; overflow: hidden;
}
.site::before {
  content: ""; position: absolute; top: 0; bottom: 0; left: 0; width: 8px;
  background: linear-gradient(to bottom, var(--m-w) 0% 20%, var(--m-u) 20% 40%, var(--m-b) 40% 60%,
                                         var(--m-r) 60% 80%, var(--m-g) 80% 100%);
}
@media (hover: hover) {
  .site:hover { background: color-mix(in srgb, var(--accent) 6%, var(--surface)); }
}
.site:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.site-name { font-family: var(--display); font-weight: 680; font-size: 1.1875rem; line-height: 1.2; }
.site .chev { transform: rotate(-90deg); }
"""

HOME_LINKS = (
    ("precons/", "Preconstructed Decks"),
    ("constructed/", "Custom-built Decks"),
)


def home_page(out):
    items = "".join(
        f'\n      <a class="site" href="{href}"><span class="site-name">{name}</span>{CHEVRON}</a>'
        for href, name in HOME_LINKS)
    header = '\n      <p class="lede">Commander decks you can borrow at game night.</p>'
    parts = [f'\n    <nav class="sites" aria-label="The two lists of decks">{items}\n    </nav>']
    page = page_html(SITE, header, parts, CSS + HOME_CSS)
    Path(out).write_text(page, encoding="utf-8")
    print(f"top page linking {len(HOME_LINKS)} pages -> {out} ({len(page):,} characters)")


def main(src, out):
    with open(src, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        decks = list(reader)
        columns = reader.fieldnames or []
    if "set_code" in columns:
        load_card_images()
        precons_page(src, out, decks)
    elif "bracket" in columns:
        load_card_images()
        own_decks_page(src, out, decks)
    else:
        sys.exit(f"Nothing written. {src} has neither a set_code column (the precon page)"
                 " nor a bracket column (the constructed decks).")


if __name__ == "__main__":
    if sys.argv[1] == "--home":
        home_page(sys.argv[2])
    else:
        main(sys.argv[1], sys.argv[2])
