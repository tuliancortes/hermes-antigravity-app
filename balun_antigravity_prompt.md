# Balun — Web App Build Prompt for Google Antigravity

> Paste this into a new Antigravity workspace in **Planning Mode**. Let the agent
> produce an implementation plan, review it, then approve. Do **not** ask for the
> whole app in one shot — work in phases (see "Build phases" at the bottom).

---

## Role

You are a senior full-stack engineer building **Balun**, an internal web app for
EMPRESA_EJEMPLO's logistics team. You will be given (a) an existing Databricks/PySpark
notebook that contains the working optimization engine and (b) a set of
spreadsheet inputs. Your job is to turn the notebook into a usable, standalone
web application.

You are not allowed to assume the user is technical. The user is a logistics
operator who works in spreadsheets all day. The UI must reflect that.

---

## Product context (do not skip — this changes design choices)

**What Balun does.** Balun decides which shipping carrier (USPS, Amazon
Logistics, Veho, ACI, etc.) should ship each package, for an entire month of
shipments, in a way that minimizes total logistics cost while respecting hard
contractual constraints with carriers (monthly volume floors and ceilings) and
soft cost constraints (per-warehouse hub-count penalties).

**Who uses it.** EMPRESA_EJEMPLO's logistics ops team. Today they do this in spreadsheets.
A monthly carrier-allocation decision takes them days and is provably suboptimal.

**Why it matters.** The cost of doing this manually and suboptimally is over
**$100,000/month** in two parts: (1) overspend from suboptimal carrier choice,
(2) hours of analyst time. The web app closes both gaps.

**The reframed problem (HMW).** "How might we improve package-to-carrier
assignment to reduce logistics cost without increasing operational complexity?"

**Success metrics the app must surface.** Time from data upload to final
allocation. Cost-per-package vs. historical baseline. Total dollars saved per
run.

---

## Scope of v1 (read this carefully)

The user has already classified every task in the solution as automatable
(rules-based), AI-needed, or "later." Build **only** the items below in v1.
Anything not on this list belongs to v2 and must be excluded for now, even if
the agent thinks it would be cool.

### v1 — must build (rules-based, no LLM needed)

1. **Two upload flows, one per data bucket.** See "Data uploads (the
   two-bucket pattern)" section below. Bucket 1 (reference data, uploaded
   once per quarter, cached on disk): `carrier_rate`, `carrier_zip_zone`,
   `carrier_hubs`. Bucket 2 (per-run data, uploaded each run): `forecast`
   OR `demand`. Accept CSV and XLSX. Validate column names and types. Hash
   files and cache parsed results so re-uploads of the same file are instant.
2. **Reference-data management screen** at `/data`. Lists every cached
   reference table with filename, upload date, row count, valid date range,
   file hash. User can re-upload (which invalidates the cache for that
   table) or inspect the first 100 rows.
3. **In-app constraint editor** for the three small constraint tables
   (`carrier_volume_constraints`, `truck_constraints`, `hub_constraints`).
   Plain HTML table with add/edit/delete rows; persisted to SQLite. An
   "import from file" escape hatch is acceptable but it is not the primary
   entry point.
4. **Confirmation screen after every upload.** "We loaded X rows from
   `carrier_rate` covering 4 carriers and date range Y..Z. Looks right?"
   Show row count, date range, distinct carriers, and the first 10 rows.
   User clicks confirm or re-uploads.
5. **Parameters panel** for the values that today live as Databricks widgets:
   `demand_source` (actual vs forecast), `ship_month`, the order-type splits
   (`so_pct`, `sobox_pct`, `soult_pct`), the batch-1 splits (`gb_b1_pct`,
   `boxy_b1_pct`, `icon_b1_pct`), and the per-order-type warehouse picks
   (`so_wh`, `sv_wh`, `sobox_wh`, `svbox_wh`, `soult_wh`, `svult_wh`).
6. **Run optimizer button.** Runs the SA optimizer (ported from the notebook —
   see "Engine port" below). Show a progress indicator with the cost over
   iterations chart updating live, the way the matplotlib chart in the
   notebook does at the end.
7. **Results screen, three tabs:**
   - **Summary**: total cost, base shipping cost, hub-count penalty, total
     packages, cost-per-package, savings vs. greedy seed.
   - **By carrier × warehouse**: the table the notebook prints at the very
     end ("OPTIMIZED ALLOCATION: CARRIER x WAREHOUSE"), plus the
     constraint-satisfaction view (each carrier's volume vs. its monthly
     min/max).
   - **By lot**: the per-lot detail (`lot_key`, `warehouse`, assigned
     `carrier`, `hub`, `packages`, `total_cost`).
8. **Re-run with new parameters**, keeping the same cached reference data
   and the same per-run upload. No re-upload required.
