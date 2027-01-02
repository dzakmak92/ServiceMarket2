import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, Check, Copy, Loader2, Pencil, UserPlus } from 'lucide-react';
import { toast } from 'sonner';
import api from '../../../api/client';
import { fmtDate } from '../../../utils/money';
import Person from '../../../components/staff/Person';
import { Tag } from '../arbeit/ui';
import StaffHours from './StaffHours';
import useUnsavedGuard from '../../../hooks/useUnsavedGuard';
import LoadError from '../../../components/LoadError';
import { showError } from '../../../utils/showError';
import { Field, FormGrid, LINE, SetBox } from './ui';

const ROLES = ['worker', 'office'];
const STATUS_TONE = { active: 'ok', invited: 'info', expired: 'warn', deactivated: 'muted' };
/* What became of the invitation mail → its sentence. */
const MAIL_TEXT = {
  sent: 'b5st_mail_sent', failed: 'b5st_mail_failed', not_configured: 'b5st_mail_not_configured', no_address: 'b5st_mail_no_address',
  not_confirmed: 'b5wo_mail_not_confirmed', limited: 'b5wo_mail_limited',
};
const EMPTY = { name: '', role: 'worker', email: '', phone: '' };

/* Mitarbeiter (migration 113): who has an own login, as what, and their
   hours. Every change is saved on its own; the page's Save is not involved.
   The server decides what each role reaches (services/staff_access.py). */
export default function StaffSection({ t }) {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(null);
  const [inviting, setInviting] = useState(false);
  const [handed, setHanded] = useState(null);      // { name, link, mail }

  const load = useCallback(async () => {
    setFailed(null);
    try {
      const { data: d } = await api.get('/api/staff');
      setData(d);
    } catch (e) { setFailed(e); }
  }, []);
  useEffect(() => { load(); }, [load]);

  if (!data) {
    return (
      <SetBox title={t('b5st_staff')} testid="staff-section">
        {failed ? (
          <div data-testid="staff-load-error"><LoadError compact error={failed} onRetry={load} /></div>
        ) : (
          <p className="flex items-center gap-2 text-sm text-ink-muted" data-testid="staff-loading">
            <Loader2 size={14} className="animate-spin" aria-hidden="true" /> {t('loading')}
          </p>
        )}
      </SetBox>
    );
  }

  const used = data.staff.filter((s) => s.active).length;
  const full = used >= data.max;
  const got = (d) => { setHanded({ name: d.member?.name, link: d.link, mail: d.mail }); setInviting(false); load(); };

  return (
    <div className="space-y-4" data-testid="staff-section">
      {!data.available && (
        <div className="rounded-xl p-3 text-sm text-amber-text flex items-start gap-2 bg-[#fbebcb]"
             style={{ border: '1px solid #f0d9a8' }} data-testid="staff-no-plan">
          <AlertCircle size={16} className="shrink-0 mt-0.5" aria-hidden="true" />
          <span>{t('b5st_no_plan')} <Link to="/billing" className="underline font-semibold">{t('w1t_choose_plan')}</Link></span>
        </div>
      )}

      <SetBox title={t('b5st_staff')} right={data.staff.length ? t('b5st_count', { n: used, max: data.max }) : null}>
        <p className="text-[13px] leading-[18px] text-ink-muted -mt-1 mb-3">{t('b5st_intro')}</p>

        {handed && <Handed t={t} handed={handed} days={data.invite_days} onClose={() => setHanded(null)} />}

        {data.staff.length === 0 && !inviting && (
          <p className="text-[13.5px] text-ink-muted py-2" data-testid="staff-empty">{t('b5st_empty')}</p>
        )}
        <ul className="m-0 p-0 list-none">
          {data.staff.map((s) => (
            <Member key={s.id} s={s} t={t} colors={data.colors} available={data.available} onChanged={load} onLink={got} />
          ))}
        </ul>

        {inviting ? (
          <InviteForm t={t} mail={data.mail_configured} days={data.invite_days} onDone={got} onClose={() => setInviting(false)} />
        ) : (
          <div className="mt-3">
            <button type="button" className="btn-primary" disabled={!data.available || full}
                    onClick={() => { setInviting(true); setHanded(null); }} data-testid="staff-invite-open">
              <UserPlus size={16} aria-hidden="true" />{t('b5st_invite')}
            </button>
            {full && <p className="text-[12.5px] text-ink-muted mt-2">{t('b5st_full', { max: data.max })}</p>}
          </div>
        )}
      </SetBox>

      <SetBox title={t('b5st_roles')}>
        <dl className="m-0 grid gap-2 text-[13px] leading-[18px]">
          {ROLES.map((r) => (
            <div key={r}>
              <dt className="font-semibold text-ink">{t(`b5st_role_${r}`)}</dt>
              <dd className="m-0 text-ink-muted">{t(`b5st_role_${r}_help`)}</dd>
            </div>
          ))}
        </dl>
      </SetBox>

      <StaffHours t={t} />
    </div>
  );
}

