-- 026 — a row may only point at a customer (or job) of its own business.
--
-- The foreign keys from 002–004 point at customers(id) and jobs(id) with
-- nothing tying the two rows to the same pro_id, so a job could be created
-- for another business's customer and the job detail then returned that
-- customer's whole record, private notes included. The application now checks
-- every id it is handed (repositories/ownership.py); these constraints are the
-- backstop for any path that forgets.
--
-- Composite keys (x_id, pro_id) → (id, pro_id). MATCH SIMPLE, so a null
-- customer_id or job_id is still allowed. The delete actions mirror the
-- existing single-column keys, so nothing that deleted before is refused now.
--
-- NOT VALID: enforced for every new or changed row, without scanning or
-- rejecting what is already stored. Run `alter table … validate constraint …`
-- once the data has been checked.
--
-- Only keys whose existing action is RESTRICT or CASCADE get a twin. The
-- SET NULL keys (invoices.job_id, expenses.job_id, jobs.recurring_contract_id,
-- job_estimates.job_id) would need SET NULL with a column list to leave
-- pro_id alone; those stay with the application check.

create unique index if not exists customers_id_pro_id_key on customers (id, pro_id);
create unique index if not exists jobs_id_pro_id_key on jobs (id, pro_id);

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'jobs_customer_same_pro_fkey') then
    alter table jobs add constraint jobs_customer_same_pro_fkey
      foreign key (customer_id, pro_id) references customers (id, pro_id)
      on delete restrict not valid;
  end if;

  if not exists (select 1 from pg_constraint where conname = 'recurring_contracts_customer_same_pro_fkey') then
    alter table recurring_contracts add constraint recurring_contracts_customer_same_pro_fkey
      foreign key (customer_id, pro_id) references customers (id, pro_id)
      on delete restrict not valid;
  end if;

  if not exists (select 1 from pg_constraint where conname = 'quotes_customer_same_pro_fkey') then
    alter table quotes add constraint quotes_customer_same_pro_fkey
      foreign key (customer_id, pro_id) references customers (id, pro_id)
      on delete restrict not valid;
  end if;

  if not exists (select 1 from pg_constraint where conname = 'quotes_job_same_pro_fkey') then
    alter table quotes add constraint quotes_job_same_pro_fkey
      foreign key (job_id, pro_id) references jobs (id, pro_id)
      on delete cascade not valid;
  end if;

  if not exists (select 1 from pg_constraint where conname = 'invoices_customer_same_pro_fkey') then
    alter table invoices add constraint invoices_customer_same_pro_fkey
      foreign key (customer_id, pro_id) references customers (id, pro_id)
      on delete restrict not valid;
  end if;
end $$;
