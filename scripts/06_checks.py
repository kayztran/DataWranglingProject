"""Step 4: checks and report for moma_ai_tags.csv.

Verifies the row count and the tag spellings, then prints the summary numbers:
coverage, counts by tag_source, the 20 most common tags, every painting
carrying a death-related tag, and 30 random tagged paintings with their
moma.org links for spot-checking.

Usage: python3 -I scripts/06_checks.py [random_seed]
"""
import collections, csv, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
MORBID = ["Skulls", "Skeletons", "Death", "Funerals", "Burials", "Tombs", "Mourning"]


def read(name):
    with open(os.path.join(PROJ, name), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 20261130
    paintings = read("moma_to_tag.csv")
    tags_rows = read("moma_ai_tags.csv")
    ctx = {r["object_id"]: r for r in read("moma_wikidata_context.csv")}
    bank_rows = read("met_tag_list.csv")
    bank = {r["tags"].strip() for r in bank_rows}
    title = {r["object_id"]: r["title"] for r in paintings}

    print("=" * 72)
    print("CHECKS")
    print("=" * 72)
    want = [p["object_id"].strip() for p in paintings]
    got = [r["object_id"] for r in tags_rows]
    print(f"rows in moma_ai_tags.csv ......... {len(tags_rows)} "
          f"({'OK' if len(tags_rows) == 2225 else 'EXPECTED 2225'})")
    print(f"one row per object_id, same order  {'OK' if got == want else 'MISMATCH'}")
    print(f"duplicate object_ids ............. {len(got) - len(set(got))}")

    unknown = collections.Counter()
    for r in tags_rows:
        for t in r["tags"].split("|"):
            if t and t not in bank:
                unknown[t] += 1
    if unknown:
        print("TAGS NOT IN met_tag_list.csv:")
        for t, n in unknown.most_common():
            print(f"   {t!r} x{n}")
    else:
        print("every tag appears exactly in met_tag_list.csv  OK")

    missing_bank = [t for t in MORBID if t not in bank]
    if missing_bank:
        print(f"note: not in the Met tag bank, so never assignable: "
              f"{', '.join(missing_bank)}")

    print()
    print("=" * 72)
    print("REPORT")
    print("=" * 72)
    found = sum(1 for r in tags_rows if ctx.get(r["object_id"], {}).get("wikidata_qid"))
    with_depicts = sum(1 for r in tags_rows if ctx.get(r["object_id"], {}).get("depicts_qids"))
    with_summary = sum(1 for r in tags_rows if ctx.get(r["object_id"], {}).get("wikipedia_summary"))
    tagged = [r for r in tags_rows if r["tags"]]
    print(f"paintings in moma_to_tag.csv ............. {len(paintings)}")
    print(f"found on Wikidata ........................ {found} "
          f"({found / len(paintings):.0%})")
    print(f"  ... of those, with a 'depicts' statement {with_depicts}")
    print(f"  ... with an English Wikipedia summary ... {with_summary}")
    print(f"paintings that got >=1 tag ............... {len(tagged)} "
          f"({len(tagged) / len(paintings):.0%})")
    print(f"paintings left blank ..................... {len(tags_rows) - len(tagged)}")
    print()
    src = collections.Counter(r["tag_source"] for r in tags_rows)
    print("by tag_source:")
    for k in ["wikidata_depicts", "ai", ""]:
        print(f"  {k or '(blank, no tags)':<18} {src.get(k, 0)}")
    n_tags = sum(len(r["tags"].split("|")) for r in tagged)
    print(f"total tag assignments .................... {n_tags}")
    print(f"average tags per tagged painting ......... {n_tags / len(tagged):.2f}")
    print()
    counts = collections.Counter()
    for r in tagged:
        counts.update(r["tags"].split("|"))
    print(f"distinct tags used ....................... {len(counts)} "
          f"of {len(bank)} in the bank")
    print()
    print("20 most common tags:")
    for i, (t, n) in enumerate(counts.most_common(20), 1):
        print(f"  {i:2}. {t:<22} {n}")

    print()
    print("-" * 72)
    print("every painting tagged with a death-related tag")
    print("-" * 72)
    hits = [r for r in tags_rows
            if any(t in MORBID for t in r["tags"].split("|"))]
    for r in sorted(hits, key=lambda r: r["object_id"]):
        print(f"  {r['object_id']}  {title[r['object_id']][:52]:<52} "
              f"{r['tags']}")
    print(f"  ({len(hits)} paintings)")
    per = collections.Counter(t for r in hits for t in r["tags"].split("|") if t in MORBID)
    print("  by tag: " + ", ".join(f"{t} {n}" for t, n in per.most_common()))

    print()
    print("-" * 72)
    print("30 random tagged paintings to spot-check against the images")
    print("-" * 72)
    rnd = random.Random(seed)
    for r in rnd.sample(tagged, 30):
        oid = r["object_id"]
        print(f"  {title[oid][:46]:<46} {r['tags'][:46]:<46} "
              f"https://www.moma.org/collection/works/{oid}")


if __name__ == "__main__":
    sys.exit(main())
