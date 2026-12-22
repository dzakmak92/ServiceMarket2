-- ═══════════════════════════════════════════════════════════════════════
-- 060 · Recurring visits get a time of day
--
-- Visits were generated with a visit_date and no scheduled_start, so the
-- calendar (/jobs/appointments, which reads scheduled_start) never showed a
-- single one of them: a Wartungsvertrag produced rows nobody could see.
--
-- A contract now carries the agreed time and length of a visit. Both are
-- optional; generation falls back to 08:00 for one hour, which the pro moves
-- on the calendar like any other appointment.
--
-- Existing visits that are still in the future and untouched get the default
-- slot here, so contracts created before this migration appear on the
-- calendar without the pro having to regenerate them.
--
-- Idempotent: safe to run more than once.
-- ═══════════════════════════════════════════════════════════════════════

alter table recurring_contracts add column if not exists visit_time time;
alter table recurring_contracts add column if not exists visit_minutes int;

do $$
begin
  if not exists (select 1 from pg_constraint
                  where conname = 'recurring_contracts_visit_minutes_ck') then
    alter table recurring_contracts add constraint recurring_contracts_visit_minutes_ck
      check (visit_minutes is null or visit_minutes between 15 and 720);
  end if;
end $$;

comment on column recurring_contracts.visit_time is
  'Local time a generated visit starts (Europe/Vienna or Europe/Berlin by the pro''s country). Null = 08:00.';
comment on column recurring_contracts.visit_minutes is
  'Length of a generated visit in minutes. Null = 60.';

-- Untouched future visits without a time: give them the contract's slot in the
-- pro's local time zone. Only rows that still have nothing on them, so a visit
-- someone already started or moved is left exactly as it is.
update jobs j
   set scheduled_start = (j.visit_date + coalesce(c.visit_time, time '08:00'))
                           at time zone (case when p.invoice_country = 'DE'
                                              then 'Europe/Berlin' else 'Europe/Vienna' end),
       scheduled_end   = ((j.visit_date + coalesce(c.visit_time, time '08:00'))
                           at time zone (case when p.invoice_country = 'DE'
                                              then 'Europe/Berlin' else 'Europe/Vienna' end))
                         + make_interval(mins => coalesce(c.visit_minutes, 60))
  from recurring_contracts c, pro_profiles p
 where c.id = j.recurring_contract_id
   and p.id = j.pro_id
   and j.deleted_at is null
   and j.scheduled_start is null
   and j.visit_date >= current_date
   and j.status = 'scheduled';
