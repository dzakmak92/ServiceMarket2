# Deploying to Vercel

Stack: **Vercel** serves the React SPA and runs the FastAPI backend as a
Python serverless function; **Supabase** provides Postgres and Storage. No
other host is involved.

---

## 1 · Import the repo

Vercel → **Add New → Project** → import `dzakmak92/ServiceMarket2`; production
deploys from `main`.

Leave the build settings alone — `vercel.json` already declares them:

| | |
|---|---|
| Build | copies `.claude/skills/hosting-manager` into `backend/skills/`, then `cd frontend && npm install && GENERATE_SOURCEMAP=false npm run build` (the CI job in `.github/workflows/build.yml` runs the same build with `CI=true`) |
| Output | `frontend/build` |
| Function | `api/index.py`, Python runtime, `maxDuration` 60 s, bundles `backend/**` minus `.vercelignore` |
| Cron | one entry per job, `GET /api/cron/<job>`: daily from 03:00 UTC five minutes apart (17 entries; `campaign_tick` and `demo_build_queue` are not scheduled) — see "The nightly jobs" below |
| Headers | security headers on every path; a Content-Security-Policy on every non-`/api` path — see "Security headers" below |
| Region | `fra1` (Frankfurt) — EU residency, and closest to the Supabase project in `eu-west-1` |

## 2 · Environment variables

Settings → Environment Variables. Set for **Production** *and* **Preview**.

Every variable the code reads, grouped by who reads it. "—" means unset is
a supported state.

**The function (`api/index.py` and `backend/`)**

