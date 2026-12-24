-- 089 · Nachtrag positions (catalogue Wave E, package P02, calc_tool-13).
--
-- A Nachtrag (change_orders) was one title and one net figure; positions
-- typed on the Billing tab were flattened into its description. A Nachtrag
-- priced from the catalogue (POST /api/estimate/change-order) now keeps its
-- positions here, with their kind, so the Schlussrechnung carries them as
-- lines and splits Arbeit from Material for § 35a EStG like any quote line.
--
-- change_orders.net_amount stays the figure that binds (what the customer
-- approves and what the decision hash covers). The server writes it as the
-- sum of these lines, each rounded to the cent as net_amount below; nothing
-- here recomputes it, so the zero-amount guards and the portal are unchanged.
-- A Nachtrag without lines (every existing one) is invoiced as before.
--
-- Idempotent (if not exists). New table only, no existing row is touched,
-- no backfill. Instant.

create table if not exists change_order_lines (
  id              uuid primary key default gen_random_uuid(),
  change_order_id uuid not null references change_orders(id) on delete cascade,
  position        int not null default 0,
  kind            line_kind not null default 'labor',
  description     text not null,
  qty             numeric(12,3) not null default 1,
  unit            text not null default 'pcs',
  unit_price      numeric(12,2) not null default 0,
  waste_factor    numeric(5,4) not null default 0,
  discount_pct    numeric(5,2) not null default 0,
  net_amount      numeric(12,2) generated always as (
                    round(qty * (1 + waste_factor) * unit_price * (1 - discount_pct / 100), 2)
                  ) stored,
  -- The join back to pro_rates and the catalogue job, as on quote_lines.
  rate_key        text,
  job_key         text,
  trade           text,
  created_at      timestamptz not null default now()
);
create index if not exists change_order_lines_co_idx
  on change_order_lines (change_order_id, position);

alter table change_order_lines enable row level security;
