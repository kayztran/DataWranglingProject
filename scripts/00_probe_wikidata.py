"""Probe: how many Wikidata items carry a MoMA work ID (P2014)?

Used once to decide whether the main pull can run as a single query.
"""
import json, urllib.parse, urllib.request

ENDPOINT = "https://query.wikidata.org/sparql"
UA = "MoMA-Met-TagAlignment/1.0 (university data-wrangling coursework; non-commercial research)"

QUERY = """
SELECT (COUNT(DISTINCT ?item) AS ?items) (COUNT(DISTINCT ?moma_id) AS ?ids) WHERE {
  ?item wdt:P2014 ?moma_id .
}
"""

def run(query):
    url = ENDPOINT + "?" + urllib.parse.urlencode({"query": query, "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)

if __name__ == "__main__":
    out = run(QUERY)
    b = out["results"]["bindings"][0]
    print("items with P2014:", b["items"]["value"])
    print("distinct MoMA ids:", b["ids"]["value"])
