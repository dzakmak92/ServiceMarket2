import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { toast } from 'sonner';
import { Copy, FileText, Image as Postcard, Mail, Phone, Plus, Trash2 } from 'lucide-react';
import api from '../../../api/client';
import { API, CHANNEL, errText, fmtDate, nf, pct, pl } from './lib';
import { CampNav, Empty, Field, Modal, Tag, VStrip } from './parts';

/**
 * Vorlagen (design screen 29): every text for letters, postcards, e-mails
 * and call guides, with what each achieved. A standard text cannot be
 * deleted, only copied; "Version B" makes a linked copy for an A/B test.
 */
const ICON = { letter: FileText, postcard: Postcard, email: Mail, call: Phone };
const GROUPS = [['letter', 'Briefe'], ['postcard', 'Postkarten'], ['email', 'E-Mails'], ['call', 'Anruf-Leitfäden']];
const rate = (a, b) => (b ? Math.round((1000 * a) / b) / 10 : null);

export default function VorlagenPage() {
  const [data, setData] = useState(null);
  const [blocked, setBlocked] = useState(null);
  const [sel, setSel] = useState(null);
  const [creating, setCreating] = useState(false);
  const load = useCallback(() => api.get(`${API}/templates`).then(({ data: d }) => {
    setData(d);
    setSel((s) => (s && d.templates.some((t) => t.id === s) ? s : d.templates[0]?.id || null));
  }).catch((e) => toast.error(errText(e))), []);
  useEffect(() => {
    load();
    api.get(API).then(({ data: d }) => setBlocked(d.suppressions)).catch(() => {});
  }, [load]);
  const ts = useMemo(() => data?.templates || [], [data]);
  const t = ts.find((x) => x.id === sel);
  const sum = (k) => ts.filter((x) => x.channel !== 'call').reduce((a, x) => a + (x.stats?.[k] || 0), 0);
  const best = useMemo(() => {
    const cand = ts.filter((x) => x.channel !== 'call' && (x.stats?.sent || 0) >= 20);
    return cand.sort((a, b) => rate(b.stats.answered, b.stats.sent) - rate(a.stats.answered, a.stats.sent))[0];
  }, [ts]);
  return (
    <div className="okamp" data-testid="vorlagen-page">
      <div className="page-h">
        <div><p className="meta">Texte für Brief, Postkarte, E-Mail und Anruf</p><h1>Vorlagen</h1></div>
        <div className="ph-actions">
          <CampNav on="vorlagen" blocked={blocked} />
          <button type="button" className="btn primary" onClick={() => setCreating(true)} data-testid="new-template"><Plus className="i" />Neue Vorlage</button>
        </div>
      </div>
      <VStrip cls="s5" cells={[
        { l: 'Vorlagen', v: nf(ts.length), n: `${ts.filter((x) => x.is_standard).length} Standard` },
        { l: 'Verschickt', v: nf(sum('sent')), n: 'Brief, Postkarte, E-Mail' },
        { l: 'Vorschau besucht', v: pct(rate(sum('visited'), sum('sent'))), n: `${pl(nf(sum('visited')), 'Betrieb', 'Betriebe')}` },
        { l: 'Antworten', v: pct(rate(sum('answered'), sum('sent'))), n: `${pl(nf(sum('answered')), 'Betrieb', 'Betriebe')}` },
        { l: 'Bester Text', v: best ? best.name : '–', n: best ? `${pct(rate(best.stats.answered, best.stats.sent))} Antworten` : 'ab 20 Versendungen', c: 'nx' },
      ]} />
      {data && !ts.length ? <div className="kcard"><Empty title="Keine Vorlagen" /></div> : (
        <div className="c26 c29">
          <div className="tbl-wrap">
            <table className="tbl ctbl">
              <colgroup><col /><col className="w-n" /><col className="w-n" /><col className="w-n" /><col className="w-dt" /></colgroup>
              <thead><tr><th>Vorlage</th><th className="r">Verschickt</th><th className="r">Besucht</th><th className="r">Antworten</th><th>Geändert</th></tr></thead>
              {GROUPS.map(([ch, label]) => {
                const rows = ts.filter((x) => x.channel === ch);
                if (!rows.length) return null;
                const I = ICON[ch];
                return (
                  <tbody key={ch}>
                    <tr className="grp"><td colSpan={5}><I className="i s16" /> {label} <span className="cnt">{rows.length}</span></td></tr>
                    {rows.map((x) => {
                      const s = x.stats || {};
                      const call = ch === 'call';
                      return (
                        <tr key={x.id} className={x.id === sel ? 'sel' : ''} tabIndex={0} onClick={() => setSel(x.id)}
                          onKeyDown={(e) => { if (e.key === 'Enter') setSel(x.id); }} data-testid={`tpl-${x.std_key || x.id}`}>
                          <td><b>{x.name}</b>{x.is_standard && <Tag l="Standard" c="t-neutral" />}{x.variant_of && <Tag l="Version B" c="t-info" />}
                            <span className="sub">{x.purpose || (x.used_in.length ? `in ${x.used_in.join(', ')}` : 'noch nicht verwendet')}</span></td>
                          <td className="r">{call ? `${nf(s.reached)} erreicht` : nf(s.sent)}</td>
                          <td className="r">{call ? <span className="mut">–</span> : s.sent ? pct(rate(s.visited, s.sent)) : <span className="mut">–</span>}</td>
                          <td className="r">{call ? <span className="mut">–</span> : s.sent ? pct(rate(s.answered, s.sent)) : <span className="mut">–</span>}</td>
                          <td>{fmtDate(x.updated_at)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                );
              })}
            </table>
            <p className="cap tnote">Je Betrieb einmal gezählt. Antworten = Rückruf über die Vorschau-Seite, Antwort per Post, Telefon oder E-Mail. Bei weniger als etwa 50 Versendungen je Text sind Unterschiede meist Zufall.</p>
          </div>
          <aside className="cpan">
            {t && <Detail key={t.id} t={t} all={ts} vars={data.variables} privacy={data.privacy_block} onChanged={load} onSelect={setSel} />}
          </aside>
        </div>
      )}
      {creating && <NewTemplate onClose={() => setCreating(false)} onCreated={(x) => { setCreating(false); load().then(() => setSel(x.id)); }} />}
    </div>
  );
}

function Detail({ t, all, vars, privacy, onChanged, onSelect }) {
  const [f, setF] = useState({ name: t.name, purpose: t.purpose || '', subject: t.subject || '', body: t.body });
  const box = useRef(null);
  const dirty = f.name !== t.name || f.purpose !== (t.purpose || '') || f.subject !== (t.subject || '') || f.body !== t.body;
  const base = t.variant_of ? all.find((x) => x.id === t.variant_of) : null;
  const twins = all.filter((x) => x.variant_of === t.id);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));
  const insert = (v) => {
    const el = box.current;
    const a = el?.selectionStart ?? f.body.length;
    const b = el?.selectionEnd ?? a;
    const tok = `{{${v}}}`;
    setF((x) => ({ ...x, body: x.body.slice(0, a) + tok + x.body.slice(b) }));
    requestAnimationFrame(() => { if (el) { el.focus(); el.selectionStart = el.selectionEnd = a + tok.length; } });
  };
  const save = async () => {
    try {
      await api.patch(`${API}/templates/${t.id}`, { name: f.name.trim(), purpose: f.purpose.trim() || null, subject: f.subject || null, body: f.body });
      toast.success('Vorlage gespeichert');
      onChanged();
    } catch (e) { toast.error(errText(e)); }
  };
  const copy = async () => {
    try { const { data } = await api.post(`${API}/templates/${t.id}/copy`); toast.success('Version B angelegt'); await onChanged(); onSelect(data.id); }
    catch (e) { toast.error(errText(e)); }
  };
  const del = async () => {
    if (!window.confirm(`„${t.name}“ löschen?`)) return;
    try { await api.delete(`${API}/templates/${t.id}`); toast.success('Gelöscht'); onChanged(); } catch (e) { toast.error(errText(e)); }
  };
  const used = new Set(t.variables);
  const unknown = (f.body.match(/\{\{\s*([a-z_]+)\s*\}\}/g) || []).map((x) => x.replace(/[{}\s]/g, '')).filter((x) => !vars.some((v) => v.name === x));
  const I = ICON[t.channel];
  return (
    <>
      <div className="cp-h">
        <div className="tg"><span className={`chp ${t.channel === 'call' ? 'call' : t.channel === 'email' ? 'mail' : 'brief'}`}><I className="i s16" />{CHANNEL[t.channel].l}</span>
          {t.is_standard && <Tag l="Standard" c="t-neutral" />}{t.variant_of && <Tag l="Version B" c="t-info" />}</div>
        <h3>{t.name}</h3>
        <p className="meta">{t.used_in.length ? `verwendet in ${t.used_in.join(', ')}` : 'in keiner Kampagne'}</p>
      </div>
      <div className="cp-b">
        <div className="okform">
          <Field label="Name" htmlFor="tp-n"><input id="tp-n" value={f.name} onChange={set('name')} maxLength={160} /></Field>
          <Field label="Wofür" htmlFor="tp-p"><input id="tp-p" value={f.purpose} onChange={set('purpose')} maxLength={400} placeholder="z. B. Erstkontakt mit Vorschau-Seite" /></Field>
          {t.channel !== 'call' && <Field label={t.channel === 'email' ? 'Betreff' : 'Betreffzeile'} htmlFor="tp-s"><input id="tp-s" value={f.subject} onChange={set('subject')} maxLength={300} /></Field>}
          <div className="ed">
            <div className="tb"><span className="cap">Einfügen:</span>
              {vars.map((v) => <code key={v.name} className={`var${used.has(v.name) ? ' on' : ''}`} role="button" tabIndex={0} title={v.help}
                onClick={() => insert(v.name)} onKeyDown={(e) => { if (e.key === 'Enter') insert(v.name); }}>{v.name}</code>)}</div>
            <textarea ref={box} className="tx okta" rows={16} value={f.body} onChange={set('body')} spellCheck={false} aria-label="Text" data-testid="tpl-text" />
            <div className="ft"><span>{t.channel === 'call' ? 'Leitfaden – wird nicht verschickt' : '+ Datenschutzhinweis und Widerspruchs-Link (fest)'}</span><span>{f.body.length} Zeichen</span></div>
          </div>
          {unknown.length > 0 && <div className="okbad"><span>Unbekannte Variablen: {unknown.join(', ')}</span></div>}
          {t.channel !== 'call' && privacy && (
            <details className="okdet"><summary>Datenschutzhinweis (steht unter jedem Brief und jeder E-Mail)</summary><div className="okfoot">{privacy}</div></details>
          )}
          {(base || twins.length > 0) && <ABCompare a={base || t} bs={base ? [t] : twins} />}
        </div>
      </div>
      <div className="cp-f okacts">
        <button type="button" className="btn primary" disabled={!dirty || !f.name.trim() || !f.body.trim()} onClick={save} data-testid="tpl-save">Speichern</button>
        {dirty && <button type="button" className="btn secondary" onClick={() => setF({ name: t.name, purpose: t.purpose || '', subject: t.subject || '', body: t.body })}>Verwerfen</button>}
        <button type="button" className="btn secondary" onClick={copy} data-testid="tpl-copy"><Copy className="i s16" />Version B anlegen</button>
        {!t.is_standard && <button type="button" className="btn quiet danger-q" onClick={del}><Trash2 className="i s16" />Löschen</button>}
      </div>
    </>
  );
}

function ABCompare({ a, bs }) {
  const row = (x, l) => {
    const s = x.stats || {};
    return (
      <tr key={x.id}><td><b>{l}</b><span className="sub">{x.name}</span></td><td className="r">{nf(s.sent)}</td>
        <td className="r">{s.sent ? pct(rate(s.visited, s.sent)) : '–'}</td><td className="r">{s.sent ? pct(rate(s.answered, s.sent)) : '–'}</td></tr>
    );
  };
  const small = [a, ...bs].some((x) => (x.stats?.sent || 0) < 50);
  return (
    <div>
      <div className="sl">Version A und B</div>
      <table className="tbl ctbl"><thead><tr><th>Text</th><th className="r">Verschickt</th><th className="r">Besucht</th><th className="r">Antworten</th></tr></thead>
        <tbody>{row(a, 'A')}{bs.map((b) => row(b, 'B'))}</tbody></table>
      {small && <p className="cap" style={{ marginTop: 4 }}>Kleine Zahlen: unter etwa 50 Versendungen je Version ist ein Unterschied meist Zufall.</p>}
    </div>
  );
}

function NewTemplate({ onClose, onCreated }) {
  const [f, setF] = useState({ channel: 'letter', name: '', subject: '', body: '{{anrede}},\n\n' });
  const go = async () => {
    try {
      const { data } = await api.post(`${API}/templates`, { channel: f.channel, name: f.name.trim(), subject: f.subject || null, body: f.body });
      toast.success('Vorlage angelegt');
      onCreated(data);
    } catch (e) { toast.error(errText(e)); }
  };
  return (
    <Modal title="Neue Vorlage" onClose={onClose}
      foot={<><button type="button" className="btn secondary" onClick={onClose}>Abbrechen</button>
        <button type="button" className="btn primary" disabled={!f.name.trim() || !f.body.trim()} onClick={go}>Anlegen</button></>}>
      <div className="okform">
        <Field label="Kanal" htmlFor="nt-c"><select id="nt-c" value={f.channel} onChange={(e) => setF({ ...f, channel: e.target.value })}>
          {Object.entries(CHANNEL).map(([k, v]) => <option key={k} value={k}>{v.l}</option>)}</select></Field>
        <Field label="Name" htmlFor="nt-n"><input id="nt-n" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} maxLength={160} /></Field>
        {f.channel !== 'call' && <Field label="Betreff" htmlFor="nt-s"><input id="nt-s" value={f.subject} onChange={(e) => setF({ ...f, subject: e.target.value })} maxLength={300} /></Field>}
        <Field label="Text" htmlFor="nt-b" hint="Variablen wie {{firma}} oder {{demo_url}} können Sie danach einfügen."><textarea id="nt-b" rows={6} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} /></Field>
      </div>
    </Modal>
  );
}
