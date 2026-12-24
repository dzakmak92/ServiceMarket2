-- 088 · Quote document model: Alternativ-, Bedarfs- and Regiepositionen,
--       Pauschal / Regie pricing, Skonto, Zahlungsplan, Ausschlüsse and the
--       Förderklausel (catalogue Wave E, package P02).
--
-- quote_lines
--   alt_group   text. Lines sharing a non-null alt_group are alternatives to
--               each other ("statt"): exactly one of them is selected and
--               counts. The first line of the group (by position) is the
--               Grundposition; the others print "Alternativ zu Pos. x".
--   alt_of      int. The position of the group's Grundposition, written by
--               the server on every save (repositories/quotes.py) so a stored
--               line still says what it stands in for.
--   contingent  Bedarfsposition (Eventualposition): unit price binding, the
--               quantity only if needed. Never part of the total.
--   estimated   The quantity is an estimate (Regie: hours "voraussichtlich",
--               material "nach Verbrauch"). Printed, not summed differently.
--
-- quotes
--   pricing_mode        'einheitspreis' (default, what every quote was) |
--                       'pauschal' (scope list + one price) | 'regie'
--                       (Abrechnung nach Aufwand).
--   skonto_pct/_days    per-quote Skonto; NULL = none (or the pro default
--                       below when the quote is created).
--   payment_plan        jsonb list of {label, pct, due}; NULL = none.
--   execution_period    free text "Ausführungszeitraum".
--   exclusions          free text "Nicht enthalten".
--   consumer_building_contract
--                       DE Verbraucherbauvertrag (§ 650i BGB). Only then do
--                       the § 650m BGB checks on the payment plan apply.
--   subject_to_funding  the contract is conditional on a Förderzusage (KfW
--                       458: "aufschiebende oder auflösende Bedingung").
--   funding_condition   'aufschiebend' | 'aufloesend'.
--
-- pro_profiles.skonto_pct / skonto_days: the business's default Skonto.
-- invoices.skonto_pct / skonto_days: carried from the accepted quote onto
-- the invoice draft, printed there, frozen with the invoice once issued.
--
-- The totals trigger now counts a line when it is not a Bedarfsposition and
-- either (no alt_group and (is_selected or not is_optional)) or (alt_group
-- and is_selected). Every existing line has alt_group NULL and contingent
-- false, so every existing quote keeps exactly its totals; nothing is
-- recomputed by this migration.
--
-- Idempotent (if not exists / create or replace / guarded constraints).
-- Size and locks: new columns are nullable or carry a constant default, a
-- catalogue-only change in PostgreSQL 11+ with no table rewrite; the check
-- constraints are added NOT VALID and validated in the same statement batch
-- (a scan of quotes, which holds thousands of rows, not the ~209,000
-- prospects; prospects are not touched). No backfill. Instant.

alter table quote_lines add column if not exists alt_group  text;
alter table quote_lines add column if not exists alt_of     int;
alter table quote_lines add column if not exists contingent boolean not null default false;
alter table quote_lines add column if not exists estimated  boolean not null default false;

alter table quotes add column if not exists pricing_mode text not null default 'einheitspreis';
alter table quotes add column if not exists skonto_pct   numeric(5,2);
alter table quotes add column if not exists skonto_days  int;
alter table quotes add column if not exists payment_plan jsonb;
alter table quotes add column if not exists execution_period text;
alter table quotes add column if not exists exclusions   text;
alter table quotes add column if not exists consumer_building_contract boolean not null default false;
alter table quotes add column if not exists subject_to_funding boolean not null default false;
alter table quotes add column if not exists funding_condition text;

alter table pro_profiles add column if not exists skonto_pct  numeric(5,2);
alter table pro_profiles add column if not exists skonto_days int;

alter table invoices add column if not exists skonto_pct  numeric(5,2);
alter table invoices add column if not exists skonto_days int;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'quotes_pricing_mode_chk') then
    alter table quotes add constraint quotes_pricing_mode_chk
      check (pricing_mode in ('einheitspreis','pauschal','regie')) not valid;
    alter table quotes validate constraint quotes_pricing_mode_chk;
  end if;
  if not exists (select 1 from pg_constraint where conname = 'quotes_funding_condition_chk') then
    alter table quotes add constraint quotes_funding_condition_chk
      check (funding_condition is null or funding_condition in ('aufschiebend','aufloesend')) not valid;
    alter table quotes validate constraint quotes_funding_condition_chk;
  end if;
  if not exists (select 1 from pg_constraint where conname = 'quotes_skonto_chk') then
    alter table quotes add constraint quotes_skonto_chk
      check ((skonto_pct is null or (skonto_pct > 0 and skonto_pct < 100))
         and (skonto_days is null or (skonto_days between 1 and 180))) not valid;
    alter table quotes validate constraint quotes_skonto_chk;
  end if;
  if not exists (select 1 from pg_constraint where conname = 'pro_profiles_skonto_chk') then
    alter table pro_profiles add constraint pro_profiles_skonto_chk
      check ((skonto_pct is null or (skonto_pct > 0 and skonto_pct < 100))
         and (skonto_days is null or (skonto_days between 1 and 180))) not valid;
    alter table pro_profiles validate constraint pro_profiles_skonto_chk;
  end if;
end $$;

-- One place for "does this line count towards the quote total". The trigger
-- and recalc_quote both use it; the Python side mirrors it in
-- services/quote_model.counts().
create or replace function quote_line_counts(is_optional boolean, is_selected boolean,
                                             alt_group text, contingent boolean)
returns boolean language sql immutable as $$
  select not coalesce(contingent, false)
     and case when alt_group is not null then coalesce(is_selected, false)
              else (coalesce(is_selected, true) or not coalesce(is_optional, false)) end
$$;

create or replace function recalc_quote(q uuid) returns void
language plpgsql as $$
declare
  n numeric(12,2);
  v numeric(12,2);
begin
  select coalesce(sum(net_amount), 0),
         coalesce(sum(round(net_amount * vat_rate / 100, 2)), 0)
    into n, v
    from quote_lines
   where quote_id = q
     and quote_line_counts(is_optional, is_selected, alt_group, contingent);

  update quotes
     set net_total   = round(n * (1 - discount_pct / 100), 2),
         vat_total   = round(v * (1 - discount_pct / 100), 2),
         gross_total = round(n * (1 - discount_pct / 100), 2)
                     + round(v * (1 - discount_pct / 100), 2)
   where id = q;
end $$;

create or replace function recalc_quote_totals() returns trigger
language plpgsql as $$
begin
  perform recalc_quote(coalesce(new.quote_id, old.quote_id));
  return null;
end $$;

alter function quote_line_counts(boolean, boolean, text, boolean) set search_path = public, pg_temp;
alter function recalc_quote(uuid)  set search_path = public, pg_temp;
alter function recalc_quote_totals() set search_path = public, pg_temp;