function RoleSelect({ id, value, onChange, t }) {
  return (
    <select id={id} value={value} onChange={(e) => onChange(e.target.value)} className="sm-select" data-testid={id}>
      {ROLES.map((r) => <option key={r} value={r}>{t(`b5st_role_${r}`)}</option>)}
    </select>
  );
}

function InviteForm({ t, mail, days, onDone, onClose }) {
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [sent, setSent] = useState(false);
  useUnsavedGuard(!sent && !!(form.name || form.email || form.phone));
  const first = useRef(null);
  useEffect(() => { first.current?.focus(); }, []);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const ready = form.name.trim() && (form.email.trim() || form.phone.trim());

  const submit = async (e) => {
    e.preventDefault();
    if (!ready || busy) return;
    setBusy(true); setErr('');
    try {
      const { data } = await api.post('/api/staff', {
        name: form.name.trim(), role: form.role,
        ...(form.email.trim() ? { email: form.email.trim() } : {}),
        ...(form.phone.trim() ? { phone: form.phone.trim() } : {}),
      });
      setSent(true);
      onDone(data);
    } catch (x) { setErr(showError(x)); setBusy(false); }
  };

  return (
    <form onSubmit={submit} className="mt-3 rounded-xl p-3 bg-[#fdf8ef]" style={{ border: `1px solid ${LINE}` }}
          data-testid="staff-invite-form">
      <FormGrid cols={2}>
        <Field label={t('name')} htmlFor="staff-name">
          <input id="staff-name" ref={first} value={form.name} onChange={set('name')} maxLength={80} required
                 autoComplete="off" className="sm-input" data-testid="staff-name" />
        </Field>
        <Field label={t('b5st_role')} htmlFor="staff-role">
          <RoleSelect id="staff-role" value={form.role} onChange={(role) => setForm((f) => ({ ...f, role }))} t={t} />
        </Field>
        <Field label={t('email')} htmlFor="staff-email">
          <input id="staff-email" type="email" value={form.email} onChange={set('email')} autoComplete="off"
                 className="sm-input" data-testid="staff-email" />
        </Field>
        <Field label={t('phone')} htmlFor="staff-phone">
          <input id="staff-phone" type="tel" value={form.phone} onChange={set('phone')} autoComplete="off" maxLength={40}
                 className="sm-input" data-testid="staff-phone" />
        </Field>
      </FormGrid>
      <p className="text-[12.5px] leading-[17px] text-ink-muted mt-2">
        {t(mail ? 'b5st_invite_help_mail' : 'b5st_invite_help', { n: days })}
      </p>
      {err && <p className="text-[13px] text-red-warn mt-2" role="alert" data-testid="staff-invite-error">{err}</p>}
      <div className="flex flex-wrap gap-2 mt-3">
        <button type="submit" className="btn-primary" disabled={!ready || busy} data-testid="staff-invite-submit">
          {busy ? <Loader2 size={15} className="animate-spin" aria-hidden="true" /> : <UserPlus size={15} aria-hidden="true" />}
          {t('b5st_invite_create')}
        </button>
        <button type="button" className="btn-ghost" onClick={onClose}>{t('cancel')}</button>
      </div>
    </form>
  );
}

/* The link is shown once: the server keeps only its hash. */
function Handed({ t, handed, days, onClose }) {
  const [copied, setCopied] = useState(false);
  const field = useRef(null);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(handed.link);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch { field.current?.select(); }     // a browser that refuses the clipboard: mark it
  };
  return (
    <div className="mb-3 rounded-xl p-3 bg-[#eef5f7]" style={{ border: '1px solid #9fc0cb' }} role="status" data-testid="staff-link">
      <p className="text-[14px] font-semibold text-ink">{t('b5st_link_title', { name: handed.name || '' })}</p>
      <p className="text-[12.5px] leading-[17px] text-ink-soft mt-0.5" data-testid={`staff-link-mail-${handed.mail}`}>
        {t(MAIL_TEXT[handed.mail] || 'b5st_mail_failed')} {t('b5st_link_once', { n: days })}
      </p>
      <div className="flex flex-col sm:flex-row gap-2 mt-2">
        <input ref={field} readOnly value={handed.link} onFocus={(e) => e.target.select()} aria-label={t('b5st_link')}
               className="sm-input font-mono !text-[12.5px] flex-1 min-w-0" data-testid="staff-link-url" />
        <button type="button" className="btn-primary" onClick={copy} data-testid="staff-link-copy">
          {copied ? <Check size={15} aria-hidden="true" /> : <Copy size={15} aria-hidden="true" />}
          {t(copied ? 'b5st_copied' : 'b5st_copy')}
        </button>
        <button type="button" className="btn-ghost" onClick={onClose}>{t('btn_close')}</button>
      </div>
    </div>
  );
}

