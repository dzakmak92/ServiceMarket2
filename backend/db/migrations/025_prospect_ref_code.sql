-- A readable, permanent number per business: 43/WI/00001
--   43 or 49   country calling code (Austria, Germany)
--   WI         first two letters of the town (umlauts without dots, X if unknown)
--   00001      running number per country, never reused (six digits from 100000)
-- It is shown in the Prospector, searchable, and used in Claude Code chat
-- titles. The code is fixed when it is given: correcting the town later does
-- not change it. Austria is numbered first, oldest entries first.

-- Where Google gave no town, the town was looked up before numbering
-- (postcode, or the nearest town on the map); city_source records which.
alter table prospects add column if not exists city_source text;
alter table prospects add column if not exists ref_no integer;
alter table prospects add column if not exists ref_code text;

create sequence if not exists prospects_ref_at_seq;
create sequence if not exists prospects_ref_de_seq;

-- The town as one spelling: Google sometimes stores the English name, and
-- some rows only have the town inside the address ("…, 70469 Feuerbach, …").
create or replace function prospect_town_name(city text, address text) returns text
language sql immutable as $$
  with t as (
    select btrim(coalesce(nullif(btrim(city), ''), substring(address from '\d{4,5}\s+([^,]+),'), '')) as v
  )
  select case lower(v)
           when 'vienna' then 'Wien' when 'munich' then 'München' when 'cologne' then 'Köln'
           when 'nuremberg' then 'Nürnberg' when 'hanover' then 'Hannover' when 'brunswick' then 'Braunschweig'
           else regexp_replace(regexp_replace(v, '^Bezirk\s+', '', 'i'), '^(St\.|St )\s*', 'Sankt ', 'i')
         end
  from t
$$;

create or replace function prospect_town_code(city text, address text) returns text
language sql immutable as $$
  select rpad(left(regexp_replace(
           translate(upper(prospect_town_name(city, address)), 'ÄÖÜÁÀÂÉÈÊÍÓÔÚÛŠŽČ', 'AOUAAAEEEIOOUUSZC'),
           '[^A-Z]', '', 'g'), 2), 2, 'X')
$$;

create or replace function prospect_ref_code(country text, city text, address text, n integer) returns text
language sql immutable as $$
  select (case country when 'AT' then '43' when 'DE' then '49' else '00' end)
         || '/' || prospect_town_code(city, address) || '/' || lpad(n::text, greatest(5, length(n::text)), '0')
$$;

-- Existing rows: Austria first, then Germany, each in collection order.
with n as (
  select id, country, row_number() over (partition by country order by collected_at, id) as r
  from prospects where ref_code is null
)
update prospects p
set ref_no = n.r + coalesce(m.top, 0),
    ref_code = prospect_ref_code(p.country, p.city, p.address, (n.r + coalesce(m.top, 0))::int)
from n left join (select country, max(ref_no) as top from prospects group by country) m on m.country = n.country
where p.id = n.id;

select setval('prospects_ref_at_seq', greatest(1, coalesce((select max(ref_no) from prospects where country = 'AT'), 0)),
              exists(select 1 from prospects where country = 'AT'));
select setval('prospects_ref_de_seq', greatest(1, coalesce((select max(ref_no) from prospects where country = 'DE'), 0)),
              exists(select 1 from prospects where country = 'DE'));

-- New rows get the next number of their country.
create or replace function prospects_assign_ref() returns trigger
language plpgsql as $$
begin
  if new.ref_code is null then
    new.ref_no := nextval(case when new.country = 'DE' then 'prospects_ref_de_seq' else 'prospects_ref_at_seq' end);
    new.ref_code := prospect_ref_code(new.country, new.city, new.address, new.ref_no);
  end if;
  return new;
end $$;

drop trigger if exists prospects_assign_ref on prospects;
create trigger prospects_assign_ref before insert on prospects
  for each row execute function prospects_assign_ref();

alter table prospects alter column ref_code set not null;
create unique index if not exists prospects_ref_code_idx on prospects (ref_code);
create unique index if not exists prospects_country_ref_no_idx on prospects (country, ref_no);
