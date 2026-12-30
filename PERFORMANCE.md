# Performance (W3)

What was measured, what changed, and how to measure it again. All numbers
come from a local Postgres 16 and a local production build; they compare
before and after on the same machine and data, they are not production
figures.

## 1. Frontend bundle

`CI=true npx craco build`, gzip sizes as printed by the build.

| | before | after |
|---|---|---|
| main bundle (`main.*.js`) | 632.12 kB | 340.28 kB (-291.84 kB) |
| Turkish translations | in main | `lang-tr` chunk, 86.61 kB, loaded on switch |
| Spanish translations | in main | `lang-es` chunk, 85.01 kB, loaded on switch |

Two changes:

* **Lazy pages** (`frontend/src/App.js`, `frontend/src/utils/lazyPage.js`).
  Only the sign-in page and Heute stay in the main bundle. Pages a business
  opens daily are fetched in the background three seconds after start;
  public pages (status link, subcontractor, accountant share) and password
  pages are only fetched when opened. A chunk that fails to load, normally
  because a deploy replaced it, reloads the page once; after that further
  failures show the error screen until a chunk has loaded again, however
  long each failure took (a hanging request costs one reload, not one per
  timeout); offline: no reload, the error boundary shows. The list of
  static and lazy pages is pinned by `lazyPage.test.mjs`.
* **Translations by language** (`frontend/plugins/lang-split/loader.js`,
  `frontend/src/utils/langStore.js`). The 1 MB translations file held all
  four languages in the main bundle. A build-time loader cuts it per
  language: German and English stay in the main bundle, Turkish and Spanish
  become chunks loaded before the switch. The source file is unchanged, so
  every package keeps adding its keys in the same place; the loader fails
  the build if the file ever holds anything besides the one object and its
  export. The language chunks go through the same reload-once guard. When
  one cannot be fetched, the language on screen and the device's saved
  choice stay as they were and a message says so; choosing it again works
  as soon as the fetch does. On a first visit in Turkish or Spanish with
  the fetch failing, the app shows English (the fallback for any missing
  word) and switches by itself when the browser is back online. Behaviour
  difference that remains: Turkish and Spanish need one extra request the
  first time they are used in a visit.

## 2. Widget config API

