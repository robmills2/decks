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
    A line that ends in a backslash \\ breaks the line there,
    without starting a new paragraph.
    A mana symbol is written in braces, as on the cards: {4}, {X}, {C}, {W}.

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
CONSTRUCTED_TITLE = "Custom Decks"
CONSTRUCTED_DESCRIPTION = "Custom Commander decks grouped by bracket"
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

# Explanations of rules and terms, written by hand in explanations.md, at the top of the repository. On the
# Custom Decks page, a link written [words](#name), such as [legend rule](#legend-rule), opens the one with
# that heading (in lower case, with hyphens between the words) over the page, the way a card's name opens its
# picture. Its "More:" address is the link's real href, so a Ctrl or middle click still goes somewhere useful, and
# so does an ordinary one with no script. An explanation can link to cards, but not to another explanation.
EXPLANATIONS_FILE = Path(__file__).resolve().parent / "explanations.md"
explanations = None  # explanations.md's entries by name while the Custom Decks page is built; None on the others
explained = []  # the names linked so far, in the order they come up; only these go on the page
MORE_SITES = {"mtg.wiki": "MTG Wiki"}  # what the button to a "More:" address calls the site; others show their address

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
  border: 0; border-radius: 999px; cursor: pointer; background: var(--cream); color: var(--navy);
  font: 700 1rem/1 var(--body); text-decoration: none;
}
.zoom-flip:focus-visible, .zoom-scry:focus-visible { outline: 2px solid var(--mustard); outline-offset: 2px; }
.zoom-flip { margin-bottom: .5rem; }  /* more room above Close, whose outline and Flip's focus outline would nearly touch */
"""

# The constructed decks page: constructed/decks.tsv makes constructed/index.html.
#
# constructed/decks.tsv has a row for each deck: its name, its bracket (1 to 5,
# or empty if none is set yet), its Archidekt number, its commanders, its colors,
# and each commander's printing and card images (filled in by images.py).
# The page groups the decks by bracket, lowest first, with the decks that have
# no bracket last; within a bracket they go in alphabetical order. Each deck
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
#     ## Weaknesses
#     ...
#
# A deck with a sideboard in the Cards app (the sideboard column of
# constructed/decks.tsv) also has a "## Sideboard" section, last, saying which cards
# to swap in and why; a deck without one has no such section. The build
# checks both ways.
#
# A dagger († or ‡) anywhere in an entry is raised, to mark a footnote.
#
# Lines starting with ">" make an epigraph, set as in a book: the quote, then a
# line like "> —Someone" for the attribution, shown smaller and to the right.
#
# A link written [words](#name) opens an explanation of a rule or a term from
# explanations.md over the page; see EXPLANATIONS_FILE, above.
#
# Two more sections are optional, for any deck. "## Ew, math" shows after the
# others: paragraphs and formula lines only, no bullets. "## Footnote" shows at
# the very bottom of the entry with no heading, whatever sections come before it.
#
# A formula line starts with $$, such as "$$ T × n^2 × (A + (T × (n + 1))/2)",
# and is drawn as a formula: single letters are variables, longer words plain
# text, ^ makes a superscript, / a stacked fraction (brackets around each side
# say how much goes above and below the line, and don't show), * shows as ×
# and - as a minus sign.
#
# A deck with no file shows placeholder text. The build stops without writing
# anything, and names the file, on the same mistakes as on the precon page.
# A link to the page that ends in a deck's name, such as #splinter-group,
# opens that deck. A name with no letters or numbers gets its link name from
# SLUG_NAMES, below.
DECK_SECTIONS = ("What it wants to do", "The commander", "Opening hand", "Key cards", "How it wins",
                 "Weaknesses")
DECK_FIELDS = ("Themes", "Difficulty")
SIDEBOARD = "Sideboard"
MATH = "Ew, math"  # optional: worked numbers for the deck, paragraphs and $$ formula lines, no bullets
FOOTNOTE = "Footnote"  # optional: shown at the very bottom of the entry, with no heading
BRACKET_NAME = {"1": "Exhibition", "2": "Battlecruiser", "3": "Clash", "4": "High-Power", "5": "Unlimited"}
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


# A link to a picture kept in this repository's images/ folder, such as NATO's GIF, opens in the same overlay
# as a card, on the Constructed Decks page, without the "View on Scryfall" button (PICTURE_SCRIPT, below).
SITE_PICTURE = re.compile(r"https://robmills2\.github\.io/decks/images/[\w.-]+\.(?:gif|png|jpe?g|webp)", re.I)


def card_link_attrs(url):
    """The extra attributes for a link to a Scryfall card page: its pictures, or none if it has none."""
    if SITE_PICTURE.fullmatch(url):
        return f' data-front="{e(url)}" data-picture=""'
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
        if url.startswith("#") and explanations is not None:
            if url[1:] not in explanations:
                raise DescriptionError(f"{where}: {EXPLANATIONS_FILE.name} has no explanation called {url}. It has "
                                       + (", ".join(f"#{n}" for n in explanations) or "none"))
        elif not url.startswith("https://"):
            raise DescriptionError(f"{where}: a link must start with https://, and {url} doesn't")
        links.append((label, url))
        return f"\x00{len(links) - 1}\x00"

    rest = LINK.sub(set_aside, text)
    if "](" in rest or re.search(r"\]\s+\(", rest):
        raise DescriptionError(f"{where}: a link isn't written as [words](https://address)")

    def put_back(m):
        label, url = links[int(m.group(1))]
        if url.startswith("#"):
            name = url[1:]
            if name not in explained:
                explained.append(name)
            return (f'<a href="{e(explanations[name]["more"] or "#explain-" + name)}" data-explain="{e(name)}">'
                    f'{emphasis(e(label), where)}</a>')
        return f'<a href="{e(url)}"{card_link_attrs(url)}>{emphasis(e(label), where)}</a>'

    body = mana_symbols(emphasis(e(rest), where), where)
    body = re.sub(r"\x00(\d+)\x00", put_back, body).replace(BREAK + " ", "<br>").replace(BREAK, "<br>")
    return re.sub("([\u2020\u2021])", r"<sup>\1</sup>", body)  # footnote daggers, † and ‡, sit raised


BREAK = "\x01"  # stands for a line that ended in a backslash, until the line is put on the page
MANA_SYMBOL = re.compile(r"\{([^{}]*)\}")
MANA_NAMES = {"w": "white", "u": "blue", "b": "black", "r": "red", "g": "green", "c": "colorless", "x": "X"}


def mana_symbols(s, where):
    """Turn {4}, {X}, {C} and {W} (any of WUBRG) into the Mana font's symbols, with names for screen readers."""
    def symbol(m):
        name = m.group(1).strip().lower()
        if name.isdigit() and int(name) <= 20:
            label = f"{name} generic mana"
        elif name in MANA_NAMES:
            label = f"{MANA_NAMES[name]} mana"
        else:
            raise DescriptionError(f"{where}: {{{m.group(1)}}} isn't a mana symbol this page knows:"
                                   " write a number up to 20, X, C, W, U, B, R or G in braces")
        return f'<i class="ms ms-cost ms-{name}" role="img" aria-label="{label}"></i>'
    return MANA_SYMBOL.sub(symbol, s)


