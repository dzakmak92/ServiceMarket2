import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import api from '../../../api/client';
import { Field, Modal } from '../kampagnen/parts';
import { API, HOLDER, STATUS, STATUS_ORDER, errText } from './lib';

/* Create or edit a site: the business (account) and/or the Prospector
   business it was sold to, the demo it was built from, status, host,
   domain and who holds domain and DNS, version, dates, notes. The DNS
   snapshot is edited on its own (DnsDialog). */
const EMPTY = {
  pro_id: null, business_label: '', prospect_id: null, prospect_label: '', source_demo_id: null,
  status: 'geplant', host: '', domain: '', domain_owner: '', dns_owner: '', published_version: '',
  live_on: '', ended_on: '', notes: '',
};

function fromSite(s) {
  if (!s) return { ...EMPTY };
  return {
    pro_id: s.pro_id, business_label: s.business_name || s.business_email || '',
    prospect_id: s.prospect_id, prospect_label: s.prospect_name || '', source_demo_id: s.source_demo_id,
    status: s.status, host: s.host || '', domain: s.domain || '', domain_owner: s.domain_owner || '',
    dns_owner: s.dns_owner || '', published_version: s.published_version || '', live_on: s.live_on || '',
    ended_on: s.ended_on || '', notes: s.notes || '',
  };
}

export default function SiteDialog({ site, onClose, onSaved }) {
  const [f, setF] = useState(() => fromSite(site));
  const [q, setQ] = useState('');
  const [hits, setHits] = useState(null);
  const [demos, setDemos] = useState([]);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));

  useEffect(() => {
    const t = q.trim();
    if (t.length < 2) { setHits(null); return undefined; }
    const h = setTimeout(() => {
      api.get(`${API}/lookup`, { params: { q: t } }).then(({ data }) => setHits(data)).catch(() => setHits(null));
    }, 250);
    return () => clearTimeout(h);
  }, [q]);

  useEffect(() => {
    if (!f.prospect_id) { setDemos([]); return; }
    api.get(`${API}/prospect-demos/${f.prospect_id}`).then(({ data }) => setDemos(data.demos || [])).catch(() => setDemos([]));
  }, [f.prospect_id]);

  const pickBiz = (b) => { setF((x) => ({ ...x, pro_id: b.id, business_label: b.name || b.email })); setQ(''); };
  const pickPro = (p) => {
    setF((x) => ({ ...x, prospect_id: p.id, prospect_label: p.name, source_demo_id: null,
      ...(p.pro_id && !x.pro_id ? { pro_id: p.pro_id, business_label: `${p.name} (Konto)` } : {}) }));
    setQ('');
  };

  const save = async () => {
    setBusy(true);
    const body = {
      pro_id: f.pro_id || null, prospect_id: f.prospect_id || null, source_demo_id: f.source_demo_id || null,
      status: f.status, host: f.host, domain: f.domain, domain_owner: f.domain_owner || null,
      dns_owner: f.dns_owner || null, published_version: f.published_version, live_on: f.live_on || null,
      ended_on: f.ended_on || null, notes: f.notes,
    };
    try {
      const { data } = site ? await api.patch(`${API}/${site.id}`, body) : await api.post(API, body);
      toast.success(site ? 'Gespeichert' : 'Website angelegt');
      onSaved(data);
    } catch (e) { toast.error(errText(e)); setBusy(false); }
  };

  // A business or Prospector business is needed for a new site or a changed
  // link. A kept site whose business was erased has neither and stays
  // editable.
  const linksChanged = !site || (f.pro_id || null) !== (site.pro_id || null)
    || (f.prospect_id || null) !== (site.prospect_id || null);

  const holderSel = (k, id) => (
    <select id={id} value={f[k]} onChange={set(k)}>
      <option value="">unbekannt</option>
      {Object.entries(HOLDER).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  );

  return (
    <Modal title={site ? 'Website bearbeiten' : 'Neue Website'} wide onClose={onClose} testid="site-dialog"
      sub="Für welchen Betrieb, wo sie läuft und wem Domain und DNS gehören."
      foot={<><button type="button" className="btn secondary" onClick={onClose}>Abbrechen</button>
        <button type="button" className="btn primary" onClick={save} data-testid="site-save"
          disabled={busy || (!f.pro_id && !f.prospect_id && linksChanged)}>{site ? 'Speichern' : 'Anlegen'}</button></>}>
      <div className="okform">
        <Field label="Betrieb oder Prospector-Betrieb suchen" htmlFor="sd-q"
          hint="Ein Konto (Betrieb) und/oder der Betrieb aus dem Prospector, dem die Website verkauft wurde. Ein Prospector-Betrieb mit Konto bringt sein Konto mit.">
          <input id="sd-q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Name, E-Mail oder Domain" data-testid="site-lookup" />
        </Field>
        {hits && (
          <div className="owebs-hits">
            {hits.businesses.map((b) => (
              <button type="button" key={`b${b.id}`} className="owebs-hit" onClick={() => pickBiz(b)}>
                <b>{b.name || b.email}</b><span>Konto · {b.email}{b.city ? ` · ${b.city}` : ''}</span></button>
            ))}
            {hits.prospects.map((p) => (
              <button type="button" key={`p${p.id}`} className="owebs-hit" onClick={() => pickPro(p)}>
                <b>{p.name}</b><span>Prospector · {p.city || ''}{p.pro_id ? ' · mit Konto' : ''}</span></button>
            ))}
            {!hits.businesses.length && !hits.prospects.length && <p className="meta">Nichts gefunden.</p>}
          </div>
        )}
        <div className="row2">
          <Field label="Betrieb (Konto)">
            <div className="owebs-link">{f.business_label || <span className="meta">keiner</span>}
              {f.pro_id && <button type="button" className="btn quiet sm" onClick={() => setF((x) => ({ ...x, pro_id: null, business_label: '' }))}>entfernen</button>}</div>
          </Field>
          <Field label="Prospector-Betrieb">
            <div className="owebs-link">{f.prospect_label || <span className="meta">keiner</span>}
              {f.prospect_id && <button type="button" className="btn quiet sm" onClick={() => setF((x) => ({ ...x, prospect_id: null, prospect_label: '', source_demo_id: null }))}>entfernen</button>}</div>
          </Field>
        </div>
        {f.prospect_id && (
          <Field label="Aus Demo" htmlFor="sd-demo" hint="Solange die Website hier steht, wird keine Demo dieses Betriebs nach 60 Tagen gelöscht.">
            <select id="sd-demo" value={f.source_demo_id || ''} onChange={(e) => setF((x) => ({ ...x, source_demo_id: e.target.value || null }))}>
              <option value="">keine</option>
              {demos.map((d) => <option key={d.id} value={d.id}>{d.title || d.kind} · {new Date(d.created_at).toLocaleDateString('de-AT')}</option>)}
            </select>
          </Field>
        )}
        <div className="row2">
          <Field label="Status" htmlFor="sd-st">
            <select id="sd-st" value={f.status} onChange={set('status')} data-testid="site-status">
              {STATUS_ORDER.map((k) => <option key={k} value={k}>{STATUS[k][0]}</option>)}
            </select>
          </Field>
          <Field label="Hosting / Anbieter" htmlFor="sd-h"><input id="sd-h" value={f.host} maxLength={200} onChange={set('host')} /></Field>
        </div>
        <div className="row2">
          <Field label="Domain" htmlFor="sd-d"><input id="sd-d" value={f.domain} maxLength={253} onChange={set('domain')} placeholder="beispiel.at" data-testid="site-domain" /></Field>
          <Field label="Veröffentlichte Version" htmlFor="sd-v"><input id="sd-v" value={f.published_version} maxLength={500} onChange={set('published_version')} /></Field>
        </div>
        <div className="row2">
          <Field label="Domain gehört" htmlFor="sd-do">{holderSel('domain_owner', 'sd-do')}</Field>
          <Field label="DNS verwaltet" htmlFor="sd-dn">{holderSel('dns_owner', 'sd-dn')}</Field>
        </div>
        <div className="row2">
          <Field label="Livegang" htmlFor="sd-l"><input id="sd-l" type="date" value={f.live_on} onChange={set('live_on')} /></Field>
          <Field label="Ende" htmlFor="sd-e"><input id="sd-e" type="date" value={f.ended_on} onChange={set('ended_on')} /></Field>
        </div>
        <Field label="Notizen" htmlFor="sd-n"><textarea id="sd-n" rows={3} value={f.notes} maxLength={10000} onChange={set('notes')} /></Field>
      </div>
    </Modal>
  );
}

