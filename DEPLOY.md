# Deploying to Vercel

Stack: **Vercel** serves the React SPA and runs the FastAPI backend as a
Python serverless function; **Supabase** provides Postgres and Storage. No
other host is involved.

---

## 1 · Import the repo

Vercel → **Add New → Project** → import `dzakmak92/ServiceMarket2`, branch
`claude/zip-extract-md-compare-poze9h`.

Leave the build settings alone — `vercel.json` already declares them:

| | |
|---|---|
| Build | `cd frontend && npm install && npm run build` |
| Output | `frontend/build` |
| Function | `api/index.py`, Python runtime, 1024 MB, 60 s |
| Region | `fra1` (Frankfurt) — EU residency, and closest to the Supabase project in `eu-west-1` |

## 2 · Environment variables

Settings → Environment Variables. Set for **Production** *and* **Preview**.

| Name | Value | Notes |
|---|---|---|
| `DATABASE_URL` | `postgresql://postgres.mctkeujyujhafhbyokvs:PASSWORD@aws-0-eu-west-1.pooler.supabase.com:6543/postgres` | **Transaction pooler**. Serverless opens and drops connections constantly; the direct connection would exhaust its limit within minutes |
| `JWT_SECRET` | a long random string | `openssl rand -base64 48`. Changing it later logs everyone out |
| `SUPABASE_URL` | `https://mctkeujyujhafhbyokvs.supabase.co` | |
| `SUPABASE_SERVICE_KEY` | Supabase → Settings → API → `service_role` | Bypasses RLS. Server-side only — never expose it to the browser |
| `TURNSTILE_SECRET_KEY` | Cloudflare Turnstile secret | Onboarding fails closed without it |
| `REACT_APP_TURNSTILE_SITE_KEY` | Turnstile **site** key | Public by design |
| `REACT_APP_BACKEND_URL` | *(leave empty)* | The API is same-origin under `/api` |
| `FRONTEND_URL` | `https://servicemarket.at` | The canonical origin. Feeds the CORS allowlist and, more importantly, the **password-reset link**. Unset, the link falls back to `request.base_url`, so a reset mail sends the user to whatever host the request happened to arrive on — including the `*.vercel.app` one |
| `ENVIRONMENT` | `production` | Makes auth cookies `Secure` |
| `ADMIN_EMAILS` | `owner@your-domain.at` | Comma-separated. Adds the admin panel to these accounts, on top of the owner's address, which is hard-coded in `backend/auth.py` (`OWNER_ADMIN_EMAIL`) and always admin. An address counts only when that account's `users.is_email_verified` is true. There is no verification mail yet, so set it by hand once: `update users set is_email_verified = true where email = 'owner@your-domain.at';`. Accounts with `role = 'admin'` are admins regardless |
| `PURGE_SECRET` | a long random string | `openssl rand -base64 32`. Authenticates the nightly erasure job. **Without it the job refuses and no account is ever deleted** — see below |
| `CRON_SECRET` | the *same* string as `PURGE_SECRET` | Vercel sends this as `Authorization: Bearer` on every cron invocation; the endpoint accepts either header |
| `RESEND_API_KEY` | Resend API key | **Required for password reset.** Without it no reset mail is sent and locked-out users cannot get back in — see below |
| `MAIL_FROM` | `no-reply@your-domain.at` | Must be a domain verified with your mail provider |
| `SMTP_HOST` etc. | *(alternative to Resend)* | `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_STARTTLS`. Used only when `RESEND_API_KEY` is unset |

If the password contains `@ / # ? : % & +`, percent-encode it — it sits
between `:` and `@` in a URL and an unencoded `@` truncates the hostname.

### Password reset needs a mailer

`POST /api/auth/forgot-password` issues a single-use token and emails a link.
The token machinery is complete — hashed at rest, one hour, one use, all
outstanding tokens invalidated on redemption — but **delivery needs a
provider**. Set `RESEND_API_KEY` and `MAIL_FROM`, or the `SMTP_*` variables.

Until one is set the endpoint still answers normally (it deliberately never
reveals whether an address is registered) and writes the undelivered link to
the server log at WARNING. That is the only way to unlock someone in the
meantime, and it is not a substitute for configuring the mailer.

### The erasure job

`vercel.json` schedules `GET /api/me/purge-due` at 03:00 daily. That endpoint
is what actually carries out an Art. 17 request once the grace period has
expired — until it runs, a user who asked to be deleted is only *scheduled*
for deletion.