9. **Run history.** Every run is saved with a timestamp, the parameter values
   used, and the resulting cost summary. User can click a past run to reload
   its results.
10. **CSV download of the by-lot table.** User picks which columns to include.
11. **Side-by-side numeric comparison** of any two saved runs (parameter diff
    + cost diff + carrier-allocation diff).

### v1 — must build (AI-assisted, uses LLM)

12. **Rate-card interpreter.** When a user uploads a `carrier_rate` file with
    column names that do not match the canonical schema, use an LLM call to
    propose a column mapping (e.g. user's column "Charge ($)" → canonical
    `rate`). Show the proposed mapping to the user; user accepts, edits, or
    rejects.
13. **Plain-language run summary.** After a run completes, generate a short
    paragraph in plain English: "We assigned 1.2M packages this month.
    Compared to the greedy baseline, we saved $X by shifting Y% of volume
    from USPS to Amazon for ZIPs in the Northeast. All carrier minimums were
    met. NC2 used 7 hubs (within the free limit)." Two to four sentences.
14. **Plain-language run-vs-run diff explainer.** After the user picks two
    runs to compare, generate a paragraph explaining the cost delta: "Run 2
    cost $Z more than Run 1 because the SO percentage was raised from 91% to
    95%, which pushed N packages onto SO-tier carriers at higher rates."

### v2 — explicitly out of scope (do not build, do not stub)

Sugerencias automáticas de escenarios, anomaly alerts on results, executive
reports, decision dashboards, run-history analytics, direct API/database
connections to Databricks or Snowflake, Google Sheets ingestion, Google Drive
imports. These come later.

---

## Data uploads (the two-bucket pattern)

The input tables fall into two buckets with very different update cadences,
plus a third small group that should not be uploaded at all. Build the upload
flows accordingly. Do not build one generic flow that treats them the same.

### Bucket 1 — Reference data (uploaded once, cached, reused)

These tables change quarterly at most, when carrier contracts are renegotiated.
The user uploads them once and the app caches the parsed version on disk.
Subsequent optimizer runs read from the cache; no re-upload is required.

| Table | Typical rows | Update cadence |
|---|---|---|
| `carrier_rate` | 100k–2M | Quarterly |
| `carrier_zip_zone` | 200k–500k | Quarterly |
| `carrier_hubs` | <10k | Quarterly |

### Bucket 2 — Per-run data (uploaded each run)

| Table | Typical rows | Update cadence |
|---|---|---|
| `forecast` | ~40k US ZIPs | Per run |
| `demand` (actual KOs) | 100k–2M | Per run |

The user uploads either a `forecast` (when running on projected volumes) or a
`demand` (when running on actuals) — not both. The choice is dictated by the
`demand_source` parameter.

### Bucket 3 — Constraints (edited in-app, not uploaded)

| Table | Typical rows |
|---|---|
| `carrier_volume_constraints` | <100 |
| `truck_constraints` | <100 |
| `hub_constraints` | <100 |

These are small enough to manage with a table editor in the UI. An "import
from file" escape hatch is okay but it is not the primary path.

### Accepted formats — be opinionated

Accept `.csv` and `.xlsx`. **Default to and recommend CSV for any table that
might exceed 500k rows** (`carrier_rate`, `carrier_zip_zone`, `demand`). When
a user uploads a big xlsx, surface this inline:

- Excel silently truncates at 1,048,576 rows and reference data routinely
  exceeds that.
- CSV parses 5–10× faster.
- Most source systems already export CSV.

Allow xlsx for the smaller files where formatting matters more than volume.
**Do not** support Google Sheets ingestion (10M-cell limit, slow API) or
Google Drive links (adds OAuth without solving the size problem). Direct
Databricks or Snowflake connections are deferred to v2.

### Upload flow (especially for Bucket 1)

1. User selects file. Browser uploads in chunks; do not buffer the entire
   file in memory. Show progress in megabytes transferred.
2. Server computes a hash (SHA-256) of the uploaded file. If the hash
   matches a previously parsed version, skip parsing and reuse the cached
   result. Tell the user: "This file matches a version uploaded on Y by Z.
   Reusing the parsed result." This makes accidental re-uploads instant.
3. Otherwise, parse with pandas (`read_csv` for CSV, `read_excel` for XLSX).
   Stream parse progress: "Parsing… 2.1M of 4.8M rows."
