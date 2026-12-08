# SPEC — Geo-Relevanz Extraktion: raw items → verified personal facts

**Status:** Draft for review. No code until approved. Grounded in the deep-research report
[geo-relevanz-extraction](../research/geo-relevanz-extraction.md) (read it for the evidence and
the primary sources behind every choice here).
**Where:** geoqb-api — a new `app/services/extraction/` package and a crosswalk data file; it
plugs into the connector framework of [data-market-connectors](data-market-connectors.md) and
feeds the personal fact layer of [Markt-Erkundung](markt-erkundung.md). Additive.
**Why:** turn **non-geocoded** items (ER1 Beobachtungen/Ideen/Kontakte, and arbitrary text) into
**scored, geo-located facts** in the same shape and tag space as the OSM facts, so the existing
gravity / 2SFCA / Huff scoring applies **unchanged**. This is the "Geo-Relevanz Extraktion" box of
[architecture](architecture.md), and it resolves that document's open decision #2.

## 1. Goal
A pipeline that takes a raw item (text + optional address/time/contact fields) and produces either
a **written personal fact** `{lat, lon, tags, value, observed_at, entity_id, source_ref,
confidence}` or a **review/quarantine/reject** verdict — never a silently-wrong fact on the map.
It owns the hard part the other SPECs assume away: *finding* the coordinate, *tagging* into the own
vocabulary, and *deciding whether to trust* the result.

## 2. How it relates to the other SPECs (resolves architecture decision #2)
- **Markt-Erkundung** is the **transport**: the ER1 connector pulls items. Its §4 contract assumes
  ER1 hands back ready-made `{lat, lon, relevance, url}`. Reality is usually messier.
- **This SPEC** is the **pipeline** that runs when a source returns *raw* items instead of
  ready-made facts. **Extraction happens inside GeoQB**, not in ER1 (architecture decision #2,
  now decided): ER1 stays the system of record for the user's world; GeoQB geocodes, tags, scores
  and verifies.
- **Data Market** is the **connector framework**. This pipeline is reached two ways (Open Q):
  either an *extracting connector* (`source="er1-extract"`) whose `stream_geofacts` yields through
  the pipeline, or a **post-fetch stage** any connector can opt into. Either way it emits the same
  `GeoFact`s the market path already writes.

So the three compose: **connector (transport) → extraction (this) → fact layer stack → scoring**.

## 3. Today (ground truth, from the code)
- `LayerFeature` carries `lat, lon, h3_index, value, tags, name, osm_type, osm_id, observed_at,
  entity_id`. There is **no** `confidence`, `source`, or `source_ref` column yet. (`app/models.py`.)
- `Layer` has no `source`/`source_config`; `ingest_layer_task` only does OSM. No extraction exists.
- **Migration constraint (important):** tables are created on startup and **never altered** (see the
  `LayerAssetUse` note in `app/models.py`). So a new column lands only on a **fresh database**, or
  by a manual additive `ALTER TABLE` (SQLite), or by a **separate table** keyed by `layer_feature`
  id — the zero-migration option this SPEC prefers for the richer provenance (§6).

## 4. The pipeline
Seven stages (full detail in the research report §1). Separate **extraction** from **resolution**
from **verification**; score each; fuse into one calibrated confidence.
```
raw item
  [0] ingest & normalize ...... attach ER1 id → source_ref; capture observed_at
  [1] entity extraction ....... GLiNER (grq: labels); hard/implicit cases → LLM+Pydantic
  [2] tag mapping ............. classify() over the crosswalk → grq: concept(s) + weight + polarity
  [3] toponym recognition ..... place-name / address spans (subset of [1])
  [4] geocode / geoparse ...... GAZETTEER candidate selection only → point + radius + match-level
  [5] confidence fusion ....... extract-conf ⊗ geo-conf ⊗ geo-specificity → calibrated confidence
  [6] VERIFICATION GATE ....... cheap→expensive, fail-fast → AUTO-WRITE | REVIEW | REJECT
  [7] personal fact ........... write LayerFeature with confidence, in a private-by-default layer
```