It fails closed: with no `PURGE_SECRET` it returns 503 rather than running
unauthenticated, because an endpoint that erases accounts must never be
reachable by accident. Set both variables, then confirm after the first
night that the run is in the Vercel cron log.

## 2b · The custom domain

The production domain is **`servicemarket.at`**. Add it under Settings →
Domains, apex as primary with `www` redirecting to it, then create the DNS
records Vercel displays at the registrar. Current expected state:

| Host | Type | Value |
|---|---|---|
| `servicemarket.at` | `A` | `216.198.79.1` |
| `www.servicemarket.at` | `CNAME` | `cname.vercel-dns.com` |

Vercel serves new projects from `216.198.79.1`; older documentation says
`76.76.21.21`. Use whatever the dashboard shows rather than either of these.

Three things break silently when the domain changes, and none of them
produces an error that names the domain:

- **Turnstile is bound to a hostname allowlist.** The site key must list
  `servicemarket.at`. If it does not, the widget fails on the new domain and
  onboarding refuses *every* new account, because the backend fails closed
  without a valid token. The existing sign-in path is unaffected, so this
  looks like "registration is broken" rather than a domain problem.
- **`FRONTEND_URL`** — see the table above. A reset link pointing at the old
  host is a reset link pointing at a host Google Safe Browsing has flagged.
- **`MAIL_FROM` needs the domain verified with the mail provider.** Owning
  `servicemarket.at` is what makes `no-reply@servicemarket.at` deliverable:
  add the SPF and DKIM records Resend issues, then set `RESEND_API_KEY`.
  Until that is done the reset flow works and the mail never arrives.

Nothing in the application code hardcodes a hostname. Auth cookies are set
without a `domain=` so they are host-only and follow whatever serves them;
CORS matters only for local development because production is same-origin;
and customer-portal and quote share links are built from
`window.location.origin`. The legal pages (Imprint, Terms, Privacy) already
name `servicemarket.at` and `contact@servicemarket.at`.

### On the Safe Browsing warning

`*.vercel.app` preview URLs get flagged as phishing periodically. The
classifier sees a bare email-and-password form on a random-looking subdomain
of a host with a heavily-abused reputation, which is also what a phishing kit
looks like. The flag attaches to the hostname, not to this application, so a
custom domain starts clean — that, not an appeal, is the durable fix. Appeals
go to `safebrowsing.google.com/safebrowsing/report_error/` and typically clear
in 24–72 hours, but on a `vercel.app` host they tend to recur.

## 3 · Deploy and verify

```
https://servicemarket.at/api/health
```

Expected:

```json
{"status":"ok","database":true,"version":"2.0.0","region":"fra1"}
```

`"database": false` means `DATABASE_URL` is wrong or unreachable — run
`python backend/tools/check_db.py` locally with the same value; it names the
cause.

Interactive API docs: `/api/docs`.

---

## What is deployed, and what is not

**Live (70 routes):** auth, customers, jobs, quotes, invoices + PDF, tax
(USt-VA / EÜR / DATEV / expenses), project mode (tasks, materials, diary,
timer, documents, Nachträge), uploads, and the token-scoped customer portal.

**Not deployed yet** — still MongoDB-backed, listed in `.vercelignore`:
billing and subscriptions, the admin panel, push notifications, the business
directory, feedback and support, privacy/data-rights endpoints, live
location, payment links, and the legacy PM/tax/invoicing modules.

They are excluded rather than broken: importing them on Vercel would fail at
cold start because there is no MongoDB. Each returns once ported.

## Serverless constraints worth knowing

- **Pool size is 1 per instance.** Vercel may run many instances at once;
  ten connections each would exhaust the pooler. Set in `api/index.py`.
- **No background tasks.** A serverless function is killed once the response
  is sent, so the old subscription-expiry loop cannot live here. It becomes a
  Vercel Cron or a `pg_cron` job in Supabase.
- **No seeding or index creation at startup.** Those ran on every cold start
  and were MongoDB calls besides.
- **Cold starts** run 1–3 s for Python. Noticeable on the first request after
  idle, invisible afterwards.
- **60 s function limit** (Pro). The Job File PDF embeds up to 24 photos; on
  the Hobby plan's 10 s cap that one endpoint may time out.

## Backups

