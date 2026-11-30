# Tagging the MoMA paintings

How we gave the MoMA paintings subject keywords so they can be compared with
the Met paintings. Written 30 November 2026.

## The problem this solves

The Met tags each painting with subject keywords — `Skulls`, `Portraits`,
`Landscapes` — and ties each keyword to a Wikidata item. Wikidata is a free
database where every thing has an ID like `Q13147`, so two people using
different words for the same idea can still match up.

MoMA has no tags at all. Without them there is nothing to compare, so the
morbid-symbolism question cannot be asked of both museums.

So we tagged the MoMA paintings ourselves, using **only** the Met's existing
keywords. Both museums now share one vocabulary, which means a morbid share at
MoMA means the same thing as a morbid share at the Met.

AI assistance was used for this step with the instructor's approval. Claude
read each painting's details and chose its tags; the reasoning for every tag is
recorded in the `evidence` column so any of it can be checked.

## What came out of it

| File | What it holds |
|---|---|
| `moma_ai_tags.csv` | The result. 2,225 rows: `object_id`, `tags`, `tag_source`, `evidence` |
| `moma_wikidata_context.csv` | Everything we gathered first. 2,225 rows: `object_id`, `wikidata_qid`, `depicts_qids`, `depicts_labels`, `description`, `wikipedia_summary` |
| `scripts/01`–`06` | The pipeline, so the whole thing can be run again |
| `raw/` | The untouched SPARQL response, the Wikipedia cache, the 45 batch files that were read, and the 45 decision files |

Inputs, both already in this repo:

- `moma_to_tag.csv` — 2,225 MoMA paintings: `object_id`, `title`, `start_year`,
  `end_year`, `medium`. The `object_id` is MoMA's own number, so
  `https://www.moma.org/collection/works/<object_id>` opens the painting.
- `met_tag_list.csv` — the 723 allowed keywords: `tags`, `wikidata_id`, `n`,
  where `n` is how many Met paintings carry that keyword.

### The columns in `moma_ai_tags.csv`

- **`tags`** — keywords joined with `|`, e.g. `Women|Portraits|Mirrors`. Blank
  when nothing clearly fitted.
- **`tag_source`** — `wikidata_depicts` if every tag came from Wikidata's own
  "depicts" data, `ai` if any tag came from Claude's judgement, blank if there
  are no tags.
- **`evidence`** — a few words on what each tag was based on, e.g.
  `wikipedia: portrait of a woman standing before a mirror`.

## How it worked

### Step 1 — gather context (`scripts/01`, `scripts/02`)

A title and a medium are usually not enough to know what a painting shows, so
we collected more first.

One SPARQL query to the official Wikidata query service at
`https://query.wikidata.org/sparql`. SPARQL is the query language for Wikidata,
like SQL is for a database. The query asked for every item carrying a **MoMA
work ID** (property `P2014`) and returned, for each one:

- the MoMA ID, so it can be joined to `moma_to_tag.csv`
- the item's own Q-ID
- its **depicts** values (property `P180`) with English labels — Wikidata's
  record of what is actually pictured
- its English description
- its English Wikipedia article title, if it has one

The query was restricted to our 2,225 IDs. That is one request instead of
pulling every P2014 item in Wikidata, which mattered because the service was
rate-limiting to one request per minute during an outage. We used the query
service rather than scraping web pages, sent a descriptive non-personal
User-Agent, and backed off when told to.

Then, for each painting with an English Wikipedia article, we fetched the short
summary from the Wikipedia REST API
(`/api/rest_v1/page/summary/<title>`). Summaries are cached in
`raw/wikipedia_summaries.json` so a rerun does not request them twice.

**What we got back was thinner than expected:**

| | Count | Share |
|---|---|---|
| Paintings in `moma_to_tag.csv` | 2,225 | |
| Found on Wikidata | 1,787 | 80% |
| …of those, with a `depicts` statement | 143 | 6% |
| …with an English Wikipedia summary | 72 | 3% |

So 80% were found, but only 6% had any record of what they actually show. The
other ~1,640 descriptions were just "painting by &lt;artist&gt;". That is still
useful — `moma_to_tag.csv` has no artist column, so Wikidata is where the
artist name came from — but it says nothing about the subject.

### Step 2 — the automatic rule (`scripts/03`)

Any `depicts` Q-ID that exactly equals a `wikidata_id` in `met_tag_list.csv`
becomes a tag automatically. Cézanne's *The Bather* depicts `Q527` (sky),
`Q8441` (man) and `Q327651` (bathing), which are the Met's `Sky`, `Men` and
`Bathing`.

This is the only step where code picks tags. It reached **61 paintings** — 3%.
Everything else needed reading.

### Step 3 — reading each painting (`scripts/04`, then by hand)

`scripts/04_make_batches.py` laid the paintings out in 45 files of 50, one line
per painting with every piece of evidence available:

