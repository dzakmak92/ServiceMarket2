-- The answer to a data-subject request is due "within one month of receipt"
-- (DSGVO Art. 12 Abs. 3), counted as a calendar month (Regulation 1182/71
-- Art. 3(2)(c)): 1 February is due 1 March, 31 January is due 28 February.
-- The default was `now() + 30 days`, which put every request received in
-- February, and on the 31st of a month before a short one, a day or two past
-- the legal deadline. Postgres' `interval '1 month'` follows the same rule.
--
-- Only the default changes. Deadlines already stored stay as they are: they
-- were shown to the person who asked, and a deadline must not quietly move.

alter table data_rights_requests
  alter column due_at set default (now() + interval '1 month');