/* The DNS records as they were before any change (go-live runbook). Records
   already noted down are replaced only when that is ticked; the earlier text
   stays in the site's history with the time it was noted down. */
export function DnsDialog({ site, onClose, onSaved }) {
  const [v, setV] = useState(site.dns_snapshot || '');
  const [busy, setBusy] = useState(false);
  const had = !!site.dns_snapshot;
  const changed = (v.trim() ? v : null) !== (site.dns_snapshot || null);
  const [replace, setReplace] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      const { data } = await api.patch(`${API}/${site.id}`, { dns_snapshot: v.trim() ? v : null, replace_dns_snapshot: replace });
      toast.success('DNS-Stand gespeichert');
      onSaved(data);
    } catch (e) { toast.error(errText(e)); setBusy(false); }
  };
  return (
    <Modal title="DNS-Stand vor der Änderung" wide onClose={onClose} testid="dns-dialog"
      sub="Vor jeder DNS-Änderung festhalten: MX, SPF, DKIM, DMARC und was sonst eingetragen ist."
      foot={<><button type="button" className="btn secondary" onClick={onClose}>Abbrechen</button>
        <button type="button" className="btn primary" onClick={save} disabled={busy || !changed || (had && !replace)} data-testid="dns-save">Speichern</button></>}>
      <div className="okform">
        {had && (
          <label className="check" style={{ marginBottom: 8 }}><input type="checkbox" checked={replace} onChange={(e) => setReplace(e.target.checked)} data-testid="dns-replace" />
            <span>Den festgehaltenen Stand vom {new Date(site.dns_snapshot_at || Date.now()).toLocaleDateString('de-AT')} ersetzen. Er bleibt unter „Frühere Stände“ erhalten.</span></label>
        )}
        <Field label="Einträge" htmlFor="dns-t" hint="Gespeichert wird der Zeitpunkt, zu dem dieser Text festgehalten wird.">
          <textarea id="dns-t" className="mono" rows={12} value={v} maxLength={20000} onChange={(e) => setV(e.target.value)}
            placeholder={'MX 10 mail.beispiel.at\nTXT "v=spf1 …"\nselector._domainkey TXT "v=DKIM1; …"\n_dmarc TXT "v=DMARC1; …"'} />
        </Field>
      </div>
    </Modal>
  );
}
