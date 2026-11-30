"""Step 3: merge the hand-made tag decisions with the depicts matches and write
moma_ai_tags.csv.

Inputs
  moma_to_tag.csv                 - the 2,225 paintings, in order
  met_tag_list.csv                - the allowed vocabulary
  raw/auto_depicts_tags.csv       - tags matched from Wikidata "depicts" (code)
  raw/decisions/batch_*.tsv       - the hand review: object_id, tags, evidence
                                    (one line per painting that was given tags;
                                    a painting with no line was reviewed and
                                    judged to have no clear tag)

tag_source is derived, not typed by hand:
  "wikidata_depicts" - every tag came from the depicts rule
  "ai"               - at least one tag came from the reviewer's judgement
  ""                 - no tags

Every tag is checked against met_tag_list.csv; unknown spellings are reported
and dropped rather than written out.

Usage: python3 -I scripts/05_write_tags.py
"""
import csv, glob, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)

OUT = os.path.join(PROJ, "moma_ai_tags.csv")


def load_bank():
    with open(os.path.join(PROJ, "met_tag_list.csv"), newline="", encoding="utf-8") as fh:
        return {r["tags"].strip() for r in csv.DictReader(fh)}


def load_auto():
    out = {}
    with open(os.path.join(PROJ, "raw", "auto_depicts_tags.csv"), newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            out[r["object_id"]] = (
                [t for t in r["auto_tags"].split("|") if t], r["auto_evidence"])
    return out


def load_decisions():
    out, dupes = {}, []
    for path in sorted(glob.glob(os.path.join(PROJ, "raw", "decisions", "batch_*.tsv"))):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.rstrip("\n")
                if not line.strip():
                    continue
                parts = line.split("\t")
                oid = parts[0].strip()
                tags = [t.strip() for t in (parts[1] if len(parts) > 1 else "").split("|") if t.strip()]
                ev = parts[2].strip() if len(parts) > 2 else ""
                if oid in out:
                    dupes.append(oid)
                out[oid] = (tags, ev)
    if dupes:
        print(f"WARNING: {len(dupes)} object_id(s) appear in more than one "
              f"decision file: {sorted(set(dupes))[:10]}", flush=True)
    return out


def main():
    bank = load_bank()
    auto = load_auto()
    manual = load_decisions()
    with open(os.path.join(PROJ, "moma_to_tag.csv"), newline="", encoding="utf-8") as fh:
        paintings = list(csv.DictReader(fh))

    bad = {}
    rows = []
    for p in paintings:
        oid = p["object_id"].strip()
        auto_tags, auto_ev = auto.get(oid, ([], ""))
        man_tags, man_ev = manual.get(oid, ([], ""))

        chosen = man_tags if man_tags else auto_tags
        # drop anything not spelled exactly as in the Met bank
        clean = []
        for t in chosen:
            if t in bank:
                if t not in clean:
                    clean.append(t)
            else:
                bad.setdefault(t, []).append(oid)

        if not clean:
            source, evidence = "", ""
        elif man_tags:
            extra = [t for t in clean if t not in auto_tags]
            source = "ai" if extra else "wikidata_depicts"
            evidence = man_ev
            if auto_tags and extra:
                kept = [t for t in clean if t in auto_tags]
                if kept:
                    evidence = f"{man_ev}; from depicts: {'|'.join(kept)}"
        else:
            source, evidence = "wikidata_depicts", auto_ev

        rows.append({"object_id": oid, "tags": "|".join(clean),
                     "tag_source": source, "evidence": evidence})

    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["object_id", "tags", "tag_source", "evidence"])
        w.writeheader()
        w.writerows(rows)

    if bad:
        print("TAGS NOT IN met_tag_list.csv (dropped):", flush=True)
        for t, ids in sorted(bad.items()):
            print(f"  {t!r} on {len(ids)} painting(s): {ids[:5]}", flush=True)
    else:
        print("every tag matches met_tag_list.csv exactly", flush=True)
    print(f"wrote {OUT} ({len(rows)} rows)", flush=True)


if __name__ == "__main__":
    sys.exit(main())
