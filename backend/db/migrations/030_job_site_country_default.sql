-- jobs.site_country defaulted to 'AT' for every pro, and no screen ever sets
-- it. Since issue() refuses work on a property abroad (tax_rules.
-- foreign_site_refusal), a German pro's job with a site address read as
-- "work in Austria" and none of its invoices could be issued.
--
-- The default now comes from the pro's own country, on every insert path
-- (lead capture, quotes, recurring contracts), and existing rows that only
-- carry the old blanket default are corrected. An explicit country sent by a
-- caller is kept.
--
-- Idempotent: safe to run more than once.

alter table jobs alter column site_country drop default;

-- search_path pinned like every other function here (see 006).
create or replace function jobs_default_site_country() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin
  if new.site_country is null or btrim(new.site_country) = '' then
    select coalesce(nullif(p.invoice_country, ''), nullif(p.business_country, ''), 'AT')
      into new.site_country
      from pro_profiles p where p.id = new.pro_id;
    new.site_country := coalesce(new.site_country, 'AT');
  end if;
  return new;
end $$;

drop trigger if exists jobs_default_site_country on jobs;
create trigger jobs_default_site_country
  before insert on jobs
  for each row execute function jobs_default_site_country();

-- Rows written under the old default. Nothing in the product let anyone
-- choose 'AT' for a non-Austrian pro, so on those rows it is the default
-- speaking, not a statement about where the work was done.
update jobs j
   set site_country = p.invoice_country
  from pro_profiles p
 where p.id = j.pro_id
   and coalesce(j.site_country, 'AT') = 'AT'
   and p.invoice_country is not null
   and p.invoice_country <> 'AT';