function Member({ s, t, colors, available, onChanged, onLink }) {
  const [editing, setEditing] = useState(false);
  const [asking, setAsking] = useState(null);       // 'deactivate' | 'withdraw' | 'remove'
  const [keepName, setKeepName] = useState(true);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  const run = async (fn, done) => {
    setBusy(true); setErr('');
    try {
      const { data } = await fn();
      setAsking(null); setEditing(false);
      if (done) done(data); else onChanged();
    } catch (e) { setErr(showError(e)); } finally { setBusy(false); }
  };
  const open = !s.accepted_at && s.status !== 'deactivated';
  const since = s.status === 'active' ? (s.last_login_at ? t('b5st_last_login', { d: fmtDate(s.last_login_at) }) : null)
    : s.status === 'invited' ? t('b5st_link_until', { d: fmtDate(s.link_expires_at) })
      : s.status === 'deactivated' && s.deactivated_at ? t('b5st_ended_at', { d: fmtDate(s.deactivated_at) }) : null;
  const askText = { deactivate: 'b5st_ask_deactivate', withdraw: 'b5st_ask_withdraw', remove: 'b5wo_ask_remove' };
  const doText = { deactivate: 'b5st_deactivate', withdraw: 'b5st_withdraw', remove: 'b5wo_remove_person' };
  const act = () => (asking === 'withdraw' ? api.delete(`/api/staff/${s.id}`)
    : asking === 'remove' ? api.post(`/api/staff/${s.id}/remove`, { keep_name: keepName })
      : api.post(`/api/staff/${s.id}/deactivate`));
  const small = 'btn-ghost !min-h-[40px] text-[13px]';

  return (
    <li className="py-3 border-b last:border-b-0" style={{ borderColor: LINE }} data-testid={`staff-row-${s.id}`} data-status={s.status}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="flex items-center gap-2 flex-wrap text-[14.5px] font-semibold">
            <Person name={s.name} color={s.color} muted={!s.active} />
            <Tag tone="muted">{t(`b5st_role_${s.role}`)}</Tag>
            <Tag tone={STATUS_TONE[s.status]} testid={`staff-status-${s.id}`}>{t(`b5st_st_${s.status}`)}</Tag>
          </p>
          <p className="text-[12.5px] leading-[18px] text-ink-muted mt-0.5 break-words">
            {[s.email, s.phone, since].filter(Boolean).join(' · ')}
          </p>
        </div>
        {s.active && !editing && (
          <button type="button" className={`${small} flex-none`} onClick={() => setEditing(true)} aria-label={`${t('b5st_edit')}: ${s.name}`}
                  data-testid={`staff-edit-${s.id}`}>
            <Pencil size={14} aria-hidden="true" /><span className="hidden sm:inline">{t('b5st_edit')}</span>
          </button>
        )}
      </div>

      {editing && (
        <EditForm s={s} t={t} colors={colors} busy={busy} onClose={() => setEditing(false)}
                  onSave={(body) => run(() => api.patch(`/api/staff/${s.id}`, body), () => { toast.success(t('b5st_saved')); onChanged(); })} />
      )}

      {asking ? (
        <div className="mt-2 rounded-xl p-3 bg-[#fbf0ee]" style={{ border: '1px solid #e8b9bf' }} data-testid={`staff-ask-${s.id}`}>
          <p className="text-[13px] leading-[18px] text-ink">{t(askText[asking], { name: s.name })}</p>
          {asking !== 'withdraw' && s.clock_since && (
            <p className="text-[13px] leading-[18px] text-ink mt-1" data-testid={`staff-ask-clock-${s.id}`}>{t('b5wo_clock_ends')}</p>
          )}
          {asking === 'remove' && s.accepted_at && (
            <label className="flex items-start gap-2 mt-2 text-[13px] leading-[18px] text-ink min-h-[32px]">
              <input type="checkbox" className="mt-0.5 w-4 h-4 flex-none" checked={keepName} onChange={(e) => setKeepName(e.target.checked)} data-testid={`staff-keep-name-${s.id}`} />
              {t('b5wo_keep_name')}
            </label>
          )}
          <div className="flex flex-wrap gap-2 mt-2">
            <button type="button" className="btn-primary !bg-red-warn" disabled={busy} data-testid={`staff-confirm-${s.id}`}
                    onClick={() => run(act)}>
              {busy && <Loader2 size={14} className="animate-spin" aria-hidden="true" />}{t(doText[asking])}
            </button>
            <button type="button" className="btn-ghost" disabled={busy} onClick={() => setAsking(null)}>{t('cancel')}</button>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2 mt-2">
          {open && (
            <>
              <button type="button" className={small} disabled={busy || !available} data-testid={`staff-resend-${s.id}`}
                      onClick={() => run(() => api.post(`/api/staff/${s.id}/link`), onLink)}>{t('b5st_new_link')}</button>
              <button type="button" className={`${small} !text-red-warn`} disabled={busy} data-testid={`staff-withdraw-${s.id}`}
                      onClick={() => setAsking('withdraw')}>{t('b5st_withdraw')}</button>
            </>
          )}
          {s.status === 'active' && (
            <button type="button" className={`${small} !text-red-warn`} disabled={busy} data-testid={`staff-deactivate-${s.id}`}
                    onClick={() => setAsking('deactivate')}>{t('b5st_deactivate')}</button>
          )}
          {s.status === 'deactivated' && (
            <button type="button" className={small} disabled={busy || !available} data-testid={`staff-reactivate-${s.id}`}
                    onClick={() => run(() => api.post(`/api/staff/${s.id}/reactivate`))}>{t('b5st_reactivate')}</button>
          )}
          {!open && (
            <button type="button" className={`${small} !text-red-warn`} disabled={busy} data-testid={`staff-remove-${s.id}`}
                    onClick={() => setAsking('remove')}>{t('b5wo_remove_person')}</button>
          )}
        </div>
      )}
      {err && <p className="text-[13px] text-red-warn mt-2" role="alert">{err}</p>}
    </li>
  );
}