FORMULA_TOKEN = re.compile(r"\s*(?:(\d+(?:\.\d+)?)|([A-Za-z]{2,}(?:\s+[A-Za-z]{2,})*|[A-Za-z])|(.))")
FORMULA_OPS = {"*": "\u00d7", "-": "\u2212"}


def formula_html(text, where):
    """Turn a $$ line into MathML: words, letters, numbers, + - * = ( ), a^b and (a)/(b)."""
    toks = []
    for num, word, ch in FORMULA_TOKEN.findall(text):
        if num or word or ch.strip():
            toks.append(("num", num) if num else ("word", word) if word else ("op", ch))
    pos = 0

    def atom():
        nonlocal pos
        if pos >= len(toks):
            raise DescriptionError(f"{where}: a formula ends where it needs one more part")
        kind, val = toks[pos]
        pos += 1
        if kind == "num":
            node = f"<mn>{e(val)}</mn>"
        elif kind == "word":
            node = f"<mi>{e(val)}</mi>" if len(val) == 1 else f"<mtext>{e(val)}</mtext>"
        elif val == "(":
            inner = row(")")
            if pos >= len(toks) or toks[pos] != ("op", ")"):
                raise DescriptionError(f"{where}: a formula has a ( with no )")
            pos += 1
            node = ("group", inner)
        else:
            raise DescriptionError(f"{where}: a formula has {val} where a number, letter or ( should be")
        if pos < len(toks) and toks[pos] == ("op", "^"):
            pos += 1
            sup = atom()
            node = f"<msup>{show(node, True)}{show(sup)}</msup>"
        return node

    def show(node, keep=False):
        if isinstance(node, tuple):
            return f"<mrow><mo>(</mo>{node[1]}<mo>)</mo></mrow>" if keep else f"<mrow>{node[1]}</mrow>"
        return node

    def row(stop=None):
        nonlocal pos
        parts = []
        while pos < len(toks) and toks[pos] != ("op", stop):
            kind, val = toks[pos]
            if kind == "op" and val in "+-*=\u00d7\u00f7\u2212":
                pos += 1
                parts.append(f"<mo>{e(FORMULA_OPS.get(val, val))}</mo>")
                continue
            node = atom()
            if pos < len(toks) and toks[pos] == ("op", "/"):
                pos += 1
                node = f"<mfrac>{show(node)}{show(atom())}</mfrac>"
            parts.append(show(node, True))
        return "".join(parts)

    body = row()
    if pos != len(toks):
        raise DescriptionError(f"{where}: a formula has a ) with no (")
    return f'<math display="block" style="font-size:1.15em;margin:0.6em 0;text-align:center;max-width:100%;overflow-x:auto">{body}</math>'


def blocks_html(lines, where):
    """Turn one section's lines into paragraphs and bulleted lists."""
    out, para, items, epi = [], [], [], []
    after_blank = False

    def end_epigraph():
        # Lines starting with ">" make an epigraph, set like one in a book: the quote in italics, indented,
        # and a line starting with a dash ("—Someone") under it as the attribution, smaller and to the right.
        if epi:
            quote = [l for l in epi if not l.startswith(("\u2014", "--"))]
            said = [l.lstrip("\u2014-").strip() for l in epi if l.startswith(("\u2014", "--"))]
            html_ = (f'<figure class="epigraph" style="margin:0.25em 0 1.4em 10%">'
                     f'<blockquote style="margin:0;font-style:italic">{inline(" ".join(quote), where)}</blockquote>')
            if said:
                html_ += (f'<figcaption style="text-align:right;font-size:0.82em;margin-top:0.4em">'
                          f'\u2014{inline(" ".join(said), where)}</figcaption>')
            out.append(html_ + "</figure>")
            epi.clear()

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
        if line.startswith(">"):
            end_para()
            end_list()
            epi.append(line[1:].strip())
            after_blank = False
            continue
        end_epigraph()
        if line.endswith("\\"):
            line = line[:-1].rstrip() + BREAK
        if not line:
            end_para()
            after_blank = True
            continue
        if line.startswith("$$"):
            end_para()
            end_list()
            out.append(formula_html(line[2:], where))
            after_blank = False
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
    end_epigraph()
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