## 5. The decisive design rule
A derived fact is **three independent claims** — (1) content/entity, (2) location, (3)
geo-relevance — and **no single LLM call may assert all three, nor may an LLM coordinate ever be
trusted directly**. An LLM may *propose* a place; it must be **snapped to a gazetteer entry** (with
an id) before it becomes a fact. This one rule structurally eliminates invented coordinates.

## 6. Where "relevance score" lives (write-time vs query-time)
Two distinct things both get called "relevance"; keeping them apart de-risks the model:
- **Write-time, per fact:** the fused **`confidence`** (0–1) and the concept's **weight × polarity**.
  Confidence is **not** a visible/hidden flag — it is a **multiplier on the per-layer gravity
  weight**: `effective_weight = concept_weight × polarity × confidence`. A low-confidence fact
  degrades its own influence gracefully instead of falling off a cliff.
- **Query-time, per stack:** the existing gravity / 2SFCA / Huff math, **unchanged**, because
  extracted facts land in the **same `grq:` concept space and the same per-layer weights** as OSM
  facts. The only new input is confidence feeding the weight.

## 7. Data model (additive; migration-aware)
- `layer_features.confidence FLOAT NULL` — the fused confidence; NULL = legacy/OSM (= 1.0 at query).
- `source` / `source_ref` reuse the columns proposed in [Markt-Erkundung](markt-erkundung.md) §5
  (`source` = e.g. `"er1-extract"`, `source_ref` = the link back to the ER1 item).
- **Per-stage provenance + sub-scores + lawful basis** (gate reason codes, geocoder match-level,
  the chosen gazetteer id, the Art. 6 basis): a JSON blob. To stay **zero-migration** on existing
  DBs, prefer a **separate table** `feature_provenance(layer_feature_id PK, data JSON)` (the
  `LayerAssetUse` pattern) over a new column. A fresh-DB build may instead add an `extraction JSON
  NULL` column. Either way it is written by the gate and read by the MCP server / review UI.
- Mapping into `value`: `value = confidence × relevance` for extracted facts (so weak items weigh
  less), keeping `value` meaning "size/attractiveness" as for OSM.

## 8. The OSM-tag ↔ own-tag crosswalk (shared with the Data Market)
An **ontology-alignment** problem, not a text problem. OSM is a 100k-key folksonomy with no
machine-readable is-a; design for **many-to-many, versioned, hand-curated**.
- A small **SKOS concept scheme** of ~15–40 `grq:` facets, each with a prose definition, a target
  layer/profile, a default **weight** and a **polarity** (e.g. `grq:Grocery +`, `grq:NoiseSource −`).
- A versioned **SSSOM-style TSV** (`geoqb-osm-mapping.tsv`): `subject_id predicate_id object_id
  confidence weight polarity source date`, SKOS predicates for strength
  (`exact/close/broad/narrow/relatedMatch`). Many-to-many, bidirectional.
- Two pure functions are the whole runtime API:
  `classify(osm_tags) -> [(grq_concept, confidence)]` and `to_overpass(grq_concept) -> query`.
  **The Data Market OSM connector uses the same two functions**, so OSM facts and extracted facts
  share one vocabulary and one set of weights/polarities.
- **Build & maintain:** seed from the **iD tagging-schema presets** + **taginfo** top tags;
  **draft → human-certify** (never auto-commit LLM/embedding mappings — recall gaps + hallucination).
  Keep the TSV in git (changed by PR); a **nightly taginfo CI** flags selectors pointing at
  deprecated/renamed tags and surfaces new high-usage tags into a review queue. Publish a
  `taginfo.json` so the tag dependencies are tracked.

