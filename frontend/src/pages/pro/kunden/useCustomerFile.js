import { useCallback, useEffect, useRef, useState } from 'react';
import api from '../../../api/client';

/**
 * Everything the Kundenakte lists for one customer: their jobs and invoices
 * from the list endpoints that already filter by customer, and quotes,
 * payments, money by year and contracts from /customers/{id}/activity.
 * Each part may fail on its own; what came back is shown.
 */
export default function useCustomerFile(customerId) {
  const [state, setState] = useState({ loading: true, failed: false, jobs: [], invoices: [], act: null });
  /* Only the newest request may write: clicking through the list quickly
     must not leave an older customer's file on screen. */
  const seq = useRef(0);

  const load = useCallback(async () => {
    if (!customerId) return;
    const mine = ++seq.current;
    setState((s) => ({ ...s, loading: true }));
    const [j, i, a] = await Promise.all([
      api.get('/api/jobs', { params: { customer_id: customerId, limit: 200 } }).catch(() => null),
      api.get('/api/invoices', { params: { customer_id: customerId, limit: 200 } }).catch(() => null),
      api.get(`/api/customers/${customerId}/activity`).catch(() => null),
    ]);
    if (mine !== seq.current) return;
    setState({
      loading: false,
      failed: !j && !i && !a,
      jobs: j?.data?.jobs || [],
      invoices: i?.data?.invoices || [],
      act: a?.data || null,
    });
  }, [customerId]);

  useEffect(() => {
    setState({ loading: true, failed: false, jobs: [], invoices: [], act: null });
    load();
  }, [load]);

  return { ...state, reload: load };
}
