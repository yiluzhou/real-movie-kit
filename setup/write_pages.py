"""Writes the pages for people out of the lists for agents: resources/*.md out of resources/catalog.json, CREDITS.md out of resources/sources.json.

    python setup/write_pages.py            after every change of one of the two lists
    python setup/write_pages.py check      only says what is wrong in them (used by the tests)
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ABOUT = dict(
    story=("Story, script, rhythm", "Writing and planning a film, and learning from other films."),
    camera=("Camera and lens", "Real lenses, recorded camera movement, film grammar."),
    light=("Light", "Skies, lamps, light in real units, renderers for difficult light."),
    look=("Look: colour, film stock, grain", "What happens to the light between the scene and the finished picture."),
    things=("Things and surfaces", "Objects, scans, materials, and tools that make them."),
    places=("Places", "Rooms, streets, towns, landscapes."),
    nature=("Nature", "Plants, water, clouds, fire, weather."),
    people=("People", "Bodies, clothes, movement, cloth and hair."),
    animals=("Animals", "Animals, their movement, fur, flocks."),
    footage=("Real footage", "Filmed clips and photos: find the camera, distances, cut out, repair, places out of photos, free archives."),
    audio=("Sound", "Recorded sounds, voices, music, rooms, mixing, checking."),
    edit=("Editing and export", "Cutting, titles, subtitles, colour tags, loudness."),
    graphics=("Graphics films", "Explaining films, maps, moving words, launch films, living stills: drawn by code."),
    publish=("Publishing", "Upright versions, covers, what comes after the film."),
    check=("Checking", "Measuring quality, finding faults, comparing with reality."),
    render=("Rendering", "Renderers, noise filters, farms."),
    browser=("Browser graphics", "Three.js and WebGPU for film pictures."),
    agents=("Agents", "Skills, MCP servers, benchmarks and films made by agents, with their source."),
)
ABOUT["ai-video"] = ("AI video models", "Open models that make or change moving pictures, and how they can be steered.")
WORDS = dict(use="**use**", watch="watch", avoid="avoid")
WORDS["try"] = "try"


def load(name):
    with open(os.path.join(ROOT, "resources", name), encoding="utf-8") as f:
        return json.load(f)


def cell(text):
    return str(text).replace("|", "/").replace("\n", " ").strip()


def problems(C, S):
    bad = []
    for e in C:
        for k in ("id", "name", "url", "category", "what", "use_for", "licence", "commercial", "verdict", "why", "checked"):
            if not e.get(k):
                bad.append("%s: %s is empty" % (e.get("id"), k))
        if e.get("category") not in ABOUT:
            bad.append("%s: unknown category %s" % (e.get("id"), e.get("category")))
        if e.get("verdict") not in WORDS:
            bad.append("%s: verdict %s" % (e.get("id"), e.get("verdict")))
        if not re.match(r"https?://", e.get("url", "")):
            bad.append("%s: address %s" % (e.get("id"), e.get("url")))
    for what, L in (("catalog", C), ("sources", S)):
        ids = [e["id"] for e in L]
        bad += ["%s: twice %s" % (what, i) for i in sorted({i for i in ids if ids.count(i) > 1})]
    for s in S:
        for k in ("id", "name", "by", "licence", "took"):
            if not s.get(k):
                bad.append("source %s: %s is empty" % (s.get("id"), k))
    return bad


def pages(C):
    out = {}
    for k, (title, about) in ABOUT.items():
        rows = [e for e in C if e["category"] == k]
        if not rows:
            continue
        t = ["# %s: outside projects" % title, "", about + " Nothing of it is in this kit; every entry was looked up on its makers' page on the day given in `catalog.json`. Read the licence yourself before you use something: they change.", "",
             "`use` clearly good, licence clean. `try` promising, not proven by us. `watch` not ready, or a condition to know. `avoid` people find it and should know why not.", "", "| project | use it for | licence | size, needs | verdict |", "|---|---|---|---|---|"]
        for e in rows:
            kit = "" if e.get("kit") in ("", "listed", None) else "<br>*in this kit: %s*" % cell(e["kit"])
            com = "" if e["commercial"] == "yes" else "; commercial use: %s" % cell(e["commercial"])
            t.append("| **[%s](%s)**<br>%s%s | %s | %s%s | %s | %s: %s |" % (cell(e["name"]), e["url"], cell(e["what"]), kit, cell(e["use_for"]) if e["use_for"] != "-" else "", cell(e["licence"]), com,
                     "; ".join(q for q in (cell(e.get("size", "")), cell(e.get("needs", "")), cell(e.get("latest", ""))) if q and q != "-"), WORDS[e["verdict"]], cell(e["why"])))
        out[k] = "\n".join(t) + "\n"
    n = {k: sum(e["category"] == k for e in C) for k in out}
    t = ["# Outside projects by category", "", "%d projects, models, libraries and texts that help to make films of every kind, collected and checked in December 2026 and January 2027. For agents: `python kit.py find WORDS` searches them together with the tools of the kit; the data is in [catalog.json](catalog.json)." % len(C), "", "| category | entries | of them `use` |", "|---|---|---|"]
    t += ["| [%s](%s.md) | %d | %d |" % (ABOUT[k][0], k, n[k], sum(e["category"] == k and e["verdict"] == "use" for e in C)) for k in out]
    out["README"] = "\n".join(t) + "\n"
    return out


def credits(S):
    t = ["# Who made what this kit stands on", "", "This kit was written by Claude for its user. A large part of what it knows was learned from other people. Everyone whose code, numbers or ideas went into it stands here; what is fetched at setup stands in `setup/downloads.json` with its licence. If something is missing or wrong: please open an issue.", "",
         "Licences: **adapted code** keeps its makers' notice at the top of the file. From projects **without a licence** only ideas were taken and told in our own words.", ""]
    groups = [("Programs, models and data that the kit uses", "program"), ("Projects whose code or method was adapted", "method"), ("Articles, posts and pages", "text"), ("Other", "")]
    for title, kind in groups:
        rows = [s for s in S if s.get("kind", "") == kind]
        if not rows:
            continue
        t += ["## " + title, "", "| source | by | licence | what we took |", "|---|---|---|---|"]
        for s in sorted(rows, key=lambda q: q["name"].lower()):
            name = "[%s](%s)" % (cell(s["name"]), s["url"]) if s.get("url") else cell(s["name"])
            used = s.get("used_in") or []
            t.append("| %s | %s | %s | %s%s |" % (name, cell(s["by"]), cell(s["licence"]), cell(s["took"]), " (`%s`)" % "`, `".join(q.split("/")[-1] for q in used[:6]) if used else ""))
        t.append("")
    return "\n".join(t)


def main():
    C = load("catalog.json")
    S = load("sources.json") if os.path.exists(os.path.join(ROOT, "resources", "sources.json")) else []
    bad = problems(C, S)
    for b in bad:
        print("BAD", b)
    if "check" in sys.argv[1:]:
        print("WRONG" if bad else "ALL RIGHT")
        sys.exit(1 if bad else 0)
    for k, text in pages(C).items():
        with open(os.path.join(ROOT, "resources", k + ".md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    if S:
        with open(os.path.join(ROOT, "CREDITS.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(credits(S))
    print("%d projects, %d sources, %d problems" % (len(C), len(S), len(bad)))


if __name__ == "__main__":
    main()
