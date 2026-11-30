"""Step 1b: parse the raw SPARQL results and add Wikipedia summaries.

Reads raw/wikidata_*.json from step 1a, keeps one row per MoMA object_id, and
for every painting that has an English Wikipedia article fetches the short
summary from the Wikipedia REST API (/api/rest_v1/page/summary/<title>).

Writes moma_wikidata_context.csv with one row per painting in moma_to_tag.csv:
  object_id, wikidata_qid, depicts_qids, depicts_labels, description,
  wikipedia_summary
Paintings that are not on Wikidata get blanks.

Summaries are cached in raw/wikipedia_summaries.json so a rerun does not
re-request pages it already has.

Usage: python3 -I scripts/02_fetch_wikipedia.py
"""
import csv, glob, json, os, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
RAW = os.path.join(PROJ, "raw")
CACHE = os.path.join(RAW, "wikipedia_summaries.json")

UA = ("MoMA-Met-TagAlignment/1.0 (university data-wrangling coursework; "
      "non-commercial research; batched, rate-limited requests)")
PAUSE = 1.5          # polite gap between Wikipedia REST calls
MAX_ATTEMPTS = 8


def val(binding, key):
    return binding.get(key, {}).get("value", "")


def load_sparql():
    """object_id -> {qid, depicts_qids, depicts_labels, description, article}"""
    out = {}
    files = sorted(glob.glob(os.path.join(RAW, "wikidata_*.json")))
    if not files:
        sys.exit("no raw/wikidata_*.json found - run scripts/01_fetch_wikidata.py first")
    for path in files:
        res = json.load(open(path, encoding="utf-8"))
        for b in res["results"]["bindings"]:
            oid = val(b, "moma_id").strip()
            if not oid:
                continue
            qid = val(b, "item").rsplit("/", 1)[-1]
            pairs = [p for p in val(b, "depicts").split("||") if p and "=" in p]
            qids, labels = [], []
            for p in pairs:
                q, _, lab = p.partition("=")
                if q not in qids:
                    qids.append(q)
                    labels.append(lab)
            article = val(b, "article")
            title = urllib.parse.unquote(article.rsplit("/", 1)[-1]).replace("_", " ") if article else ""
            row = {"wikidata_qid": qid,
                   "depicts_qids": "|".join(qids),
                   "depicts_labels": "|".join(labels),
                   "description": val(b, "desc"),
                   "wikipedia_title": title}
            # If an id somehow appears twice, keep the richer row.
            prev = out.get(oid)
            if prev is None or len(row["depicts_qids"]) > len(prev["depicts_qids"]):
                out[oid] = row
    print(f"parsed {len(out)} MoMA ids from {len(files)} raw file(s)", flush=True)
    return out


def fetch_summary(title):
    url = ("https://en.wikipedia.org/api/rest_v1/page/summary/"
           + urllib.parse.quote(title.replace(" ", "_"), safe=""))
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r).get("extract", "")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return ""
            wait = int(e.headers.get("Retry-After") or 5)
            print(f"    HTTP {e.code} on {title!r}, waiting {wait}s", flush=True)
            if attempt == MAX_ATTEMPTS:
                return ""
            time.sleep(wait)
        except Exception as e:
            print(f"    {type(e).__name__} on {title!r}", flush=True)
            if attempt == MAX_ATTEMPTS:
                return ""
            time.sleep(3)
    return ""


def main():
    ctx = load_sparql()
    with open(os.path.join(PROJ, "moma_to_tag.csv"), newline="", encoding="utf-8") as fh:
        paintings = list(csv.DictReader(fh))

    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    titles = sorted({ctx[p["object_id"].strip()]["wikipedia_title"]
                     for p in paintings
                     if p["object_id"].strip() in ctx
                     and ctx[p["object_id"].strip()]["wikipedia_title"]})
    todo = [t for t in titles if t not in cache]
    print(f"{len(titles)} paintings with an English Wikipedia article; "
          f"{len(todo)} summaries to fetch", flush=True)
    for i, t in enumerate(todo, 1):
        cache[t] = fetch_summary(t)
        if i % 10 == 0 or i == len(todo):
            print(f"  {i}/{len(todo)} summaries", flush=True)
            json.dump(cache, open(CACHE, "w", encoding="utf-8"))
        time.sleep(PAUSE)
    json.dump(cache, open(CACHE, "w", encoding="utf-8"))

    out = os.path.join(PROJ, "moma_wikidata_context.csv")
    cols = ["object_id", "wikidata_qid", "depicts_qids", "depicts_labels",
            "description", "wikipedia_summary"]
    found = 0
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for p in paintings:
            oid = p["object_id"].strip()
            c = ctx.get(oid)
            if c:
                found += 1
                w.writerow({"object_id": oid,
                            "wikidata_qid": c["wikidata_qid"],
                            "depicts_qids": c["depicts_qids"],
                            "depicts_labels": c["depicts_labels"],
                            "description": c["description"],
                            "wikipedia_summary": cache.get(c["wikipedia_title"], "")})
            else:
                w.writerow({"object_id": oid, "wikidata_qid": "", "depicts_qids": "",
                            "depicts_labels": "", "description": "", "wikipedia_summary": ""})
    print(f"wrote {out} ({len(paintings)} rows, {found} found on Wikidata)", flush=True)


if __name__ == "__main__":
    sys.exit(main())