| Name | Value | Default | Notes |
|---|---|---|---|
| `DATABASE_URL` | `postgresql://postgres.mctkeujyujhafhbyokvs:PASSWORD@aws-0-eu-west-1.pooler.supabase.com:6543/postgres` | required | **Transaction pooler**. Serverless opens and drops connections constantly; the direct connection would exhaust its limit within minutes. Port 6543 also switches asyncpg's statement cache off, which the pooler requires |
| `JWT_SECRET` | a long random string | required | `openssl rand -base64 48`. Changing it later logs everyone out. Without it every authenticated request fails |
| `SUPABASE_URL` | `https://mctkeujyujhafhbyokvs.supabase.co` | — | Storage. Without it and the key below, uploads answer 503 |
| `SUPABASE_SERVICE_KEY` | Supabase → Settings → API → `service_role` | — | Bypasses RLS. Server-side only — never expose it to the browser |
| `FRONTEND_URL` | `https://servicemarket.at` | — | The canonical origin. Feeds the CORS allowlist and, more importantly, the **password-reset link**. Unset, the link falls back to `request.base_url`, so a reset mail sends the user to whatever host the request happened to arrive on — including the `*.vercel.app` one. In production a localhost value is ignored for CORS |
| `ENVIRONMENT` | `production` | — | Makes auth cookies `Secure`, turns off `/api/docs`, `/api/redoc` and `/api/openapi.json`, and drops the localhost CORS origins. Vercel's own `VERCEL_ENV=production` (set automatically) counts the same, so preview deployments keep the docs |
| `ADMIN_EMAILS` | `owner@your-domain.at` | — | Comma-separated. Adds the admin panel to these accounts, on top of the owner's address, which is hard-coded in `backend/auth.py` (`OWNER_ADMIN_EMAIL`) and always admin. An address counts only when that account's `users.is_email_verified` is true. There is no verification mail yet, so set it by hand once: `update users set is_email_verified = true where email = 'owner@your-domain.at';`. Accounts with `role = 'admin'` are admins regardless |
| `ADMIN_MFA_REQUIRED` | `1` | — (optional) | Two-factor login for admins (migration 106, see "Admin two-factor login and audit trail" below). `1` (or `true`, `yes`, `on`): every admin and owner route answers 403 "Zwei-Faktor einrichten" to an admin who has not set it up; the set-up under Admin → Sicherheit (`/api/auth/mfa/*`) stays reachable. Unset: each admin may switch it on. Apply migration 106 before setting it. Tenants are never affected |
| `AUDIT_RETENTION_DAYS` | integer, e.g. `730` | — (keep) | How long the admin audit trail (`admin_audit`, migration 106) is kept. The nightly `security_traces` job deletes older rows. Unset, `0` or not a number: kept |
| `REGISTRATION_MODE` | `open` or `invite` | `open` | Who may create an account (`routes/auth_routes.py`). `open` (also when unset or empty, the default since go-live package P5): anyone may sign up and starts the 30-day trial (Explorer, see "Plans, trial and paywalls" below). An invite token (`/auth?invite=…`) is optional: a valid one links the prospect exactly as in invite mode; an invalid, used or expired one does not stop the sign-up, the account is opened without the link and the answer carries `invite_status: "invalid"`, so the page shows a short note. `invite` (also any other, misspelt value): `/api/auth/register` needs a valid, unused, unexpired Prospector invite token (created in the prospect file); without one it answers 403 before anything is written, and the sign-up spends the token and links the prospect. There is no exemption in invite mode, the admin addresses included. Before setting `is_email_verified` for an admin address (see `ADMIN_EMAILS`), check that the account is the one you opened yourself (`select id, created_at from users where email = …`). Sign-in, password reset and existing accounts are unaffected by the mode. The sign-in page reads it from `GET /api/auth/registration` (public, `{mode}`, no secrets) |
| `PURGE_SECRET` | a long random string | — | `openssl rand -base64 32`. Authenticates the nightly jobs (the erasure among them). **Without it every job refuses and no account is ever deleted** — see below |
| `CRON_SECRET` | the *same* string as `PURGE_SECRET` | — | Read by the code only to say whether it is set and equal (Admin → Einrichtung), and by the manual `/api/recurring/top-up`. Vercel sends it as `Authorization: Bearer` on every cron invocation, and the job endpoints (`/api/cron/<job>`, `/api/me/purge-due`) compare that with `PURGE_SECRET` |
| `RESEND_API_KEY` | Resend API key | — | **Required for password reset.** Without a mailer no reset mail is sent and a locked-out user cannot get back in — see below |
| `MAIL_FROM` | `no-reply@your-domain.at` | `no-reply@servicemarket.at` | Must be a domain verified with your mail provider |
| `CAMPAIGN_MAIL_FROM` | `Name <kampagne@mail.your-domain.at>` | — | **Owner decision pending.** The sender of every campaign e-mail (steps, the opt-in confirmation, the invite from a campaign file), on its own subdomain so complaints about campaign mail cannot hurt password resets and documents; the display name is shown in front of the address. Must be verified with the mail provider. Unset, not one plain address, or on the domain of `MAIL_FROM`: campaign e-mail cannot be switched on, a switch left on sends nothing, and nothing falls back to `MAIL_FROM`. See "Outreach hardening" below |
| `OBJECTION_GRACE_DAYS` | whole days, 1–3650 | — | **Owner decision pending.** After an objection through a campaign link the business is blocked at once and its data erased after this many days (`objection_erasure` job). Unset: erased at once, as before. No default is assumed |
| `PROSPECT_RETENTION_DAYS` | whole days, 1–3650 | — | **Owner decision pending.** Prospects without an answer, consent, account or site are deleted this many days after the last contact (`prospect_retention` job). Unset: off, nothing is deleted. No default is assumed |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_STARTTLS` | *(alternative to Resend)* | port `587`, STARTTLS on | Used only when `RESEND_API_KEY` is unset |
| `RESEND_WEBHOOK_SECRET` | the signing secret Resend shows for the webhook (`whsec_…`) | — | Bounces and spam complaints for documents sent by the platform (see "Documents sent by the platform" below). Unset, `/api/webhook/resend` answers 503 and accepts nothing |
| `DOC_MAIL_MAX_PER_HOUR` | integer | `30` | How many quotes, invoices and reminders one business may send by e-mail per hour (every attempt counts, failed ones too) |
| `PRIVACY_NOTIFY_EMAIL` | comma-separated addresses | the admin list | Who is mailed when a data-subject request arrives |
| `DB_POOL_MIN` / `DB_POOL_MAX` | integers | `0` / `3` | Connections per function instance. None idle, because an instance can sit frozen and the pooler counts open clients; a few rather than one, because one serialised overlapping requests. Raise `DB_POOL_MAX` only with the pooler's client limit in mind (instances × max) |
| `DB_ACQUIRE_TIMEOUT` | seconds | `10` | How long a request waits for a free connection before answering 503 with `Retry-After` |
| `DB_COMMAND_TIMEOUT` | seconds | `30` | Longest a single statement may run |
| `DB_CONNECT_TIMEOUT` | seconds | `10` | Longest opening a connection may take, so an unreachable database fails fast instead of eating the 60 s |
| `DB_MAX_IDLE` | seconds | `60` | An idle connection is closed after this |
| `ANTHROPIC_API_KEY` | Anthropic API key | — | Prospector "Build website" (`services/site_builder.py`). Without it the button reports what is missing |
| `TREG_TOKEN` | Treg token | — | Prospector sourcing and the site builder's research (place, reviews, web mentions). Without it sourcing is off |
| `SITE_BUILDER_BUDGET_USD` | number | `8` | Spending cap per website build |
| `SITE_BUILDER_MAX_MINUTES` | minutes | `120` (at least 15) | Time cap per website build |
| `AI_QUOTE_ENABLED` | `1` | — | Switches on "KI-Entwurf" in the calculator (`services/ai_quote.py`): a first quote draft from a description and photos. Needs `ANTHROPIC_API_KEY` and migration 117 too. **Unset or anything but `1`: off**, no business sees the button. An owner decision, see "Owner decisions pending" |
| `AI_QUOTE_MODEL` | a model id of the AI provider | the site builder's model (`MODEL` in `services/site_builder.py`) | The model that reads the description. A model of its own needs `AI_QUOTE_TOKEN_PRICES`, or the feature stays off |
| `AI_QUOTE_TOKEN_PRICES` | `input,output` in USD per million tokens, e.g. `1.5,7.5` | the prices of the site builder's model (`TOKEN_USD_PER_MTOK` beside it) | What the monthly budget is counted with. Take both figures from the provider's price page |
| `CLAUDE_ROUTINE_URL` / `CLAUDE_ROUTINE_TOKEN` | routine fire URL and token | — | Prospector website chat (`services/site_builder_chat.py`). The misspelling `CLOUDE_…` is accepted too |
| `TURNSTILE_SITE_KEY` / `TURNSTILE_SECRET_KEY` | a Cloudflare Turnstile key pair | — | Anfragen-Rechner (`routes/site_open_routes.py`): with **both** set, a website enquiry needs a Turnstile token. The widget runs on the businesses' own domains, so the site key must allow those hostnames (or any hostname). Unset, enquiries are still protected by the honeypot and the rate limit |
| `VERCEL_ENV`, `VERCEL_REGION`, `VERCEL_GIT_COMMIT_SHA` | *(set by Vercel)* | — | Production detection; the region `/api/health` reports to an admin; the commit (first 12 characters) recorded as the release of every error (see "Error tracking") |
| `ERROR_ALERT_EMAIL` | an address, or up to five comma-separated | — | Who the nightly `error_digest` mails new or reopened errors to (see "Error tracking"). **Unset: no mail**, the errors still show in Admin → Fehler. An owner decision, listed under "Owner decisions pending" |
| `DECLINED_ENQUIRY_RETENTION_DAYS` | whole number of days | — | How long a declined enquiry is kept after the decline before the nightly `declined_enquiries` job deletes it. **Unset, empty or 0: kept**, the job does nothing. No default period is assumed: an owner decision, see "Owner decisions pending" |

**The frontend build**

| Name | Value | Notes |
|---|---|---|
| `REACT_APP_BACKEND_URL` | *(leave empty)* | The API is same-origin under `/api`. Unset in a production build means the same |
| `ENABLE_HEALTH_CHECK` | `true` | Development server only (craco) |

**Tools and tests (never set on Vercel)**

| Name | Read by | Notes |
|---|---|---|
| `SUPABASE_ANON_KEY`, `PROSPECTOR_SECRET` (+ `SUPABASE_URL`, `TREG_TOKEN`) | `backend/tools/prospector/*.py` | The sourcing and website-rating scripts, run from a workstation |
| `MONGO_URL`, `DB_NAME` | `backend/tools/export_backup.py`, `import_from_mongo.py`, `migrate_gridfs.py`, `restore_backup.py` | The MongoDB-era data, until it is imported |
| `PG_DUMP` | `backend/tools/backup_pg.py` | Path to a `pg_dump` at least as new as the server |
| `SM_API_URL`, `SM_ADMIN`, `SM_PRO` | `backend/tests/test_ops_admin.py` | Optional live half of that test (`email:password` pairs) |
| `BACKUP_TEST_DSN`, `BACKUP_TEST_RESTORE_DSN` | `backend/tests/test_backup_pg.py` | Optional dump/restore rehearsal |
| `SCRIPT_TEST_TIMEOUT` | `backend/tests/conftest.py` | Seconds per script-style test under pytest (default 900) |
| `DATABASE_URL`, `PYTHON`, `DB_TEST_TIMEOUT`, `DB_TESTS_LOG_DIR`, `DB_TESTS_VERBOSE`, `DB_TESTS_ALLOW_REMOTE` | `backend/tools/run_db_tests.sh` | Runs every `backend/tests/*_db.py` on its own fresh copy of a database with all migrations applied, as the `db-tests` CI job does (`.github/workflows/build.yml`, Postgres 16). `DATABASE_URL` names a **local** scratch server the script may create databases and roles on, e.g. `postgresql://postgres@127.0.0.1:5432/postgres?sslmode=disable`; it refuses any other host unless `DB_TESTS_ALLOW_REMOTE=1`. Never a shared or production server |

**Not read by any code** — safe to delete from the Vercel project if they are
set: `REACT_APP_TURNSTILE_SITE_KEY` (the challenge was removed from
onboarding; `TURNSTILE_SECRET_KEY` is read again, by the Anfragen-Rechner, see
above), and every `LLM_*` variable (nothing reads them).

If the password contains `@ / # ? : % & +`, percent-encode it — it sits
between `:` and `@` in a URL and an unencoded `@` truncates the hostname.

### Admin → Einrichtung: what is missing

After setting variables, open **Admin → Einrichtung** (`/admin?tab=setup`,
admin only). It lists the variables above that matter, grouped by what does
not work without them (`backend/services/setup_check.py`, `ITEMS`), each as
required, recommended or an owner decision. It says only **whether** a
variable is set, never its value, its length or a part of it;
`PURGE_SECRET` and `CRON_SECRET` are compared and answered as equal or not
(a line break at the end of `PURGE_SECRET` counts as not equal, because
Vercel's call would be refused). One of a pair without the other (Turnstile)
is a fault. The number of missing required settings is on the admin
overview and in the menu. "Gesetzt" is not "funktioniert", so two checks can
be started there, at most five of each in a row, both in the audit trail:

- **Test-Mail**: one mail to the signed-in admin's own address.
- **Dateispeicher**: writes, reads and deletes a 1 × 1 pixel PNG under
  `setup-check/` in the `documents` bucket and names the step that failed.

A variable added to the table above also goes into `ITEMS` (or, with the
reason, into `NOT_CHECKED`); `backend/tests/test_setup_check.py` fails
otherwise.

**Last run of every job** (migration **112**, `cron_job_runs`, one row per
job): the same page shows the last successful run and warns when a scheduled
job has had none for more than 26 hours, or when its latest run failed. The
unscheduled jobs are listed and never warned about. A call refused for its
secret shows there too, with the reason (`PURGE_SECRET` missing here, no
secret sent, wrong secret). Anyone can cause such a refusal, so it is
written at most once a minute per job and never adds a row for an unknown
name. Before 112 has run the page says that the runs are not known; the jobs
run either way.

**Uploads** are checked by content, not by name or declared type
(`storage.check_upload`): JPG, PNG, WebP, HEIC (job photos) and PDF as each
bucket allows. SVG is no longer accepted anywhere; files stored earlier keep
working, and the buckets still allow the type so that a backup holding one
can be restored.

### Password reset needs a mailer

`POST /api/auth/forgot-password` issues a single-use token and emails a link.
The token machinery is complete — hashed at rest, one hour, one use, all
outstanding tokens invalidated on redemption — but **delivery needs a
provider**. Set `RESEND_API_KEY` and `MAIL_FROM`, or the `SMTP_*` variables.

Until one is set the endpoint still answers normally (it deliberately never
reveals whether an address is registered), but **a reset cannot be
completed**: the link is not written anywhere. It used to be logged, which
made the log a list of working account takeovers for anyone with access to
the Vercel dashboard or a log drain; now only "password reset mail for user
<id> could not be sent" is logged at ERROR. Configure Resend before relying
on self-service resets. The Resend request itself (endpoint, bearer key,
sender, recipient, link in the body) is covered by
`backend/tests/test_reset_mail.py` against a mocked HTTP call.

### The nightly jobs

The scheduled work is nineteen jobs (`backend/services/cron_jobs.py`, `JOBS`),
each callable on its own at `GET` or `POST /api/cron/<job>` with the same
secret. `vercel.json` schedules each one as its own cron entry, in this
order, so every job gets its own function call and its own 60 s instead of
sharing one. They run once a day, five minutes apart. Two jobs are not
scheduled (`UNSCHEDULED` in `cron_jobs.py`), but stay callable with the
secret: `campaign_tick`, because the owner sends campaign e-mail by hand
("E-Mails jetzt senden"), and `demo_build_queue`, because it must run every
few minutes, which the Hobby plan does not allow:

| UTC | Job | What it does |
|---|---|---|
| 03:00 | `erasure` | Art. 17: carries out the deletions whose grace period expired |
| 03:05 | `objection_erasure` | erases businesses that objected through their campaign link once `OBJECTION_GRACE_DAYS` is over; flags an account or customer for the owner instead (105). Finds nothing while the variable is unset |
| not scheduled | `campaign_tick` | sends the confirmation links of consents still waiting for theirs (at most 25 per run, each once), then due Kampagnen e-mail steps from their send time on, on their day and later days alike, so an overdue step never goes out at night (only with the owner's switch on, `CAMPAIGN_MAIL_FROM` set, a mailer, and to confirmed addresses). The unique send claim (096) keeps overlapping runs to one e-mail per business and step |
| 03:10 | `price_index` | rebuilds the pooled price index (086), after the erasure |
| 03:15 | `quote_expiry` | closes offers past their validity date |
| 03:20 | `recurring_top_up` | keeps recurring contracts' visits 90 days ahead |
| 03:25 | `overdue_marking` | marks unpaid invoices past their due date overdue |
| 03:30 | `security_traces` | deletes spent reset tokens and old login-throttle counters (also those of two-factor codes), and admin audit rows older than `AUDIT_RETENTION_DAYS` when set |
| 03:35 | `prospect_purge` | purges old Prospector demos and builds |
| 03:40 | `build_expiry` | closes website builds nobody polls any more |
| 03:45 | `calculator_hits` | deletes Anfragen-Rechner rate-limit rows older than two days (093) |
| 03:50 | `held_enquiries` | deletes held website enquiries that are due (098, see "Plans, trial and paywalls") |
| 03:55 | `speed_to_lead` | deletes spent e-mail confirmation tokens after a week and enquirer-mail counters after two days (100, see "Speed to lead") |
| 04:00 | `prospect_retention` | deletes prospects past `PROSPECT_RETENTION_DAYS` without an answer (105); off while unset |
| not scheduled | `demo_build_queue` | starts preview builds queued from a campaign file within the monthly build budget and the concurrency limit, and polls the running ones (105) |
| 04:05 | `declined_enquiries` | deletes declined enquiries `DECLINED_ENQUIRY_RETENTION_DAYS` after the decline; unset, it keeps them and does nothing (104, see "Owner decisions pending") |
| 04:10 | `period_billing` | writes Abo starts, plan changes and agreed ends into the plans, then drafts the invoice of every due period of a Wartungsvertrag or Abo, once each; drafts only (110, see "Abo and billing by period") |
| 04:15 | `maintenance_reminders` | one notice in the app per maintenance visit that is due within the contract's days and not scheduled yet; for contracts with "Kunden automatisch erinnern" on, one e-mail to the customer about a scheduled visit (114, see "Photos, review requests and maintenance reminders") |
| 04:20 | `error_digest` | mails errors that are new or came back since the last digest to `ERROR_ALERT_EMAIL` (each once), deletes errors not seen for 90 days (104, see "Error tracking"); last, so a job that failed tonight is in it |

Seventeen entries, each once a day: within the Hobby plan's cron limits (at
most once a day each, and not at an exact minute). The bulk preview queue
("Vorschauen bauen" in a campaign file) is hidden while `demo_build_queue`
is not scheduled: on the Pro plan, add it back to `vercel.json` with
`*/10 * * * *` and set `BUILD_QUEUE_ON` in `KampagneAktePage.jsx`. Check the current cron limits in the Vercel dashboard
before adding more entries.

Each job has its own time budget below the 60 s function limit; one that
runs out is stopped and reported as `timed_out`, with what it had already
committed as its `result` (marked `partial: true`; the erasure, the build
expiry and the campaign tick record their counts as they go). A campaign
tick whose own sending budget ran out with due e-mails unsent reports
`campaign_emails_left: true` and fails, so a backlog that waits a day does
not look like a clean night. Every job is idempotent: a
second run, or a retry, finds nothing left to do. Each answers with a report
(`{job, ok, seconds, budget_s, result}`, plus `error` when not ok) and with
**500** when it failed, so a broken night shows as a failed cron invocation
in the Vercel cron log rather than a green one. An account whose deletion had
to be postponed (its files could not be erased) fails the `erasure` job.
`GET /api/cron` (secret required) lists the jobs and their budgets.

The erasure job is what actually carries out an Art. 17 request once the
grace period has expired — until it runs, a user who asked to be deleted is
only *scheduled* for deletion. Every job fails closed: with no
`PURGE_SECRET` it returns 503 rather than running unauthenticated, because
an endpoint that erases accounts must never be reachable by accident. Set
both variables, then confirm after the first night under Admin → Einrichtung
that every job shows a successful run.

`GET /api/me/purge-due`, the old single endpoint, still works and is no
longer scheduled: it is the dispatcher for a manual run (or anything still
calling it). It runs every job in the order above, each within its own budget
and what is left of 55 s, carries on after a job fails, and answers with every
job's counts at the top level as before, `jobs` (one report each), and
`failures` plus a 500 when any job failed or was not reached in time. To run
one job by hand: `GET /api/cron/<job>` with `Authorization: Bearer
<PURGE_SECRET>` or the `x-purge-secret` header. A failed job answers 500
and is recorded in the error log as its own group, route
`/api/cron/<job>` (the job's name), type `CronJobFailed` (`CronJobTimeout`
when its budget ran out), with the report's error (scrubbed) as the
message; also when the dispatcher ran it. So every job that fails is in the
next morning's error digest by name — see "Error tracking" below.

## Plans, trial and paywalls

Migration **098** (`098_plans_trial.sql`) gives every business a plan
(`pro_profiles.plan`: `explorer` = the trial, `solo`, `team`, `solo_plus`,
`team_plus`), a status (`trial`, `active`, `ended`) and a trial end. Apply it
like any other migration (`python backend/tools/migrate.py`), together with
the deploy. Code that is live before 098 has run limits nothing and shows no
plan (`GET /api/plan` answers a neutral state, the Anfragen counts show no
held enquiries); nothing answers 500 in that window.
Right after it has run, activate the plan of every business that already
pays (Admin → Pläne): from that moment every existing business is in the
trial, and one with more than 10 documents in a section gets 402 on new
ones and has new website enquiries held until its plan is active.

- **Existing businesses** start a 30-day trial on the day 098 runs. A new
  business's trial runs 30 days from when it is set up (its profile is
  created at onboarding), so finishing onboarding late does not start with
  a trial that is already over. `plan_tier` is
  kept equal to `plan` by a trigger, so older code reading it stays right.
- **The rules** are in one module, `backend/services/plans.py` (unit tested
  in `tests/test_plans.py`); `services/plan_guard.py` loads the stored plan
  and the counts. Trial: everything Team has plus the website widget, at
  most 10 per business each of Kalkulationen, Angebote (a quote with its
  versions counts once), Aufträge, Projekte, Rechnungen (Storno never
  counts), Wartungsverträge, Ausgaben and Anfragen. The 11th answers
  **402** `{code: "plan_limit", section, limit, used}`. Solo has no projects
  (`plan_feature`), Team adds projects, the Plus plans add the widget.
  Every job counts in exactly one section (`plans.job_section`): a project
  in Projekte however it was made (also "Neues Projekt" through the capture
  form, or a quote accepted as a project), an enquiry in Anfragen, a
  Wartung visit in none, every other job in Aufträge (also the job an
  estimator quote makes). Changing a job's mode into another section is a
  create there. Counting and creating run under one lock per business and
  section (`plan_guard.creating`), so parallel requests cannot pass the
  limit; website enquiries likewise (`plan_guard.enquiry_slot`).
- **After the trial without a plan** the account is read-only: one
  dependency on every mounted router (`plan_guard.gate`, wired in
  `api/index.py`) answers 402 `plan_required` to every mutating tenant call
  except the routes listed in `plans.NEVER_LIMITED` (customers, Storno,
  payments, reminders, sending existing documents, settings, uploads,
  notifications, the GDPR and export routes, the plan request). Reading and
  exporting always work. A new route is refused until it is either in that
  list or deliberately allowed: `tests/test_plans_db.py` walks every
  mounted route.
- **Website enquiries** the plan does not take (past the trial's 10, after
  the trial without a plan, on a plan without the widget) are accepted with
  the normal success answer and stored in `held_enquiries`: no customer, no
  job, nothing in lists or searches. The business sees only "N weitere
  Anfragen warten – Plan wählen" and a notification without the enquirer's
  details. Activating any plan writes them as leads at once. The nightly
  purge deletes them 30 days after the trial or plan ended without a plan;
  on an active plan without the widget they are kept until a plan with it
  releases them (or that plan ends and the 30 days run).
- **Admins are never limited**: `role = 'admin'` and the verified
  `ADMIN_EMAILS` addresses, the owner's included.
- **Prices and plan names** shown on "Plan wählen" (`/billing`) come only
  from the owner catalogue (`backend/data/owner_catalog.json` with the
  "Mein Katalog" overrides of migration 092); items whose status says
  "geplant" are not shown. "Plan anfragen" stores a request
  (`plan_requests`) and notifies the admins in the app, and by mail when a
  mailer is configured. Nothing is charged by the app.
- **Admin → Pläne** lists every business with plan, status, trial end,
  usage and held enquiries; activates a plan, extends a trial by N days (not
  while a plan is active), ends a plan, and marks requests done (activating
  a plan also closes the business's open request). Each action
  is recorded in `plan_events` (who, when, what). Ending or downgrading
  never deletes data.

## Lead to cash: reopen, spam, lost quotes, Auftrag → Projekt

Migration **099** (`099_lead_to_cash_chain.sql`). Apply it with the deploy,
like 098. Code that is live before it has run behaves as before: no Spam
tab content, quotes leave their job alone, "Verloren" is saved without its
short reason, no project link (the link answers 409). Every statement that
names a 099 column is behind `jobs.chain_ready()`; marking a quote lost,
the customer's decline in the portal and reopening a quote are tested with
the 099 quote columns removed (`test_lead_chain_db.py`, 5e). Still, apply
099 together with the code rather than leave a window. The project link's
foreign key uses `on delete set null (project_id)`, which needs
PostgreSQL 15 or later: check the live server's version before applying.

**What the first run after 099 does to existing data.** The first nightly
`/api/me/purge-due` (or the first time a business opens its job or quote
lists) expires every sent quote past its date, as before, and then moves
every job still in 'quoted' whose quotes are all lost (declined or marked
verloren) or past their date, with none open or accepted, to `cancelled`
with `quote_outcome` lost or expired. Not moved: a job with an appointment
still ahead (`scheduled_end`, or `scheduled_start`, in the future) stays
'quoted' and in the calendar until that date has passed; a job with no
quote that ever went out; a job cancelled by hand. Nothing is deleted, and
each moved job can be brought back: reopen a quote (an expired one gets a
new validity date: the business's own, or as many days from today as the
offer originally ran), send a new one, or set the status to accepted ("the
order came by phone"), or give it a date with the order confirmed.

- **Anfragen:** a declined enquiry can be reopened (filter "Abgelehnt",
  "Wieder öffnen"). "Als Spam markieren" takes an open enquiry out of the
  inbox, every count and the plan's Anfragen, and deletes its bell
  entries; "Kein Spam" in the Spam tab undoes it (402 at the trial's limit,
  as a new enquiry would be). A new website enquiry from the same e-mail or
  phone to the same business is written straight into Spam: no customer
  record, no notification, not counted, never held. Matching is per
  business only. Who declined, reopened or marked what, and when, is in
  `lead_events` and on the Anfrage-Akte.
- **Quotes:** "Verloren" takes an optional reason (zu teuer, anderer
  Anbieter, Zeitpunkt, keine Rückmeldung, Umfang geändert, Sonstiges) and
  free text. When every offer on a job is lost or past its date, the job
  leaves 'quoted' (`status` cancelled, `quote_outcome` lost or expired);
  reopening a quote, sending a new one or an acceptance brings it back. A
  still-valid quote keeps the job 'quoted', so the customer's link still
  accepts it. Expiry runs in the nightly `/api/me/purge-due` and whenever
  the business opens its job or quote lists; jobs left in 'quoted' by
  older quotes move on the first of those runs after 099.
- **Auftrag → Projekt:** `PUT /api/jobs/{id}/project` links a plain job to a
  project of the same business (`jobs.project_id`); "Aus Auftrag ein
  Projekt machen" saves `mode = 'project'`. Both need a plan with Projekte
  (402 `plan_feature` on Solo); unlinking never does.

## Speed to lead: e-mail confirmation, enquirer mail, widget approval

Migration **100** (`100_speed_to_lead.sql`) adds two tables
(`email_verification_tokens`, `enquiry_confirmations`, both RLS-closed) and
`pro_profiles.rates_confirmed_at`. It changes no account: whoever is
verified stays verified, whoever is not stays unverified. Apply it with the
deploy. Code that is live before 100 has run keeps the settings page and the
admin list working (prices count as not confirmed); the confirmation links
and the enquirer mail are not sent (logged, sign-up and enquiries still
work), and the three new routes (verify, resend, confirm prices) fail.

- **Sign-up** mails a link to `{FRONTEND_URL}/verify?token=…` (48 hours,
  single use, only its SHA-256 stored, bound to the address). "Bestätigungs-
  Mail erneut senden" (`POST /api/auth/resend-verification`) allows 3 an
  hour and 10 a day per account (429 above). Without a mailer the link is
  not sent and nothing fails; an admin can set `users.is_email_verified`.
  Parallel clicks cannot get past the limit (counted and stored under a
  per-account lock).
- **ADMIN_EMAILS**: an address on that list counts as admin once confirmed,
  so its link is redeemed only from a signed-in session of that same
  account (403 `needs_session` otherwise, nothing spent). Someone who
  registered the address with their own password therefore cannot become
  admin when the mailbox's owner clicks the link. Where an ADMIN_EMAILS
  address has no account yet, create it before opening sign-up, or set
  `is_email_verified` by hand for the real owner's account.
- **Until confirmed**, mails to the business carry no personal data (the
  in-app notice does): a website enquiry mails "new enquiry, details in the
  app", a quote, Nachtrag or Abnahme mails its number and "details in the
  app", anything else a neutral notice. No notice is dropped. Admins are
  never asked. Existing unconfirmed accounts get no mail at deploy; the
  banner in the app asks them to confirm.
- **The enquirer** gets a short German confirmation for every enquiry that
  becomes a lead (not for held enquiries, the honeypot or texts with links),
  at most 3 per mailbox in 24 hours across businesses (`+tag` and Gmail
  dots count as the same mailbox) and at most 30 a day per business; only
  a keyed hash of the address is kept, and the nightly purge deletes it
  after 2 days. It is sent after the answer to the visitor (5 s timeout),
  and a send the provider refused gives the slot back. The visitor's name
  is echoed only when it looks like a name; a business name with a link,
  domain, address or phone number is not used (neutral subject). Reply-To
  is the saved "Kontakt für Besucher" address, only when it is also the
  confirmed login address; the login address is never shown to visitors
  otherwise.
- **Switching the widget on** needs a confirmed address and, for calculator
  modes, a verified Gewerbeschein and "Preise bestätigt" (settings page).
  The check and the save run in one transaction with the widget row
  locked. "Preise bestätigt" needs an hourly rate, and is cleared by a
  trigger when the hourly rate or a rate the business typed changes (rates
  learnt from accepted quotes do not clear it). Widgets that already run
  are not switched off: **Admin → Gewerke & Freigaben → Website-Widgets
  ohne Freigabe** lists them (also those whose prices changed).
- **Site builders**: the snippet carries `data-api`. A builder that frames
  custom code on its own host needs that host listed under Websites; a
  sandboxed frame (`Origin: null`) is refused with 403 `origin_opaque`
  before anything is stored (see `routes/site_open_routes.py`).

## Documents sent by the platform: "Per E-Mail senden", delivery log

Migration **101** (`101_document_deliveries.sql`) adds `document_deliveries`
(RLS-closed). Apply it with the deploy; until it has run the new routes
fail and the dunning list and data export carry no mail entries, nothing
else changes.

- **What can be sent**: a quote once it is with the customer (sent, viewed,
  negotiating, accepted), an issued invoice (also Storno, Schluss- and
  Abschlagsrechnung, Rechnungskorrektur) and a payment reminder (the level
  the ladder allows, only once the invoice is overdue). The PDF is the same
  one the download serves (an issued invoice's archived PDF; a reminder
  carries the invoice PDF). The text is German, editable, with the portal
  link where the job has one; a fixed footer says the mail is sent through
  ServiceMarket on behalf of the business and where replies go. "Vorschau"
  shows exactly what goes out.
- **Sender**: From is `MAIL_FROM` with the business name as display name;
  Reply-To is the business's login address, only when it is confirmed.
- **Refused** (409/503, with a code and a German sentence) when the business
  has not confirmed its address (`not_confirmed`), the customer has no
  e-mail address or was deleted (`no_customer_email`), no mailer is
  configured (`mailer_off`), the document is a draft (`wrong_state`), the
  invoice was cancelled by a Storno (`cancelled`: mail the Storno instead),
  or the reminder is not due (`not_due`, `reminder_refused`). Per business: one send at a
  time per document (`in_flight`), `DOC_MAIL_MAX_PER_HOUR` per hour
  (`rate_limited`, 429).
- **Double click**: each press of "Jetzt senden" carries a key; the same key
  sends once and answers the first log row. Sending again is a new press
  and a new row. "Bearbeiten" in the dialog takes a new key, and a known key
  that comes back with another subject or text is refused (`key_reused`),
  so an edited message is never answered as a duplicate of the old one.
- **Order of the checks**: refusals, then the in-flight and hourly checks,
  then the PDF. A PDF that cannot be rendered is logged as `failed`
  (`pdf: <error>`) and nothing is sent.
- **Rows that stay 'sending'**: a row leaves `sending` in a finally block,
  also when the request is cancelled (then `unclear`, error `interrupted`).
  A row still `sending` after 2 minutes (the process died) reads `unclear`
  in the log and on the dunning list, and the business's next send turns
  it into `unclear` in the table.
- **Delivery log**: who sent what to which address, when and with what
  result (`sent`, `failed` with a short reason, `unclear` when the provider
  did not answer in time, then `delivered`, `bounced`, `complained` from the
  webhook). Shown on the quote, the invoice and the dunning list ("Gesendet
  am … an …"). It is part of the data export (`document_deliveries`) and is
  deleted with the account by the erasure job. A mailed reminder is also
  recorded on the ladder (channel `email`).
- **Plans**: sending and previewing existing documents is never limited
  (`NEVER_LIMITED` in `services/plans.py`).
- **Bounces (Resend)**: in Resend, add a webhook to
  `https://<your-domain>/api/webhook/resend` for `email.delivered`,
  `email.bounced`, `email.complained`, `email.failed` (and
  `email.delivery_delayed` if wanted), and put its signing secret into
  `RESEND_WEBHOOK_SECRET`. An event that matches no row while some
  document mail is between Resend's answer and its stored id (a `sending`
  row younger than a minute) is answered 409, so Resend retries it; other
  unmatched events get 200. The
  signature (`svix-id`, `svix-timestamp`, `svix-signature`, 5 minutes
  tolerance) is checked before anything is read; a delivered event never
  overrides a bounce or complaint already recorded. Only the bounce type is
  stored, not the provider's message.
