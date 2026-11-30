"""Step 2 preparation: lay the paintings out in batches of 50 for hand review.

Writes raw/batches/batch_NN.txt, each holding 50 paintings, one line per
painting with everything available about it:

  <object_id> | <title> | <years> | <medium> | by:<artist from the Wikidata
  description> | auto:<tags already matched from depicts> | d:<description>
  | w:<Wikipedia summary>

These files are the input a human (or Claude) reads to choose tags. No tagging
happens here - this script only arranges the evidence.

Usage: python3 -I scripts/04_make_batches.py
"""
import csv, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
OUT = os.path.join(PROJ, "raw", "batches")
SIZE = 50


def artist_from_description(desc):
    """'painting by Pablo Picasso' -> 'Pablo Picasso'. Blank if not that shape."""
    if not desc:
        return ""
    m = re.search(r"\bby ([^,]+?)(?: (?:in|from|held)\b.*)?$", desc.strip())
    if m:
        return m.group(1).strip()
    m = re.search(r"\bpainting(?: of \d{4})? ([A-Z][^,]+?) held", desc.strip())
    return m.group(1).strip() if m else ""


def clean(s, limit=None):
    s = re.sub(r"\s+", " ", (s or "")).strip()
    return s[:limit] + "..." if limit and len(s) > limit else s


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(PROJ, "moma_to_tag.csv"), newline="", encoding="utf-8") as fh:
        paintings = list(csv.DictReader(fh))
    ctx = {}
    with open(os.path.join(PROJ, "moma_wikidata_context.csv"), newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            ctx[r["object_id"]] = r
    auto = {}
    with open(os.path.join(PROJ, "raw", "auto_depicts_tags.csv"), newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            auto[r["object_id"]] = r

    nb = 0
    for start in range(0, len(paintings), SIZE):
        nb += 1
        chunk = paintings[start:start + SIZE]
        path = os.path.join(OUT, f"batch_{nb:02d}.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(f"# batch {nb}: rows {start + 1}-{start + len(chunk)} "
                     f"of {len(paintings)}\n")
            for p in chunk:
                oid = p["object_id"]
                c = ctx.get(oid, {})
                a = auto.get(oid, {})
                desc = clean(c.get("description", ""))
                artist = artist_from_description(desc)
                yrs = p["start_year"] if p["start_year"] == p["end_year"] else \
                    f"{p['start_year']}-{p['end_year']}"
                bits = [oid, clean(p["title"]) or "(no title)", yrs,
                        clean(p["medium"], 70) or "(no medium)"]
                if artist:
                    bits.append("by:" + artist)
                if a.get("auto_tags"):
                    bits.append("auto:" + a["auto_tags"])
                dl = clean(c.get("depicts_labels", ""))
                if dl:
                    bits.append("depicts:" + dl)
                if desc and not artist:
                    bits.append("d:" + desc)
                w = clean(c.get("wikipedia_summary", ""), 320)
                if w:
                    bits.append("w:" + w)
                if not c:
                    bits.append("(not on wikidata)")
                fh.write(" | ".join(bits) + "\n")
    print(f"wrote {nb} batch files of up to {SIZE} paintings to "
          f"{os.path.relpath(OUT, PROJ)}/", flush=True)


if __name__ == "__main__":
    sys.exit(main())
