-- 074 · Last sign-in for the admin user list, and the Prospector bulk RPCs
--
-- 1. users.last_login_at: written on every successful password sign-in, so
--    the admin list's "Letzter Login" stops reading "—" for everyone.
--
-- 2. The four functions the offline tools call through PostgREST
--    (backend/tools/prospector/source.py, webscore.py, retry.py):
--    prospector_ingest, prospector_web_batch, prospector_retry_batch and
--    prospector_web_update. Production has them, but no migration did, so a
--    fresh database could not run the tools. They are reconstructed from
--    their callers (parameter names, the rows they read and return) and are
--    created ONLY where a function of that name does not exist yet: on
--    production this part changes nothing.
--
--    They run with the caller's anon key, so each one checks p_secret
--    against the SHA-256 stored in platform_settings under the key
--    'prospector_secret' ({"sha256": "<hex>"}) and fails closed without it.
--    The insert/update triggers of migrations 070 and 072 apply to every
--    row they write, so the block list holds on this path too.

alter table users add column if not exists last_login_at timestamptz;

create or replace function prospector_check_secret(p_secret text) returns void
language plpgsql stable security definer set search_path = public as $$
declare
  want text;
begin
  select value->>'sha256' into want from platform_settings where key = 'prospector_secret';
  if want is null or p_secret is null
     or encode(sha256(convert_to(p_secret, 'UTF8')), 'hex') <> want then
    raise exception 'forbidden' using errcode = '42501';
  end if;
end $$;
revoke all on function prospector_check_secret(text) from public;

do $do$
declare
  created text[] := '{}';
  f text;
