<!-- Research synthesis produced by a 5-agent deep-research workflow on 2026-12-08. Method: four parallel research dimensions (NVIDIA fact-extraction/auto-ontology · entity extraction + geoparsing · OSM tag ontology/mapping · relevance scoring + verification gate) → one synthesis agent. ~465k tokens, 70 tool calls, all claims link to primary sources. This is a decision-input document, not a committed SPEC. -->

# GeoQB "Geo-Relevanz Extraktion" Layer — Implementation Recommendation

**Purpose.** Turn non-geocoded items (ER1 observations, ideas, contacts; and arbitrary text/data) into scored, geo-located facts in a private **personal fact layer**, in the same shape and tag space as GeoQB's existing OSM/Overpass facts, so the existing gravity / 2SFCA / Huff scoring applies unchanged.

**One-sentence verdict.** Build a tiered, CPU-friendly, **Python-native** pipeline inside the existing FastAPI service — **GLiNER + LLM-structured-output for extraction, a gazetteer for every coordinate (never the LLM), a curated SSSOM-style OSM↔own-tag crosswalk, and a fail-fast verification gate where confidence becomes a gravity weight** — and treat NVIDIA as, at most, one swappable hosted LLM provider behind an interface, not as the architecture. All four research dimensions converge on this; the disagreements are minor and noted below.

---

## 1. Recommended end-to-end pipeline