- **Bounces (SMTP)**: not available. With `SMTP_HOST` instead of Resend the
  log records what the SMTP server answered at send time (accepted, or
  refused with the reason); a bounce that arrives later as a mail in the
  sender's mailbox is not read. The log then says "gesendet", which means
  "accepted by the server", not "delivered".
- **Message ids**: Resend's id is stored (`provider_message_id`) and matched
  by the webhook; with SMTP the `Message-ID` header the platform set is
  stored. No `List-Unsubscribe` header is set on documents (they are not
  marketing). Campaign e-mails carry `List-Unsubscribe: <objection link>`
  (the recipient's `/v/<code>/stop` page, the link in their footer); no
  `List-Unsubscribe-Post`, because that page asks before it erases.
- **Reminder PDF**: a mailed payment reminder attaches the invoice's PDF
  and carries the reminder text in the mail; there is no separate
  Mahnung document.

## Photos, review requests and maintenance reminders

Migration 114 (`114_job_followups.sql`) adds the columns and the table for all
three. Until it ran, the app works as before: the review and reminder parts
are not shown, the job `maintenance_reminders` does nothing, and photos work
(they need no migration). Nothing has to be configured; e-mails use the mailer
of "Documents sent by the platform".

**Photos.** The job file shows the job's photos as before / during / after
(`job_documents` kinds `photo_before`, `photo`, `photo_after`; "during" is the
existing kind). "Für den Kunden sichtbar" is off for a new photo; only photos
with it on appear on the customer page. Deleting a photo also deletes the
stored file, unless a diary entry, a material line or another document still
uses it. The job file PDF prints the photos in the same three groups, with a
limit on their number that is shared fairly between the groups.

**Review requests.** The business saves its own link (Einstellungen → Über
mich, https only; the platform never opens it). Once a job is finished and its
acceptance is recorded, the job file and Heute offer "Um Bewertung bitten"
(Heute for 30 days after the acceptance, at most five). Copying the text and
opening WhatsApp only write a log line; an e-mail goes out only when the
business ticks that the customer agreed, stored with time and user
(`review_requests`). Nothing is ever sent by itself. One request per job; a
second one only after "Nochmals bitten".

**Maintenance reminders.** A visit is *open* until the business presses
"Termin steht" or moves it to another time; a change of the contract that
moves the visit opens it again. The nightly job writes one notice in the app
per open visit within the contract's days (`remind_days`, default 14, 0 = off).
The message to the customer is sent only by a click. With "Kunden automatisch
erinnern" on (off by default, per contract) the job mails the customer once
about a fixed visit, `remind_customer_days` before it (default 3). It sends
nothing without a mailer or a customer address, when the business has already
written about the visit within those days, or when its plan has ended. A
failed mail is tried again on the next nights, three times at most; these
mails count towards the hourly limit of the business.

## Websites: customer sites registry and minutes log

Migration **103** (`103_customer_sites.sql`) adds four admin-only tables
(`customer_sites`, `customer_site_entries`, `customer_site_months`,
`customer_site_dns_history`; RLS on, anon and authenticated revoked). Apply it with the deploy. Code that is live
before 103 has run keeps the Prospector and the nightly demo purge working
as before (the registry clause of the demo exemption is added only once the
table exists, `prospect_sales.sites_ready`); the Websites pages and
`/api/owner/sites` fail until it has run.

- **Owner menu → Websites** (`/owner/websites`, `require_admin` on every
  route, 403 for a tradesperson): one row per customer site with the
  business (account) and/or the Prospector business and demo, status
  (geplant, in Arbeit, live, pausiert, beendet), host, domain, who holds the
  domain and the DNS (Kunde, ServiceMarket, Dritte), the DNS records before
  any change (free text with the time it was noted; records already noted
  are replaced only when that is ticked, and the earlier text stays in the
  site's DNS history), version, go-live and end date, notes.
- **Demo purge**: a prospect with a site in the registry keeps its demos
  past the 60 days, like a prospect linked to an account or at "customer".
  The nightly purge asks the database itself whether the registry exists;
  if that question fails, the job fails (and runs again the next night)
  rather than purging without the exemption.
- **Minutes log**: date, minutes in 15-minute steps, what was changed, who
  asked, customer approval for paid work. Per month the allowance from the
  owner catalogue ("… Minuten Änderungen pro Monat") is included in date
  order; minutes above it are billable only with approval, rounded up to 15
  minutes and priced at "Website-Änderungen über … Minuten" with the Mein
  Katalog override. Nothing is priced when the catalogue lacks the allowance
  or the price.
- **Abgerechnet**: the owner issues the invoice from their own business in
  the app and enters its number here. The month then stores a snapshot of
  what was billed and is locked (API and a trigger); a site with a billed
  month cannot be deleted, and its business or Prospector business cannot
  be changed. Only months that have ended (Vienna date) can be billed.
  "Abrechnung aufheben" reopens a month (for a cancelled invoice). CSV per
  month for the invoice.
- **Erasure of a business** (`DELETE /api/me`, nightly erasure job): its
  sites are found by the business profile or by the Prospector business
  linked to the account (a site registered before the account existed;
  linking the account, or finishing onboarding after the link, also fills
  in the site's business). Its sites without a billed month and every
  unbilled log entry are deleted. A
  billed month's entries are kept as the record behind ServiceMarket's own
  invoice (date, minutes, what was changed, approval; "who asked" is
  removed), and the kept site loses notes, DNS snapshot, version note and
  Prospector links. The deletion notice lists this with the invoices rule
  (7 years, § 132 BAO); have the Steuerberater confirm that period. Nothing
  deletes it automatically after the period yet (same as invoices).
- **Erasure of a Prospector business** (Art. 17 in the Prospector, or the
  objection link of a campaign letter): the same rule for its sites that
  name no business account. A site that names an account stays that
  account's and only loses the Prospector link. A kept site without
  business or Prospector business stays editable.
- **Open points for the owner** (not decided by the spec): erasing an
  account ends a live site in the registry (deleted when nothing was
  billed, else set to "beendet" without its DNS records), although hosting
  and the domain may outlive the app account; approved but not yet billed
  work is deleted with the account after the grace period; the allowance
  applies to every site, whatever the business bought; the business's own
  data export does not include the registry or the log.

## From prospect to customer: invite, pre-fill, returned letters

Migration **102** (`102_handover.sql`) adds `account_handovers` (RLS-closed),
`prospects.invite_campaign_id / invite_created_at / letter_returned_at /
letter_returned_note`, `pro_profiles.website` and
`trade_change_requests.source` (`business` or `invite`; `licence_ref` may be
null only for `invite`). It changes no existing row. Number **101** is not
used on this branch: it belongs to another Wave 2 package, and the runner
applies files in number order without needing the numbers to be
contiguous. If 101 is not merged first, 102 still applies on its own (it
depends only on 094 and earlier). Code that is live before 102 has run
links an invited account as before (stage trial, no pre-fill, no handover
row) and the campaign file opens without the new columns.

- **Invites** (Kampagnen › Akte: "Einladung senden", "Einladungslink
  kopieren"; the row button; the Prospector drawer). Only the hash of a link
  is stored, so an open link cannot be shown again. While one is open, a new
  link is made only after the owner confirms (409 `invite_open`, then
  `?replace=true`); the row button is not offered then. "Einladung senden"
  follows the rules of every campaign e-mail: only to the address with
  consent, re-checked against objection and block list right before the send,
  and only while **E-Mail-Versand für Kampagnen** is on (409 `email_off`
  otherwise; copy the link instead). A second invite mail to the same
  business within 10 minutes is refused (409 `invite_recent`).
- **Sign-up with an invite** links the account (prospect stage customer; a
  link made by hand in the Prospector still gives trial), ends its row in the
  invite's campaign as customer and its rows in every other campaign as
  `ended` (they count no contact, answer or customer there), and stores the
  pre-fill (name, address, postcode, city, country, phone, website; never a
  tax, legal or bank field). Onboarding records each field as accepted
  (confirmed one by one), unconfirmed (sent back unchanged without the
  confirmation), edited (with the new value) or cleared; the admin sees this
  under Verwaltung › Benutzer.
- **The trade taken from the prospect** is not switched on: at onboarding,
  and also through the first choice in Settings, it becomes a
  `trade_change_requests` row with source `invite`, decided in Gewerke &
  Freigaben. Every admin gets a bell notice (and a mail when a mailer is set
  up) at once; the business sees the waiting trade at the end of the
  onboarding, in Settings › Gewerk and on the empty Kalkulation screen. Until
  confirmed the business has no calculator for that trade (owner decision
  pending: see the hand-over report).
- **Demos** of a linked or customer prospect are kept past their 60 days
  (purge exemption) for the website handover and stay visible in the owner's
  campaign file and the admin view. The public preview link `/v/{code}` still
  closes after the 60 days.
- **Rücklauf**: a returned letter stops every later letter and postcard to
  that business in every campaign until its street, postcode, city or
  country is corrected in the Prospector, or the owner takes it back
  ("Rücklauf zurücknehmen", `DELETE /api/prospector/{id}/letter-returned`).
  Both are logged on the business's timeline.
- **GDPR**: `account_handovers` is in the Art. 15 export; account erasure
  deletes the row and clears `pro_profiles.website`; an Art. 17 erasure of
  the prospect clears the pre-fill copied from it.

## Abo and billing by period

Migration **110** (`110_abo_period_billing.sql`) adds `abo_subscriptions`,
`billing_terms` and `billing_periods` (all RLS-closed) and widens the check
on `plan_events.action`. It changes no existing row. Code that is live
before 110 has run bills contracts per visit as before, refuses period
billing and answers 503 on the Abo routes.

- **Abo.** Admin → Pläne → "Abo" on a business: plan, net price per month as
  agreed (typed, never taken from the catalogue), rhythm, start, minimum
  term (empty: none), notice (empty: open, no earliest end is shown),
  cancellation and end. A new price or plan is a new entry; the old ones
  stay. The business sees the same on "Plan wählen", read-only.
- **Access stays with `pro_profiles.plan_status`.** The Abo writes into it:
  on its start and plan changes (activated) and after its agreed end
  (ended). An unpaid invoice changes nothing; that rule is not decided.
  "Beenden" ends a running Abo the same day.
- **Who invoices.** The business profile of the owner's admin account
  (`OWNER_ADMIN_EMAIL`), and only once its e-mail address is confirmed
  (`users.is_email_verified`), as for the admin rights. VAT, the exemption note and the bank account come
  from that profile. While it is missing or incomplete the Abo screen lists
  what is missing and no draft is made without a profile.
- **Period billing.** Wartungsverträge can be billed monthly or quarterly
  again, at a net price per month. A period is drafted after it is over, a
  part of a month by the day. A unique key per contract and period
  (`billing_periods`) makes a second draft impossible, also in parallel. A
  deleted draft is not made again by itself: the contract's screen shows the
  gap, what a new draft would bill now, and offers "Neu erstellen" once the
  period is over. A price or start more than 24 months ahead is refused. Contracts saved as monthly or quarterly
  before 110 are not billed until a monthly price is entered.
- **After downtime** the next run drafts everything that is due, oldest
  first. "Entwürfe jetzt erstellen" does the same for one contract.

## Outreach hardening: double opt-in, campaign sender, objection, retention

Migration **105** (`105_outreach_hardening.sql`) adds `prospect_email_optins`
and `prospect_build_queue` (both RLS-closed), and on `prospects`
`email_optin_confirmed_at`, `objection_erase_after`, `objection_review_at`,
`objection_review_note` and `objection_kept_stage`, and `campaigns.retention_deleted`,
with a trigger that clears the confirmation whenever the consent address
changes. It changes no existing row. Code that
is live before 105 has run sends no campaign e-mail to any consent (none is
confirmed yet) and the new routes answer 503.

- **Double opt-in.** An e-mail consent (the call-back form of the preview
  page, or ticked by the owner in the Prospector) gets a confirmation mail
  to exactly that address with a single-use link (`/einwilligung/<token>`,
  valid 48 hours, stored only as its SHA-256). It counts for campaign
  e-mail only after the click. Kept per request: the consent words shown and
  their version, the time and a hashed IP of the request and of the
  confirmation. The confirmation mail is campaign mail too: it goes out only
  while campaign e-mail may go out at all (switch on, `CAMPAIGN_MAIL_FROM`,
  a mail provider). A consent recorded while it cannot, and every consent
  recorded before 105, gets its link with the owner's next "E-Mails jetzt
  senden" once it can (at most 25 per run, each link once); the
  owner can also send one at any time ("Bestätigungslink senden"). For
  consents from before 105 the way in is read from the log (call-back form:
  wording v1; the owner's tick: `owner_record`; otherwise `legacy`). While
  no confirmation mail can go out, the call-back form does not offer the
  e-mail tick at all, so its words never promise a mail that is not sent.
- **Campaign sender.** Campaign steps, the confirmation mail and the invite
  from a campaign file go out from `CAMPAIGN_MAIL_FROM` with a
  `List-Unsubscribe` header pointing at the business's objection link
  (`/v/<code>/stop`); replies go to the sender e-mail of the campaign
  settings. Unset, not a plain address, or on the same domain as
  `MAIL_FROM` (the separation is the point), the switch "E-Mail-Versand für
  Kampagnen" cannot be turned on (409 `no_campaign_sender`, the screen says
  which of the three). A display name (`Name <address>`) is shown in front
  of the address.
- **Objection.** The link blocks at once. Then: erased at once (unset
  `OBJECTION_GRACE_DAYS`), or after the grace period by the
  `objection_erasure` job; a business with an account or that is a customer
  is never erased automatically but flagged for the owner in the campaign
  file and the Prospector ("Widerspruch prüfen") with a bell notice, on all
  of its duplicate rows; "Geprüft" clears it on all of them. The block sets
  the stage to `do_not_contact` (a database rule); a customer's earlier
  stage is kept in `objection_kept_stage`, so its demo stays exempt from the
  60-day purge and lifting the block makes it a customer again. Queued
  preview builds of the business are cancelled. One business whose erasure
  fails does not stop the job: the others are erased and the cron log
  names the failures.
- **Retention.** With `PROSPECT_RETENTION_DAYS` set, `prospect_retention`
  deletes prospects without an account, consent, answer, open campaign,
  customer site, account handover, open invite or running build, and
  without a follow-up planned for today or later, whose last activity (or,
  never contacted, whose import) is older. An answer is also one recorded
  in the Prospector log: a call that reached someone, an e-mail marked
  replied, any meeting, a call-back request. An erasure record keeps date,
  reason and reference number, no name; each campaign counts how many of
  its recipients retention removed (`retention_deleted`, shown next to its
  figures). The Prospector's compliance tab shows the dry run: the count
  and the oldest 100 due businesses by name, reference and last activity
  (`GET /api/outreach/retention`).
- **Bulk preview builds.** "Vorschauen bauen" in the campaign file queues a
  build for every recipient without a live preview, after showing the count
  and, for API builds, the most it may cost (budget per build × count), the
  average of finished builds when there are any, and what is left of the
  monthly build budget. No price is assumed. `demo_build_queue` starts them
  within the limits; "Wartende abbrechen" cancels what still waits. Queueing
  does not reserve money: what does not fit this month waits and starts
  next month, on that month's budget. Before each start the job reads the
  candidate rule again and skips an entry whose campaign was deleted or
  finished, whose recipient was removed, ended or said no, or whose
  business objected, became a customer or has a preview by now; deleting a
  draft, finishing a campaign or removing a recipient also cancels its
  waiting entries. An entry whose start was cut off (time limit) is put
  back in the queue, or gets the build that began; a second cut marks it
  failed.

### Owner decisions pending

Each is an environment variable that is **off when unset**; nothing assumes
a value for it:

| Decision | Variable | While unset |
|---|---|---|
| The sending address and subdomain of campaign mail | `CAMPAIGN_MAIL_FROM` | no campaign e-mail of any kind |
| How long after an objection the data is kept before erasure | `OBJECTION_GRACE_DAYS` | erased at once |
| How long prospects without any answer are kept | `PROSPECT_RETENTION_DAYS` | kept, nothing deleted automatically |

Questions for the owner that are not variables (the code does what is
described above until decided otherwise):

- Retention: are never-contacted imports in scope (now: yes, counted from
  the import), and is the list of what counts as an answer complete?
- Does the opt-in confirmation mail count as campaign e-mail (now: yes, it
  needs the switch and `CAMPAIGN_MAIL_FROM`)? Does it need the full sender
  details of the campaign steps' footer (now: sender name and company, the
  objection link)? A legal point.
- How long are the opt-in records with their hashed IP addresses kept as
  evidence of consent (now: as long as the business is stored)?
- The objection page tells the link holder when a business is kept because
  it has an account or is a customer. Is that disclosure wanted?
- Hourly and ten-minute cron entries need the Vercel Pro plan.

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

Two things break silently when the domain changes, and none of them
produces an error that names the domain:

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

## Migrations 113 to 119 together

Run them **before** the code goes live, in this order: `113_staff.sql`,
`114_job_followups.sql`, 115 (BMD and RZL), `116_article_catalogs.sql`,
117 (KI-Entwurf), `119_staff_fixes.sql`. There is no 118. All add only;
the code before them keeps running on the changed tables.

## Employees with their own login (migrations 113 and 119)

Migration **113** (`113_staff.sql`) adds `staff_members`, `staff_invitations`
and `job_assignments` (all RLS-closed) and `staff_id` on `job_time_logs`.
Run it **before** the code goes live: the hours of a job read the new column.

- One decision says what an employee's login reaches:
  `backend/services/staff_access.py`. A route that is not on its list is
  refused. A new route for office staff is added there on purpose, and
  `tests/test_staff_access.py` holds the full list.
- A worker reaches `/api/my-work/*` only, an office login the daily work. Plan,
  settings, bank data, tax, exports, employees and admin stay with the owner.
- Invitations: the owner always gets the link. It is also mailed when mail is
  configured. Only the hash is stored; it works once, for 7 days.
- The invitation is mailed only for an owner who confirmed the own address,
  and at most five times a day to one address (all businesses together).
- Locking an employee, or a plan without "team", ends their sessions at once
  and stops a running clock at that moment. Hours, notes and photos stay; the
  owner corrects or deletes hours of any age (Einstellungen → Mitarbeiter, and
  the job). A trial that ends by its date has its clocks stopped by the
  nightly `speed_to_lead` job.
- "Person entfernen" anonymises the login and frees the e-mail address. The
  hours stay, with the name or as "Ehemalige Person".
- A worker sees a job, with the customer's address and phone, until 14 days
  after it is completed, invoiced, closed or cancelled
  (`my_work.AFTER_DAYS`).

## 3 · Deploy and verify

```
https://servicemarket.at/api/health
```

Expected, for anyone:

```json
{"status":"ok","database":"connected","failed_router_count":0}
```

The rest is for a signed-in admin, or with the cron secret
(`Authorization: Bearer <PURGE_SECRET>` or `x-purge-secret`, which works
even when authentication itself failed to load):

```json
{"status":"ok","database":"connected","failed_router_count":0,
 "database_url_set":true,"routes_mounted":237,"version":"2.0.0",
 "region":"fra1","release":"0123456789ab","failed_routers":[]}
```

Before go-live wave 2 the public answer carried all of it; route counts,
region, version, module names and database errors are a map for an
attacker and are no longer public.

`"database": "unavailable"` means `DATABASE_URL` is wrong or unreachable —
the admin answer then carries a `detail` and a password-free breakdown of the DSN,
and `python backend/tools/check_db.py` run locally with the same value names
the cause. An `import_error` means a core module (the database layer, auth,
the plan gate or the ownership check) failed to import and **no** API route is
mounted. A name under `failed_routers` (with `"status": "degraded"` and the
count in `failed_router_count`) means
that one router module failed to import: its routes answer 404, everything
else is up. The function log has the module's traceback ("router module …
failed to import").

Interactive API docs (`/api/docs`, `/api/redoc`, `/api/openapi.json`) exist
locally and on preview deployments only; production does not serve them.

---

## What is deployed, and what is not

**Live:** 196 paths (238 operations) under `/api`, all on Postgres — auth
(login, registration, password change and reset, sessions), onboarding and
the business profile, customers, jobs, quotes (versions, numbers, portal
decisions), invoices and their PDF, payments, Nachträge, project mode
(tasks, materials, diary, timer, documents), recurring work, estimates and
templates, uploads with signed downloads, tax (USt-VA, EÜR, expenses,
DATEV, Steuerberater share), notifications, feedback, privacy and
data-subject rights including the erasure job, the admin panel and the
Prospector. `/api/health` reports the exact count it mounted.

**Not live:** Stripe and online payment. There is no payment webhook and no
pay page (the unused placeholder and page were removed in go-live wave 2);
there is no subscription billing yet.
The MongoDB-era modules are gone from `backend/routes/`; what is left of that
era is in `backend/tools/` (export, import, GridFS move), which
`.vercelignore` keeps out of the function.

## Serverless constraints worth knowing

- **Pool size is 0–3 per instance** (`DB_POOL_MIN` / `DB_POOL_MAX`), with a
  10 s wait for a free connection (`DB_ACQUIRE_TIMEOUT`) after which the
  request gets 503. Vercel may run many instances at once; ten connections
  each would exhaust the pooler. Against a local PGlite set `DB_POOL_MAX=1`:
  it shares one backend between connections and their cached statements
  collide.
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
   direct LLM SDK for receipt OCR and classification. A Stripe webhook is
   added to `api/index.py` with it (there is none until then).
5. **Port the remaining routes** listed above.

## Migrations

`backend/db/migrations/NNN_name.sql` are applied in numeric order by
`backend/tools/migrate.py`, which records each file in
`public.app_migrations` (filename, sha256, when, and whether it was run,
marked or adopted) and never runs a recorded file again:

```bash
# what has run and what is pending — changes nothing
DATABASE_URL='postgresql://postgres:<pw>@db.<ref>.supabase.co:5432/postgres' \
  python backend/tools/migrate.py --status
python backend/tools/migrate.py --dry-run      # what would run
python backend/tools/migrate.py                # apply what is pending
```

- Each file runs in one transaction with its bookkeeping row; the first
  failure rolls that file back and stops the run.
- Use port **5432** (direct or session pooler), not the app's 6543.
- A host other than localhost asks for a typed "yes" unless `--yes` is given.
- A file changed after it was applied is reported, not re-run. Fix forward
  with a new file.
- Comment-only files (changes applied through Supabase and recorded here for
  history, such as `011`) are recorded without being sent.
- Two files with the same number (branches developed in parallel) both run,
  in name order, with a warning. They must not depend on each other; renumber
  one if they do.

**Production, first time.** 001–046 were applied through Supabase. When
`supabase_migrations.schema_migrations` exists, the runner adopts every file
whose stem (`016_password_reset`), unique name part (`password_reset`) or
version matches a row there, with source `supabase`, and never re-applies it.
Files recorded under a different name in Supabase (for example `011`, applied
as `builtin_trade_templates_maler_sanitaer`) will show as pending, so run
`--status` first, and if 001–046 are all in, record them once with

```bash
python backend/tools/migrate.py --mark-applied --through 046
```

After that, new files are applied with the plain command. Run it from a
workstation or CI, never from the function: it needs the direct connection
(5432) and asks before touching a remote database.

## Security headers

`vercel.json` sends `X-Content-Type-Options`, `Referrer-Policy`, HSTS and
`X-Frame-Options: SAMEORIGIN` on every path, and on every non-`/api` path a
Content-Security-Policy:

- scripts from this origin only — no inline script anywhere. `index.html`
  loads `error-guard.js` as a file, and `craco.config.js` drops CRA's inlined
  webpack runtime, whose content changes with every build;
- inline styles allowed (the UI libraries inject `<style>` elements);
- images from this origin, `data:`/`blob:`, `*.supabase.co` (signed Storage
  URLs) and `*.tile.openstreetmap.org` (the service-area map);
- `connect-src` this origin and `*.supabase.co`; frames from this origin and
  `blob:` only; `object-src 'none'`; `frame-ancestors 'self'`.

`SAMEORIGIN` rather than `DENY` because the invoice preview frames the
app's own `/api/invoices/<id>/pdf`. API responses carry no CSP from
`vercel.json`; the one HTML page the API serves, a Prospector demo, sets its
own `sandbox` policy so its scripts run in an opaque origin. Adding a new
third-party origin (an analytics host, a font CDN, a map provider) means
adding it to the policy, or the browser blocks it — check the console for
"Refused to load".

## Sign-in protection

- **Throttling.** Failed logins (and failed current-password checks on
  password change) feed three counters, each a 15-minute window: 5 per
  IP + address, 20 per address from anywhere, 50 per IP across addresses.
  Any one at its limit answers 429 for 15 minutes. The per-address limit can
  be tripped by anyone against someone else's account; it is set high so it
  only caps distributed guessing. The IP is the first `X-Forwarded-For` hop,
  which Vercel sets; off Vercel a client can forge it, which defeats the two
  IP-keyed counters but not the per-address one.
- **Timing.** An unknown address costs a full bcrypt check, as a wrong
  password does, and registration hashes before checking for a duplicate.
- **Account enumeration — open decision.** Registration still answers an
  existing address with 400 "Email already registered" and a new one with a
  session. Making both identical means not signing the user in on
  registration and finishing it by mail instead — a change to the sign-up
  flow that needs a working mailer first. Not done; it needs the owner's call.
  With `REGISTRATION_MODE=invite` the invite is checked first, so only
  someone holding a valid invite gets as far as that answer. In open mode
  (the default) anyone does.

## Admin two-factor login and audit trail

Migration 106 (`admin_mfa`, `admin_mfa_recovery_codes`, `admin_audit`).

**Two-factor login (admins only).** Admin → Sicherheit: "Einrichten" shows a
key, its `otpauth://` link and a QR code for any authenticator app (TOTP,
SHA1, 6 digits, 30 seconds). The first correct code switches it on and shows
ten recovery codes once (stored only as hashes; each works once). From then
on the admin's sign-in is two steps: the password answers a five-minute
ticket, and `POST /api/auth/mfa/login` with the code (or a recovery code)
starts the session. The session carries a two-factor mark through every
refresh; admin routes refuse an admin session without it (403
`mfa_step_up`, the admin page then asks for a code). Switching on or off
ends the admin's other sessions. Switching off needs the password and a
code; new recovery codes need a code from the app. A code is accepted once
(the 30-second step is stored), and codes are throttled like passwords: 5
attempts per account (50 per IP) in 15 minutes, then 429. Each attempt is
counted before the code is checked, so parallel requests get no more
guesses; a right code clears the account's count. The five-minute ticket
works once, and confirming with a code never restarts the 30-day session
clock (`SESSION_MAX_AGE` counts from the password). Someone who knows the
password but not the code can keep the second step locked for 15 minutes
at a time; a password reset ends their tickets. An account that has
two-factor on but is no longer admin (taken off `ADMIN_EMAILS`, say) still
needs the code at sign-in and can still see, renew and switch it off under
Admin → Sicherheit. A password
reset does not replace the second factor: an admin with two-factor gets no
session from the reset link and signs in with password and code.
`ADMIN_MFA_REQUIRED=1` makes it compulsory for the admin routes (see the
variables table). Set it only after migration 106 is applied: before that,
set-up answers 503 and the switch closes the whole admin area (the one way
the switch itself locks admins out; unset it to reopen). Tenants never see
any of this.

The key is stored in the database in the clear (like the session secret, it
is what the server checks codes against); anyone who can read the
database can already change any account, so treat database access as
admin access.

**Recovery, so the owner is never locked out.** Without the phone: sign in
with a recovery code instead of the app code (Admin → Sicherheit then
offers new codes). Without the phone *and* the codes: the owner runs this
once in the Supabase SQL editor, with the admin's own address:

```sql
delete from admin_mfa_recovery_codes where user_id = (select id from users where email = 'owner@your-domain.at');
delete from admin_mfa where user_id = (select id from users where email = 'owner@your-domain.at');
```

The next sign-in needs the password only; set two-factor up again right
away (with `ADMIN_MFA_REQUIRED=1` the admin routes ask for it). A forgotten
password is the ordinary reset link. Nothing here changes who is an admin:
`OWNER_ADMIN_EMAIL` in `backend/auth.py` stays admin.

**Audit trail.** Every change through an admin or owner route (admin,
plans, trade approvals, document checks, feedback, data-rights requests,
Mein Katalog, Websites, Prospector, Kampagnen) writes one `admin_audit` row
after it succeeded: who, the action (`prospect.update`, `plan.extend` …),
the target and its id, a short details object, a keyed hash of the caller's
IP, and the time. The details keep field names, ids and short codes only:
no names, addresses, e-mail addresses, phone numbers, free text, passwords,
codes or tokens; only fields the route declares are looked at, numbers only
under known names. A bulk change keeps the ids it touched (the first 200 and
the count), and the target-id filter finds the row by any of them. A
refused change writes nothing; reading writes nothing. Whatever a request
body holds, the row is written: when the full row cannot be stored, a
minimal one with `details_dropped` is written instead (and only a database
failure on both is left to the error log). Not in the trail: sign-ins and
wrong codes (see the throttle counters), reads and exports, and changes
made by the scheduled jobs.
`auth.require_admin` writes the row, so a new admin route is covered by
the guard it already needs; `services/admin_audit.ACTIONS` names it, and
`backend/tests/test_admin_security.py` fails when a mutating admin route is
missing there. Switching two-factor on or off, new recovery codes and a
sign-in with a recovery code are written too.

Admin → Protokoll lists the trail newest first, filtered by who, action (or
a whole area such as `prospect`), target, target id and dates (Vienna), and
exports the same filter as CSV (`GET /api/admin/audit/export.csv`). Kept for
`AUDIT_RETENTION_DAYS` when set, otherwise for good.

## Error tracking

Own, with no outside service and no processor agreement (migration **104**,
`backend/services/error_log.py`). Apply 104 with the deploy; before it has
run nothing is recorded and Admin → Fehler says so.

- **What is recorded.** Every unhandled backend exception and every answer
  with a 5xx status (`api/index.py`, around every request; the answer
  itself is never changed), and in the app: render crashes caught by the
  error boundary, uncaught errors and unhandled promise rejections
  (`frontend/src/lib/errorReport.js`, sent to the public
  `POST /api/client-errors`: at most 8 KB, 10 reports a minute per address
  and 300 per instance, then 429). A new frontend group is taken while
  there are fewer than 1,000 **open** frontend groups (muted and resolved
  ones do not count; when full, the oldest open group seen only once is
  deleted to make room) and fewer than 300 new frontend groups in the last
  24 hours. A flood of invented reports can therefore not lock real ones
  out for longer than that day, and Admin → Fehler can delete groups.
- **Grouped.** One row per fingerprint: source (backend or frontend),
  exception type, the route as a template (`/api/jobs/{job_id}`), and the
  top frame in our own code. Per group: how often, first and last seen, the
  release (`VERCEL_GIT_COMMIT_SHA`), the last message, a few top frames,
  the last status and method, and the **role** of the user (anonymous,
  tradesperson, admin …), never who it was. Writes are throttled to one a
  minute per group per instance; what happens in between is counted and
  added to the next write. A throttled occurrence still checks, at most
  every 5 seconds, whether its group was resolved meanwhile, and reopens it
  at once. **Counts are a lower bound:** occurrences counted in an
  instance's memory are lost when Vercel freezes or recycles that instance
  before its next write.
- **Scrubbed before stored, by pattern.** Query strings (first, whole),
  e-mail addresses, phone numbers, IP addresses, IBANs (any case), tokens
  (JWTs, bearer values, long random strings, credentials in a connection
  string) and the values of secret-named keys (any key containing
  password, passwort, kennwort, pwd, secret, token, api_key, session,
  cookie …, bare or quoted) are removed from messages, frames and routes;
  in a database "invalid input" message every quoted value goes. Every
  field is capped in length. This is pattern matching, not a guarantee:
  a name or a street address in free text can still pass, so the error
  log is treated as personal data (admin only, 90 days). An app rejection
  that is not an Error is sent as its shape (`Non-Error object with keys:
  …`), never its contents.
- **Never in the way.** The recorder never raises; it gives up after two
  seconds and then rests 30 seconds, so a database that is down cannot turn
  a 500 into a hang or a 500 storm into a write storm.
- **Admin → Fehler** (`/admin?tab=errors`, admin only, 403 for anyone
  else): the groups with counts, last seen, release and sample frames;
  "Stumm schalten" (no more alerts), "Erledigt" (resolved) and "Löschen"
  (one group, or every group in the current view). A resolved group that
  happens again is reopened and alerts again. Unmuting a group that was
  never mailed, or came back since its last mail, puts it in the next
  digest.
- **Alerts.** The nightly `error_digest` job mails the groups that are new
  or reopened since the last digest, each once, to `ERROR_ALERT_EMAIL`
  (needs a mailer, see "Password reset needs a mailer"). Unset, nothing is
  mailed and the groups wait, still due, for when it is set. The due groups
  are claimed before the mail goes out, so two runs at the same time mail
  once; the send carries an idempotency key. Only when every recipient's
  send was certainly refused are they due again the next night; a send
  that may have gone out counts as sent. A recipient refused while another
  got the mail is reported in the job's result
  (`error_alerts_refused_recipients`), not retried. Text from the public
  endpoint never goes into the mail: an app error reported by a signed-in
  user is listed by route and count only, those reported without a session
  are one summary line; server errors keep type, frame and message, each
  on one line without links.
- **Retention.** The same job deletes groups not seen for 90 days.
- **Chunk errors after a deploy** (a tab still holding the old build asks
  for files that are gone) reload the page once instead of reporting; a
  second failure in the same tab is reported once.

Vercel's function logs still have every traceback in full; the error log is
the overview and the alert, not a replacement for them.

## Owner decisions pending

Switches the code has, set to do nothing until the owner decides. Each is an
environment variable; unset means off.

| Variable | Decision | Unset |
|---|---|---|
| `ERROR_ALERT_EMAIL` | Who is told about new errors (go-live plan, owner decision 23: "name who gets the alerts") | No alert mail; errors only in Admin → Fehler |
| `AI_QUOTE_ENABLED` | Whether businesses get the "KI-Entwurf" (see below: contract and privacy page first) | Off: the button is not shown, nothing goes to the AI provider |
| `DECLINED_ENQUIRY_RETENTION_DAYS` | How long a declined enquiry (with what the enquirer typed and their consent record) is kept after the decline. A retention period is a legal question for the owner and their adviser; the code assumes none | Declined enquiries are kept; the `declined_enquiries` job does nothing |

What `declined_enquiries` deletes once a period is set: the enquiry (an
Anfrage that came in, declined, not filed as spam) with its history and its
notifications, when nothing attached to it is a business record of its own
(no quote, invoice, document, job filed under it as a project, and no time
log, diary entry, material, task, change order or customer decision on
it). A declined enquiry with such records is kept and counted in the job's
result (`declined_enquiries_kept_with_records`). The
calculator's estimate stays for the price learning, without the link; a
customer record the business keeps is not touched (a website enquiry's own
record was already deleted at the decline when nothing else used it).

### Before switching on the KI-Entwurf (`AI_QUOTE_ENABLED=1`)

The code does not change the legal pages. To be settled by the owner, with
their adviser, **before** the variable is set:

- **Data-processing agreement with the businesses (AVV).** Add the AI
  provider (Anthropic) as a further processor: name and address of the
  contracting entity, where it processes the data and on which basis if
  that is outside the EU/EEA, and the purpose (reading a work description
  and photos to propose positions of a calculation). Kinds of data: the
  text the business writes, up to 4 photos per request, the job names of
  its catalogue, country and language. Affected persons: the business's
  staff who write the text, and its customers as far as the text or a
  photo shows something about them. Check whether the businesses have to be
  told about a new processor in advance.
- **Agreement with the AI provider.** Whether its data-processing terms are
  accepted for this account, how long it keeps requests and answers, and
  whether it may use them for its own purposes. None of this is checked by
  the code, and the consent screen therefore says nothing about it.
- **Privacy page.** The same facts for the reader: which provider, which
  data, what for, the legal basis, how long, the transfer abroad if any,
  and that a business can withdraw its consent (in the KI-Entwurf window).
  What ServiceMarket itself keeps: who agreed and when; per request the
  time, the user, the number of photos, tokens, cost and how it ended.
  Not the text, not the photos (unless the user puts them on the job), not
  the answer beyond the calculation draft.
- **What is taken out before sending is a filter, not a guarantee:**
  e-mail addresses, phone numbers, IBANs, addresses it recognises (a street
  with a house number, a postcode with a town),
  "Herr/Frau/Familie/Firma …", everything about the linked customer, and
  names and addresses of the business's other customers. A bare first name,
  an unusual street without a postcode or a name on a letterbox in a photo is not recognised; the screen asks
  the user to leave them out.
- **Money.** Each business gets 30 requests per calendar month
  (`USES_PER_MONTH`). The whole platform stops at 50 USD per calendar month
  (`DEFAULT_MONTHLY_USD`, a starting figure, not a decision); another one is
  set without a deploy with
  `insert into platform_settings (key, value) values ('ai_quote_limits', '{"monthly_usd": 80}') on conflict (key) do update set value = excluded.value;`
- **How long the list of uses is kept.** It is kept while the account
  exists; no period is assumed. With the account's deletion the consent
  goes and the uses lose their link to business and person.

If the text of the consent changes (`b5ai_consent_*` in the translations),
raise `CONSENT_VERSION` in `services/ai_quote.py`: every business is then
asked again.

Also open for the owner (no switch in the code yet):

- `/api/health` shows its full answer to an admin session **and** to
  anyone holding `PURGE_SECRET` (as `Authorization: Bearer` or
  `x-purge-secret`), so the operator can read an `import_error` even when
  authentication itself failed to load. Whether the cron secret may open
  it is the owner's call; removing that is one function (`_secret_ok` in
  `api/index.py`).
- The error log keeps groups 90 days after they were last seen
  (`RETENTION_DAYS` in `services/error_log.py`); it holds scrubbed
  technical data and the user's role only.

## Article catalogues (migration 116)

Settings → Artikelkataloge. A business imports its wholesaler's price list
(DATANORM 4/5 or CSV) and picks articles in the calculation, the quote and the
material list of a job.

- **Order:** run `116_article_catalogs.sql` before the code goes live; the
  screens answer with an error without its tables. It needs `pg_trgm` in the
  `extensions` schema. No environment variable, no cron.
- **Where the work happens:** the browser reads the files and sends pieces of
  at most 2,000 articles, so no request comes near the body limit. A piece can
  be sent twice without harm, and an import that broke off goes on when the
  same files are chosen again.
- **Limits per business** (`services/catalog_rows.py`): 250,000 articles in all
  catalogues together, 20 catalogues, 10,000 discount groups per catalogue,
  long texts up to 2,000 characters.
- **Not read:** DATANORM 3, archives, other currencies than euro, records Z, J,
  C, G and K, and price marks other than list and net. They are counted and
  shown after reading. The sources for the layout are in
  `frontend/src/datanorm/datanorm.js`; the official specification is a paid
  book and was not consulted, so compare some prices with the wholesaler's
  shop after the first real import.
- **Discount multipliers** (kind 2 in a RAB record): public descriptions
  disagree on the implied decimals. Only an unmistakable value is used (0850
  is 0.85, or a written decimal point); 0085 is reported as unclear and the
  owner enters the discount by hand. Percentages (kind 1) are not affected.
- **Prices are copies:** a quote line or job material keeps the price it was
  picked with. Deleting or replacing a catalogue changes no document.
- **Purchase prices are confidential.** `/api/catalogs` answers only the
  business itself; keep it closed for worker logins.

## Anon RPC clean-up (migration 104)

On Supabase every function in `public` could be called by anyone holding
the anon key, through `/rest/v1/rpc/…`. 104 revokes EXECUTE from `PUBLIC`,
`anon` and `authenticated` on every function in `public` that the
migration role owns and that does not belong to an extension, and grants
it back to `anon` only for the four Prospector RPCs the workstation tools
call with the anon key (`prospector_ingest`, `prospector_web_batch`,
`prospector_retry_batch`, `prospector_web_update`; each checks its own
secret). Functions owned by other roles are not touched. The backend is
unaffected: it connects as the owner of the functions, and a trigger is not
checked for EXECUTE when it fires.

**Production's four Prospector RPCs are not in the repo** (074 created its
reconstructions only where none existed). The revoke is safe for them only
if each runs as its owner, so 104 first checks that every one of the four
that exists is `SECURITY DEFINER` and owned by the role running the
migration. If not, it changes **nothing** in this part and logs a NOTICE
naming the function (`104: anon RPC clean-up SKIPPED …`).

Steps for the deploy:

1. Before applying 104, dump the live definitions and commit them (they
   belong in the repo):
   `select p.oid::regprocedure, p.prosecdef, pg_get_userbyid(p.proowner), pg_get_functiondef(p.oid) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and p.proname like 'prospector%';`
   Each of the four should say `prosecdef = t` and the owner should be the
   role the migrations run as (normally `postgres`).
2. Apply 104 and read its output for the NOTICE above.
3. `select has_function_privilege('anon', 'next_invoice_number(uuid,int)', 'execute')`
   must answer false (true means the part was skipped: see step 1).
4. One read-only call as the tools make it: an HTTPS POST to
   `<SUPABASE_URL>/rest/v1/rpc/prospector_web_batch` with the anon key in
   the `apikey` and `Authorization: Bearer` headers and the body
   `{"p_secret": "<PROSPECTOR_SECRET>", "p_limit": 1}`. Expected: a JSON
   array (possibly empty). `permission denied for function …` means a
   helper the live RPC calls lost its EXECUTE: grant it to `anon` again
   (`grant execute on function <name>(<args>) to anon;`) and report it.

New functions created by the migration role no longer get EXECUTE for
`anon` and `authenticated` in `public`, and no longer get EXECUTE for
`PUBLIC` **in any schema**: PostgreSQL has no per-schema way to take
PUBLIC's default off, so the change is global for that role. A function
(or an extension's function created by that role) that must be callable by
another role is granted in its own migration.