def load_explanations():
    """Read explanations.md: for each "## Name" heading, its text as HTML and its "More:" address, if it has one."""
    found, parts, title = {}, {}, None
    text = EXPLANATIONS_FILE.read_text(encoding="utf-8-sig") if EXPLANATIONS_FILE.exists() else ""
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith("## "):
            title = line[3:].strip()
            if not slug(title) or slug(title) in (slug(t) for t in parts):
                raise DescriptionError(f'{EXPLANATIONS_FILE.name}, line {n}: "{line}" has no letters or numbers to'
                                       " link to, or its name is in the file twice")
            parts[title] = []
        elif title:
            parts[title].append(line)
    for title, lines in parts.items():
        where, more = f'{EXPLANATIONS_FILE.name}, "## {title}"', ""
        while lines and not lines[-1]:
            lines.pop()
        if lines and lines[-1].startswith("More:"):
            more = lines.pop()[len("More:"):].strip()
            if not re.fullmatch(r"https://\S+", more):
                raise DescriptionError(f"{where}: the More: line needs an address that starts with https://")
        if any(line.startswith("More:") for line in lines):
            raise DescriptionError(f"{where}: the More: line goes last")
        if not any(lines):
            raise DescriptionError(f"{where}: there is no text under the heading")
        found[slug(title)] = {"title": title, "html": keep_together(blocks_html(lines, where)), "more": more}
    return found


def pips_html(ident):
    """The deck's colors as mana symbols (from the Mana font), with their names for screen readers."""
    label = words(ident)
    pips = "".join(f'<i class="ms ms-cost ms-{c.lower()}"></i>' for c in ident)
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
          <a class="arch" href="{href}">See the full list on Archidekt<svg class="go" aria-hidden="true" viewBox="0 0 16 16"><path d="M4.5 11.5 11.5 4.5M5.5 4.5h6v6" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg></a>
          </div>
        </div></div>
      </details>"""


CSS = """
/* The look: a cream sheet seen through a navy frame with rounded inner corners, like the 1972 subway map's
   key. Navy and cream are the dark and light colors; coral and mustard are only ever blocks and lines, never
   text. On a phone there is no frame (the screen's edges are the frame; iPhone Safari also draws the page
   behind its see-through bars, which left a fixed frame floating mid-page) and every symbol hangs in one
   narrow left column. From 48rem the sheet sits in the frame and is a 12-column grid whose first column is
   that symbol column. The fonts are in fonts/, with their licenses. */
@font-face { font-family: "EB Garamond"; font-weight: 400 800; font-display: swap;
  src: url(/decks/fonts/eb-garamond/latin.woff2) format("woff2");
  unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD; }
@font-face { font-family: "EB Garamond"; font-weight: 400 800; font-display: swap;
  src: url(/decks/fonts/eb-garamond/latin-ext.woff2) format("woff2");
  unicode-range: U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF; }
@font-face { font-family: "Atkinson Hyperlegible Next"; font-weight: 400 700; font-display: swap;
  src: url(/decks/fonts/atkinson-hyperlegible-next/latin.woff2) format("woff2");
  unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD; }
@font-face { font-family: "Atkinson Hyperlegible Next"; font-weight: 400 700; font-display: swap;
  src: url(/decks/fonts/atkinson-hyperlegible-next/latin-ext.woff2) format("woff2");
  unicode-range: U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF; }
@font-face { font-family: "Atkinson Hyperlegible Next"; font-style: italic; font-weight: 400 700; font-display: swap;
  src: url(/decks/fonts/atkinson-hyperlegible-next/italic-latin.woff2) format("woff2");
  unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD; }
@font-face { font-family: "Atkinson Hyperlegible Next"; font-style: italic; font-weight: 400 700; font-display: swap;
  src: url(/decks/fonts/atkinson-hyperlegible-next/italic-latin-ext.woff2) format("woff2");
  unicode-range: U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF; }
@font-face { font-family: "Mana"; font-display: block; src: url(/decks/fonts/mana/mana.woff2) format("woff2"); }
@font-face { font-family: "Keyrune"; font-display: block; src: url(/decks/fonts/keyrune/keyrune.woff2) format("woff2"); }

:root {
  --navy: #1D2A4A;
  --cream: #F2EAD8;
  --coral: #EC7A5F;
  --mustard: #E5AE3A;
  --sheet: var(--cream);
  --ink: var(--navy);
  --frame-line: transparent;  /* the frame's inner edge; only dark mode needs one, where frame and sheet are both navy */
  --ring: var(--navy);        /* focus rings */
  /* The mana symbols keep the card colors at full strength, nudged warm to sit with the four colors: red is a
     crimson well clear of coral, blue a bright cobalt well clear of navy, and black a warm black, not navy. */
  --mana-w: #FBEDB0;
  --mana-u: #1F77C8;
  --mana-b: #2B2421;
  --mana-r: #C8232E;
  --mana-g: #188A4C;
  --display: "EB Garamond", Garamond, serif;  /* headings: EB Garamond ExtraBold (800) */
  --body: "Atkinson Hyperlegible Next", sans-serif;
  /* --frame is the frame's width, --pad the sheet's margin inside it, --cg the grid's column gap. --g is the
     symbol column's width and --gap the space after it: a fixed 26px on a phone, the grid's first column from
     48rem (cqw is the sheet's width; .wrap is the container). */
  --frame: 0px; --pad: 16px; --cg: 24px; --g: 26px; --gap: 14px;
  color-scheme: only light;  /* light only: the site has no dark mode, and phones shouldn't darken it */
}
@media (min-width: 48rem) {
  :root { --frame: 24px; --pad: 48px; --g: calc((100cqw - 11 * var(--cg)) / 12); --gap: var(--cg); }
}
:root {
  --rule: color-mix(in srgb, var(--ink) 22%, var(--sheet));
  --muted: color-mix(in srgb, var(--ink) 74%, var(--sheet));  /* placeholder text only */
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; background: var(--sheet); scrollbar-color: var(--coral) var(--navy); }
body { margin: 0; padding: var(--frame); background: var(--sheet); color: var(--ink); font: 400 1rem/1.55 var(--body); }
::selection { background: var(--mustard); color: var(--navy); }
a { color: var(--ink); text-decoration-thickness: 1px; text-underline-offset: .2em; }
@media (hover: hover) { a:hover { text-decoration-thickness: 2px; } }
a:focus-visible { outline: 2px solid var(--ring); outline-offset: 2px; border-radius: 3px; }

