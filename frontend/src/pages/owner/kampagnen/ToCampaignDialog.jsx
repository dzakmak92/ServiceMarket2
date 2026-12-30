import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import api from '../../../api/client';
import { API, STATUS, errText, pl } from './lib';
import { Field, Modal } from './parts';

/* Prospector › selection › "Zur Kampagne": add the picked businesses to an
   open campaign or start a new draft with them. Businesses that objected are
   never added (the server skips them and says how many). */
export default function ToCampaignDialog({ ids, onClose }) {
  const nav = useNavigate();
  const [camps, setCamps] = useState(null);
  const [pick, setPick] = useState('new');
  const [name, setName] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api.get(API).then(({ data }) => {
      const open = data.campaigns.filter((c) => c.status !== 'done');
      setCamps(open);
    }).catch((e) => { toast.error(errText(e)); setCamps([]); });
  }, []);
  const go = async () => {
    setBusy(true);
    try {
      const { data } = pick === 'new'
        ? await api.post(API, { name: name.trim(), prospect_ids: ids })
        : await api.post(`${API}/${pick}/recipients`, { prospect_ids: ids });
      const a = data.added || {};
      const extra = [a.blocked ? `${a.blocked} gesperrt` : '', a.already ? `${a.already} schon dabei` : ''].filter(Boolean).join(', ');
      toast.success(`${pl(a.added ?? 0, 'Betrieb', 'Betriebe')} hinzugefügt${extra ? ` (${extra})` : ''}`);
      onClose();
      nav(`/owner/kampagnen/${data.campaign.id}`);
    } catch (e) { toast.error(errText(e)); setBusy(false); }
  };
  const ok = pick !== 'new' || name.trim().length > 0;
  return (
    <Modal title="Zur Kampagne" sub={`${pl(ids.length, 'Betrieb', 'Betriebe')} ausgewählt. Gesperrte Betriebe werden nicht übernommen.`}
      onClose={onClose} testid="to-campaign"
      foot={<><button type="button" className="btn secondary" onClick={onClose}>Abbrechen</button>
        <button type="button" className="btn primary" onClick={go} disabled={busy || !ok} data-testid="to-campaign-go">Übernehmen</button></>}>
      <div className="okform">
        <label className="check okrad"><input type="radio" name="tc" checked={pick === 'new'} onChange={() => setPick('new')} />
          <span><b>Neue Kampagne</b><small>als Entwurf, mit Brief, Postkarte und Anruf als Ablauf</small></span></label>
        {pick === 'new' && (
          <Field label="Name" htmlFor="tc-name"><input id="tc-name" value={name} onChange={(e) => setName(e.target.value)}
            placeholder="z. B. Malerbetriebe Linz, Jänner" maxLength={160} /></Field>
        )}
        {camps === null && <p className="meta">Kampagnen werden geladen …</p>}
        {camps?.map((c) => (
          <label className="check okrad" key={c.id}>
            <input type="radio" name="tc" checked={pick === c.id} onChange={() => setPick(c.id)} />
            <span><b>{c.name}</b><small>{c.code} · {STATUS[c.display_status]?.[0] || c.status} · {c.n} Betriebe</small></span>
          </label>
        ))}
      </div>
    </Modal>
  );
}