## 9. The extraction + tagging module
A three-tier NER design in `app/services/extraction/`, CPU-only, in the FastAPI process:
- **Tier 1 — `extract.py` (GLiNER):** `predict_entities(text, labels, threshold)` with the `grq:`
  vocabulary as the label set — no retraining. Use an **Apache-2.0 checkpoint** (v2.1 /
  gliner-community), **not** the CC-BY-NC v0 ones.
- **Tier 3 — LLM behind an `LLMProvider` protocol:** implicit entities, normalization, free text →
  `grq:` ontology, via **Instructor + Pydantic** (auto-retry to *parseable* JSON — not *grounded*;
  always keep `source_ref`). One provider to start; the interface lets a hosted **NVIDIA Nemotron**
  endpoint be benchmarked as one option later. **NVIDIA is a swappable provider, not the backbone**
  — "NVIDIA Auto-Ontology" is a text-to-SQL tool and does not fit; borrow only its draft→certify
  *pattern*, which §8 already uses.
- **`crosswalk.py`** (`classify`/`to_overpass` over the TSV), **`geocode.py`** (gazetteer),
  **`confidence.py`** (fusion + calibration), **`gate.py`** (§10).

## 10. The verification / trust gate
Composable, **fail-fast, cheap→expensive**; each stage emits a sub-score + reason code stored in the
feature provenance (§7).

| # | Stage | Check | Hard/Soft |
|---|---|---|---|
| 0 | schema & spatial sanity | fields present; coord in range; not (0,0); inside the stack AOI + expected country | **Hard** |
| 1 | extraction confidence | cheap judge/verbalized score; route only uncertain claims to self-consistency; calibrated ≥ τ | Soft |
| 2 | location resolution | **gazetteer candidate selection (no free LLM coords)**; store point + radius + match-level | **Hard** |
| 3 | text ↔ location consistency | reverse-geocode the point; admin/name matches the text | Soft → review |
| 4 | cross-run geometric voting | N=3 runs; ≥2 agree within radius R; else review | Soft |
| 5 | tag/ontology mapping | maps into `grq:` **and** OSM key=value; unmapped → quarantine | **Hard** |
| 6 | dedup / entity resolution | H3 blocking (cell + k-ring1) → exact great-circle distance → name/tag match vs existing facts | — |
| 7 | guardrail rails (v2) | NeMo `self_check_facts` / hallucination / AlignScore over the source text | Soft |
| 8 | **privacy gate** | lawful basis present; special-category block; precision-minimize persons; set retention | **Hard** |