Nothing backs this system up by default. Supabase's own daily backups depend
on the plan, cannot be downloaded on the free one, and do not cover Storage
objects at all; `backend/tools/export_backup.py` reads MongoDB, which
production no longer uses. Invoices must be kept 7 years (AT, § 132 BAO) or
10 (DE, § 147 AO), so a copy you control is not optional.

`backend/tools/backup_pg.py` makes one:

```bash
DATABASE_URL='postgresql://postgres:<pw>@db.<ref>.supabase.co:5432/postgres' \
SUPABASE_URL=https://<ref>.supabase.co SUPABASE_SERVICE_KEY=<service key> \
  python backend/tools/backup_pg.py --out /srv/sm-backups
```

- **Database:** `pg_dump` of the `public` schema in custom format to
  `db/servicemarket-<UTC>.dump`, read back with `pg_restore --list` before the
  run counts as good. Use port **5432** (direct or session pooler), not the
  app's 6543 transaction pooler, which pg_dump cannot use; the tool refuses
  it. `pg_dump` must be at least the server's major version.
- **Storage:** every object in the five buckets, mirrored to
  `storage/<bucket>/<key>`. Keys are never rewritten, so later runs only
  fetch what is new.
- **Manifest:** `manifests/<UTC>.json` lists sizes, the dump's sha256 and
  every error. The exit status is non-zero if anything failed, so a cron job
  can alert on it.
- **Restore** into an empty database, then copy the buckets back:
  `python backend/tools/backup_pg.py --restore db/<file>.dump --target "$EMPTY_DB_URL"`.
  It installs the extensions migration 001 needs and stops at the first
  error. This was rehearsed against Postgres 16: all 44 tables came back with
  identical row counts, case-insensitive email lookup included. Repeat the
  rehearsal against a scratch Supabase project before relying on it.

Run it nightly from a machine you control — not from Vercel, whose functions
stop after 60 s — for example `17 3 * * * cd /srv/servicemarket2 && python
backend/tools/backup_pg.py --out /srv/sm-backups`. The output holds every
customer's personal data: keep it on an encrypted volume inside the EU,
readable only by you, and delete old dumps on a schedule you state in the
Datenschutzerklärung.

**Still to decide:** whether to enable Supabase point-in-time recovery
(a paid add-on; check Project Settings → Database → Backups for what the
current plan includes), where the nightly job runs, where the encrypted copy
lives, and how long dumps are kept.

## Still to do before this replaces Emergent entirely

1. **Extract the MongoDB data** — it lives in Emergent's container. Do this
   before cancelling anything. `backend/tools/export_backup.py`.
2. **Import it** — `backend/tools/import_from_mongo.py`.
3. **Move the GridFS binaries** — `backend/tools/migrate_gridfs.py`.
4. **Replace `emergentintegrations`** — the real Stripe SDK for payments, a
   direct LLM SDK for receipt OCR and classification. The Stripe webhook in
   `api/index.py` is a logged placeholder until then.
5. **Port the remaining routes** listed above.

### Optional — AI features (B2 lead structuring, B5 vision)

Absent by default, and absent is a supported state: the app runs exactly as it
does without them.

| Variable | Example | Notes |
|---|---|---|
| `LLM_BASE_URL` | `https://api.mistral.ai/v1` | Any OpenAI-compatible endpoint |
| `LLM_API_KEY` | | Provider key |
| `LLM_MODEL` | `pixtral-12b-2409` | Vision-capable model for B5 |
| `LLM_VISION` | `1` | **Separate switch.** Without it images are refused even with a valid key |
| `LLM_PROVIDER` | `Mistral (EU)` | Label recorded in the audit trail and disclosed to customers |

**On choosing a provider.** Job photos are the inside of a customer's home —
personal data under DSGVO, and you are the controller. Two things follow:

- Free tiers that train on submitted data (Mistral's Experiment tier, Google's
  free tier) are fine for development against synthetic photos and unsuitable
  for real customer images.
- The hosted Chinese APIs — DeepSeek, Qwen, Kimi, GLM — process prompts in
  China, which has no EU adequacy decision, and Chinese law can compel
  disclosure. Their *weights* are open (Qwen3 Apache 2.0, DeepSeek and GLM
  MIT), so the same models can run on EU infrastructure (Scaleway, OVH,
  Nebius) or self-hosted. That keeps the capability and removes the transfer.

`LLM_VISION` exists so that setting a key can never silently start sending
photos: enabling it is a decision made on purpose, with a processor agreement
behind it.