4. Validate columns. If column names do not match the canonical schema,
   route to the AI-assisted Rate-card interpreter (v1 item #12) for a
   proposed mapping.
5. Persist parsed result as Parquet on local disk, keyed by file hash.
   SQLite stores the upload metadata (filename, hash, uploaded by, uploaded
   at, row count, date range covered, schema fingerprint).
6. Show the confirmation screen: row count, date range, distinct carriers
   found, first 10 rows. User confirms.

### Dry-run preview (Bucket 1 only)

For Bucket 1 uploads, offer a "preview with first 10,000 rows" toggle. This
parses only the head of the file and runs full validation, taking a few
seconds even for a 500MB CSV. The user verifies column mappings and date
ranges before committing to the full parse. Once they approve the preview,
the full parse runs in the background and the user is free to navigate
elsewhere; they get a notification when it finishes.

---

## Engine port (this is the trickiest part; do not get it wrong)

The optimization engine is in `Balun_101.py` (provided). It works. It uses
simulated annealing and produces correct results. Your job is to **lift it out
of Databricks/PySpark into plain Python** so it can run inside a normal
backend process.

What stays the same (do not modify the algorithm):

- The lot construction (one lot per `warehouse × zip × order_type`).
- The flattened NumPy arrays for options (`option_costs`, `option_carriers`,
  `option_hubs`, `lot_option_start`, `lot_option_counts`, `lot_quantities`).
- The objective function `evaluate_objective_with_constraints`.
- The seeding pass that satisfies carrier minimums by swapping cheapest-first.
- The SA loop with the temperature auto-calibration phase.
- The feasibility-preserving swap-based mutation operator.
- The constraint definitions: monthly carrier volume (hard, enforced by
  mutation), and the NC2 hub-count penalty ($20,000 per hub over 7, soft).

What must change:

- Replace every `spark.sql(...)` and `spark.createDataFrame(...)` call with
  pandas. The SQL views (`ko_demand`, `demand_carrier_cost`,
  `demand_carrier_cost_agg`, `historical_avg_weight`, `products_weights`)
  must be re-implemented as pandas joins and groupbys.
- Replace `dbutils.widgets` with normal function arguments / a config object.
- Replace `gspread`/Google Sheets reads with reads from the cached Parquet
  files (Bucket 1) and the per-run upload (Bucket 2). The constraint tables
  come from SQLite (Bucket 3).
- Replace `dbutils.secrets` with environment variables. No secrets
  hardcoded.
- Replace `display(...)` and `dbutils.fs.put(...)` with returning a result
  object the web layer can serialize.

The engine should expose one function:

```python
def run_balun(
    inputs: BalunInputs,        # all input tables as pandas DataFrames
    params: BalunParams,        # ship_month, splits, warehouse picks, etc.
    sa_config: SAConfig | None = None,  # optional; sane defaults
    progress_cb: Callable | None = None,  # called with (iter, current_cost, best_cost)
) -> BalunResult:
    ...
```

`BalunResult` must include: total cost, base cost, penalty breakdown, the
per-lot assignment dataframe, the cost-history array, the carrier-volume
report, the NC2-hub report, and the run metadata dict.

---

## Inputs (canonical schemas — for upload validation)

Reference data (Bucket 1 — uploaded once, cached as Parquet):

```
carrier_rate:              from, to, carrier, country, warehouse, zone, weight_min, weight_max, order_type, rate, fuel_surcharge, das
carrier_zip_zone:          carrier, country, warehouse, zip, zone, hub, das_flag
carrier_hubs:              from, to, carrier, country, warehouse, hub, kickover_hub, kickover_limit
```

Per-run data (Bucket 2 — uploaded with each run):

```
demand:                    from, to, country, zip, warehouse, program, order_type, quantity, weight
forecast:                  zip, gb_active, boxy_active, icon_active
```

Constraints (Bucket 3 — edited in-app, stored in SQLite):

```
carrier_volume_constraints: from, to, carrier, volume_min, volume_max, volume_used
truck_constraints:          warehouse, order_type, volume_min, volume_max
hub_constraints:            warehouse, order_type, hub_min, hub_max
```

Output table the engine produces (one row per warehouse × carrier × order_type
× hub):

```
balun_output: from, to, country, warehouse, carrier, program, order_type, hub, rate, volume, cost, trucks, kickover_hub, kickover_rate, kickover_volume, kickover_cost, kickover_trucks
```

Use the user-provided `balun_tables.xlsx` (which contains real sample rows) to
write fixtures and tests against.

---

## Tech stack — please propose, then we choose

In your implementation plan, propose a concrete stack and justify each
choice in one line. My constraints:

- **Backend**: Python (the engine is Python-native; do not split languages).
  FastAPI is the obvious default; if you propose anything else, justify it.
- **Frontend**: small and boring. Either a server-rendered Python framework
  (Streamlit, NiceGUI, Reflex) or a thin React frontend talking to FastAPI.
  The user is a logistics operator, not a designer. Optimize for clarity.
- **Storage**: hybrid, picked per data shape.
  - **Parquet on local disk** for parsed Bucket 1 reference tables (millions
    of rows; SQLite would be slow and bloated for this).
  - **SQLite** for run history, run results, parameter configs, upload
    metadata, and the small Bucket 3 constraint tables.
  - No Postgres in v1 unless you can defend the complexity.
- **LLM**: use the Anthropic API for the AI-assisted tasks (#12, #13, #14).
  Read the API key from an environment variable. Use a small, cheap model for
  the column-mapping task; use a frontier model for the plain-language
  summaries.
- **File uploads**: chunked / streamed (do not load whole files into memory).
  Hash each upload (SHA-256 of contents) for caching. The frontend shows MB
  transferred during upload and rows parsed during parse.
- **Deployment**: v1 must run locally with a single `uv run` or `python -m`
  command. Do not over-engineer Docker, k8s, or cloud deploy in v1.

For long-running optimizations (the SA loop can take minutes for big inputs),
use a background-task pattern (FastAPI `BackgroundTasks`, or a simple
in-process job queue). The frontend polls for progress. **Do not** make the
user stare at a hung browser tab. The same applies to large-file parses —
they run in the background and the user can navigate away.

---

## UX rules (non-negotiable)

- The user uploads a spreadsheet and gets a confirmation screen — never silent
  ingestion. They have been burned before.
- Every error message tells the user **what to do next**, not just what went
  wrong. "Column `weight_max` is missing" → bad. "Column `weight_max` is
  missing from the carrier_rate sheet. Add it (or rename `Max Weight (oz)` →
  `weight_max`) and re-upload." → good.
- Upload progress is shown in concrete units ("45 MB of 312 MB", then
  "Parsing… 2.1M of 4.8M rows"), not as an indeterminate spinner.
- A re-upload of a file the app has already parsed (same SHA-256 hash) is
  instant and tells the user it was reused. Never silently re-parse.
- If a user uploads an `.xlsx` that has more than ~800k rows, warn them
  inline that Excel may have truncated it and recommend CSV instead. Do not
  block the upload.
- Money is shown with the dollar sign and thousands separators ($1,234,567.89),
  never as raw floats.
- Carrier names render in the case the user uploaded them, but compare
  case-insensitively internally.
- Long-running runs show a live cost chart, not a spinner. The user wants to
  see the cost going down.

---

## Build phases (do this in order; do not skip ahead)

**Phase 0** — Read the entire `Balun_101.py` file. Read `balun_tables.xlsx`.
Confirm in your plan that you understand: (a) the lot model, (b) which SQL
views need pandas ports, (c) what the SA loop does, (d) the two constraints,
(e) the two-bucket upload pattern. Do not write code yet.

**Phase 1** — Port the engine to plain Python in a `balun/engine/` module
with no web layer at all. End of phase: a CLI command `balun run --inputs
path/to/balun_tables.xlsx --params path/to/params.json` produces the same
numbers the notebook produces. Tests against the sample data are green.

**Phase 2** — FastAPI backend with the bucket split reflected in the API:
`POST /reference-data/{table}` (Bucket 1, hashed and cached as Parquet,
returns upload metadata), `POST /runs` (accepts the per-run upload + ids of
the cached Bucket 1 datasets to use; starts a background optimization),
`GET /runs/{id}` (status + result), `GET /runs` (history),
`GET /runs/{id}/csv` (download), `GET /reference-data` (list cached
datasets), `GET /constraints` and `PUT /constraints/{table}` (Bucket 3
editing). Storage: SQLite for metadata + run history + constraints; Parquet
on disk for parsed reference data. End of phase: full app testable via
curl/httpie.

**Phase 3** — Frontend (whatever you proposed). Wire up: reference-data
upload → confirm → cached, separate from per-run upload → confirm →
parameters → run → results. End of phase: the v1 must-build rules-based
features (#1–#11) all work end-to-end in the browser.

**Phase 4** — Add the three AI-assisted features (#12, #13, #14). Each one
isolated behind a thin `llm_client` so the model can be swapped.

**Phase 5** — Polish: empty states, error states, the "what to do next" error
copy, the live cost chart during runs, the CSV column picker, the dry-run
preview for Bucket 1 uploads.

After each phase, stop and produce a verification artifact (screenshots or a
short browser recording) so the user can confirm before you move on.

---

## What I want from you right now

Produce a Phase-0 implementation plan with:

1. Your reading of how the engine works (5–10 bullets, in your own words).
2. The proposed tech stack with one-line justifications.
3. The exact module/file layout for Phases 1 and 2, including where Parquet
   files live on disk and how SQLite migrations are handled.
4. The list of pandas joins and groupbys that will replace the Spark SQL
   views, with the join keys.
5. Open questions for the user (max 5; if you have more, prioritize).

Do not write any code in Phase 0. Wait for approval.