`GET /api/site-open/{key}/config` and `/jobs` (the calculator on a
business's own website) read the calculator settings and business profile
from a per-instance cache (`backend/services/widget_cache.py`):

* keyed by public key; 60 s for a live calculator, 5 s for an unknown or
  switched-off key and for an answer that says the calculator is not
  available (`available: false`: no approved trade, no job on offer); at
  most 2000 keys per instance;
* dropped on every save: calculator settings, key rotation, business
  profile, trades (also by the admin), account erasure. A read that was
  under way when the save invalidated is not stored (a generation counter
  bumped by every invalidation). On serverless each instance has its own
  cache, so another instance may answer from its copy until its 60 s are up;
* enquiries, estimates and the app's own preview always read fresh;
* the origin check runs on every request, cached or not.

Browser and CDN caching: answers carry an `ETag` and answer
`If-None-Match` with `304`. `Cache-Control` is `private, max-age=60`, and
`public, max-age=60, s-maxage=60` only when the widget names the page's
origin in the URL (`o=`) and it equals the validated `Origin`, so a shared
cache keyed by URL can never hand one website's answer to another. Errors
and switched-off keys stay `no-store`; the app's preview and an
`available: false` answer get `no-cache` (revalidated on every use, a 304
when unchanged).

How stale an answer can be after a save. The answer carries an `Age`
header with the seconds its rows already spent in the instance cache, and
a cache that honours `Age` (browsers do) counts them against its max-age:
then the bound is about 60 s. For a cache that ignores `Age` the in-process
60 s and the HTTP 60 s add up, so the worst case is about two minutes. The
key-rotation warning in the settings page says so: the old key takes no
new enquiry, estimate or contact message from the moment it is rotated
(those always read fresh), and the calculator disappears from pages with
the old code within about two minutes. Sites still running the older
widget script without `o=` get browser caching only, never the CDN.

## 3. Database hot paths

Synthetic data set: 2000 businesses, one large one with 10 000 jobs, 2000
customers, ~3000 quotes and ~3300 invoices; 410 000 jobs, 136 000 invoices
in total. No N+1 patterns were found: every list endpoint runs a fixed 4 to
7 queries. The time went into a few statements.

Median of 25 calls, through asyncpg with the statement cache off, as the
app runs behind the transaction pooler (`backend/db/pg.py`), large
business:

| statement | before | after |
|---|---|---|
| quote outcome rule (runs before the Aufträge list, the tile counts and the quote list) | 112–133 ms | 4.7 ms |
| quote list, 200 rows | 102–117 ms | 6.6–11 ms |
| Aufträge list page, 200 rows | 41 ms (without the new index) | 2.3 ms |
| user by id (every authenticated request) | 0.9–1.3 ms | 0.3 ms |

Typical businesses (200 jobs) were already at 1–2 ms per endpoint and stay
there.

### Heute and the tile counts

Heute (`ProHomePage`) asks `/api/profile/pro`, `/api/jobs?limit=200` and
`/api/jobs/leads/counts`; the Aufträge tiles ask `/api/jobs/counts`. Same
data set, after the changes, one call each with every statement recorded
and then run under `explain (analyze, buffers)`:

| endpoint | statements | sum of execution times, large business (10 000 jobs) | typical (200 jobs) |
|---|---|---|---|
| `/api/profile/pro` | 6 | 1.6 ms | 0.3 ms |
| `/api/jobs?limit=200` | 6 | 14.5 ms | 2.4 ms |
| `/api/jobs/leads/counts` | 4 | 5.4 ms | 0.3 ms |
| `/api/jobs/counts` | 7 | 16.5 ms | 0.7 ms |

A fixed number of statements per endpoint, so no N+1. The largest parts
are the quote outcome rule (below, about 8 ms) and the per-status counts,
which read every job of the business once through the new index:

```
Aggregate (actual time=6.040..6.042 rows=1)
  Buffers: shared hit=207
  ->  Bitmap Heap Scan on jobs (actual time=0.326..3.373 rows=10000)
        Recheck Cond: ((pro_id = '…'::uuid) AND (deleted_at IS NULL))
        Heap Blocks: exact=196
        ->  Bitmap Index Scan on jobs_list_order_idx (actual time=0.294..0.294 rows=10000)
Execution Time: 6.087 ms
```

That grows with the business (196 pages for 10 000 jobs) and stays a few
milliseconds at that size, so no further index was added for it; a
covering index for the counts would cost every job write for little.

### Quote outcome rule (`repositories/jobs.QUOTE_OUTCOME_SQL`)

Four `EXISTS` probes per job, copied by the planner into both the CTE and
the `UPDATE`, gave a cost estimate of 134 149, above `jit_above_cost`
(100 000). Planned afresh on every call, it JIT-compiled every time:

```
Update on jobs j  (cost=38.80..134149.25 rows=11) (actual time=83.6..83.6 rows=0)
JIT:
  Functions: 146
  Timing: Generation 5.6 ms, Optimization 4.4 ms, Emission 72.1 ms, Total 82.1 ms
Execution Time: 89.5 ms
```

Now one lateral `bool_or` aggregate per job over its quotes, and the
candidate set materialised once:

```
Update on jobs j  (cost=14040.82..14162.94 rows=11) (actual time=4.1..4.1 rows=0)
Execution Time: 4.2 ms
```

Same rule; `tests/test_w3_perf_db.py` runs the old and the new statement on
the same rows (expired, lost, live again, won, dated, cancelled by hand)
and compares what each moved and left behind.

### Quote list (`repositories/quotes.list_for_pro`)

`job_paid` was an `EXISTS` next to the `LIMIT`; the planner hashed every
paid invoice on the platform (a sequential scan across all businesses,
58 000 rows) and JIT-compiled the plan. Now the page is cut first and
`job_paid` is a `LIMIT 1` probe per row by `invoices_job_idx`.

### Aufträge list (`repositories/jobs.list_for_pro`) and migration 109

The page joined every job of the business to its customer before sorting,
which made the planner hash the whole customers table (all businesses),
and sorted all 10 000 jobs for a page of 200. Now the count has no join
when there is no search, the page is cut from the jobs and only its rows
are joined. Migration `109_list_order_index.sql` adds an index in the
list's own order:

```
Limit (actual time=0.031..0.122 rows=200)
  ->  Index Scan using jobs_list_order_idx on jobs j (actual time=0.030..0.110 rows=200)
        Index Cond: (pro_id = '…'::uuid)
Execution Time: 0.192 ms        (before: Bitmap Heap Scan + top-N sort, 11.6 ms)
```

The migration uses `create index if not exists` with a 5 s lock timeout;
the file explains how to build it `concurrently` by hand first on a large
table, after which the migration does nothing.

### Invoice list (`repositories/invoices.list_for_pro`)

The reminder and draft-total laterals are now applied to the page only.
Before, the planner priced them for every invoice of the business and
started a parallel worker to sort a few thousand rows.

### User lookups

`where id::text = $1 or legacy_id = $1` (`auth.load_user_and_version`,
`routes/_pro.require_pro_id`, `user_uuid`, `services/plan_guard`, and the
`plan_tier` reads in `auth_routes`) could use no index: every authenticated
request read the whole users table, twice. `auth.id_or_legacy` now passes
the uuid and the legacy text separately, so the lookup is a primary-key
or unique-index probe; legacy ids still work.

## 4. Exports

`GET /api/me/export` (Art. 15/20) loaded every table whole, built one JSON
string, zipped it into memory and copied it into the response. Now
(`backend/services/data_export.py`):

* rows come through a SQL cursor (`DECLARE … NO SCROLL CURSOR`, then
  `FETCH FORWARD 1000`), in one read-only repeatable-read transaction (one
  snapshot for all sections). Not asyncpg's `con.cursor()`: that always
  prepares a named statement, even with the statement cache off, and behind
  the transaction pooler the name can stay on a backend where another
  instance's counter collides with it. DECLARE/FETCH run as unnamed
  statements; `test_w3_perf_db.py` runs the export with the cache off and
  checks `pg_prepared_statements` is empty afterwards;
* each chunk is written into the ZIP entry as it arrives, in exactly the
  layout `json.dumps(..., indent=2)` produced, so the file is unchanged;
* the ZIP goes into a spooled temp file (in memory up to 8 MB, then disk)
  and is streamed out in 64 kB pieces.

Large business, 25 306 rows, ZIP 1.59 MB:

| | before | after |
|---|---|---|
| peak Python memory (tracemalloc) | 156.4 MB | 5.9 MB |
| time | 1.1–1.4 s | 1.2–1.6 s |

`GET /api/invoices/export.zip` (up to 500 PDFs) now also writes into a
spooled file and streams it, instead of holding the archive twice.

No background job: the export is one read-only snapshot that finishes
within a request, and keeping the finished file for a later download would
need storage outside the instance. If exports ever approach the function's
time limit, the same writer can run in a job with a status row.

Limits of this, stated plainly:

* The ZIP is complete in the spooled file before the first byte is sent,
  so the time to the first byte is the whole export, and it must finish
  inside the function's 60 s `maxDuration`. The large synthetic business
  takes under 2 s.
* Not checked against the platform: the hosting platform's limit on the
  size of a function's response, and whether its Python runtime passes the
  streamed body through in pieces or buffers it. The large synthetic
  business gives a 1.6 MB ZIP; a business with several times that data
  should be tried on a preview deployment before go-live. If the limit is
  hit, the file must go to storage and be fetched from there, which is the
  background-job variant above.
* The other large exports were not changed: each is bounded by its own
  filter, not by the life of the account. DATEV, revenue and expense CSVs
  cover one year or quarter of one business; a campaign CSV one campaign;
  the Prospector CSV is for the platform admin only and capped at 50 000
  rows (20 000 by default).

## How to measure again

* Bundle: `cd frontend && CI=true npx craco build`.
* Database: load a large synthetic business into a scratch database, then
  run the statements above with `explain (analyze, buffers)` and, for the
  app's view, through asyncpg with `statement_cache_size=0`.
* Correctness of the rewritten statements and of the export:
  `DATABASE_URL=… python backend/tests/test_w3_perf_db.py`.