begin
  if not exists (select 1 from pg_proc where proname = 'prospector_ingest') then
    execute $q$
      create function prospector_ingest(p_secret text, p_rows jsonb, p_run jsonb)
      returns jsonb language plpgsql security definer set search_path = public as $fn$
      declare
        res record;
      begin
        perform prospector_check_secret(p_secret);
        with ins as (
          insert into prospects (source, place_id, cid, name, category_key, category_keys, wave,
            gmaps_category, gmaps_categories, address, street, postal_code, city, region, country,
            lat, lng, phone, website, domain, rating, review_count, business_status,
            legal_form, sole_proprietor, web_label, source_query)
          select 'google_maps', r->>'place_id', r->>'cid', r->>'name', r->>'category_key',
            array[r->>'category_key'], (r->>'wave')::smallint, r->>'gmaps_category',
            case when jsonb_typeof(r->'gmaps_categories') = 'array'
                 then array(select jsonb_array_elements_text(r->'gmaps_categories')) end,
            r->>'address', r->>'street', r->>'postal_code', r->>'city', r->>'region', r->>'country',
            (r->>'lat')::numeric, (r->>'lng')::numeric, r->>'phone', r->>'website', r->>'domain',
            (r->>'rating')::numeric, (r->>'review_count')::int, r->>'business_status',
            r->>'legal_form', (r->>'sole_proprietor')::boolean,
            case when r->>'website' is null then 'none' else 'pending' end, r->>'source_query'
          from jsonb_array_elements(coalesce(p_rows, '[]'::jsonb)) r
          where r->>'place_id' is not null and r->>'name' is not null
          on conflict (place_id) do update set
            category_keys = array(select distinct unnest(prospects.category_keys || excluded.category_keys)),
            category_key  = case when excluded.wave < prospects.wave then excluded.category_key
                                 else prospects.category_key end,
            wave          = least(prospects.wave, excluded.wave),
            rating        = coalesce(excluded.rating, prospects.rating),
            review_count  = coalesce(excluded.review_count, prospects.review_count)
          returning (xmax = 0) as is_new
        ) select count(*) filter (where is_new)::int as new, count(*)::int as total into res from ins;
        if p_run is not null and p_run->>'term' is not null then
          insert into prospect_source_runs (category_key, term, area, country, lat, lng, result_count,
                                            new_count, capped, cost_micro)
          values (p_run->>'category_key', p_run->>'term', p_run->>'area', p_run->>'country',
                  (p_run->>'lat')::numeric, (p_run->>'lng')::numeric,
                  coalesce((p_run->>'result_count')::int, 0), res.new,
                  coalesce((p_run->>'capped')::boolean, false), coalesce((p_run->>'cost_micro')::int, 0))
          on conflict (term, area, country) do update set result_count = excluded.result_count,
            new_count = excluded.new_count, capped = excluded.capped,
            cost_micro = prospect_source_runs.cost_micro + excluded.cost_micro, created_at = now();
        end if;
        return jsonb_build_object('new', res.new, 'total', res.total);
      end $fn$
    $q$;
    created := created || 'prospector_ingest(text, jsonb, jsonb)'::text;
  end if;

  if not exists (select 1 from pg_proc where proname = 'prospector_web_batch') then
    execute $q$
      create function prospector_web_batch(p_secret text, p_after uuid default null, p_limit int default 100,
                                           p_shard int default 0, p_shards int default 1,
                                           p_country text default null)
      returns table (id uuid, website text) language plpgsql stable security definer
      set search_path = public as $fn$
      begin
        perform prospector_check_secret(p_secret);
        return query
          select p.id, p.website from prospects p
           where p.web_label = 'pending' and p.website is not null and p.duplicate_of is null
             and (p_after is null or p.id > p_after)
             and (p_country is null or p.country = p_country)
             and mod(abs(hashtext(p.id::text)), greatest(p_shards, 1)) = p_shard
           order by p.id limit least(greatest(p_limit, 1), 1000);
      end $fn$
    $q$;
    created := created || 'prospector_web_batch(text, uuid, int, int, int, text)'::text;
  end if;

  if not exists (select 1 from pg_proc where proname = 'prospector_retry_batch') then
    execute $q$
      create function prospector_retry_batch(p_secret text, p_after uuid default null, p_limit int default 100,
                                             p_shard int default 0, p_shards int default 1)
      returns table (id uuid, website text) language plpgsql stable security definer
      set search_path = public as $fn$
      begin
        perform prospector_check_secret(p_secret);
        return query
          select p.id, p.website from prospects p
           where p.web_label = 'unreachable' and p.website is not null and p.duplicate_of is null
             and not coalesce((p.web_checks->>'retried')::boolean, false)
             and (p_after is null or p.id > p_after)
             and mod(abs(hashtext(p.id::text)), greatest(p_shards, 1)) = p_shard
           order by p.id limit least(greatest(p_limit, 1), 1000);
      end $fn$
    $q$;
    created := created || 'prospector_retry_batch(text, uuid, int, int, int)'::text;
  end if;

  if not exists (select 1 from pg_proc where proname = 'prospector_web_update') then
    execute $q$
      create function prospector_web_update(p_secret text, p_rows jsonb)
      returns int language plpgsql security definer set search_path = public as $fn$
      declare
        n int;
      begin
        perform prospector_check_secret(p_secret);
        with u as (
          update prospects p set
            web_label = r->>'web_label',
            web_score = (r->>'web_score')::smallint,
            web_checks = r->'web_checks',
            web_checked_at = now(),
            email = coalesce(p.email, nullif(r->>'email', '')::citext),
            emails = case when jsonb_typeof(r->'emails') = 'array' and jsonb_array_length(r->'emails') > 0
                          then array(select jsonb_array_elements_text(r->'emails')) else p.emails end
          from jsonb_array_elements(coalesce(p_rows, '[]'::jsonb)) r
          where p.id = (r->>'id')::uuid
            and r->>'web_label' in ('none', 'unreachable', 'bad', 'lacking', 'good')
          returning 1)
        select count(*)::int into n from u;
        return n;
      end $fn$
    $q$;
    created := created || 'prospector_web_update(text, jsonb)'::text;
  end if;

  -- Callable with the anon key (the secret is the gate). Only for functions
  -- created here: production's own grants stay as they are.
  foreach f in array created loop
    execute format('revoke all on function %s from public', f);
    if exists (select 1 from pg_roles where rolname = 'anon') then
      execute format('grant execute on function %s to anon', f);
    end if;
  end loop;
end $do$;


