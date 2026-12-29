import React from 'react';
import { pinGroup } from './prospectorLogic';

/* Small pieces of the Prospector's desk design (prospector.css). */

const STAGE_TONE = { new: 'new', kon: 'kon', demo: 'demo', kunde: 'kunde', off: 'off', dnc: 'dnc' };

/** The stage as a tag, in the pin's colour family. */
export function StageTag({ status, dnc, t, testid }) {
  const tone = STAGE_TONE[pinGroup(status, dnc)];
  return (
    <span className={`rsp-tag ${tone}`} data-testid={testid}>
      {dnc ? t('rsp_st_do_not_contact') : t(`rsp_st_${status || 'new'}`)}
    </span>
  );
}

/** The website rating as the design's "Note" chip: the word, and the score
 *  where the check produced one. */
export function WebChip({ label, score, t, title, compact }) {
  const k = label || 'pending';
  const scored = score != null && ['bad', 'lacking', 'good'].includes(k);
  // compact (table): a rated site shows just its 0–100 score; the word is in the tooltip.
  if (compact && scored) {
    return <span className={`rsp-web ${k} tabular-nums`} title={`${t(`rsp_web_${k}`)} · ${score} – ${title || t(`rsp_web_hint_${k}`)}`}>{score}</span>;
  }
  return (
    <span className={`rsp-web ${k}`} title={title || t(`rsp_web_hint_${k}`)}>
      {t(`rsp_web_${k}`)}{scored ? <span className="tabular-nums font-medium opacity-80">· {score}</span> : null}
    </span>
  );
}

/** A letter number (ref_code), as on the letters themselves. */
export function Ref({ code }) {
  if (!code) return null;
  return <span className="rsp-ref" data-testid="ref-code">{code}</span>;
}

/** Up/down mark on sortable column headers. */
export function SortMark() {
  return (
    <svg width="7" height="10" viewBox="0 0 8 12" aria-hidden="true" fill="currentColor">
      <path d="M4 1.5 7 5H1z" /><path d="M4 10.5 1 7h6z" />
    </svg>
  );
}

/** One section of the business panel: a title line, then the content. */
export function Sec({ title, right, children, testid }) {
  return (
    <section className="rsp-ds" data-testid={testid}>
      {(title || right) && <div className="sl"><span>{title}</span>{right}</div>}
      {children}
    </section>
  );
}