**Decision rule:** `overall = min(hard gates) × weighted_sum(soft scores)` →
**AUTO-WRITE** / **REVIEW queue or quarantine** / **REJECT**. Store `confidence` on the fact and
couple it to the gravity weight (§6) — **down-weight, don't hide**.
**Non-negotiable anti-hallucination core:** (a) candidate-set constraint (gazetteer id, never
free-form coords); (b) independent re-geocoding agreement within the radius; (c) cross-run
geometric voting. **Normalize every geocoder** into GeoQB's own `point + uncertainty-radius +
match-level` enum (rooftop/street/locality/region) — provider confidence scores are not comparable.
**Dedup:** H3 co-membership is only *blocking*; always confirm with exact distance (+ name/tag);
raise confidence only on **independent** corroboration (re-running the same LLM is not corroboration).

## 11. GDPR for contacts (hard constraints — can veto a write)
A personal layer built from a user's contacts contains people who did not consent — the sharpest
case. These are **hard gates**, not nice-to-haves:
- **Lawful-basis field** per personal fact (consent | legitimate-interest | n/a); the
  legitimate-interest necessity limb fails if a less-intrusive means exists.
- **Special-category inference block** (Art. 9): do not infer clinic / place-of-worship / etc.
  visits from clustered locations unless an Art. 9 basis exists.
- **Precision-minimize persons**: store a person at a **coarse H3 cell**, never a rooftop point.
- **Pseudonymize** by `entity_id`; keep raw PII out of the layer; **retention/TTL + erasure by
  `entity_id`**; personal layer **private-by-default**; audit trail in the provenance.
- **Storage-safe geocoding only**: a *persisted* fact layer cannot legally cache Google / Mapbox
  free-tier coordinates → **self-hosted Nominatim** (or OpenCage, which permits caching). This is a
  second reason the pipeline self-hosts geocoding.
- A **DPIA** before launch; several questions need a real privacy/legal answer (Open Q 4).

## 12. v1 scope (ship this first) and v2
**v1 (CPU, open-source, no GPU, no NVIDIA):** GLiNER (grq: labels) → crosswalk tag mapping →
**Nominatim** for items carrying an **address** (most contacts) → confidence fusion → **hard gates
only** (0, 2, 5, 8) → H3 fact write with `source_ref`/`observed_at`/`entity_id`/`confidence`, plus
an **LLM+Pydantic Tier-3 fallback** and a **review queue behind the MCP server**. Free-text-only
place mentions route to review. **Benchmark on ~100–200 real ER1 items before tuning thresholds.**
**v2:** Mordecai3 (free-text geoparsing, needs Elasticsearch/GeoNames), cross-run voting (gate 4),
Splink dedup, NeMo guardrail rails (gate 7); optional fine-tuned GLiNER student.

## 13. Testing
- Crosswalk: `classify()` / `to_overpass()` are pure over a fixture TSV — golden cases, many-to-many.
- Extraction: a fake `LLMProvider` + a small labelled set of real-ish ER1 items; assert entities,
  grq: tags, and that `source_ref` survives every stage.
- Gate: each hard gate rejects its bad input (out-of-AOI coord, unmapped tag, missing lawful basis);
  a free-form LLM coordinate is **never** written unless it matches a gazetteer entry.
- Privacy: a person fact is stored at a coarse cell; erasure by `entity_id` removes every fact;
  no geocoder key is echoed.
- Regression: OSM and upload layers, and all existing scoring, are untouched (extracted facts are
  just `LayerFeature`s).

## 14. Rollout (one PR per step)
1. The crosswalk: `geoqb-osm-mapping.tsv` (~15–40 concepts) + `crosswalk.py` + tests; wire
   `classify()` into the OSM connector so OSM facts gain `grq:` concepts (shared vocabulary).
2. Model: `confidence` + the `feature_provenance` table (or `extraction` JSON) + migration note.
3. Extraction Tier 1 (GLiNER) + `confidence.py` + the hard-gate `gate.py`; the review queue.
4. Tier 3 (`LLMProvider` + Instructor) + Nominatim `geocode.py`; address items end-to-end.
5. MCP: surface the review queue + a verdict tool; dashboard renders personal facts (clickable
   `source_ref`), persons at coarse cells.
6. Docs: `API.md`, `CONCEPTS`, a worked example turning ER1 items into a personal fact layer.
7. v2 items as separate, larger PRs.

## 15. Open questions (your call)
1. **ER1 interface** — API/webhook/file export? What do observations/ideas/contacts actually carry
   (structured address, geo hints, or free text only)? This sets how often Tier-3 and free-text
   geoparsing are needed.
2. **Calibration set** — who labels the first ~100–200 real ER1 items, and what is "ground truth"
   for an *idea's* location?
3. **Review-queue UX** — via the MCP server (agent-assisted), a GeoQB UI, or both? Who certifies the
   crosswalk?
4. **Legal** — which Art. 6 basis for third-party contacts, and does the "compare-and-forget"
   remedy conflict with *persisting* contact-derived facts? (A privacy/legal answer, not an
   engineering one — it may constrain the whole contacts use case.)
5. **Confidence → weight transfer function** — a linear multiplier, or a floor/curve so
   low-confidence facts don't vanish from 2SFCA/Huff entirely?
6. **Reach point** — an *extracting connector* (`source="er1-extract"`) or a **post-fetch stage**
   any connector opts into (recommended: the stage, so OSM can use `classify()` too)?
