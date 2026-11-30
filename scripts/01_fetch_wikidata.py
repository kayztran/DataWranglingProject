"""Step 1a: pull Wikidata context for the MoMA paintings in moma_to_tag.csv.

One SPARQL query against the official Wikidata Query Service, asking for items
that carry a MoMA work ID (P2014) and returning, per item:
  - the MoMA work ID (matches moma_to_tag.csv object_id)
  - the item's Q-id
  - its "depicts" (P180) values, as Qid=EnglishLabel pairs
  - its English description
  - its English Wikipedia article title, if any

The query is restricted to the 2,225 MoMA ids we actually need via a VALUES
block. That is one request instead of a full ~100k-row dump of every P2014
item, which matters because WDQS is currently rate-limiting to 1 request per
minute. If the single query is refused or times out, the script automatically
falls back to sequential chunks, pausing between them.

Raw responses are written to raw/ so the parsing step can be rerun offline.

Usage: python3 -I scripts/01_fetch_wikidata.py
"""
import csv, json, os, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
RAW = os.path.join(PROJ, "raw")

ENDPOINT = "https://query.wikidata.org/sparql"
# Descriptive, non-personal User-Agent, as the WDQS etiquette policy asks for.
UA = ("MoMA-Met-TagAlignment/1.0 (university data-wrangling coursework; "
      "non-commercial research; batched, rate-limited requests)")

PAUSE = 70          # seconds between requests (service allows ~1/min right now)
MAX_ATTEMPTS = 20   # per request

QUERY_TMPL = """
SELECT ?moma_id ?item ?desc ?article
       (GROUP_CONCAT(DISTINCT ?pair; separator="||") AS ?depicts)
WHERE {
  VALUES ?moma_id { %s }
  ?item wdt:P2014 ?moma_id .
  OPTIONAL {
    ?item wdt:P180 ?d .
    ?d rdfs:label ?dl .
    FILTER(LANG(?dl) = "en")
    BIND(CONCAT(STRAFTER(STR(?d), "entity/"), "=", ?dl) AS ?pair)
  }
  OPTIONAL {
    ?item schema:description ?desc .
    FILTER(LANG(?desc) = "en")
  }
  OPTIONAL {
    ?article schema:about ?item ;
             schema:isPartOf <https://en.wikipedia.org/> .
  }
}
GROUP BY ?moma_id ?item ?desc ?article
"""


def load_ids():
    path = os.path.join(PROJ, "moma_to_tag.csv")
    with open(path, newline="", encoding="utf-8") as fh:
        return [r["object_id"].strip() for r in csv.DictReader(fh)]


def post_query(query):
    """POST the query (ids make it too long for a GET URL), with backoff on 429."""
    data = urllib.parse.urlencode({"query": query, "format": "json"}).encode()
    req = urllib.request.Request(
        ENDPOINT, data=data,
        headers={"User-Agent": UA,
                 "Accept": "application/sparql-results+json",
                 "Content-Type": "application/x-www-form-urlencoded"})
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read()[:300].decode("utf-8", "replace")
            wait = PAUSE
            if e.code == 429:
                wait = int(e.headers.get("Retry-After") or PAUSE)
            print(f"  attempt {attempt}: HTTP {e.code} ({body.strip()[:140]}) "
                  f"- waiting {wait}s", flush=True)
            if attempt == MAX_ATTEMPTS:
                raise
            time.sleep(wait + 5)
        except Exception as e:                      # timeouts, connection resets
            print(f"  attempt {attempt}: {type(e).__name__}: {e} "
                  f"- waiting {PAUSE}s", flush=True)
            if attempt == MAX_ATTEMPTS:
                raise
            time.sleep(PAUSE)
    raise RuntimeError("unreachable")


def values_block(ids):
    return " ".join('"%s"' % i for i in ids)


def fetch(ids, label):
    out = os.path.join(RAW, f"wikidata_{label}.json")
    if os.path.exists(out):
        print(f"{label}: already fetched, skipping", flush=True)
        return json.load(open(out, encoding="utf-8"))
    print(f"{label}: querying {len(ids)} MoMA ids ...", flush=True)
    res = post_query(QUERY_TMPL % values_block(ids))
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh)
    n = len(res["results"]["bindings"])
    print(f"{label}: {n} rows -> {os.path.relpath(out, PROJ)}", flush=True)
    return res


def main():
    os.makedirs(RAW, exist_ok=True)
    ids = load_ids()
    print(f"{len(ids)} MoMA object_ids to look up", flush=True)
    try:
        fetch(ids, "all")
        print("done (single query)", flush=True)
        return
    except Exception as e:
        print(f"single query failed ({type(e).__name__}: {e}); "
              f"falling back to chunks", flush=True)
    size = 250
    chunks = [ids[i:i + size] for i in range(0, len(ids), size)]
    for n, chunk in enumerate(chunks, 1):
        fetch(chunk, f"chunk{n:02d}")
        if n < len(chunks):
            time.sleep(PAUSE)
    print("done (chunked)", flush=True)


if __name__ == "__main__":
    sys.exit(main())
