-- ═══════════════════════════════════════════════════════════════════════
-- 036 · Quotes get a number when they leave the business
--
-- `quotes.quote_number` has existed since 003 and nothing ever wrote it, so
-- every Angebot — accepted ones included — printed "Angebot Nr. Entwurf"
-- above the line where the customer signs. A customer cannot refer to it, an
-- accountant cannot file it, and two offers to the same customer look alike.
--
-- AN-YYYY-NNNN, per business and year, from the same counter table as jobs
-- (A-…) and invoices (RG-…). "AN" rather than "A" because A-2026-0001 is
-- already the job number on the same screens.
--
-- A revision keeps its predecessor's number with the version appended
-- (AN-2026-0007-V2): it is the same offer, changed, and the customer should
-- be able to see that it replaces the one they already have.
--
-- Allocated when the quote is sent, accepted or converted — the moments it
-- stops being a private draft. A draft keeps no number, so binned drafts do
-- not burn any. Quotes are not subject to the gap-free rule invoices are, but
-- the counter is transactional all the same.
-- ═══════════════════════════════════════════════════════════════════════

create or replace function assign_quote_number(p_quote uuid) returns text
language plpgsql
set search_path = public, pg_temp
as $$
declare
  q record;
  base text;
  cand text;
  n bigint;
  y int;
begin
  select id, pro_id, version, supersedes_id, quote_number,
         coalesce(sent_at, decided_at, created_at, now()) as at
    into q
    from quotes where id = p_quote
     for update;
  if not found then
    return null;
  end if;
  if q.quote_number is not null then
    return q.quote_number;
  end if;

  if q.supersedes_id is not null then
    select quote_number into base from quotes where id = q.supersedes_id;
    if base is not null then
      cand := regexp_replace(base, '-V[0-9]+$', '') || '-V' || q.version;
      if not exists (select 1 from quotes
                      where pro_id = q.pro_id and quote_number = cand) then
        update quotes set quote_number = cand where id = p_quote;
        return cand;
      end if;
    end if;
  end if;

  y := extract(year from q.at)::int;
  -- Skip any number already taken: quotes numbered before this counter
  -- existed (imported or typed in) would otherwise collide with the unique
  -- (pro_id, quote_number) index the day the counter reaches them.
  loop
    insert into number_counters (pro_id, kind, year, value)
    values (q.pro_id, 'quote', y, 1)
    on conflict (pro_id, kind, year)
      do update set value = number_counters.value + 1
    returning value into n;
    cand := 'AN-' || y || '-' || lpad(n::text, 4, '0');
    exit when not exists (select 1 from quotes
                           where pro_id = q.pro_id and quote_number = cand);
  end loop;
  update quotes set quote_number = cand where id = p_quote;
  return cand;
end $$;

-- Start each business's counter after the highest AN-YYYY-NNNN it already
-- has, so existing numbers are continued rather than restarted at 0001.
insert into number_counters (pro_id, kind, year, value)
select pro_id, 'quote', (m[1])::int, max((m[2])::bigint)
  from (select pro_id, regexp_match(quote_number, '^AN-([0-9]{4})-([0-9]+)') m
          from quotes where quote_number is not null) x
 where m is not null
 group by pro_id, (m[1])::int
on conflict (pro_id, kind, year)
  do update set value = greatest(number_counters.value, excluded.value);

-- Everything that has already left the business, oldest first and earlier
-- versions before later ones, so a revision can take its predecessor's number.
do $$
declare r record;
begin
  for r in
    select id from quotes
     where quote_number is null and status <> 'draft'
     order by coalesce(sent_at, decided_at, created_at), version
  loop
    perform assign_quote_number(r.id);
  end loop;
end $$;
