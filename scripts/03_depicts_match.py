"""Step 2, first rule: turn Wikidata "depicts" Q-ids into Met tags.

Any depicts Q-id that equals a wikidata_id in met_tag_list.csv becomes a tag
automatically. Where two Met tag names share one Q-id (e.g. Q345 is both
"Virgin Mary" and "Madonna"), the more frequent Met spelling wins, so the
choice is deterministic.

Writes raw/auto_depicts_tags.csv: object_id, auto_tags, auto_evidence.
This is the only tag source produced by code; everything else is read and
judged by hand.

Usage: python3 -I scripts/03_depicts_match.py
"""
import csv, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)


def load_bank():
    """wikidata_id -> Met tag spelling (most frequent wins on ties)."""
    with open(os.path.join(PROJ, "met_tag_list.csv"), newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh)]
    by_qid = {}
    for r in sorted(rows, key=lambda r: -int(r["n"])):
        qid, tag = r["wikidata_id"].strip(), r["tags"].strip()
        if not qid or qid == "NA" or tag == "Tags":     # junk row in the bank
            continue
        by_qid.setdefault(qid, tag)
    return by_qid


def main():
    bank = load_bank()
    ctx_path = os.path.join(PROJ, "moma_wikidata_context.csv")
    if not os.path.exists(ctx_path):
        sys.exit("moma_wikidata_context.csv missing - run scripts/02_fetch_wikipedia.py first")
    with open(ctx_path, newline="", encoding="utf-8") as fh:
        ctx = list(csv.DictReader(fh))

    out = os.path.join(PROJ, "raw", "auto_depicts_tags.csv")
    hits = 0
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["object_id", "auto_tags", "auto_evidence"])
        for r in ctx:
            qids = [q for q in r["depicts_qids"].split("|") if q]
            labels = r["depicts_labels"].split("|")
            tags, ev = [], []
            for i, q in enumerate(qids):
                tag = bank.get(q)
                if tag and tag not in tags:
                    tags.append(tag)
                    lab = labels[i] if i < len(labels) else q
                    ev.append(f"{tag}<-depicts {lab} ({q})")
            if tags:
                hits += 1
            w.writerow([r["object_id"], "|".join(tags), "; ".join(ev)])
    print(f"wrote {out}: {hits} paintings got >=1 tag straight from depicts", flush=True)
    print(f"bank has {len(bank)} usable Q-id -> tag mappings", flush=True)


if __name__ == "__main__":
    sys.exit(main())