/* From 48rem the frame stays put while the sheet scrolls under it. pointer-events: none lets taps through. */
@media (min-width: 48rem) {
  body::after {
    content: ""; position: fixed; inset: var(--frame); z-index: 20; pointer-events: none; border-radius: 36px;
    box-shadow: 0 0 0 1px var(--frame-line), 0 0 0 100vmax var(--navy);
  }
}
.wrap { container-type: inline-size; padding: 0 var(--pad); }

/* The header: the title, then a rule, then the intro set close under the rule, so the rule heads the intro.
   The header ends on the intro's last line, and the room after it (.top + .set) is what parts it from the
   list. From 48rem the rule runs the full width under the title, with the intro in columns 1 to 6. */
.top { padding: 32px 0 0; }
.back { margin: 0 0 18px; font-size: .9375rem; line-height: 1.5; }
.back a {
  /* The padding makes the link a 44px-tall target; the negative margin gives the room back. */
  display: inline-block; padding: .75rem 0; margin: -.75rem 0;
}
.top h1 {
  margin: 0; padding-bottom: 22px; border-bottom: 3px solid var(--ink);
  font: 800 clamp(2.875rem, 1.6rem + 5vw, 5.75rem)/.94 var(--display); letter-spacing: -0.01em; text-wrap: balance;
}
/* The intro is one tight block: every line at the same close spacing, with no gap before the AI note. */
.lede { margin: 14px 0 0; max-width: 40ch; font-size: 1.0625rem; line-height: 1.25; text-wrap: pretty; }
.lede .ai { display: block; font-size: .9375rem; font-style: italic; }
@media (min-width: 48rem) {
  .top { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); column-gap: var(--cg); padding: 56px 0 0; }
  .top > * { grid-column: 1 / -1; }
  .top h1 { padding-bottom: 28px; }
  /* Wide enough for the intro to run two or three full lines, not four short ones. */
  .lede { grid-column: 1 / 11; max-width: 64ch; margin-top: 18px; }
}

/* A set (or bracket) heading stays pinned under the frame while its decks scroll. Its line is coral or
   mustard, alternately, and an open deck's route line takes the same color. */
.set { --line: var(--coral); margin-top: 28px; }
.top + .set { margin-top: 44px; }
.set:nth-of-type(even) { --line: var(--mustard); }
.set h2 {
  position: sticky; top: var(--frame); z-index: 2; display: grid; grid-template-columns: var(--g) minmax(0, 1fr) auto;
  column-gap: var(--gap); align-items: center; margin: 0; padding: 14px 0 10px; background: var(--sheet);
  border-bottom: 3px solid var(--line); font: 800 1.5rem/1.1 var(--display); letter-spacing: -0.005em;
}
.set h2 .ss {
  grid-column: 1; justify-self: center; display: grid; place-items: center; width: 30px; height: 30px; border-radius: 50%;
  background: var(--ink); color: var(--sheet); font-size: 17px;
}
.set h2 .set-name { grid-column: 2; }
/* The second line of the Spicy heading. */
.set h2 .aka { display: block; margin-top: 2px; font-size: 1rem; font-weight: 600; letter-spacing: 0; }
.set-count { grid-column: 3; font: 400 .9375rem/1 var(--body); letter-spacing: 0; font-variant-numeric: tabular-nums;
  white-space: nowrap; }
@media (min-width: 48rem) {
  .set { margin-top: 44px; }
  .top + .set { margin-top: 64px; }
  .set h2 { grid-template-columns: repeat(12, minmax(0, 1fr)); column-gap: var(--cg); padding: 16px 0 10px; font-size: 1.75rem; }
  .set h2 .ss { justify-self: start; width: 44px; height: 44px; font-size: 24px; }
  .set h2 .set-name { grid-column: 2 / 12; }
  .set h2 .aka { font-size: 1.125rem; }
  .set-count { grid-column: 12; justify-self: end; }
}

/* A deck row. On a phone: its colors stacked in the symbol column, then its name, commander and tags. From
   48rem: one line of the key, name (columns 2 to 5), commander (6 to 8), tags (9 to 12). */
