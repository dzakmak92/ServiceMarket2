-- 095 · Contact-only enquiry on the website widget (go-live plan B8, owner
--       decision O6: a simple contact form)
--
-- Until now the only public enquiry needed a catalogue job: a Betrieb that
-- does not want to show prices, or whose trade has no calculator, got no
-- web enquiries at all. The same widget (and the same public key, origin
-- list, consent record, honeypot, rate limit and Turnstile) can now show a
-- plain contact form instead of, or next to, the calculator.
--
-- website_calculators.mode:
--   'calculator'  the instant-price calculator only (every row before 095);
--   'contact'     a plain contact form only: name, e-mail and/or phone,
--                 message, optional postcode. No job, no price, and no trade
--                 needed, so the trade lock does not apply to it;
--   'both'        the calculator, and a "just send a message" form for work
--                 the calculator does not list. With no job on offer the
--                 widget falls back to the form.
--
-- A contact enquiry becomes the same kind of lead as a calculator enquiry
-- (new customer, job with status 'lead' and source 'web', consent record in
-- lead_payload), with source_ref 'kontakt:<calculator id>' and
-- lead_payload.kind 'website_contact', and no job_estimates row. The rate
-- limit rows stay kind 'inquiry': one budget per address for both forms.
--
-- Additive and idempotent: the column is added only when missing, the
-- constraint only when missing. Existing rows read 'calculator', so nothing
-- changes for a widget already embedded.

alter table website_calculators add column if not exists mode text not null default 'calculator';

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'website_calculators_mode_chk') then
    alter table website_calculators add constraint website_calculators_mode_chk
      check (mode in ('calculator', 'contact', 'both'));
  end if;
end $$;

comment on column website_calculators.mode is
  'What the website widget shows: calculator (instant price), contact (plain contact form, no price, no trade needed) or both (migration 095).';