function EditForm({ s, t, colors, busy, onSave, onClose }) {
  const [f, setF] = useState({ name: s.name, role: s.role, phone: s.phone || '', color: s.color });
  useUnsavedGuard(f.name !== s.name || f.role !== s.role || f.phone !== (s.phone || '') || f.color !== s.color);
  const submit = (e) => {
    e.preventDefault();
    if (f.name.trim()) onSave({ name: f.name.trim(), role: f.role, phone: f.phone.trim(), color: f.color });
  };
  return (
    <form onSubmit={submit} className="mt-2 rounded-xl p-3 bg-[#fdf8ef]" style={{ border: `1px solid ${LINE}` }} data-testid={`staff-form-${s.id}`}>
      <FormGrid>
        <Field label={t('name')} htmlFor={`staff-n-${s.id}`}>
          <input id={`staff-n-${s.id}`} value={f.name} maxLength={80} required className="sm-input"
                 onChange={(e) => setF({ ...f, name: e.target.value })} />
        </Field>
        <Field label={t('b5st_role')} htmlFor={`staff-r-${s.id}`}>
          <RoleSelect id={`staff-r-${s.id}`} value={f.role} onChange={(role) => setF({ ...f, role })} t={t} />
        </Field>
        <Field label={t('phone')} htmlFor={`staff-p-${s.id}`}>
          <input id={`staff-p-${s.id}`} type="tel" value={f.phone} maxLength={40} className="sm-input"
                 onChange={(e) => setF({ ...f, phone: e.target.value })} />
        </Field>
      </FormGrid>
      <div className="flex flex-wrap gap-2 mt-3" role="radiogroup" aria-label={t('b5st_color')}>
        {colors.map((c, i) => (
          <button key={c} type="button" role="radio" aria-checked={f.color === c} aria-label={`${t('b5st_color')} ${i + 1}`}
                  onClick={() => setF({ ...f, color: c })} className="tap-44 w-9 h-9 rounded-full grid place-items-center"
                  style={{ background: c, boxShadow: f.color === c ? `0 0 0 2px #fff, 0 0 0 4px ${c}` : undefined }}>
            {f.color === c && <Check size={15} color="#fff" aria-hidden="true" />}
          </button>
        ))}
      </div>
      <div className="flex flex-wrap gap-2 mt-3">
        <button type="submit" className="btn-primary" disabled={busy || !f.name.trim()}>
          {busy && <Loader2 size={14} className="animate-spin" aria-hidden="true" />}{t('btn_save')}
        </button>
        <button type="button" className="btn-ghost" onClick={onClose}>{t('cancel')}</button>
      </div>
    </form>
  );
}