The decisive design rule, confirmed across the extraction and the trust/gate research: **a derived fact is three independent claims — (1) content/entity, (2) location, (3) geo-relevance/association — and no single LLM call may assert all three, nor may an LLM coordinate ever be trusted directly** ([ALIGN defense-in-depth, arXiv 2511.06316](https://arxiv.org/pdf/2511.06316); [GeoHaluBench, arXiv 2507.19586](https://arxiv.org/html/2507.19586v1)). Separate extraction from resolution from verification; score each; fuse into one calibrated confidence that modulates the per-layer gravity weight.

```
raw item (text + optional metadata: address, timestamp, contact fields)
  │
  ├─[0] Ingest & normalize ........ attach origin id → source_ref; capture observed_at
  │
  ├─[1] Entity extraction ......... Tier-1 GLiNER (grq: labels) ; escalate hard/implicit
  │                                 cases to Tier-3 LLM+Pydantic → {entity,type,tags,
  │                                 place_mention,value,relation,observed_at}
  │
  ├─[2] Tag mapping ............... classify() over the crosswalk → grq: concept(s)
  │                                 (+ back-filled OSM key=value), weight, polarity
  │
  ├─[3] Toponym recognition ....... place-name / address spans (subset of [1])
  │
  ├─[4] Geocode / geoparse ........ GAZETTEER CANDIDATE SELECTION ONLY:
  │                                 address → Nominatim ; free-text place → Mordecai3
  │                                 (GeoNames) → point + uncertainty radius + match-level
  │
  ├─[5] Confidence fusion ......... extract-conf ⊗ geo-conf ⊗ geo-specificity flag
  │                                 → calibrated confidence ; snap lat/lon → H3 cell
  │
  ├─[6] VERIFICATION GATE ......... ordered, cheap→expensive, fail-fast (see §5)
  │        └─ AUTO-WRITE | HITL-REVIEW/quarantine | REJECT
  │
  └─[7] Personal fact ............. {lat/lon, h3_cell, tags(grq:+osm), value,
                                     observed_at, entity_id, source_ref, confidence}
                                     written to a private-by-default personal layer
```

**Where "relevance score" actually lives — an important clarification.** There are two distinct things the task calls "relevance score," and keeping them apart de-risks the SPEC:

- **Write-time (per fact):** the fused **confidence** and the concept's **weight × polarity**. This is computed in the gate and stored on the fact. Confidence is *not* a visible/hidden flag — it is a **multiplier on the per-layer gravity weight**, so a low-confidence fact degrades its own influence gracefully instead of creating a hard cliff.
- **Query-time (per stack/layer):** the existing **gravity / 2SFCA / Huff** scoring, run over the written facts. Because extracted facts land in the **same grq: concept space and the same per-layer weights/profiles** as Overpass-sourced facts, this math is reused **unchanged**. The only new input is that the gravity weight of each personal fact = `concept_weight × polarity × confidence`.

**Pipeline stages map 1:1 onto GeoQB's existing fact primitives** (no schema rebuild): `source_ref` is the home for provenance + per-stage sub-scores + lawful-basis; `entity_id` is the dedup/merge/erasure key; `observed_at` drives corroboration and retention; the H3 grid is reused as the dedup blocking index and as the privacy precision-minimization mechanism; the MCP server exposes the gate verdict.

---

## 2. The OSM-tag ↔ own-tag mapping

This is an **ontology-alignment / crosswalk** problem, **not** a text-extraction problem. OSM is a *folksonomy* — 100k+ keys, flat (no machine-readable is-a), noisy, continuously churning ([OSM Tags wiki](https://wiki.openstreetmap.org/wiki/Tags); [Mooney & Minghini, MDPI IJGI 2016](https://www.mdpi.com/2220-9964/5/12/232)). So you are mapping to a large living folksonomy; design for **many-to-many, versioned, continuously maintained**.

### Design (concrete)

1. **Define the own-vocabulary top-down from relevance, not bottom-up from OSM.** A small **SKOS concept scheme** of ~15–40 `grq:` facets, each with a prose definition and a scoring role: target **layer/profile**, default **weight**, and **polarity** (positive amenity vs. negative dis-amenity — which the gravity model already expresses). Examples: `grq:Grocery`, `grq:Dining`, `grq:Transit`, `grq:Greenspace`, `grq:Healthcare`, `grq:Education`, `grq:Nightlife`, `grq:NoiseSource`, `grq:Industrial`, `grq:Childcare`.

2. **Store the crosswalk as a versioned, SSSOM-style TSV** (Simple Standard for Sharing Ontological Mappings — flat TSV, required `subject_id/predicate_id/object_id` + provenance/confidence metadata; [SSSOM paper](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9216545/), [repo](https://github.com/mapping-commons/sssom)). Use **SKOS mapping predicates** for semantic strength (`exactMatch/closeMatch/broadMatch/narrowMatch/relatedMatch`). Many-to-many and bidirectional:

   ```
   # geoqb-osm-mapping.tsv  (SSSOM-style)
   subject_id              predicate_id       object_id        confidence weight polarity source         date
   osm:shop=supermarket    skos:broadMatch    grq:Grocery      0.98       1.0    +        id-preset      2026-12-08
   osm:shop=convenience    skos:closeMatch    grq:Grocery      0.85       0.6    +        taginfo+review 2026-12-08
   osm:amenity=pub         skos:relatedMatch  grq:Nightlife    0.80       0.8    +        id-preset      2026-12-08
   osm:amenity=pub         skos:relatedMatch  grq:Dining       0.75       0.6    +        id-preset      2026-12-08
   osm:landuse=industrial  skos:closeMatch    grq:NoiseSource  0.70       0.9    -        manual         2026-12-08
   ```

3. **Two pure functions** against that file are the entire runtime API:
   - `classify(osm_tags) -> [(grq_concept, confidence)]` — used when ingesting OSM/Overpass facts **and** as the target for extracted-fact tags, so both sources share one ontology.
   - `to_overpass(grq_concept) -> query` — turns a concept into an Overpass selector set to fetch facts for a layer.
   - The layer **weight and polarity come from the concept**, so scoring stays structurally unchanged.

4. Carry a handful of `skos:exactMatch` rows from `grq:` concepts out to **Wikidata / WorldKG** classes so non-OSM sources (ER1, uploads) map into the same scheme and facts are interoperable beyond OSM.

### Build & maintain (start minimal, hand-curated core)

- **Seed from living, maintained vocabularies — do not re-derive OSM semantics.** Primary seeds: the **iD tagging schema** presets (feature-type → tag bundle, the closest thing OSM has to a consumable taxonomy; [GitHub](https://github.com/openstreetmap/id-tagging-schema)) and **taginfo** top tags by usage ([taginfo](https://taginfo.openstreetmap.org/)). Use **OSMonto / OSM Semantic Network / WorldKG** only as *conceptual references* and for a few outward Wikidata links — they are largely stale research endpoints, not runtime dependencies.
- **Draft → human-certify** is the proven-accurate recipe; full-auto matching does not reach the precision a scoring product needs (WorldKG's NCA: ~100% precision only *after* manual filtering, but 63–81% recall; [WorldKG ar5iv](https://ar5iv.labs.arxiv.org/html/2109.10036)). Embedding similarity and/or an LLM may **propose** rows (predicate + confidence); a curator certifies. **Never auto-commit LLM/embedding mappings** (recall gaps + hallucination; [OAEI-LLM, arXiv 2409.14038](https://arxiv.org/pdf/2409.14038)).
- **Living-artifact maintenance loop:** keep the TSV + SKOS scheme **in git, changed by PR**; publish a **`taginfo.json`** project file so your tag dependencies are tracked ([Taginfo/Projects](https://wiki.openstreetmap.org/wiki/Taginfo/Projects)); run a **nightly taginfo CI** that flags selectors pointing at deprecated/renamed tags and surfaces new high-usage tags under keys you map, into a review queue.
- **Defer** formal OWL/RDF publishing and neural matchers until the hand-curated core is proven.

**MVP for §2:** pick ~15–40 concepts, author one `geoqb-osm-mapping.tsv` seeded by scraping iD presets + taginfo for those facets, hand-review (≈1–2 days of curation), implement `classify()` / `to_overpass()`, wire concept weight/polarity into the layer. That is the whole first version.

---

## 3. The entity-extraction + tagging module

Use the **three-tier NER architecture** — cheap encoders first, zero-shot GLiNER in the middle, LLMs only for reasoning-heavy cases ([NER guide 2026](https://slavadubrov.com/blog/2026/04/02/ner-guide/)). Benchmark cited: GLiNER ~0.08 s vs GPT-4.1-mini ~1.21 s per call, but GLiNER zero-shot is "fully correct" on only ~53% of normalization cases vs ~100% for the LLM — i.e. the tiers are complementary, not competing.

| Tier | Tool | Role | Cost | Notes |
|---|---|---|---|---|
| 1 | **GLiNER** (`predict_entities(text, labels, threshold)`) | high-volume span tagging; **grq: concepts are the label set** at inference, no retraining | CPU, ~free | custom labels give `city/poi/address` directly (fixes spaCy's "everything is GPE"); ONNX/INT8 ([repo](https://github.com/urchade/GLiNER)) |
| 1b | **spaCy `en_core_web_trf`** (optional) | fast baseline `GPE/LOC/ORG/PERSON/DATE`; `EntityRuler` for deterministic dict/regex | CPU | mature, MIT |
| 2 | **GLiNER2 / GLiNER-Relex** | one pass = entities + classification + fields; relations when you need subject-relation-object | CPU | add only when a single request needs multi-task ([GLiNER2, arXiv 2507.18546](https://arxiv.org/abs/2507.18546)) |
| 3 | **LLM + structured output** (Instructor/Pydantic, or Outlines) | implicit entities, value normalization, disambiguation, **mapping free text → grq: ontology** | per-token, ~1.2 s | schema guarantees *parseable* JSON, **not grounded** fields — always keep `source_ref`, verify spans ([Instructor](https://github.com/567-labs/instructor)) |

**Licensing caveat (must verify per checkpoint):** original v0 `gliner_base/multi` are **CC-BY-NC-4.0 (non-commercial)**; pick an **Apache-2.0** checkpoint explicitly — the **v2.1 family** or **gliner-community** models ([license thread](https://huggingface.co/urchade/gliner_base/discussions/3); [v2.1 Apache model](https://huggingface.co/urchade/gliner_large-v2.1)).

**LLM output schema (align to the fact shape):**
```json
{ "entity": "...", "type": "...", "grq_tags": ["grq:Clinic"], "osm_tags": ["amenity=clinic"],
  "place_mention": "near the old station", "value": 1.0, "relation": null, "observed_at": "..." }
```
Always populate `source_ref` so every field is traceable to the ER1 item.

### RECOMMENDED MINIMAL FIRST VERSION (build this first)

A thin `extraction/` module, no GPU, running in the existing FastAPI process:

1. **GLiNER (Apache-2.0 checkpoint)** as the Tier-1 tagger, fed the `grq:` concept vocabulary from §2 as labels.
2. **One LLM provider behind a provider interface** (`LLMProvider` protocol) doing Tier-3 extraction with **Instructor + Pydantic** (auto-retry on invalid output), invoked only when Tier-1 confidence is low or the item is an "idea"/implicit. Start with a single provider; the interface lets you swap (incl. hosted NVIDIA Nemotron) later.
3. **Self-hosted Nominatim** for items carrying an address (most *contacts*). **Defer Mordecai3 + Elasticsearch** (free-text toponym resolution) to v2 — it is the ops-heaviest piece (local Elasticsearch GeoNames index) and not needed until you have many free-text place mentions. For v1, route free-text-only place items to the review queue.
4. **Confidence fusion + review queue**, surfaced via the MCP server.
5. **Hard gates only** in v1 (schema/spatial sanity, geo resolution via candidate selection, tag mapping, privacy); add the soft anti-hallucination stages (§5) in v2.
6. **Benchmark on a small labelled set of real ER1 items** (observations/ideas/contacts) *before* tuning tier-escalation thresholds or committing to any fine-tuning — the geoparsing literature is unanimous that off-the-shelf accuracy does not transfer ([Pragmatic Guide, arXiv 1810.12368](https://arxiv.org/pdf/1810.12368)).

**Optional later optimization (strong ROI, defer):** fine-tune a GLiNER "student" on LLM-labelled data. One case study: zero-shot GLiNER 87.0% F1 → fine-tuned 93.4% F1 at **~$0.10/hr CPU**, vs a 70B teacher at 92.7% and **~$8/hr** (directional — benchmark on your own data).

---

## 4. NVIDIA tooling vs lighter alternatives

**Recommendation: do not adopt an NVIDIA stack as the backbone. Build the lighter Python-native stack; keep NVIDIA as one swappable hosted-LLM provider behind the Tier-3 interface, evaluated head-to-head on your accuracy and per-fact cost.** The research is unambiguous:

- **"NVIDIA Auto-Ontology" is a name-match, not a function-match.** [`github.com/NVIDIA/auto-ontology`](https://github.com/NVIDIA/auto-ontology) (Apache-2.0) is a **text-to-SQL semantic layer over structured databases** (Postgres/Snowflake/BigQuery/DuckDB…): it reads tables, columns, keys, query history and emits business terms + join-based relationships. **No free-text entity extraction, no geo**, "relationships" = DB joins, unstructured support is explicitly future work. It does **not** fit either GeoQB need. What *is* worth borrowing is the **pattern** — its "draft an ontology automatically → human expert certifies" loop is exactly the right shape for the §2 crosswalk (and mirrors WorldKG's draft→certify). Adopt the pattern; do not run the tool. (Revisit only if GeoQB later wants a governed semantic layer over its *own* datastore — and note it shares GeoQB's FastAPI + FastMCP + pgvector serving pattern.)
- **NVIDIA's real fact-extraction asset is just "LLM structured extraction into triples"** — the **txt2kg playbook** ([build.nvidia.com/playbooks/txt2kg](https://build.nvidia.com/playbooks/txt2kg/overview), runs on Ollama/vLLM, targets DGX Spark/Station) and the **LoRA-fine-tuned Llama-3-8B** triplet extractor ([NVIDIA KG blog](https://developer.nvidia.com/blog/insights-techniques-and-evaluation-for-llm-driven-knowledge-graphs/), reported ~98% vs ~54% triplet accuracy on a 100-doc internal test — directional). **It is not geo-aware** (no toponym resolution) and in that reference the ontology/schema is **manual** (12 hard-coded entity types, 15 relations) — there is no auto-ontology. Reuse the *accuracy techniques* (re-prompt malformed output, fine-tune a small model to emit valid JSON, defensive parsing); these are model-agnostic.
- **Self-hosting NIMs is a datacenter commitment** mismatched to a small FastAPI service: **NVIDIA AI Enterprise ≈ $4,500 / GPU / year** (or $1/GPU-hr), **A100/H100-class GPUs**, NeMo Retriever extraction recommending ≥256 GB RAM / ≥32 cores ([AI Enterprise pricing](https://docs.nvidia.com/ai-enterprise/planning-resource/licensing-guide/latest/pricing.html); [NIM FAQ](https://docs.api.nvidia.com/nim/docs/faq)). NeMo Curator (training-data curation) and the KG-RAG reference (billion-node graphs) solve problems GeoQB does not have.
- **Tellingly, NVIDIA's own lightweight-NER choice is GLiNER** — it ships GLiNER/GLiNER-PII inside **NeMo Guardrails** as "a generalist and lightweight model for named entity recognition" ([NeMo Guardrails GLiNER](https://docs.nvidia.com/nemo/guardrails/latest/configure-rails/guardrail-catalog/community/gliner.html)). That validates the non-NVIDIA Tier-1 choice.

**Trade-off summary for a small Python/FastAPI service:**

| | Lighter stack (recommended) | NVIDIA stack |
|---|---|---|
| Extraction | GLiNER (CPU) + LLM+Pydantic | NIM-served LoRA model (GPU) |
| GPU / license | none | A100/H100 + ~$4.5k/GPU/yr |
| Geo-awareness | native (gazetteer step) | none (must add anyway) |
| Ontology mapping | curated SSSOM crosswalk | Auto-Ontology = wrong domain (SQL) |
| Where NVIDIA still earns a place | — | **hosted `build.nvidia.com` Nemotron** as a plug-compatible OpenAI-style endpoint for the Tier-3 step (no local GPU, free for dev/test) |

**Two useful NVIDIA pieces, narrowly:** (1) the **hosted Nemotron endpoint** as *one* Tier-3 provider behind your interface; (2) **NeMo Guardrails** (`self_check_facts`, `self_check_hallucination`) as a production-grade, versioned verification rail in the gate (§5). Treat both as swappable, not foundational.

---

## 5. The verification / trust gate (and GDPR for contacts)

The governance literature finds that **spatially-specific verification — checking a generated spatial claim against the actual GIS layer — is largely absent from operational systems** ([arXiv 2609.16232](https://arxiv.org/pdf/2609.16232)); Bellingcat/GIJN found a majority of 24 tested LLMs confidently geolocate to the *wrong* place ([GIJN](https://gijn.org/stories/updated-test-24-llms-ai-geolocation/)). So this is where GeoQB must invest. Build the gate as a composable, **fail-fast, cheap→expensive** FastAPI pipeline; each stage emits a sub-score + reason code persisted on `source_ref`.

| # | Stage | Check | Hard/Soft |
|---|---|---|---|
| 0 | Schema & spatial sanity | required fields; coord in range; not null-island (0,0); inside stack AOI bbox + expected country | **Hard** |
| 1 | Extraction confidence | cheap **verbalized/judge-trace** score first; **route** only uncertain claims to expensive self-consistency sampling; **calibrated** score ≥ τ_extract | Soft |
| 2 | Location resolution | **gazetteer candidate selection (no free LLM coords)**; store point + radius + match-level; geo-conf ≥ τ_geo | **Hard** |
| 3 | Text↔location consistency | reverse-geocode chosen point; admin/name matches the text | Soft (mismatch → HITL, per Nominatim nearest-feature caveat) |
| 4 | Cross-run geometric voting | N=3 runs; ≥2 agree within radius R; else HITL (ALIGN pattern) | Soft |
| 5 | Tag/ontology mapping | maps into grq: **and** OSM key=value space; unmapped → quarantine | **Hard** |
| 6 | Dedup / entity resolution | **H3 blocking (cell + k-ring1) → exact great-circle distance → Splink** vs existing facts; merge or create | — |
| 7 | Guardrail rails | NeMo `self_check_facts` / `self_check_hallucination` / AlignScore over source text | Soft |
| 8 | **Privacy gate** | lawful basis present for personal entities; special-category block; precision-minimize persons; set retention | **Hard** |

**Decision rule:** `overall = min(hard gates) × weighted_sum(soft scores)` → **AUTO-WRITE** (high) / **HITL-REVIEW queue or quarantine layer** (medium) / **REJECT** (low). Store final confidence on the fact and **couple it to the per-layer gravity weight** (down-weight, don't hide).

**Non-negotiable anti-hallucination core (the three that actually work):** (a) **candidate-set constraint** — never accept free-form LLM coordinates; retrieve candidates from GeoNames/OSM (RAG) and force the model to *pick one with an ID*, which structurally eliminates invented coordinates; (b) **independent re-geocoding agreement** within the uncertainty radius; (c) **cross-run geometric voting** (N=3, ≥2 agree) — a hallucinated location rarely recurs identically ([ALIGN, arXiv 2511.06316](https://arxiv.org/pdf/2511.06316)). An LLM may *propose* a coordinate for vague items, but it must be snapped to a gazetteer entry before becoming a fact.

**Confidence hygiene:** raw LLM confidence and LLM-as-judge are **systematically overconfident** — calibrate (temperature/Platt scaling) and track **Expected Calibration Error**, not just accuracy ([Verdi, arXiv 2605.11334](https://arxiv.org/html/2605.11334)). Score at the **claim/fact level** (exactly one GeoQB fact). Emit **geo-specificity** as part of the fused score (exact address > named place > relative "near the station"), which naturally yields the gradient: contacts high, observations medium, ideas low.

**Geocoder confidence is provider-specific and NOT comparable** — do not threshold uniformly. Nominatim `importance` = prominence not match quality; Google `location_type` = precision enum; OpenCage 0–10 = bbox size ("nothing to do with correctness"); Stadia = distance. **Normalize every geocoder into GeoQB's own `point + uncertainty radius + match-level enum`** (rooftop/street/locality/region); store the radius — it feeds both dedup thresholds and the gravity weight.

**Dedup:** H3 is only a *blocking* approximation — cell co-membership is not a match; always confirm with exact great-circle distance ([Sedona H3](https://sedona.apache.org/1.8.0/blog/2025/09/05/should-you-use-h3-for-geospatial-analytics-a-deep-dive-with-apache-spark-and-sedona/)). Use **Splink** (Fellegi–Sunter + EM, runs on DuckDB, built-in `distance_in_km_*` comparators; [docs](https://moj-analytical-services.github.io/splink)) with a comparison like `null → exact-id → distance-band(s) → name-similarity`. Spatial distance alone is weak — combine with tag overlap + entity name. **Merge policy:** keep a stable `entity_id`, union tags, retain the most-precise `source_ref`, and **raise confidence only on corroboration from independent sources** (re-running the same LLM is not corroboration).

### GDPR angle for contacts (hard constraints, can veto any write)

The personal fact layer built from a user's contacts contains **people who did not consent** — the sharpest case.

- **Location + contact data are personal data** ([EU location-privacy guidelines](https://interoperable-europe.ec.europa.eu/sites/default/files/document/2019-11/LocationPrivacyGuidelines_FINAL.pdf)). Clustering a person's locations can trip **Art. 9 special-category** by inference (clinic/place-of-worship visits) → **block special-category inferences** unless an Art. 9 basis exists.
- **Lawful basis (Art. 6):** consent or legitimate interest; the latter's **necessity limb fails if a less-intrusive means exists** ([ICO](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/legitimate-interests/when-can-we-rely-on-legitimate-interests)).
- **Third-party contacts are the danger zone** — the Belgian DPA fined **Twoo €50,000** for processing non-users' address-book data; the acceptable pattern was **"compare and forget"** (delete imported contact data immediately after use) ([summary](https://marketinglaw.osborneclarke.com/data-and-privacy/thats-not-friends/)).
- **Storage/caching licensing is a second hard constraint:** a *persisted* fact layer **cannot** legally use Google (30-day cache cap) or Mapbox free-tier (temp-tier) coordinates. **Self-hosted Nominatim (or OpenCage, which permits caching) are the storage-safe choices** — another reason the pipeline self-hosts geocoding.

**Concrete controls to build as hard gates:** a **lawful-basis field on `source_ref`** (consent | legitimate-interest | n/a) per personal fact; **precision minimization** — store persons at a **coarse H3 cell**, never a rooftop; **pseudonymization** by `entity_id`, raw PII kept out of the layer; **retention/TTL + right-to-erasure by `entity_id`**; **personal layer private-by-default**; **special-category inference block**; audit trail via `source_ref`; and a **DPIA** before launch. Flag for a real privacy review — several questions are settled case-by-case under national guidance.

---

## 6. Risks and open questions

**Technical risks**
- **Geoparsing accuracy does not transfer** from published benchmarks — toponyms are massively ambiguous (GeoNames has 97 places named "Paris"). *Mitigation:* benchmark on a GeoQB-specific labelled corpus (GeoWebNews-style) before setting thresholds; report Accuracy@161 km + median error.
- **Mordecai3 ops cost** (local Elasticsearch GeoNames index, English-centric, research-grade support). *Mitigation:* defer to v2; v1 handles addresses via Nominatim and routes free-text-only place mentions to review.
- **LLM hallucination / ungrounded fields** — schema-constrained output is parseable but not grounded; LLMs invent coordinates confidently. *Mitigation:* the non-negotiable core (candidate-set constraint + re-geocoding + cross-run voting); never let an LLM coordinate become a fact unconfirmed.
- **GLiNER licensing** — verify each checkpoint is Apache-2.0 (not CC-BY-NC v0) *and* check its training-data license.
- **Over-tuning a single extractor degrades it** — GeoHaluBench's DynamicKTO lifted geo-accuracy +38% but dropped MMLU 69.2→63.8. *Mitigation:* prefer the gate + gazetteer grounding over heavy fine-tuning; if you fine-tune, do it on a GLiNER student, not the generalist LLM.

**Mapping risks**
- **OSM tag drift** breaks selectors silently. *Mitigation:* nightly taginfo CI + published `taginfo.json` + review queue.
- **Full-auto ontology matching recall gaps** (63–81%) and hallucinated correspondences. *Mitigation:* draft→certify only; never auto-commit.

**Open questions for the SPEC**
1. **ER1 interface** — is it an API/webhook/file export? What fields do observations/ideas/contacts actually carry (structured address? geo hints? free text only)? This decides how often Tier-3 and Mordecai3 are needed.
2. **Threshold calibration set** — who labels the first ~100–200 real ER1 items, and what is "ground truth" for an *idea's* location?
3. **Review-queue UX** — is HITL review done via the MCP server (agent-assisted), a GeoQB UI, or both? Who is the human certifier for the crosswalk?
4. **Legal** — which Art. 6 basis does GeoQB rely on for third-party contacts; does "compare-and-forget" conflict with the desire to *persist* contact-derived facts? (This may constrain the whole contacts use case and needs a privacy/legal answer, not an engineering one.)
5. **Confidence→weight transfer function** — linear multiplier, or a floor/curve, so low-confidence facts don't vanish from 2SFCA/Huff entirely?
6. **LLM provider choice** — evaluate hosted Nemotron vs other hosted/local models head-to-head on *your* extraction accuracy and per-fact cost before committing the Tier-3 default.

**Minimal viable stack (ship v1):** FastAPI worker → **GLiNER** extraction (grq: labels) → **crosswalk** tag mapping (SSSOM TSV) → **Nominatim** resolution (addresses) → confidence fusion → hard-gate verification → **H3 fact write** with `observed_at`/`entity_id`/`source_ref`/`confidence`, plus an **LLM+Pydantic** Tier-3 fallback and a **review queue behind the MCP server**. All components are open-source and Python-embeddable; **no GPU or NVIDIA dependency is required to ship.** Add Mordecai3, cross-run voting, Splink, and NeMo Guardrails rails in v2.

---

### Key sources
GLiNER [repo](https://github.com/urchade/GLiNER) · [NAACL 2024](https://aclanthology.org/2024.naacl-long.300) · [license thread](https://huggingface.co/urchade/gliner_base/discussions/3) · GLiNER2 [arXiv 2507.18546](https://arxiv.org/abs/2507.18546) · [NER guide 2026](https://slavadubrov.com/blog/2026/04/02/ner-guide/) · Instructor [repo](https://github.com/567-labs/instructor) · Mordecai3 [paper](https://arxiv.org/abs/2303.13675)/[repo](https://github.com/ahalterman/mordecai3) · Geoparsing eval [arXiv 1810.12368](https://arxiv.org/pdf/1810.12368) · Nominatim ranking [docs](https://nominatim.org/release-docs/3.7.2/develop/Ranking) · OpenCage accuracy [guide](https://opencagedata.com/guides/how-to-think-about-geocoding-accuracy) · Google geocoding storage [pricing](https://www.woosmap.com/blog/google-maps-geocoding-api-pricing) · SSSOM [paper](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9216545/)/[repo](https://github.com/mapping-commons/sssom) · iD tagging schema [repo](https://github.com/openstreetmap/id-tagging-schema) · [taginfo](https://taginfo.openstreetmap.org/)/[Projects](https://wiki.openstreetmap.org/wiki/Taginfo/Projects) · WorldKG [paper](https://arxiv.org/abs/2109.10036)/[ar5iv](https://ar5iv.labs.arxiv.org/html/2109.10036) · OAEI-LLM [arXiv 2409.14038](https://arxiv.org/pdf/2409.14038) · ALIGN [arXiv 2511.06316](https://arxiv.org/pdf/2511.06316) · GeoHaluBench [arXiv 2507.19586](https://arxiv.org/html/2507.19586v1) · spatial-verification review [arXiv 2609.16232](https://arxiv.org/pdf/2609.16232) · Splink [docs](https://moj-analytical-services.github.io/splink) · NeMo Guardrails fact-checking [catalog](https://docs.nvidia.com/nemo/guardrails/latest/configure-guardrails/guardrail-catalog/fact-checking) · NeMo Guardrails GLiNER [docs](https://docs.nvidia.com/nemo/guardrails/latest/configure-rails/guardrail-catalog/community/gliner.html) · NVIDIA Auto-Ontology [repo](https://github.com/NVIDIA/auto-ontology) · NVIDIA txt2kg [playbook](https://build.nvidia.com/playbooks/txt2kg/overview) · NVIDIA KG blog [link](https://developer.nvidia.com/blog/insights-techniques-and-evaluation-for-llm-driven-knowledge-graphs/) · AI Enterprise [pricing](https://docs.nvidia.com/ai-enterprise/planning-resource/licensing-guide/latest/pricing.html) · Twoo/GDPR [summary](https://marketinglaw.osborneclarke.com/data-and-privacy/thats-not-friends/) · ICO legitimate interest [guidance](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/legitimate-interests/when-can-we-rely-on-legitimate-interests)
