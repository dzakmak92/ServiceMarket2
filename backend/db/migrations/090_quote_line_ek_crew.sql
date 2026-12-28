-- 090 · Einkaufspreis and crew class on a quote line (Wave E P03)
--
-- A Meister prices material as Einkaufspreis + Aufschlag, and labour by who
-- does it (Facharbeiter or Helfer). The quote line kept only the selling
-- price, so the business could not see its margin per line, and a revised
-- quote lost what the material had cost.
--
--   ek_net       the business's own net purchase price per unit (EK), for
--                its margin view only. Never shown to the customer: the
--                portal strips it (routes/quote_routes.py,
--                _PORTAL_LINE_HIDDEN) and the PDF does not print it.
--   crew_class   which rate class the labour line is priced at:
--                'facharbeiter' | 'helfer' (the two classes AK Wien and WKO
--                publish prices for; services/estimator.py `_apply_crew`).
--                NULL is the business's ordinary Stundensatz, as today.
--
-- Both nullable, no default, informational: totals, VAT (the
-- recalc_quote_totals trigger) and rate learning do not read them, so every
-- existing quote prices exactly as before. (A Helfer line carries the Helfer
-- ratio in its `uplift`, so learning still divides a Facharbeiter base out.)
--
-- Not here: a `fremdleistung` line kind. `line_kind` is an enum the invoice
-- copies and the § 35a / Lohnanteil split reads; a new value needs its own
-- decision on how a subcontracted line is classified, and `alter type ...
-- add value` cannot be undone.
--
-- Idempotent: `add column if not exists`, the constraint is dropped and
-- re-added. Size and locks: quote_lines only (prospects are not touched);
-- `add column` without a default is a catalogue-only change, no rewrite and
-- no backfill. Each check is added `not valid` (a brief lock, no scan) and
-- then validated under a lock that lets reads and writes go on; the scan
-- finds only NULLs and takes well under a second at today's row count.

alter table quote_lines add column if not exists ek_net numeric(12,2);
alter table quote_lines add column if not exists crew_class text;

alter table quote_lines drop constraint if exists quote_lines_ek_net_check;
alter table quote_lines add constraint quote_lines_ek_net_check
  check (ek_net is null or ek_net >= 0) not valid;
alter table quote_lines validate constraint quote_lines_ek_net_check;

alter table quote_lines drop constraint if exists quote_lines_crew_class_check;
alter table quote_lines add constraint quote_lines_crew_class_check
  check (crew_class is null or crew_class in ('facharbeiter', 'helfer')) not valid;
alter table quote_lines validate constraint quote_lines_crew_class_check;

comment on column quote_lines.ek_net is
  'Net purchase price per unit (Einkaufspreis) the business entered; margin view only, never shown to the customer (migration 090).';
comment on column quote_lines.crew_class is
  'Rate class of a labour line: facharbeiter or helfer; NULL = the ordinary Stundensatz (migration 090).';
