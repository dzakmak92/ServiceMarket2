/** What a job is worth to the customer, gross: the agreed amount plus the
 *  approved change orders, added up by the server (`order_value`). */
export const jobWorth = (job) => Number(job?.order_value ?? job?.contract_amount ?? 0) || 0;