```
78311 | Girl before a Mirror | 1932 | Oil on canvas | by:Pablo Picasso |
  w:Girl before a Mirror is an oil on canvas painting by Pablo Picasso...
  depicted standing in front of a mirror looking at her reflection...
```

Claude read all 45 batches and wrote its decisions to `raw/decisions/batch_NN.tsv`
as `object_id`, `tags`, `evidence`. **No keyword rules or pattern matching were
used to choose tags** — every tag came from reading that painting's own details.

The rules followed:

- Only keywords from `met_tag_list.csv`, spelled exactly as written there —
  `Skulls`, never `skull`.
- Several tags per painting are fine, joined with `|`.
- Blank when nothing clearly fits, and blank rather than guessing from a vague
  title. `Untitled`, `Number 1` and `#7 - 1967` get no tags from the title
  alone.
- `Abstraction` where a work is clearly non-representational, which for an
  untitled work means judging from the artist and medium, not the title.

### Step 4 — merge and check (`scripts/05`, `scripts/06`)

`scripts/05_write_tags.py` combines the hand decisions with the automatic
matches and writes `moma_ai_tags.csv`. `tag_source` is worked out by the code,
not typed by hand: if the tags add anything beyond what `depicts` gave, it is
`ai`. Every tag is checked against `met_tag_list.csv` and anything unrecognised
is reported and dropped rather than written out.

`scripts/06_checks.py` verifies and reports. Both checks pass:

- 2,225 rows, one per `object_id`, same order, no duplicates
- every tag appears exactly in `met_tag_list.csv`

## Results

| | Count | Share |
|---|---|---|
| Paintings with at least one tag | 1,699 | 76% |
| Left blank | 526 | 24% |
| **by `tag_source`:** `ai` | 1,692 | |
| `wikidata_depicts` | 7 | |
| blank | 526 | |

Only 7 rows are pure `wikidata_depicts` because on 54 of the 61
automatically-matched paintings the Q-IDs missed something that reading found —
*House by the Railroad* matched `Railways` but not the house in its own title.

2,560 tag assignments in total, 1.51 per tagged painting, drawing on 346 of the
722 available keywords.

**Ten most common tags**

| | Tag | Count |
|---|---|---|
| 1 | Abstraction | 760 |
| 2 | Women | 138 |
| 3 | Men | 126 |
| 4 | Portraits | 114 |
| 5 | Still Life | 85 |
| 6 | Landscapes | 57 |
| 7 | Human Figures | 31 |
| 8 | Interiors | 27 |
| 9 | Flowers | 27 |
| 10 | Fruit | 27 |

### Death-related tags: 22 paintings

| Tag | Paintings |
|---|---|
| Death | 20 |
| Funerals | 3 |
| Tombs | 1 |
| Skulls | 1 |
| Skeletons | 0 |

Including Picasso's *The Charnel House*, Richter's *October 18, 1977*, Ensor's
*Masks Confronting Death*, Urteaga's *Burial of a Veteran*, Warhol's *Orange Car
Crash Fourteen Times*, and Jacob Lawrence's lynching panel from the Migration
Series.

`scripts/06_checks.py` prints the full list, plus 30 random tagged paintings
with their moma.org links for checking tags against the actual images.

## Things to know before using this data

### 1. The morbid vocabulary is fixed, and we choose from it

`Burials`, `Mourning`, `Grief`, `Dying` and `Graves` are **not** in
`met_tag_list.csv`, so they can never be assigned. The Met never tagged its
paintings that way, so there would be nothing to compare against.

What is available, with how often each appears at each museum:

**Clearly about death**

| Tag | Met | MoMA |
|---|---|---|
| Skulls | 18 | 1 |
| Death | 17 | 20 |
| Skeletons | 6 | 0 |
| Tombs | 5 | 1 |
| Funerals | 4 | 3 |

**Related, but a judgement call**

| Tag | Met | MoMA | Why it is a judgement call |
|---|---|---|---|
| Crucifixion | 28 | 3 | A death, but a routine religious subject |
| Sadness | 16 | 5 | Grief, which may not be about a death |
| Demons | 14 | 1 | Dark, not deadly |
| Suffering | 8 | 5 | Pain, not death |
| Cemeteries | 4 | 0 | A place |
| Corpses | 3 | 3 | A body, not the event |
| Hell | 3 | 0 | A place |
| Illness | 3 | 0 | May not end in death |
| Coffins | 2 | 1 | An object |
| Execution | 1 | 1 | A killing |

Deciding which of these count as morbid is our call, and it belongs in the
`morbidity` lookup table the report describes. Nothing in the data decides it.

**`Crucifixion` is the one that matters.** Count it and the Met's morbid share
jumps by 28 paintings, nearly all religious commissions from 1400–1700 with no
connection to any nearby war, while MoMA barely moves. We would be measuring
how much Christian art each museum collects. Our plan is to use the five clear
tags as the main definition and report the wider one alongside it.

Most of the others change almost nothing: `Corpses`, `Coffins` and `Execution`
sit on paintings already tagged `Death`, so adding them brings in no new
paintings at all.

