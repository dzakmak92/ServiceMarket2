/* What the Kleinunternehmer card says for one answer of
   GET /api/tax/kleinunternehmer (services/klein_limit.py). */

/** { bars, warn, notes }: the limits to draw, whether anything needs
 *  attention, and the translation keys of the sentences. */
export function kleinView(d) {
  if (!d?.applies) return null;
  if (!d.limits_known) return { bars: [], warn: false, notes: ['b4t_old'] };
  const notes = [];
  let bars;
  if (d.country === 'DE') {
    bars = [d.limit_previous, d.limit_current];
    if (d.state === 'over') notes.push('b4t_de_over');
    else {
      if (d.state === 'near') notes.push('b4t_de_near');
      if (d.next_year === 'over') notes.push('b4t_de_next_over');
      else if (d.next_year === 'near') notes.push('b4t_de_next_near');
      else notes.push('b4t_de_ok');
      notes.push('b4t_de_start');
    }
  } else {
    bars = [d.limit_current];
    notes.push({ ok: 'b4t_at_ok', near: 'b4t_at_near', tolerance: 'b4t_at_tol',
      over: 'b4t_at_over' }[d.state]);
  }
  const warn = d.state !== 'ok' || d.next_year !== 'ok' || !!d.previous_over;
  return { bars, warn, notes };
}
