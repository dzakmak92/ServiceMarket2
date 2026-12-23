-- 078 · Receipts booked at a VAT rate the pro's country does not have
--
-- The receipt form offered Austria's 20 / 13 / 10 / 0 % to every pro and the
-- API defaulted to 20 %. A German pro's 119 € receipt was stored as
-- 99,17 net + 19,83 VAT, which overstated the Vorsteuer (Kz 66) and
-- understated the EÜR expense. The API now takes the rate from the pro's
-- tax country (`pro_profiles.invoice_country`, as the invoices do) and
-- refuses a rate that country does not have.
--
-- Rows already stored cannot be corrected automatically: whether a German
-- pro's "20 %" receipt was really 19 %, 7 %, or a foreign invoice (0 % as
-- domestic Vorsteuer) is only on the paper. So they are flagged for review,
-- which puts them in the "Belege prüfen" count, and the pro corrects them.
-- Nothing is recomputed here.
--
-- Same rule for an Austrian pro holding a German rate (19 / 7 %), which the
-- old form could not produce but the API accepted.
--
-- Set-based, one statement, touching only the mismatched rows of the
-- expenses table (a few thousand rows at most); it should take well under a
-- second and holds row locks only on the rows it flags. Idempotent: a row
-- already flagged is skipped.

update expenses e
   set needs_review = true
  from pro_profiles p
 where p.id = e.pro_id
   and not e.needs_review
   and e.vat_rate is not null
   and (
        (upper(coalesce(nullif(p.invoice_country, ''), 'AT')) = 'DE'
         and e.vat_rate not in (19, 7, 0))
     or (upper(coalesce(nullif(p.invoice_country, ''), 'AT')) = 'AT'
         and e.vat_rate not in (20, 13, 10, 0))
   );