/* scroll-margin-top clears the frame and the pinned heading (the Spicy one is the tallest). */
.deck { position: relative; scroll-margin-top: 6.75rem; }
.deck + .deck::before { content: ""; position: absolute; top: 0; left: calc(var(--g) + var(--gap)); right: 0; border-top: 1px solid var(--rule); }
.deck summary {
  display: grid; grid-template-columns: var(--g) minmax(0, 1fr) auto; column-gap: var(--gap); row-gap: 3px; align-items: start;
  padding: 16px 0 17px; cursor: pointer; list-style: none; -webkit-tap-highlight-color: transparent;
}
.deck summary::-webkit-details-marker { display: none; }
@media (hover: hover) {
  .deck summary:hover { background: color-mix(in srgb, var(--ink) 5%, var(--sheet)); }
}
.deck summary:focus-visible { outline: 2px solid var(--ring); outline-offset: -2px; }
.head, .meta { display: contents; }
.deck h3 { grid-column: 2; grid-row: 1; margin: 0; font: 800 1.375rem/1.15 var(--display); letter-spacing: -0.005em; text-wrap: balance; }
.meta > span:last-child { grid-column: 2; grid-row: 2; font-size: 1rem; line-height: 1.35; }
.tags { grid-column: 2; grid-row: 3; display: flex; flex-wrap: wrap; gap: 0 .875rem; font-size: .875rem; line-height: 1.4; text-wrap: pretty; }
.chev { grid-column: 3; grid-row: 1; width: 20px; height: 20px; margin-top: 1px; color: var(--ink); transition: transform .2s ease; }
.deck[open] .chev { transform: rotate(180deg); }
@media (min-width: 48rem) {
  .deck { scroll-margin-top: 7.5rem; }
  .deck summary { grid-template-columns: repeat(12, minmax(0, 1fr)); column-gap: var(--cg); padding: 14px 0 15px; }
  .deck h3 { grid-column: 2 / 6; font-size: 1.3125rem; }
  .meta > span:last-child { grid-column: 6 / 9; grid-row: 1; padding-top: 2px; }
  .tags { grid-column: 9 / 13; grid-row: 1; padding: 3px 36px 0 0; }
  .chev { grid-column: 12; justify-self: end; }
}