### 2. `Abstraction` is 45% of all MoMA tags

760 of 2,560 assignments. MoMA's painting collection is overwhelmingly
20th-century abstract work; the Met's 1400–1900 paintings have almost none.

This asymmetry will show up in **any** comparison between the two museums, not
just the morbid share, and it is a real feature of the collections rather than
a tagging artefact. An abstract painting usually has no subject to be morbid
about, which drags MoMA's morbid share down for reasons that have nothing to do
with war. Worth stating in the write-up, and worth considering whether to
exclude abstract works or report the share among representational paintings
only.

### 3. `met_tag_list.csv` has some faults

**Three rows have no usable Wikidata ID** — their `wikidata_id` is the literal
text `NA`:

| tag | wikidata_id | n |
|---|---|---|
| Saint Catherine | NA | 15 |
| Dressing | NA | 3 |
| Tags | NA | 1 |

`Tags` is the column header read in as a data row. `scripts/03` skips all three,
so these two real keywords can never be matched automatically — though they can
still be assigned by reading, and `Dressing` was used on three paintings.

**Eleven Wikidata IDs are shared by two keywords each.** The Met uses two
spellings for one idea:

| Q-ID | kept (more common) | not used |
|---|---|---|
| Q40446 | Female Nudes (157) | Male Nudes (32) |
| Q345 | Virgin Mary (127) | Madonna (1) |
| Q219160 | Couples (24) | Lovers (2) |
| Q128267 | Joseph (20) | Saint Joseph (12) |
| Q3196 | Fire (17) | Fires (2) |
| Q661199 | Dining (16) | Dining Rooms (3) |
| Q2984138 | Doves (16) | Pigeons (1) |
| Q2102 | Snakes (15) | Serpents (4) |
| Q58697 | Boars (8) | Pigs (6) |
| Q6097 | Tea Drinking (5) | Tea (2) |
| Q178885 | Gods (4) | Deities (3) |

When a painting depicts one of these, the code has to pick a name. It takes the
more frequent spelling, so the choice is the same on every run instead of
depending on file order.

`Q40446` is the one that causes trouble: nudity's Q-ID resolves to `Female
Nudes` whatever the painting actually shows. It was corrected by hand on
Cézanne's *The Bather* and Matisse's *Male Model*, both male figures.

**One Q-ID in the bank is simply wrong.** `met_tag_list.csv` maps `Watches` to
`Q6537379`, but Wikidata's English label for `Q6537379` is **"walking"**.
Picasso's *Boy Leading a Horse* depicts a boy walking, so the automatic rule
matched it and wrote out `Watches`. It was removed by hand. It was caught
because all 61 automatically-matched paintings were read before their tags were
accepted.

**What this means for the join.** If the two museums are ever matched by Q-ID —
using the Met's own `Tags Wikidata URL` column — at least one of those IDs does
not mean what its keyword says, and eleven more are shared between two
keywords. Joining on the keyword **name** avoids both problems, which is what
`moma_ai_tags.csv` is built for.

## Running it again

Needs Python 3 only; no third-party packages.

```sh
python3 -I scripts/01_fetch_wikidata.py    # one SPARQL query -> raw/wikidata_all.json
python3 -I scripts/02_fetch_wikipedia.py   # summaries -> moma_wikidata_context.csv
python3 -I scripts/03_depicts_match.py     # depicts -> raw/auto_depicts_tags.csv
python3 -I scripts/04_make_batches.py      # review batches -> raw/batches/
                                           # (step 3: read the batches, write raw/decisions/)
python3 -I scripts/05_write_tags.py        # merge -> moma_ai_tags.csv
python3 -I scripts/06_checks.py            # checks and the report above
```

Steps 1 and 2 skip work they have already done, so a rerun will not re-request
anything cached in `raw/`. Steps 5 and 6 run offline from the files in `raw/`,
so `moma_ai_tags.csv` can be rebuilt and re-checked without touching the
internet.

Wikidata is edited constantly, so re-running step 1 may return different
`depicts` data than the response saved in `raw/wikidata_all.json`.

## Honest limitations

- **The tags were chosen from text, not from the images.** Title, date, medium,
  artist, Wikidata description and Wikipedia summary — no painting was looked
  at. Where a well-known work was recognised, that knowledge was used and the
  `evidence` column says so. Those are the tags most worth spot-checking.
- **24% of paintings have no tags.** Mostly genuinely untitled or
  numerically-titled abstract work where guessing would be worse than a blank.
  They are not missing data to be filled in; they are paintings with no subject
  we could identify.
- **The Met's own tagging is uneven**, and it is the standard here. If the Met
  under-tags skulls, MoMA will look relatively more morbid for no real reason.
- **`Abstraction` was applied from artist and medium** when a work is clearly
  non-representational but has a vague title. This is the least certain
  judgement in the file and it is also the most common tag.
- **Both tag sets describe subject matter, not mood.** A painting can be bleak
  without containing a skull, and this method will not see it.
