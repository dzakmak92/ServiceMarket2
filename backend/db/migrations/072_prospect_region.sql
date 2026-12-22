-- 072 · Prospector: region (Bundesland) for prospects not from an import
--
-- Imports set the region from their search grid; a business added by hand or
-- sourced from the UI without one stayed NULL, so region filters and the
-- statistics missed it. The region is now taken from the businesses already
-- known with the same postcode (or, failing that, the same town) in the same
-- country, whenever a row has none or its address or country changes. Where
-- nothing is known about that postcode or town, it stays empty rather than
-- guessed.

create index if not exists prospects_postal_idx on prospects (country, postal_code)
  where postal_code is not null and region is not null;
create index if not exists prospects_city_lower_idx on prospects (country, lower(city))
  where city is not null and region is not null;

create or replace function prospect_guess_region(p_country text, p_postal text, p_city text)
returns text
language sql stable as $$
  select coalesce(
    (select region from prospects
      where country = p_country and postal_code = nullif(btrim(p_postal), '') and region is not null
      group by region order by count(*) desc, region limit 1),
    (select region from prospects
      where country = p_country and lower(city) = lower(nullif(btrim(p_city), '')) and region is not null
      group by region order by count(*) desc, region limit 1))
$$;

create or replace function prospects_fill_region() returns trigger
language plpgsql as $$
begin
  if tg_op = 'INSERT' then
    if new.region is null then
      new.region := prospect_guess_region(new.country, new.postal_code, new.city);
    end if;
  elsif new.region is not distinct from old.region
        and (new.country is distinct from old.country or new.postal_code is distinct from old.postal_code
             or new.city is distinct from old.city) then
    -- The place moved and nobody set a region with it: follow the place.
    new.region := coalesce(prospect_guess_region(new.country, new.postal_code, new.city),
                           case when new.country = old.country then old.region end);
  end if;
  return new;
end $$;

drop trigger if exists prospects_fill_region on prospects;
create trigger prospects_fill_region before insert or update on prospects
  for each row execute function prospects_fill_region();

-- Existing rows without a region: one pass by postcode, one by town.
with pc as (
  select distinct on (country, postal_code) country, postal_code, region
    from (select country, postal_code, region, count(*) as n from prospects
           where region is not null and postal_code is not null group by 1, 2, 3) x
   order by country, postal_code, n desc, region)
update prospects p set region = pc.region
  from pc where p.region is null and p.country = pc.country and p.postal_code = pc.postal_code;

with tc as (
  select distinct on (country, town) country, town, region
    from (select country, lower(city) as town, region, count(*) as n from prospects
           where region is not null and city is not null group by 1, 2, 3) x
   order by country, town, n desc, region)
update prospects p set region = tc.region
  from tc where p.region is null and p.country = tc.country and lower(p.city) = tc.town;