/* The colors: Mana's symbols, a circle each. On navy they get a cream ring, so black never sinks into it. */
.pips { grid-column: 1; grid-row: 1 / span 3; justify-self: center; display: inline-flex; flex-direction: column; align-items: center; gap: 4px; padding-top: 2px; font-size: 15px; }
@media (min-width: 48rem) {
  /* A row of at most three symbols: four colors sit three over one, five three over two. 62px is three
     symbols (18.5px each at this size) and their two 3px gaps. The row may run past the narrow symbol column
     into the gap after it, but never into the deck name: on the narrowest desktops (under about 864px) that
     room is less than 62px, and the row holds two symbols instead. */
  .pips { grid-row: 1; justify-self: start; flex-direction: row; flex-wrap: wrap; width: min(62px, calc(var(--g) + var(--gap) - 4px)); gap: 3px; padding-top: 3px; }
}
.ms, .ss {
  display: inline-block; font-style: normal; font-weight: normal; line-height: 1em; text-transform: none; vertical-align: middle;
  -webkit-font-smoothing: antialiased; -moz-osx-font-smoothing: grayscale;
}
.ms { font-family: Mana; }
.ss { font-family: Keyrune; }
.ms-cost { width: 1.3em; height: 1.3em; border-radius: 50%; font-size: .95em; line-height: 1.36em; text-align: center; }
.ms-cost.ms-w { background: var(--mana-w); color: var(--navy); }
.ms-cost.ms-u { background: var(--mana-u); color: #fff; }
.ms-cost.ms-b { background: var(--mana-b); color: var(--cream); }
.ms-cost.ms-r { background: var(--mana-r); color: #fff; }
.ms-cost.ms-g { background: var(--mana-g); color: #fff; }
.ms-cost { box-shadow: inset 0 0 0 1px var(--navy); }  /* a thin navy ring on every symbol */

/* An open deck: a station (a ring) beside each section's heading, centred under the deck's color symbols:
   under the middle of their column on a phone, under the first of them from 48rem, where they sit in a row.
   On a phone the
   commander's picture is a thumbnail beside the facts, with the explanation under both; .text is
   display: contents so that its facts can sit beside the picture. From 48rem the explanation takes columns
   2 to 7 and the picture starts at column 9. */
.panel { position: relative; padding: 4px 0 36px calc(var(--g) + var(--gap)); }
.panel-body { display: grid; grid-template-columns: auto minmax(0, 1fr); column-gap: 14px; align-items: start; padding-top: 10px; }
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
.cards button:focus-visible { outline: 2px solid var(--ring); outline-offset: 3px; }
.cards img { display: block; width: 5.25rem; max-width: 100%; height: auto; border-radius: 4.76% / 3.41%; background: var(--rule); }
.cards.two img { width: 4rem; }
.facts { display: grid; gap: .5rem; margin: 0; }
.facts > div { display: grid; grid-template-columns: 5.5rem 1fr; gap: .75rem; align-items: baseline; }
.facts dt { font-weight: 700; font-size: .9375rem; }
.facts dd { margin: 0; }
@media (max-width: 420px) {
  .facts > div { grid-template-columns: 1fr; gap: .1rem; }
}
.panel h4 { position: relative; margin: 26px 0 4px; font: 800 1.3rem/1.2 var(--display); letter-spacing: 0; }
.panel h4::before {
  content: ""; position: absolute; top: .25em; left: calc(-1 * (var(--g) / 2 + var(--gap)) - 7px);
  width: 14px; height: 14px; border-radius: 50%; background: var(--sheet); box-shadow: inset 0 0 0 3px var(--ink);
}
.panel p, .panel ul { margin: 0; max-width: 70ch; font-size: 1.0625rem; line-height: 1.6; }
.panel p + p, .panel p + ul, .panel ul + p { margin-top: .5rem; }
.panel ul { display: grid; gap: .5rem; padding-left: 1.125rem; }
.ph { font-style: italic; color: var(--muted); }
.arch {
  display: inline-flex; align-items: center; min-height: 44px; margin-top: 26px; padding: .55rem 22px;
  border-radius: 999px; background: var(--ink); color: var(--sheet); font-weight: 700; text-decoration: none;
}
.text > .arch { justify-self: start; }
/* The arrow on a link that leaves the site: drawn, not the ↗ character, which iPhones show as a blue emoji
   and other fonts draw too thin. It takes the button's text color. */
.arch .go { width: 1.05em; height: 1.05em; margin-left: .5em; flex: none; }
@media (hover: hover) {
  .arch:hover { background: var(--coral); color: var(--navy); }
}
.arch:focus-visible { outline: 2px solid var(--ring); outline-offset: 3px; border-radius: 999px; }
@media (min-width: 48rem) {
  .panel-body { grid-template-columns: repeat(11, minmax(0, 1fr)); column-gap: var(--cg); padding-top: 6px; }
  .text { display: block; grid-column: 1 / 7; grid-row: 1; }
  .cards, .cards.two { grid-column: 8 / 12; grid-row: 1; flex-direction: column; gap: .75rem; }
  .cards img, .cards.two img { width: 13rem; }
  .facts { margin-top: 2px; }
  .panel h4::before { left: calc(9.25px - var(--g) - var(--gap) - 7px); }  /* under the first symbol: half of 15px x .95 x 1.3 */
}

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
.zoom::backdrop { background: rgb(29 42 74 / .94); }
.zoom-box { display: grid; justify-items: center; gap: .75rem; margin: 0 auto auto; padding: .5rem 0; }
/* The picture is as wide as the screen allows (92vw, at most 30rem), but on a short screen it gets narrower, so
   that the picture and its buttons fit the visible height (dvh) with no scrolling. Its height follows its width
   (488 by 680), so it is never cropped or stretched. The second width is ignored where dvh is not understood. */
.zoom img {
  display: block; width: min(92vw, 30rem); height: auto; aspect-ratio: auto 488 / 680;
  width: min(92vw, 30rem, max(6rem, calc((100dvh - 1rem - var(--tools) * (44px + .75rem) - max(0, var(--tools) - 2) * .5rem) * 488 / 680)));
  border-radius: 4.76% / 3.41%; background: color-mix(in srgb, var(--cream) 20%, var(--navy));
}
/* Close always has the mustard outline, not only while it has focus, so it still has it after Flip is pressed. */
.zoom-close {
  min-height: 44px; padding: 0 1.5rem; border: 0; border-radius: 999px; cursor: pointer;
  background: var(--cream); color: var(--navy); font: 700 1rem/1 var(--body);
  outline: 2px solid var(--mustard); outline-offset: 2px;
}
/* The page behind does not scroll while the overlay is open; the gutter keeps it from shifting sideways. */
html.zooming { overflow: hidden; scrollbar-gutter: stable; }
.foot { max-width: 70ch; margin-top: 56px; padding: 20px 0 40px; border-top: 3px solid var(--ink); font-size: .8125rem; }
.foot p { margin: 0 0 .5rem; }
@media (min-width: 48rem) {
  .foot { max-width: none; display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); column-gap: var(--cg); }
  .foot p { grid-column: 1 / 8; }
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
<meta name="theme-color" content="#1D2A4A">
<title>{title}</title>{tags}
<link rel="icon" href="/decks/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/decks/favicon-32.png" type="image/png" sizes="32x32">
<link rel="apple-touch-icon" href="/decks/apple-touch-icon.png">
<link rel="preload" href="/decks/fonts/eb-garamond/latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/decks/fonts/atkinson-hyperlegible-next/latin.woff2" as="font" type="font/woff2" crossorigin>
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


FONTS = Path(__file__).resolve().parent / "fonts"


def glyphs(css_file, prefix, names):
    """The CSS rules that draw the named symbols, read from the font's own stylesheet (fonts/mana/mana.css,
    fonts/keyrune/keyrune.css), as {name: rule}. A name the font has no symbol for is left out."""
    css = (FONTS / css_file).read_text(encoding="utf-8")
    found = {}
    for name in names:
        m = re.search(r"\." + prefix + "-" + re.escape(name) + r'::?before\s*\{\s*content:\s*"(\\[0-9a-fA-F]+)";', css)
        if m:
            found[name] = f'.{prefix}-{name}::before {{ content: "{m[1]}"; }}'
    return found


MANA_CSS = "\n".join(glyphs("mana/mana.css", "ms", "wubrg").values()) + "\n"
# The mana symbols written in braces in the deck explanations (see mana_symbols): numbers, X and C, in the
# gray of the cards' own generic symbol. The constructed decks page only, so the precon page stays as it is.
TEXT_MANA_CSS = "\n".join(glyphs("mana/mana.css", "ms", [str(n) for n in range(21)] + ["x", "c"]).values()) + """
.ms-cost.ms-c, .ms-cost.ms-x""" + "".join(f", .ms-cost.ms-{n}" for n in range(21)) + """ { background: #CAC5C0; color: var(--navy); }
/* In running text, a symbol's circle is about as tall as a capital letter, and sits on the line with the words;
   the number or letter inside is drawn a little smaller than in the deck rows' symbols. */
.panel p .ms-cost, .panel li .ms-cost { font-size: .6em; width: 1.56em; height: 1.56em; line-height: 1.63em; margin: 0 .07em; vertical-align: 0; }
"""


def shelf_html(anchor, label, items, symbol=""):
    """One shelf of decks under its label: a set on the precon page, a bracket on the other.

    symbol is the set's Keyrune class (precon page only, and only for a set Keyrune has a symbol for).
    """
    symbol_html = f'<i class="ss {symbol}" aria-hidden="true"></i>' if symbol else ""
    n = len(items)
    return f"""
    <section class="set" aria-labelledby="{anchor}">
      <h2 id="{anchor}">{symbol_html}<span class="set-name">{label}</span><span class="set-count">{n} deck{"" if n == 1 else "s"}</span></h2>
      <div class="decks">{"".join(items)}
      </div>
    </section>"""


def precons_page(src, out, decks):
    try:
        descriptions = load_descriptions(Path(src).parent / "descriptions", decks, optional=(CHOOSING,))
    except DescriptionError as err:
        sys.exit(f"Nothing written. {err}")
    sets = [(k, list(g)) for k, g in groupby(decks, key=lambda d: (d["set_code"], d["set_name"]))]
    # A set heading gets its set symbol where Keyrune has one; a set it has no symbol for goes without.
    symbols = glyphs("keyrune/keyrune.css", "ss", [code for (code, _), _ in sets])
    parts = []
    for (code, set_name), group in sets:
        items = [deck_html(d, descriptions.get(d["name"])) for d in group]
        parts.append(shelf_html(f"set-{code}", e(set_name), items, symbol=f"ss-{code}" if code in symbols else ""))
    header = ('\n      <p class="lede">Unmodified preconstructed Commander decks, designed and sold by Wizards of'
              " the Coast, grouped by set. Tap a deck to see more about it."
              ' <span class="ai">These deck descriptions were written by AI.</span></p>')
    page = page_html(PRECONS_TITLE, header, parts, CSS + CARD_CSS + MANA_CSS + "\n".join(symbols.values()) + "\n",
                     DECK_SCRIPT,
                     (PRECONS_DESCRIPTION, SITE_URL + "precons/"))
    Path(out).write_text(page, encoding="utf-8")
    print(f"{len(decks)} decks in {len(sets)} sets, {len(descriptions)} with a real description"
          f" -> {out} ({len(page):,} characters)")
    report_pictures()


# ---- The constructed decks page ----

DECKS_CSS = """
.tags { flex-direction: column; }
.links { display: flex; flex-wrap: wrap; gap: .625rem; margin-top: 26px; }
.links .arch { margin-top: 0; }
.nw { white-space: nowrap; }
/* A footnote is about three-quarters the size of the text above it. The size is set on its paragraphs, because .panel p
   sets theirs. */
.footnote { margin-top: 22px; }
.panel .footnote p { font-size: .83rem; }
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


# Only the Constructed Decks page has this, so the precon page is unchanged. DECK_SCRIPT's click handler opens
# the overlay first; this one runs after it, and for a link to one of the site's own pictures hides the
# "View on Scryfall" button and leaves room for Close alone.
PICTURE_SCRIPT = """
  <script>
    document.addEventListener("click", function (ev) {
      var link = ev.target.closest && ev.target.closest("a[data-picture]");
      if (!link || !ev.defaultPrevented) return;
      var zoom = document.getElementById("zoom");
      zoom.querySelector(".zoom-scry").hidden = true;
      zoom.style.setProperty("--tools", 1);
    });
  </script>"""


# An explanation's overlay (see EXPLANATIONS_FILE), only on the Custom Decks page, and only when an entry
# links to one. It has the card overlay's navy and its buttons, with the text on a sheet of its own, edged in
# coral, in the middle of the screen. When a long one doesn't fit, its text scrolls and the buttons stay in view. The link's dotted line tells it apart from a card's.
EXPLAIN_CSS = """
a[data-explain] { text-decoration-style: dotted; text-decoration-thickness: 2px; }
.explain .zoom-box { display: flex; flex-direction: column; align-items: center; width: min(100%, 36rem); max-height: 100%; margin: auto; padding: 1rem; }
.explain .zoom-box > * { flex: none; }
.explain .explain-sheet { flex: 0 1 auto; min-height: 0; overflow-y: auto; overscroll-behavior: contain; }
.explain-sheet { width: 100%; margin-bottom: .25rem; padding: 1.25rem 1.5rem 1.5rem; border: 4px solid var(--coral); border-radius: 20px; background: var(--sheet); color: var(--ink); }
.explain-sheet h2 { margin: 0 0 .375rem; font: 800 1.625rem/1.2 var(--display); letter-spacing: -0.005em; }
.explain-sheet p, .explain-sheet ul { margin: 0; font-size: 1.0625rem; line-height: 1.6; }
.explain-sheet p + p, .explain-sheet p + ul, .explain-sheet ul + p { margin-top: .75rem; }
.explain-sheet ul { display: grid; gap: .5rem; padding-left: 1.125rem; }
.explain-sheet .ms-cost { font-size: .6em; width: 1.56em; height: 1.56em; line-height: 1.63em; margin: 0 .07em; vertical-align: 0; }
"""
EXPLAIN_SCRIPT = """
  <dialog class="zoom explain" id="explain" aria-labelledby="explain-title">
    <div class="zoom-box">
      <div class="explain-sheet"><h2 id="explain-title"></h2><div class="explain-text"></div></div>
      <a class="zoom-scry" target="_blank" rel="noopener" hidden></a>
      <button type="button" class="zoom-close" autofocus>Close</button>
    </div>
  </dialog>
  <script>
    (function () {
      var explain = document.getElementById("explain");
      var more = explain.querySelector(".zoom-scry");
      var opener = null;
      // An ordinary left click on an explanation's link shows it. Any other click goes to its "More:" page.
      document.addEventListener("click", function (ev) {
        var link = ev.target.closest && ev.target.closest("a[data-explain]");
        if (!link || ev.defaultPrevented || ev.button !== 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
        ev.preventDefault();
        var text = document.getElementById("explain-" + link.getAttribute("data-explain"));
        explain.querySelector("h2").textContent = text.getAttribute("data-title");
        explain.querySelector(".explain-text").replaceChildren(text.content.cloneNode(true));
        more.hidden = !text.hasAttribute("data-site");
        more.textContent = "More on " + text.getAttribute("data-site");
        more.setAttribute("href", link.getAttribute("href"));
        opener = link;
        document.documentElement.classList.add("zooming");
        explain.showModal();
        explain.querySelector(".explain-sheet").scrollTop = 0;  // the last one may have been left scrolled down
      });
      // Close, or anywhere that is not the text or the other button, closes it. So does Escape.
      explain.addEventListener("click", function (ev) {
        if (!ev.target.closest(".explain-sheet, .zoom-scry")) explain.close();
      });
      explain.addEventListener("close", function () {
        document.documentElement.classList.remove("zooming");
        if (opener) { opener.focus({ preventScroll: true }); opener = null; }
      });
      // A card opened from an explanation shows over it, and closing the card goes back to the explanation, so
      // the page behind still must not scroll.
      document.getElementById("zoom").addEventListener("close", function () {
        if (explain.open) document.documentElement.classList.add("zooming");
      });
    })();
  </script>"""


def explain_html():
    """The explanations the page links to, each in a template of its own, then their overlay; nothing if it links none."""
    if not explained:
        return ""
    out = []
    for name in explained:
        x = explanations[name]
        host = re.sub(r"^https://(?:www\.)?([^/]+).*$", r"\1", x["more"])
        site = f' data-site="{e(MORE_SITES.get(host, host))}"' if host else ""
        out.append(f'\n  <template id="explain-{name}" data-title="{e(x["title"])}"{site}>{x["html"]}</template>')
    return "".join(out) + EXPLAIN_SCRIPT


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
        "Weaknesses": placeholder_list("A card or situation that gives this deck trouble.",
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
    body = "".join(f"\n          <h4>{e(s)}</h4>\n          {sections[s]}"
                   for s in DECK_SECTIONS + (SIDEBOARD, MATH) if s in sections)
    if FOOTNOTE in sections:
        body += f'\n          <div class="footnote">{sections[FOOTNOTE]}</div>'
    arrow = '<svg class="go" aria-hidden="true" viewBox="0 0 16 16"><path d="M4.5 11.5 11.5 4.5M5.5 4.5h6v6" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>'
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
    global explanations
    try:
        explanations = load_explanations()
        descriptions = load_descriptions(Path(src).parent / "descriptions", decks, DECK_SECTIONS, DECK_FIELDS,
                                         tsv=src, example="splinter-group.md", optional=(SIDEBOARD, MATH, FOOTNOTE))
    except DescriptionError as err:
        sys.exit(f"Nothing written. {err}")
    for d in decks:
        desc = descriptions.get(d["name"])
        if not desc:
            continue
        where = Path(src).parent / "descriptions" / f"{slug(d['name'])}.md"
        cards = d.get("sideboard", "").strip()
        if "<ul>" in desc["sections"].get(MATH, ""):
            sys.exit(f'Nothing written. {where}: "## {MATH}" takes paragraphs and $$ formula lines, not bullets.')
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
                     " A bracket is 1 to 5, or empty if none is set yet.")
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
        parts.append(shelf_html(f"bracket-{bracket or 'none'}", label, items))
    header = ('\n      <p class="lede">Commander decks I&#8217;ve designed and built myself, grouped by bracket from'
              " most casual to most powerful. Tap a deck to see more about it.</p>")
    page = page_html(CONSTRUCTED_TITLE, header, parts, CSS + CARD_CSS + MANA_CSS + TEXT_MANA_CSS + DECKS_CSS
                     + (EXPLAIN_CSS if explained else ""), DECK_SCRIPT + PICTURE_SCRIPT + explain_html(),
                     (CONSTRUCTED_DESCRIPTION, SITE_URL + "constructed/"))
    Path(out).write_text(page, encoding="utf-8")
    print(f"{len(decks)} decks in {len(order)} brackets, {len(descriptions)} with a real explanation"
          f" -> {out} ({len(page):,} characters)")
    unused = [n for n in explanations if n not in explained]
    print(f"Rules and terms explained on the page: {len(explained)}"
          + (f"; in {EXPLANATIONS_FILE.name} but not linked: {', '.join(unused)}" if unused else ""))
    report_pictures()


# ---- The top page, linking both ----
#
# python3 build.py --home index.html makes the page at the top of the site,
# robmills2.github.io/decks/, with one link to each of the other two pages.
# It reads no deck list, so it changes only when this script does.

HOME_CSS = """
/* The two links: lines of the key, each over its own colored line, like the set headings. */
.sites { display: grid; margin-top: 18px; }
.site {
  display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; column-gap: 16px;
  padding: 26px 0 18px; border-bottom: 3px solid var(--coral); color: var(--ink); text-decoration: none;
}
.site + .site { border-bottom-color: var(--mustard); }
@media (hover: hover) {
  .site:hover { background: color-mix(in srgb, var(--ink) 5%, var(--sheet)); }
  .site:hover .site-name { text-decoration: underline 2px; text-underline-offset: .12em; }
}
.site:focus-visible { outline: 2px solid var(--ring); outline-offset: 2px; border-radius: 0; }
.site-name { font: 800 clamp(1.75rem, 1.2rem + 2.4vw, 2.75rem)/1.05 var(--display); letter-spacing: -0.01em; }
.site .chev { grid-column: 2; grid-row: 1; width: 28px; height: 28px; transform: rotate(-90deg); }
@media (min-width: 48rem) {
  .sites { grid-template-columns: repeat(12, minmax(0, 1fr)); column-gap: var(--cg); margin-top: 24px; }
  .site { grid-column: span 6; padding-top: 40px; }
}
"""

HOME_LINKS = (
    ("precons/", "Preconstructed Decks"),
    ("constructed/", "Custom Decks"),
)


def home_page(out):
    items = "".join(
        f'\n      <a class="site" href="{href}"><span class="site-name">{name}</span>{CHEVRON}</a>'
        for href, name in HOME_LINKS)
    header = ('\n      <p class="lede">My Commander decks, in two lists: preconstructed decks as they came out of'
              " the box, and custom decks I&#8217;ve designed and built myself.</p>"
              '\n      <p class="lede">If we&#8217;re playing together, you&#8217;re welcome to borrow any deck here,'
              " as long as I&#8217;m not planning to play it myself.</p>")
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
