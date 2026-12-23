-- ═══════════════════════════════════════════════════════════════════════
-- 081 · Remove reminder records that "Text kopieren" escalated in a burst
--
-- The dunning screen recorded a reminder every time its text was copied,
-- and always recorded the level after the last one. Three copies in a row
-- therefore stored Zahlungserinnerung, 1. Mahnung and 2. Mahnung for the
-- same invoice within seconds, although at most one text went out. Copying
-- records nothing any more (OverduePage, "Als gesendet markieren").
--
-- What is removed, and why it is safe to tell apart:
--   a row with channel 'copy' when the same invoice already has an earlier
--   'copy' row of a LOWER level created less than 10 minutes before it.
-- Before this fix the screen could not offer the same level twice and
-- escalated on every copy, so a second copy within minutes was always this
-- bug, never a deliberate next step: a real next level is days apart (the
-- texts give the customer 7 days). The earliest row of each burst stays:
-- it is the first text the pro copied, and keeping the lower level never
-- makes the next text claim more than was sent. Rows from any other
-- channel (email, phone, letter, other) are never touched.
--
-- Not changed: a single 'copy' row that went straight to 1./2. Mahnung on
-- the days alone (the other half of the bug). That text was copied and may
-- well have been sent; deleting it would hide what the customer received.
--
-- Size: invoice_reminders holds one row per reminder sent (a few per
-- overdue invoice, nowhere near the prospects table). One set-based DELETE
-- using invoice_reminders_invoice_idx; expected well under a second.
--
-- Idempotent: a second run finds no burst left and deletes nothing.
-- ═══════════════════════════════════════════════════════════════════════

delete from invoice_reminders later
 where later.channel = 'copy'
   and exists (
     select 1
       from invoice_reminders earlier
      where earlier.invoice_id = later.invoice_id
        and earlier.channel = 'copy'
        and earlier.id <> later.id
        and array_position(array['reminder','first','second'], earlier.level)
            < array_position(array['reminder','first','second'], later.level)
        and earlier.created_at <= later.created_at
        and later.created_at - earlier.created_at < interval '10 minutes'
   );
