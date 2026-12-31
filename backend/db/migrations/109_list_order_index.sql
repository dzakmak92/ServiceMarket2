-- 109: an index in the order the Aufträge list is read (W3 performance).
--
-- GET /api/jobs sorts a business's jobs by urgency, then by appointment (or
-- creation) date, newest first, and the app reads the first 200
-- (repositories/jobs.list_for_pro). Without an index in that order every
-- read fetched and sorted all of the business's jobs: 11.6 ms for a
-- business with 10 000 jobs on the synthetic data set in
-- PERFORMANCE.md, 0.2 ms with this index (an ordered index scan that
-- stops after the page). The expressions must stay exactly as written in
-- list_for_pro for the planner to use it.
--
-- Safe on a big table: `if not exists`, and a short lock_timeout so the
-- build gives up rather than queue behind a long transaction while every
-- write to jobs waits behind it. On a large production table build it first
-- by hand, outside a transaction, without blocking writes:
--
--   create index concurrently if not exists jobs_list_order_idx on jobs (
--     pro_id,
--     (case urgency when 'emergency' then 0 when 'urgent' then 1 else 2 end),
--     (coalesce(scheduled_start, created_at)) desc)
--   where deleted_at is null;
--
-- and this migration then finds it and does nothing.

set local lock_timeout = '5s';

create index if not exists jobs_list_order_idx on jobs (
  pro_id,
  (case urgency when 'emergency' then 0 when 'urgent' then 1 else 2 end),
  (coalesce(scheduled_start, created_at)) desc)
where deleted_at is null;
