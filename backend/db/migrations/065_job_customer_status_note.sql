-- The job's share tab has offered an "Öffentliche Statusnotiz" since the
-- Mongo days: a short line for the customer at the top of their link. The
-- Postgres port never gave it a column, so PATCH answered 200 and the text
-- went nowhere. Nullable, no default: existing jobs simply have no note.
-- The 280-character limit is enforced here as well as in the API, so a
-- second writer cannot store an essay on the customer's page.

alter table jobs add column if not exists customer_status_note text;

do $$
begin
  if not exists (
    select 1 from pg_constraint where conname = 'jobs_customer_status_note_len'
  ) then
    alter table jobs add constraint jobs_customer_status_note_len
      check (customer_status_note is null or char_length(customer_status_note) <= 280);
  end if;
end $$;
