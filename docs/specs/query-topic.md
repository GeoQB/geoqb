# CONCEPT — Query Topic (a self-updating, time-sliceable query stream)

**Status:** Concept + design for review. No code until approved. Builds on time-per-fact (merged),
[potential-overlay-map](potential-overlay-map.md) and the Data Market / connector SPEC
(`data-market-connectors.md`, in review).

## 1. The idea
A **Query Topic** turns a standing OSM query into a **live, timestamped event stream**. It runs the
query regularly against **any OSM backend**, computes the **delta** to the last run, and writes the
changes — each with a **reference to the query and a timestamp** — into a **topic**. A **Fact Layer**
bound to that topic (its "query mode") consumes the stream; because every change is timestamped and
the topic keeps the history, the layer's **time slices can be scrolled and paged through**.

In one line: a Query Topic is a **materialized OSM query with change-data-capture, published as an
event-sourced log**, and a Fact Layer is the **projection** you can replay to any point in time.

## 2. The Smart Topic loop
A Query Topic is defined by `{ query_id, osm_backend, query (tags + area), interval }`. A scheduler
runs it on the interval:
1. **Run** the query against the OSM backend (Overpass or another) → the current result set.
2. **Diff** against the last snapshot kept for this `query_id`, keyed by OSM object identity
   (`osm_type + osm_id`): `added`, `updated` (tags/geometry/value changed), `removed`.
3. **Emit** the delta to the topic: one message per change
   `{ query_id, ts, change: added|updated|removed, fact: GeoFact }`, where `ts` is the run time.
4. **Store** the new snapshot as the next baseline.
Nothing changed since last run → no messages. The topic is therefore an **append-only log of what
changed, when**.

## 3. What rides on the topic
Each message is a timestamped change of a `GeoFact` (the Data Market's common currency) plus its
`query_id` and `change` type. The `query_id + ts` is the fact's provenance and its temporal key; it
maps onto a `LayerFeature` with `observed_at = ts`, `source_ref` = the query/run, and the OSM id for
identity.

## 4. The Fact Layer over a Query Topic
A layer's source is `{ mode: "query-topic", topic: <query_id> }`. The connector (from the Data
Market SPEC) **consumes** the topic. Two things the layer can now do that a one-shot build cannot:
- **Current state** = fold every delta up to now (latest version of each object, minus removed).
- **State at time T (a time slice)** = fold the deltas with `ts <= T`. This is exactly time-per-fact's
  `at` query, but now backed by real history instead of a single snapshot.

## 5. Scrolling and paging through time
- **Scroll (slider):** set `at = T` on the map/queries → the layer shows its state at T; dragging the
  slider replays the log to that instant (continuous time travel). Pairs directly with the
  potential-overlay map's planned time axis.
- **Page (step):** jump to the previous / next **change event** (`ts` of the nearest delta) — flip
  through the discrete updates, not just a continuous slider. "Durchblättern."
- Both read the same event log; no re-query of OSM.

## 6. The model implication (the key new thing)
Time slices need **history**, not just the latest state. Today a `LayerFeature` holds one state per
object. A Query-Topic layer must keep **versions**:
- **Append-only deltas**: each change is a new, timestamped `LayerFeature` version (add/update/remove
  marker), never overwriting. "State at T" = per object, the latest version with `observed_at <= T`
  that is not a removal. Efficient because only *changes* are stored, not every object every run.
- **Retention**: the log and the stored versions grow; bound them by a **time window** (keep the last
  N days of slices) and/or periodic **compaction** to a base snapshot + recent deltas. The topic's own
  retention mirrors this.

## 7. How it fits the existing design
- **Data Market / connectors:** the Query Topic is the **producer** (a smart source) feeding a topic;
  the KafScale connector is the **consumer**. The Query Topic is the concrete shape of the SPEC's
  "continuous / living layer" (its §9).
- **time-per-fact:** supplies `observed_at` and the `at` / window filter the time slices use.
- **potential-overlay map:** gets its **time axis** for free — the slider sets `at`, the overlay
  recolours to the potential **at that moment**.
- **Living-layer lifecycle:** a Query-Topic layer is never "completed"; it has a scheduler and a
  "last updated at", and a stop control (the lifecycle change the Data Market SPEC flagged).

## 8. Operations
- A **scheduler** per Query Topic (interval, next-run, backoff on OSM failure; a run that fails leaves
  the last good state and retries).
- **Idempotency / dedup**: a change is keyed by `osm_id + ts`; at-least-once delivery is deduped on
  that key.
- **Bounds**: max objects per query, max message rate, retention window.

## 9. Critical notes
- **OSM is a snapshot source, not a changefeed.** Overpass returns the current state; GeoQB derives
  the delta by self-diffing successive runs. So the **resolution of change is the interval** — edits
  between two runs collapse into one delta, and a value that flips back and forth between runs is not
  seen. True per-edit history would need OSM's replication/augmented diffs; self-diffing is the
  **provider-agnostic** choice for "any OSM backend" and is enough for a Lage-Radar. State this limit
  openly in the UI ("as of the last refresh at …").
- **Not every layer should be a Query Topic.** It costs a scheduler, storage and a running consumer.
  Static reference layers stay one-shot; Query Topics are for data that genuinely moves.

## 10. Open questions (your call)
1. **Delta source:** self-diff successive Overpass runs (provider-agnostic, recommended), or consume
   OSM replication/augmented diffs where available (true per-edit, heavier)?
2. **History store:** append-only `LayerFeature` versions in the DB (recommended), or keep history only
   in the topic and fold on read?
3. **Retention:** a fixed time window of slices (e.g. 30 days) + compaction — what default?
4. **Time-slice granularity in the UI:** free slider (continuous) and/or step-to-next-change (paging)
   — both (recommended)?
5. **Interval:** per-topic schedule (minutes? hours?) and who may set it?
6. Does a Query Topic also drive **alerts** (a change near an asset) later, or is that a separate layer?
