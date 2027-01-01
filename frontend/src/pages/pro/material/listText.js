/* The calculated material list as figures and as plain text. */

/** The catalogue writes m2 and m3; a reader gets m² and m³. */
export const unitText = (u) => ({ m2: 'm²', m3: 'm³' }[u] || u);

/** "2 × 15 kg Eimer + 1 × 5 kg Eimer"; without packs the amount itself. */
export function packText(row, num) {
  if (!row.packs?.length) return `${num(row.amount)} ${unitText(row.unit)}`;
  return row.packs.map((p) => (p.size === 1 && row.unit === 'Stk'
    ? `${p.count} × ${p.label}` : `${p.count} × ${num(p.size)} ${unitText(row.unit)} ${p.label}`)).join(' + ');
}

/** The rows by who gets them, in buying order, empty groups left out. */
export function groups(rows) {
  return ['betrieb', 'offen', 'kunde']
    .map((supply) => ({ supply, rows: (rows || []).filter((r) => r.supply === supply) }))
    .filter((g) => g.rows.length);
}

/** For the merchant or a colleague: names and packs, never a price. */
export function listText(rows, num, title, heads) {
  return [title, ...groups(rows).flatMap((g) => [
    '', ...(heads[g.supply] ? [`${heads[g.supply]}:`] : []),
    ...g.rows.map((r) => `- ${packText(r, num)}: ${r.name}`),
  ])].join('\n').replace(/\n{3,}/g, '\n\n');
}

/** What to look for in the supplier's price list: the name without the pack
 *  size the transfer puts behind the last comma. */
export const searchWords = (name) => String(name || '').replace(/, [\d.,]+ \S+$/, '').slice(0, 80);

/** An article picked for a material already on the job's list. The name stays:
 *  it is how the list knows the line is there. */
export function articlePatch(body) {
  return { brand: body.name, supplier: body.supplier, barcode: body.barcode,
    qty: body.qty, unit: body.unit, planned_cost: body.planned_cost };
}
