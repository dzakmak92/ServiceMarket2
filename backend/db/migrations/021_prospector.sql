-- 021 · Prospector
--
-- The admin-only prospecting workbench. `business_directory` stays what it is
-- (the OSM import that feeds the onboarding claim step); `prospects` is the
-- sales list: Google Maps rows sourced per trade and area, the OSM rows copied
-- in beside them, a website score, and the pipeline state of each contact.
--
-- Outreach law is part of the schema, not an afterthought: cold email is not
-- allowed in AT or DE, so consent, objection (do_not_contact + suppressions),
-- the Art. 14 notice date and the provenance of every row are first-class
-- columns.

create table prospects (
  id                uuid primary key default gen_random_uuid(),
  source            text not null check (source in ('google_maps','osm','manual')),
  place_id          text unique,                 -- Google place id
  cid               text,
  directory_id      uuid unique references business_directory(id) on delete set null,
  duplicate_of      uuid references prospects(id) on delete set null,

  name              text not null,
  category_key      text not null,               -- backend/services/prospect_categories.py
  category_keys     text[] not null default '{}',-- every search term that found it
  wave              smallint not null default 2, -- 1 calculator live · 2 same flow · 9 hold
  gmaps_category    text,
  gmaps_categories  text[],

  address           text,
  street            text,
  postal_code       text,
  city              text,
  region            text,                        -- Bundesland
  country           text not null default 'AT',
  lat               numeric(9,6),
  lng               numeric(9,6),

  phone             text,
  email             citext,
  emails            text[],
  website           text,
  domain            text,
  rating            numeric(2,1),
  review_count      integer,
  business_status   text,
  legal_form        text,                        -- GmbH, e.U., KG, …
  sole_proprietor   boolean,                     -- personal data under GDPR when true

  -- website analysis
  web_label         text not null default 'pending'
                    check (web_label in ('pending','none','unreachable','bad','lacking','good')),
  web_score         smallint,
  web_checks        jsonb,
  web_checked_at    timestamptz,

  -- pipeline
  status            text not null default 'new' check (status in
                    ('new','researched','contacted','replied','demo','trial',
                     'customer','not_interested','do_not_contact')),
  priority          smallint not null default 0,
  next_follow_up    date,
  notes             text,
  last_activity_at  timestamptz,

  -- compliance
  do_not_contact    boolean not null default false,
  consent_email_at  timestamptz,
  consent_phone_at  timestamptz,
  art14_notified_at timestamptz,
  source_query      text,
  collected_at      timestamptz not null default now(),

  -- How promising the lead is, 0-100, from what is known without contacting
  -- anyone: a trade the product already serves, a weak or missing website, a
  -- reachable phone/e-mail, a small-business review count, a cared-for rating.
  fit               smallint generated always as (
    (case wave when 1 then 30 when 2 then 20 else 5 end)
    + (case web_label when 'none' then 25 when 'bad' then 25 when 'lacking' then 20
         when 'unreachable' then 15 when 'pending' then 10 else 8 end)
    + (case when phone is not null then 10 else 0 end)
    + (case when email is not null then 10 else 0 end)
    + (case when review_count is null or review_count < 5 then 8
            when review_count <= 150 then 15 else 5 end)
    + (case when rating >= 4.3 then 10 when rating >= 3.5 then 5 else 0 end)
  ) stored,

  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now()
);
create index prospects_fit_idx       on prospects (fit desc);
create index prospects_region_idx    on prospects (region);
create index prospects_geo_idx       on prospects (lat, lng);
create index prospects_cat_idx       on prospects (category_key);
create index prospects_country_idx   on prospects (country, region, city);
create index prospects_status_idx    on prospects (status);
create index prospects_web_idx       on prospects (web_label);
create index prospects_follow_idx    on prospects (next_follow_up) where next_follow_up is not null;
create index prospects_domain_idx    on prospects (domain) where domain is not null;
create index prospects_name_trgm     on prospects using gin (name extensions.gin_trgm_ops);
create trigger prospects_updated before update on prospects
  for each row execute function set_updated_at();

create table prospect_activities (
  id           uuid primary key default gen_random_uuid(),
  prospect_id  uuid not null references prospects(id) on delete cascade,
  kind         text not null check (kind in
               ('note','call','letter','email','meeting','status','consent','objection')),
  outcome      text,
  body         text,
  created_by   uuid references users(id) on delete set null,
  created_at   timestamptz not null default now()
);
create index prospect_activities_p_idx on prospect_activities (prospect_id, created_at desc);
create index prospect_activities_t_idx on prospect_activities (created_at desc);

-- One row per (search term, area): what was asked, what came back, what it
-- cost. `capped` marks areas where the result list hit the provider's limit,
-- i.e. there are more businesses than were returned.
create table prospect_source_runs (
  id            uuid primary key default gen_random_uuid(),
  category_key  text not null,
  term          text not null,
  area          text not null,
  country       text not null,
  lat           numeric(9,6),
  lng           numeric(9,6),
  result_count  integer not null default 0,
  new_count     integer not null default 0,
  capped        boolean not null default false,
  cost_micro    integer not null default 0,
  created_at    timestamptz not null default now(),
  unique (term, area, country)
);

-- Objections survive re-imports: a match here forces do_not_contact on ingest.
create table prospect_suppressions (
  id          uuid primary key default gen_random_uuid(),
  kind        text not null check (kind in ('domain','email','phone','place_id')),
  value       text not null,
  reason      text,
  created_at  timestamptz not null default now(),
  unique (kind, value)
);

create table prospect_views (
  id          uuid primary key default gen_random_uuid(),
  name        text not null,
  filters     jsonb not null default '{}',
  created_at  timestamptz not null default now()
);

alter table prospects             enable row level security;
alter table prospect_activities   enable row level security;
alter table prospect_source_runs  enable row level security;
alter table prospect_suppressions enable row level security;
alter table prospect_views        enable row level security;
