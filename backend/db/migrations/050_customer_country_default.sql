-- customers.country defaulted to 'AT' for every pro and no customer form had
-- a country field, so a German pro's Berlin customer was stored as Austrian:
-- the invoice printed "10115 Berlin / AT", the § 35a hint (which needs 'DE')
-- never appeared, and the tax context treated a domestic customer as foreign.
--
-- The default now comes from the pro's own invoice country, on every insert
-- path (customer form, lead capture, external invoice), the same way 030 did
-- it for jobs.site_country. An explicit country sent by a caller is kept.
--
-- Idempotent: safe to run more than once.

alter table customers alter column country drop default;

-- search_path pinned like every other function here (see 006).
create or replace function customers_default_country() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin
  if new.country is null or btrim(new.country) = '' then
    select coalesce(nullif(p.invoice_country, ''), nullif(p.business_country, ''), 'AT')
      into new.country
      from pro_profiles p where p.id = new.pro_id;
    new.country := coalesce(new.country, 'AT');
  end if;
  return new;
end $$;

drop trigger if exists customers_default_country on customers;
create trigger customers_default_country
  before insert on customers
  for each row execute function customers_default_country();

-- Rows written under the old default for pros outside Austria. Narrower than
-- 030 on purpose: the external-invoice form did have a free-text country
-- field prefilled with "AT", so 'AT' on a German pro's customer may have been
-- typed. A four-digit postcode is the Austrian shape and is left alone; a
-- five-digit one (or none at all) under 'AT' is the default speaking.
-- Issued invoices are untouched: they carry their own frozen snapshot.
update customers c
   set country = p.invoice_country
  from pro_profiles p
 where p.id = c.pro_id
   and c.country = 'AT'
   and p.invoice_country is not null
   and p.invoice_country <> 'AT'
   and (c.postal_code is null or btrim(c.postal_code) = ''
        or btrim(c.postal_code) ~ '^[0-9]{5}$')
   -- An Austrian UID says Austrian, whatever the postcode field holds.
   and upper(regexp_replace(coalesce(c.vat_id, ''), '\s', '', 'g')) not like 'ATU%';
