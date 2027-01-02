import React from 'react';
import { Plus, X, Ruler, SplitSquareHorizontal } from 'lucide-react';
import { aufmassTotals, AUFMASS_BASES, thresholdFor, deNum } from './estimateCardLogic';

/**
 * Aufmaß einer Position, Raum für Raum (Wave E P01, calc_tool-03).
 *
 * Eine Position hatte nur eine Menge, und die Leisten- und Fugenmeter rechnet
 * der Katalog daraus, als wäre alles ein einziger quadratischer Raum: 60 m²
 * Boden sind dann 31,0 lfm Sockelleiste, drei Zimmer zu je 20 m² aber
 * 53,7 lfm. Hier stehen die Räume mit Länge, Breite, Höhe und Öffnungen; die
 * Summe wird die Menge der Position, der Umfang setzt die Leisten- und
 * Fugenpositionen, und das Angebot bekommt ein Aufmaßblatt.
 *
 * Was es rechnet, steht in `aufmassTotals` (estimateCardLogic.js), dieselbe
 * Rechnung wie backend/services/aufmass.py für das Aufmaßblatt.
 */
const UNIT = { m2: 'm²', lfm: 'm' };
const fmt = (n, d = 2) => new Intl.NumberFormat('de-AT', {
  minimumFractionDigits: d, maximumFractionDigits: d }).format(Number(n) || 0);

function Field({ value, onChange, label, testid, wide = false, placeholder = '' }) {
  return (
    <label className={wide ? 'min-w-0 flex-1' : 'w-[54px] shrink-0'}>
      <span className="block text-[12px] lg:text-[8.5px] font-extrabold uppercase tracking-[.05em] text-ink-muted">
        {label}
      </span>
      <input type="text" inputMode={wide ? 'text' : 'decimal'} value={value ?? ''}
             placeholder={placeholder} maxLength={wide ? 60 : 8}
             onChange={(e) => onChange(e.target.value)} data-testid={testid}
             className={`w-full min-h-[44px] lg:min-h-0 rounded-[7px] border border-navy/25 bg-paper px-1.5 py-1
                         text-[12px] font-bold text-ink outline-none
                         ${wide ? 'text-left' : 'text-right'}`} />
    </label>
  );
}

export default function AufmassSheet({ value, trade, onChange, onSplit, t, tid }) {
  const a = value || { basis: 'boden', rows: [] };
  const res = aufmassTotals(a, trade);
  const set = (patch) => onChange({ ...a, ...patch });
  const setRow = (i, patch) => set({ rows: a.rows.map((r, j) => (j === i ? { ...r, ...patch } : r)) });
  const setOpening = (i, k, patch) => setRow(i, {
    openings: (a.rows[i].openings || []).map((o, j) => (j === k ? { ...o, ...patch } : o)) });
  const thrDefault = thresholdFor(trade);
  const rule = trade === 'maler' ? 'est_auf_rule_maler'
    : trade === 'fliesen' ? 'est_auf_rule_fliesen' : 'est_auf_rule_none';

  return (
    <div className="mt-3 rounded-[11px] border border-navy/20 bg-navy/[.03] px-2.5 py-2.5"
         data-testid={`estimate-aufmass-${tid}`}>
      <p className="flex items-center gap-1.5 text-[12px] lg:text-[9.5px] font-extrabold uppercase tracking-[.07em]
                    text-navy">
        <Ruler size={12} aria-hidden="true" /> {t('est_auf_title')}
      </p>

      <div role="radiogroup" aria-label={t('est_auf_basis')}
           className="mt-2 flex flex-wrap items-center gap-x-1.5 gap-y-3 lg:gap-y-1.5 text-[12px] lg:text-[11px]">
        <span className="font-bold text-ink-muted">{t('est_auf_basis')}</span>
        {AUFMASS_BASES.map((b) => (
          <button key={b} type="button" role="radio" aria-checked={a.basis === b}
                  onClick={() => set({ basis: b })} data-testid={`estimate-aufmass-basis-${tid}-${b}`}
                  className={`tap-44 min-h-[32px] lg:min-h-0 rounded-full border px-2.5 py-1 font-bold
                              ${a.basis === b ? 'border-navy bg-navy/[.08] text-ink'
                                              : 'border-sm-border bg-paper text-ink-muted'}`}>
            {t(`est_auf_${b}`)}
          </button>
        ))}
      </div>

      <div className="mt-2 space-y-2">
        {(a.rows || []).map((r, i) => {
          const rr = res.rows[i];
          return (
            <div key={r.id || i} className="rounded-[9px] border border-rule bg-paper px-2 py-2"
                 data-testid={`estimate-aufmass-row-${tid}-${i}`}>
              <div className="flex flex-wrap lg:flex-nowrap items-end gap-1.5">
                <Field wide value={r.name} label={t('est_auf_room')}
                       placeholder={t('est_auf_room_ph', { n: i + 1 })}
                       onChange={(v) => setRow(i, { name: v })} testid={`estimate-aufmass-name-${tid}-${i}`} />
                <Field value={r.l} label={t('est_auf_l')} onChange={(v) => setRow(i, { l: v })}
                       testid={`estimate-aufmass-l-${tid}-${i}`} />
                <Field value={r.b} label={t('est_auf_b')} onChange={(v) => setRow(i, { b: v })}
                       testid={`estimate-aufmass-b-${tid}-${i}`} />
                <Field value={r.h} label={t('est_auf_h')} onChange={(v) => setRow(i, { h: v })}
                       testid={`estimate-aufmass-h-${tid}-${i}`} />
                <button type="button" onClick={() => set({ rows: a.rows.filter((_, j) => j !== i) })}
                        aria-label={t('est_auf_remove_room')} title={t('est_auf_remove_room')}
                        className="h-11 w-11 -mr-1.5 lg:mr-0 lg:mb-0.5 lg:h-7 lg:w-7 shrink-0 rounded text-ink-muted hover:text-red-warn">
                  <X size={14} className="mx-auto" aria-hidden="true" />
                </button>
              </div>
              {!(Number(String(r.l).replace(',', '.')) > 0 && Number(String(r.b).replace(',', '.')) > 0) && (
                <div className="mt-1.5 flex items-end gap-1.5">
                  <Field value={r.area} label={t('est_auf_area')} onChange={(v) => setRow(i, { area: v })}
                         testid={`estimate-aufmass-area-${tid}-${i}`} />
                  {rr.square && (
                    <span className="pb-1 text-[12px] lg:text-[10px] text-ink-muted">{t('est_auf_square')}</span>
                  )}
                </div>
              )}
              {(r.openings || []).map((o, k) => (
                <div key={k} className="mt-1.5 flex flex-wrap lg:flex-nowrap items-end gap-1.5">
                  <label className="min-w-0 flex-1">
                    <span className="block text-[12px] lg:text-[8.5px] font-extrabold uppercase tracking-[.05em] text-ink-muted">
                      {t('est_auf_opening')}
                    </span>
                    <select value={o.kind || 'fenster'} onChange={(e) => setOpening(i, k, { kind: e.target.value })}
                            className="w-full min-h-[44px] lg:min-h-0 rounded-[7px] border border-navy/25 bg-paper px-1 py-1 text-[12px]">
                      {['tuer', 'fenster', 'sonstige'].map((kd) => (
                        <option key={kd} value={kd}>{t(`est_auf_${kd}`)}</option>
                      ))}
                    </select>
                  </label>
                  <Field value={o.b} label={t('est_auf_b')} onChange={(v) => setOpening(i, k, { b: v })}
                         testid={`estimate-aufmass-ob-${tid}-${i}-${k}`} />
                  <Field value={o.h} label={t('est_auf_h')} onChange={(v) => setOpening(i, k, { h: v })}
                         testid={`estimate-aufmass-oh-${tid}-${i}-${k}`} />
                  <Field value={o.n} label={t('est_auf_count')} onChange={(v) => setOpening(i, k, { n: v })}
                         placeholder="1" testid={`estimate-aufmass-on-${tid}-${i}-${k}`} />
                  <button type="button" aria-label={t('est_auf_remove_room')}
                          onClick={() => setRow(i, { openings: r.openings.filter((_, j) => j !== k) })}
                          className="h-11 w-11 -mr-1.5 lg:mr-0 lg:mb-0.5 lg:h-7 lg:w-7 shrink-0 rounded text-ink-muted hover:text-red-warn">
                    <X size={12} className="mx-auto" aria-hidden="true" />
                  </button>
                </div>
              ))}
              <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[12px] lg:text-[10.5px]">
                {(r.openings || []).length < 30 && (
                  <button type="button" data-testid={`estimate-aufmass-add-opening-${tid}-${i}`}
                          onClick={() => setRow(i, { openings: [...(r.openings || []),
                            { kind: 'fenster', b: '', h: '', n: '' }] })}
                          className="flex items-center gap-1 min-h-[44px] lg:min-h-0 font-bold text-teal">
                    <Plus size={11} aria-hidden="true" /> {t('est_auf_opening')}
                  </button>
                )}
                <span className="ml-auto tabular-nums text-ink-muted">
                  {fmt(rr.floor)} m² · {fmt(rr.perimeter, 1)} m
                  {rr.wall_gross > 0 && ` · ${t('est_auf_wand')} ${fmt(rr.wall_net)} m²`}
                </span>
                {onSplit && a.rows.length > 1 && (
                  <button type="button" onClick={() => onSplit(i)}
                          data-testid={`estimate-aufmass-split-${tid}-${i}`}
                          className="flex items-center gap-1 min-h-[44px] lg:min-h-0 font-bold text-navy">
                    <SplitSquareHorizontal size={11} aria-hidden="true" /> {t('est_auf_split')}
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {(a.rows || []).length < 60 && (
        <button type="button" data-testid={`estimate-aufmass-add-${tid}`}
                onClick={() => set({ rows: [...(a.rows || []),
                  { id: `r${Date.now().toString(36)}`, name: '', l: '', b: '', h: '', openings: [] }] })}
                className="mt-1 lg:mt-2 flex items-center gap-1 min-h-[44px] lg:min-h-0 text-[12px] lg:text-[11px] font-bold text-teal">
          <Plus size={12} aria-hidden="true" /> {t('est_auf_add_room')}
        </button>
      )}

      {a.basis === 'wand' && (
        <div className="mt-2 flex items-center gap-1.5 text-[12px] lg:text-[10.5px]">
          <span className="font-bold text-ink-muted">{t('est_auf_threshold')}</span>
          <input type="text" inputMode="decimal" value={a.threshold ?? ''} placeholder={deNum(thrDefault)}
                 onChange={(e) => set({ threshold: e.target.value })} maxLength={6}
                 data-testid={`estimate-aufmass-threshold-${tid}`}
                 className="w-[64px] min-h-[44px] lg:w-[52px] lg:min-h-0 rounded-[7px] border border-navy/25 bg-paper px-1.5 py-0.5
                            text-right text-[12px] lg:text-[11.5px] font-bold" />
          <span className="text-ink-muted">m²</span>
          <span className="min-w-0 text-[12px] lg:text-[9.5px] text-ink-muted">· {t(rule)}</span>
        </div>
      )}

      {res.rows.length > 0 && (
        <p className="mt-2 text-[12px] lg:text-[11px] font-extrabold text-ink tabular-nums"
           data-testid={`estimate-aufmass-sum-${tid}`}>
          {t('est_auf_sum', { v: fmt(res.qty, res.unit === 'lfm' ? 1 : 2), u: UNIT[res.unit] })}
          <span className="block text-[12px] lg:text-[10px] font-bold text-ink-muted">
            {t('est_auf_edge', { v: fmt(res.edge, 1) })}
          </span>
        </p>
      )}
    </div>
  );
}
