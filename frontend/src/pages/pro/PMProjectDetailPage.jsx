import React, { useEffect, useRef, useState, useMemo } from 'react';
import NumberField from '../../components/NumberField';
import { parseDecimal } from '../../utils/number';
import { Link, useLocation, useParams, useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import api, { apiBase, formatError } from '../../api/client';
import StoredImage from '../../components/StoredImage';
import { signedUrl } from '../../api/files';
import { sendOrQueue, newId } from '../../offline/queue';
import { useLang } from '../../contexts/LangContext';
import useEscapeKey from '../../hooks/useEscapeKey';
import useBusy from '../../hooks/useBusy';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import LoadError from '../../components/LoadError';
import { showError } from '../../utils/showError';
import {
  ArrowLeft, Loader2, Plus, Trash2, KanbanSquare, Boxes, BookOpen, Share2,
  Copy, RefreshCw, ExternalLink, Save, LayoutDashboard, CalendarDays, UserPlus, X, Eye, Receipt,
  Calculator, ScanBarcode, Camera, Image as ImageIcon, FileDown,
} from 'lucide-react';
import { statusLabel } from '../../utils/jobStatus';
import ErrorBoundary from '../../components/ErrorBoundary';
import JobChain from './JobChain';
import JobPhotos from '../../components/photos/JobPhotos';
import ReviewRequestCard from '../../components/pro/ReviewRequestCard';
import JobTimer from '../../components/pro/JobTimer';
import { DiaryVisibilityToggle, DiaryVisibilityCheckbox } from '../../components/pro/DiaryVisibility';
import KanbanTab from './pm/KanbanTab';
import GanttTab from './pm/GanttTab';
import ArticlePicker from './kataloge/ArticlePicker';
import MaterialListSheet from './material/MaterialListSheet';
import BillingTab from './pm/BillingTab';
import BarcodeScannerModal from '../../components/BarcodeScannerModal';
import ExportJobFileModal from '../../components/ExportJobFileModal';
import ScrollSnapTabStrip, { SwipeableTabPanel } from '../../components/ScrollSnapTabStrip';
import { fmtDate, fmtEur, fmtQty } from '../../utils/money';
import { uploadFile, uploadErrorMessage } from '../../utils/upload';

const BACKEND = apiBase || '';

const TABS = [
  { key: 'overview', icon: LayoutDashboard, labelKey: 'pm_tab_overview' },
  { key: 'kanban', icon: KanbanSquare, labelKey: 'pm_tab_kanban' },
  { key: 'gantt', icon: CalendarDays, labelKey: 'pm_tab_gantt' },
  { key: 'materials', icon: Boxes, labelKey: 'pm_tab_materials' },
  { key: 'diary', icon: BookOpen, labelKey: 'pm_tab_diary' },
  { key: 'photos', icon: Camera, labelKey: 'b5jo_photos' },
  { key: 'billing', icon: Receipt, labelKey: 'pm_tab_billing' },
  { key: 'share', icon: Share2, labelKey: 'pm_tab_share' },
];

export default function PMProjectDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { t } = useLang();
  const [project, setProject] = useState(null);
  /* `?tab=billing` opens a tab directly (the priced Nachtrag, Wave E P02,
     comes back here). */
  const { search } = useLocation();
  const want = new URLSearchParams(search).get('tab');
  const tab = TABS.some((x) => x.key === want) ? want : 'overview';
  const setTab = (k) => navigate({ search: k === 'overview' ? '' : `?tab=${k}` }, { replace: true });
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(null);
  const [exportOpen, setExportOpen] = useState(false);
  /* Only for a `simple` job: the project tools are hidden until asked for,
     and stay open for the rest of the visit once they are. */
  const [tools, setTools] = useState(!['overview', 'photos'].includes(tab));

  const shown = useRef(null);
  const load = async () => {
    /* Only another job blanks the page. After a change on this one the open
       step and what is typed stay where they are. */
    if (shown.current !== id) { setProject(null); setLoading(true); }
    try {
      const { data } = await api.get(`/api/jobs/${id}`);
      setProject(data);
      setFailed(null);
      shown.current = id;
    } catch (e) {
      if (e?.response?.status === 404) navigate('/projects', { replace: true });
      else if (shown.current === id) showError(e);
      else setFailed(e);
    } finally { setLoading(false); }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  /* `?tab=photos` on a job without tabs goes to its photo section. */
  const photosRef = useRef(null);
  const wantsPhotos = tab === 'photos' && !loading && !!project && project.mode !== 'project';
  const scrolled = useRef(false);
  /* Once the photos are there: what is above them has mostly loaded too. */
  const toPhotos = () => {
    if (!wantsPhotos || scrolled.current) return;
    scrolled.current = true;
    setTimeout(() => photosRef.current?.scrollIntoView(), 300);
  };

  if (loading) return <div className="min-h-screen bg-cream flex items-center justify-center"><Loader2 size={28} className="text-teal animate-spin" /></div>;
  if (!project) {
    return (
      <div className="min-h-screen bg-cream pb-24 md:pb-12" data-testid="pm-load-failed">
        <div className="page-container py-0 max-w-3xl">
          <ProjectHead project={{ title: '' }} t={t} />
          <LoadError className="mt-5" title={t('pm_load_failed')} error={failed} onRetry={() => { setLoading(true); load(); }} />
        </div>
      </div>
    );
  }

  /* A two-hour visit to somebody's bathroom is not a project, and it used to
     be shown one: seven tabs of Kanban, Gantt, materials, diary, billing and
     sharing above a grid of € 0,00. The machinery is still one tap away for
     the jobs that turn out to need it — it is just no longer the default for
     the jobs that never will. */
  const isProject = project.mode === 'project';
  const showTabs = isProject || tools;

  return (
    <div className="min-h-screen bg-cream pb-24 md:pb-12">
      <div className="page-container py-0 max-w-3xl">
        <ProjectHead project={project} t={t}
                     onExport={() => setExportOpen(true)} />

        {/* Tab strip — horizontally scrollable on mobile with scroll-snap */}
        {showTabs && (
          <ScrollSnapTabStrip
            tabs={TABS.map(({ key, labelKey }) => ({ key, label: t(labelKey) }))}
            activeKey={tab}
            onChange={setTab}
            testidPrefix="pm-tab"
            variant="pills"
            className="mb-5 mt-4"
          />
        )}
        {!showTabs && <div className="h-4" />}

        {/* Boundary per tab, not per page: a tab that throws leaves the
            other six, the header and the navigation intact. Without one, a
            single bad field reference unmounted the whole app and the pro
            got a blank browser window. */}
        <SwipeableTabPanel tabKeys={showTabs ? TABS.map((t2) => t2.key) : ['overview']}
                           activeKey={showTabs ? tab : 'overview'} onChange={setTab}>
          <ErrorBoundary t={t} key={showTabs ? tab : 'overview'}>
            {(!showTabs || tab === 'overview') && (
              <JobChain jobId={id} job={project} reload={load} t={t} />
            )}
            {showTabs && tab === 'kanban' && <KanbanTab projectId={id} t={t} />}
            {showTabs && tab === 'gantt' && <GanttTab projectId={id} t={t} />}
            {showTabs && tab === 'materials' && <MaterialsTab projectId={id} t={t} />}
            {showTabs && tab === 'diary' && <DiaryTab projectId={id} t={t} />}
            {showTabs && tab === 'photos' && <JobPhotos jobId={id} status={project.status} t={t} />}
            {showTabs && tab === 'billing' && <BillingTab projectId={id} t={t} />}
            {showTabs && tab === 'share' && <ShareTab project={project} reload={load} t={t} />}
          </ErrorBoundary>
        </SwipeableTabPanel>

        {/* Photos of a job without tabs: always one scroll away, on site
            nobody turns project tools on first. */}
        {!showTabs && (
          <section ref={photosRef} className="mt-6 scroll-mt-4 rounded-2xl border border-sm-border bg-paper px-3.5 py-3.5"
                   data-testid="job-photos">
            <h2 className="mb-3 text-[14px] font-semibold text-ink">{t('b5jo_photos')}</h2>
            <JobPhotos jobId={id} status={project.status} t={t} onChange={toPhotos} />
          </section>
        )}

        {(!showTabs || tab === 'overview') && (
          <ReviewRequestCard job={project} t={t} onChanged={load} className="mt-6" />
        )}

        {/* The status control, at the foot of the chain rather than in the
            head. The chain only ever moves forward; this is the one way to put
            a job back a step when something was tapped too early, so removing
            it from the head could not mean removing it from the page. Down
            here it is where you already are when something is wrong, and it no
            longer costs the title half its width. */}
        {(!showTabs || tab === 'overview') && (
          <div className="flex items-center gap-3 mt-6 rounded-2xl border border-sm-border
                          bg-paper px-3.5 py-3" data-testid="pm-status-row">
            <span className="text-[12px] text-ink-muted">{t('pm_status_row')}</span>
            <span className="ml-auto"><ProjectStatusSelect project={project} reload={load} t={t} /></span>
          </div>
        )}

        {(!showTabs || tab === 'overview') && project.mode !== 'recurring' && (
          <ProjectLink job={project} reload={load} t={t} />
        )}

        {!isProject && !tools && (
          <p className="text-center text-[12px] text-ink-faint leading-relaxed mt-6">
            {t('job_tools_hint')}{' '}
            <button type="button" onClick={() => setTools(true)} data-testid="job-tools-show"
                    className="tap-44 font-bold text-teal underline underline-offset-2">
              {t('job_tools_show')}
            </button>
          </p>
        )}
      </div>

      <ExportJobFileModal
        open={exportOpen}
        onClose={() => setExportOpen(false)}
        exportPath={`/api/jobs/${id}/export-pdf`}
        fileName={project.title || project.job_title}
      />
    </div>
  );
}


/* ──────────────────────────────────────────────
   Auftrag und Projekt (migration 099), saved on the server:
   - an Auftrag can be put under one of the business's projects
     ("Auftrag einem Projekt zuordnen", PUT /api/jobs/{id}/project) or be
     made a project itself ("Aus Auftrag ein Projekt machen", PATCH mode);
   - a project lists the Aufträge under it.
   Both moves need a plan with Projekte: a 402 opens the paywall (the API
   client raises it), nothing else happens here. Unlinking always works.
   ────────────────────────────────────────────── */
function ProjectLink({ job, reload, t }) {
  const [projects, setProjects] = useState(null);   // null: not read yet
  const [pick, setPick] = useState('');
  const [busy, setBusy] = useState(false);
  const isProject = job.mode === 'project';

  const loadProjects = async () => {
    if (projects) return;
    try {
      const { data } = await api.get('/api/jobs', { params: { mode: 'project', limit: 200 } });
      setProjects((data?.jobs || []).filter((p) => p.id !== job.id && p.status !== 'cancelled'));
    } catch (e) {
      setProjects([]);
      toast.error(formatError(e));
    }
  };

  const run = async (fn, done) => {
    if (busy) return;
    setBusy(true);
    try {
      await fn();
      if (done) toast.success(t(done));
      await reload();
    } catch (e) {
      if (e?.response?.status !== 402) toast.error(formatError(e));
    } finally {
      setBusy(false);
    }
  };
  const link = (projectId) => run(
    () => api.put(`/api/jobs/${job.id}/project`, { project_id: projectId || null }),
    projectId ? 'w2c_pl_linked' : 'w2c_pl_unlinked');
  const makeProject = () => run(() => api.patch(`/api/jobs/${job.id}`, { mode: 'project' }), 'w2c_pl_made');

  if (isProject) {
    const under = job.project_jobs || [];
    if (!under.length) return null;
    return (
      <section className="mt-4 rounded-2xl border border-sm-border bg-paper px-3.5 py-3" data-testid="pm-project-jobs">
        <h3 className="text-[12px] font-semibold uppercase tracking-[0.04em] text-ink-muted mb-1.5">{t('w2c_pl_jobs')}</h3>
        <ul className="grid gap-1">
          {under.map((j) => (
            <li key={j.id} className="flex items-baseline gap-2 text-[14px]">
              <Link to={`/projects/${j.id}`} className="text-teal font-semibold min-w-0 break-words py-2">{j.title || j.job_number}</Link>
              <span className="ml-auto text-[12px] text-ink-muted shrink-0">{statusLabel(j.status, t, j)}</span>
            </li>
          ))}
        </ul>
      </section>
    );
  }

  return (
    <section className="mt-4 rounded-2xl border border-sm-border bg-paper px-3.5 py-3 grid gap-2" data-testid="pm-project-link">
      <h3 className="text-[12px] font-semibold uppercase tracking-[0.04em] text-ink-muted">{t('w2c_pl_title')}</h3>
      {job.project ? (
        <div className="flex flex-wrap items-center gap-2 text-[14px]">
          <span className="text-ink-muted">{t('w2c_pl_belongs')}</span>
          <Link to={`/projects/${job.project.id}`} className="text-teal font-semibold" data-testid="pm-project-link-to">
            {job.project.title || job.project.job_number}
          </Link>
          <button type="button" disabled={busy} onClick={() => link(null)} data-testid="pm-project-unlink"
                  className="tap-44 ml-auto text-[12.5px] font-semibold text-ink-muted underline underline-offset-2">
            {t('w2c_pl_unlink')}
          </button>
        </div>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <label className="sr-only" htmlFor="pm-project-pick">{t('w2c_pl_assign')}</label>
            <select id="pm-project-pick" value={pick} onFocus={loadProjects} onMouseDown={loadProjects}
                    onChange={(e) => setPick(e.target.value)} data-testid="pm-project-pick"
                    className="input text-[14px] min-w-[200px] flex-1">
              <option value="">{projects === null ? t('w2c_pl_choose') : projects.length ? t('w2c_pl_choose') : t('w2c_pl_none')}</option>
              {(projects || []).map((p) => (
                <option key={p.id} value={p.id}>{[p.job_number, p.title].filter(Boolean).join(' · ')}</option>
              ))}
            </select>
            <button type="button" className="btn-primary text-sm min-h-[44px] px-4" disabled={busy || !pick}
                    onClick={() => link(pick)} data-testid="pm-project-assign">{t('w2c_pl_assign')}</button>
          </div>
          <button type="button" disabled={busy} onClick={makeProject} data-testid="pm-make-project"
                  className="tap-44 justify-self-start py-2 text-[13px] font-semibold text-teal underline underline-offset-2">
            {t('w2c_pl_make')}
          </button>
        </>
      )}
    </section>
  );
}


/* ──────────────────────────────────────────────
   The head: back, name, number. Nothing else.

   The status control that used to sit on the right is gone. It cost the title
   half its width — "ZZZ Bad-Sanierung F…" — to repeat something the chain
   below already shows in colour. The one thing it could do that the chain
   cannot is move a job *backwards*, so it reappears as a line at the foot of
   the chain rather than vanishing.

   Who the customer is and where the site is are not repeated here either: the
   first card of the chain is the customer card and says both, in full, forty
   pixels further down. A head that restates the card under it is a head that
   costs height for nothing.

   The kind word — Auftrag or Projekt — came off the right as well, and the
   title took the sixty pixels.
   ────────────────────────────────────────────── */
function ProjectHead({ project, t, onExport }) {
  const bleed = '-mx-4 sm:-mx-6 lg:-mx-8 px-4 sm:px-6 lg:px-8';
  const navigate = useNavigate();
  const { key } = useLocation();
  const home = project.mode === 'project' ? '/projects?mode=project' : '/projects';
  /* Back to the calendar day, the contract or the list it was opened from;
     the list only when this is the first page of the visit. */
  const back = (
    <Link to={home} data-testid="pm-back" aria-label={t('back')}
          onClick={(e) => { if (key !== 'default') { e.preventDefault(); navigate(-1); } }}
          className="tap-44 inline-flex items-center justify-center w-8 h-8 -ml-1 rounded-full
                     hover:bg-white/10 shrink-0">
      <ArrowLeft size={18} />
    </Link>
  );
  const num = project.job_number && (
    <span className="text-[12px] tabular-nums text-teal-tint shrink-0">{project.job_number}</span>
  );
  const exportBtn = ['completed', 'invoiced', 'closed'].includes(project.status) && (
    <button onClick={onExport} data-testid="pm-export-jobfile-btn"
            className="tap-44 text-[12px] font-bold text-teal-tint underline underline-offset-2">
      {t('pm_export_jobfile')}
    </button>
  );

  return (
    <header data-testid="pm-head" data-variant="3c">
      <div className={`${bleed} bg-teal-deep text-paper py-2.5 rounded-b-[18px]`}>
        <div className="flex items-center gap-2">
          {back}
          <h1 className="text-[17px] font-headings font-bold leading-tight line-clamp-2 break-words min-w-0 text-paper"
              data-testid="job-title">{project.title}</h1>
          <span className="ml-auto flex items-center gap-3 shrink-0">
            {exportBtn && <span className="hidden sm:inline">{exportBtn}</span>}{num}
          </span>
        </div>
        {/* On the phone the link took the width the name needs. */}
        {exportBtn && <div className="sm:hidden pl-9 pt-1 pb-1">{exportBtn}</div>}
      </div>
    </header>
  );
}

// ──────────────────────────────────────────────
// Status dropdown + hourly rate input
// ──────────────────────────────────────────────
function ProjectStatusSelect({ project, reload, t }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  // Only the moves the backend would accept, straight from the job payload.
  // A terminal job (closed, cancelled) has none, so the control is read-only
  // rather than a dropdown that rejects everything in it.
  const next = project.allowed_transitions || [];

  const onChange = async (e) => {
    const status = e.target.value;
    if (status === project.status) return;
    if (status === 'cancelled' && !window.confirm(t('pm_cancel_q'))) {
      e.target.value = project.status;
      return;
    }
    setBusy(true); setError('');
    try {
      await api.patch(`/api/jobs/${project.id}/status`, { status });
      await reload();
    } catch (err) {
      // set_status returns the legal moves in its message; showing it is more
      // use than "something went wrong".
      setError(formatError(err));
      showError(err);
      e.target.value = project.status;
    } finally { setBusy(false); }
  };

  if (!next.length) {
    return (
      <span className="text-xs text-ink-muted" data-testid="pm-status-final">
        {statusLabel(project.status, t, project)}
      </span>
    );
  }

  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center gap-2">
        <select
          value={project.status}
          onChange={onChange}
          disabled={busy}
          className="sm-select text-xs"
          data-testid="pm-status-select"
        >
          {/* Current first, so the control reads as "it is X, move it to…". */}
          <option value={project.status}>{statusLabel(project.status, t, project)}</option>
          {next.map((s) => (
            <option key={s} value={s}>{statusLabel(s, t)}</option>
          ))}
        </select>
        {busy && <Loader2 size={14} className="text-teal animate-spin" />}
      </div>
      {error && (
        <span className="text-[12px] text-red-warn" data-testid="pm-status-error">{error}</span>
      )}
    </div>
  );
}


// ──────────────────────────────────────────────
// Materials tab (unchanged from prior P0)
// ──────────────────────────────────────────────
function MaterialsTab({ projectId, t }) {
  const [items, setItems] = useState([]);
  const [totals, setTotals] = useState({ planned: 0, actual: 0, variance: 0 });
  const [loading, setLoading] = useState(true);
  const [draft, setDraft] = useState({ name: '', qty: 1, unit: 'Stk', planned_cost: 0, actual_cost: '', supplier: '', barcode: '', brand: '' });
  const [scanOpen, setScanOpen] = useState(false);
  const [picking, setPicking] = useState(false);
  const [calc, setCalc] = useState(false);
  const [lookingUp, setLookingUp] = useState(false);
  const [uploadingId, setUploadingId] = useState(null);
  const [lightbox, setLightbox] = useState(null);
  const [failed, setFailed] = useState(null);
  const [adding, once] = useBusy();
  useEscapeKey(!!lightbox, () => setLightbox(null));

  const load = async () => {
    try {
      const { data } = await api.get(`/api/jobs/${projectId}/materials`);
      setItems(data.materials || []);
      setTotals(data.totals || { planned: 0, actual: 0, variance: 0 });
      setFailed(null);
    } catch (e) { setFailed(e); } finally { setLoading(false); }
  };
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  const handleScanned = async (code) => {
    setScanOpen(false);
    if (!code) return;
    setLookingUp(true);
    try {
      const { data } = await api.get(`/api/pm/barcode-lookup?code=${encodeURIComponent(code)}`);
      if (data.found && data.name) {
        setDraft((d) => ({ ...d, name: data.name, brand: data.brand || '', barcode: code, supplier: d.supplier || data.brand || '' }));
        toast.success(t('pm_scan_found').replace('{name}', data.name));
      } else {
        setDraft((d) => ({ ...d, barcode: code }));
        toast.info(t('pm_scan_notfound').replace('{code}', code));
      }
    } catch (e) {
      setDraft((d) => ({ ...d, barcode: code }));
      toast.error(t('pm_scan_error'));
    } finally { setLookingUp(false); }
  };

  /* One change and the list again; a refusal is said, and what was typed
     stays. True when it was saved. */
  const write = async (fn) => {
    try { await fn(); } catch (e) { showError(e); return false; }
    await load();
    return true;
  };

  const add = () => once(async () => {
    if (!draft.name.trim()) return;
    const ok = await write(() => api.post(`/api/jobs/${projectId}/materials`, {
      name: draft.name.trim(),
      /* NumberField hands back numbers (or '' when empty), never text, so
         nothing here re-reads a string with Number(). */
      qty: typeof draft.qty === 'number' && draft.qty > 0 ? draft.qty : 1,
      unit: draft.unit || 'Stk',
      planned_cost: typeof draft.planned_cost === 'number' ? draft.planned_cost : 0,
      actual_cost: typeof draft.actual_cost === 'number' ? draft.actual_cost : null,
      supplier: draft.supplier || null,
      barcode: draft.barcode || null,
      brand: draft.brand || null,
    }));
    if (ok) setDraft({ name: '', qty: 1, unit: 'Stk', planned_cost: 0, actual_cost: '', supplier: '', barcode: '', brand: '' });
  });

  const addArticle = (body) => once(async () => {
    setPicking(false);
    await write(() => api.post(`/api/jobs/${projectId}/materials`, body));
  });

  const updateField = (id, field, val) => write(
    () => api.patch(`/api/jobs/${projectId}/materials/${id}`, { [field]: val }));

  const uploadPhoto = async (mat, file) => {
    if (!file) return;
    if (!file.type.startsWith('image/')) { toast.error(t('pm_mat_photo_imgonly')); return; }
    setUploadingId(mat.id);
    try {
      const data = await uploadFile(file, { kind: 'job_photo' });
      // The ref, never the signed URL the API also returns. Storing the URL
      // works until it expires; storing the ref works forever.
      const photos = [...(mat.photos || []), data.storage_ref];
      await api.patch(`/api/jobs/${projectId}/materials/${mat.id}`, { photos });
      await load();
      toast.success(t('pm_mat_photo_added'));
    } catch (e) {
      toast.error(uploadErrorMessage(e, t, t('pm_mat_photo_failed')));
    } finally { setUploadingId(null); }
  };

  const openLightbox = async (ref) => {
    const url = await signedUrl(ref);
    if (url) setLightbox(url);
  };

  const removePhoto = async (mat, url) => {
    if (!window.confirm(t('pm_photo_delete_q'))) return;
    const photos = (mat.photos || []).filter((p) => p !== url);
    await write(() => api.patch(`/api/jobs/${projectId}/materials/${mat.id}`, { photos }));
  };

  const remove = (m) => {
    if (!window.confirm(t('pm_mat_delete_q', { title: m.name }))) return;
    write(() => api.delete(`/api/jobs/${projectId}/materials/${m.id}`));
  };

  if (loading) return <div className="flex justify-center py-10"><Loader2 size={20} className="text-teal animate-spin" /></div>;

  if (failed && !items.length) return <LoadError error={failed} onRetry={() => { setLoading(true); load(); }} />;

  return (
    <div className="space-y-4" data-testid="pm-materials">
      {picking && <ArticlePicker t={t} mode="cost" onPick={addArticle} onClose={() => setPicking(false)} />}
      {calc && <MaterialListSheet t={t} jobId={projectId} onTaken={load} onClose={() => setCalc(false)} />}
      <div className="grid grid-cols-3 gap-3">
        <div className="card-lg p-4"><p className="text-[12px] uppercase font-bold text-ink-muted">{t('pm_material_planned')}</p><p className="text-xl font-headings font-bold text-ink">{fmtEur(totals.planned)}</p></div>
        <div className="card-lg p-4"><p className="text-[12px] uppercase font-bold text-ink-muted">{t('pm_material_actual')}</p><p className="text-xl font-headings font-bold text-ink">{fmtEur(totals.actual)}</p></div>
        <div className="card-lg p-4">
          <p className="text-[12px] uppercase font-bold text-ink-muted">{t('pm_material_variance')}</p>
          <p className={`text-xl font-headings font-bold ${totals.variance > 0 ? 'text-red-warn' : 'text-green-text'}`}>{fmtEur(totals.variance)}</p>
        </div>
      </div>

      <div className="card-lg">
        <div className="flex items-center justify-between mb-2 gap-2">
          <p className="text-xs uppercase font-bold text-ink-muted tracking-wider flex items-center gap-2"><Plus size={12} /> {t('pm_material_add')}</p>
          <span className="flex flex-wrap justify-end gap-2">
            <button onClick={() => setCalc(true)} className="btn-ghost text-xs flex-shrink-0" data-testid="pm-material-calc">
              <Calculator size={12} /> {t('mat_from_calc')}
            </button>
            <button onClick={() => setPicking(true)} className="btn-ghost text-xs flex-shrink-0" data-testid="pm-material-catalog">
              <BookOpen size={12} /> {t('b5da_from_catalog')}
            </button>
            <button onClick={() => setScanOpen(true)} className="btn-ghost text-xs flex-shrink-0" data-testid="pm-material-scan-btn">
              {lookingUp ? <Loader2 size={12} className="animate-spin" /> : <ScanBarcode size={12} />} {t('pm_scan_barcode')}
            </button>
          </span>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-6 gap-2">
          <input className="sm-input text-xs col-span-2" placeholder={t('pm_material_name')} value={draft.name} onChange={(e) => setDraft((d) => ({ ...d, name: e.target.value }))} data-testid="pm-material-name" />
          {/* NumberField: a German "12,5" typed into type="number" arrived as 125. */}
          <NumberField min={0} className="sm-input text-xs" placeholder={t('pm_material_qty')} value={draft.qty === '' ? null : Number(draft.qty)} onChange={(v) => setDraft((d) => ({ ...d, qty: v ?? '' }))} data-testid="pm-material-qty" />
          <input className="sm-input text-xs" placeholder={t('pm_material_unit')} value={draft.unit} onChange={(e) => setDraft((d) => ({ ...d, unit: e.target.value }))} />
          <NumberField min={0} className="sm-input text-xs" placeholder={t('pm_material_planned')} value={draft.planned_cost === '' ? null : Number(draft.planned_cost)} onChange={(v) => setDraft((d) => ({ ...d, planned_cost: v ?? '' }))} data-testid="pm-material-planned" />
          <NumberField min={0} className="sm-input text-xs" placeholder={t('pm_material_actual')} value={draft.actual_cost === '' ? null : Number(draft.actual_cost)} onChange={(v) => setDraft((d) => ({ ...d, actual_cost: v ?? '' }))} data-testid="pm-material-actual" />
        </div>
        <div className="flex items-center gap-2 mt-2 flex-wrap">
          <input className="sm-input text-xs flex-1" placeholder={t('pm_material_supplier')} value={draft.supplier} onChange={(e) => setDraft((d) => ({ ...d, supplier: e.target.value }))} />
          <button onClick={add} disabled={adding} className="btn-primary text-xs" data-testid="pm-material-create">{adding ? <Loader2 size={12} className="animate-spin" /> : <Plus size={12} />} {t('pm_material_add')}</button>
        </div>
      </div>

      <div className="card-lg overflow-x-auto">
        <table className="w-full text-sm stack-table">
          <thead className="text-[12px] uppercase text-ink-muted">
            <tr>
              <th className="text-left p-2">{t('pm_material_name')}</th>
              <th className="text-right p-2">{t('pm_material_qty')}</th>
              <th className="text-right p-2">{t('pm_material_planned')}</th>
              <th className="text-right p-2">{t('pm_material_actual')}</th>
              <th className="text-left p-2">{t('pm_material_supplier')}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr><td colSpan="6" className="text-center text-ink-muted py-4 text-xs">{t('pm_material_empty')}</td></tr>
            ) : items.map((m) => (
              <tr key={m.id} className="border-t border-sm-border" data-testid={`pm-material-${m.id}`}>
                <td className="p-2 font-medium text-ink">
                  <div>{m.name}
                    {m.barcode && <span className="ml-1 inline-flex items-center gap-0.5 text-[12px] text-ink-muted align-middle"><ScanBarcode size={9} /> {m.barcode}</span>}
                  </div>
                  <div className="flex items-center gap-1.5 mt-1.5 flex-wrap">
                    {(m.photos || []).map((ref) => (
                      <span key={ref} className="relative group mr-3">
                        <button type="button" onClick={() => openLightbox(ref)} aria-label={`${m.name}: ${t('b5jo_photos')}`} className="block" data-testid={`pm-material-photo-${m.id}`}>
                          <StoredImage storageRef={ref} alt=""
                                       className="w-9 h-9 rounded-md object-cover border border-sm-border"
                                       fallbackClassName="w-9 h-9 rounded-md border border-sm-border flex" />
                        </button>
                        {/* Shown at all times where nothing can hover. */}
                        <button type="button" onClick={() => removePhoto(m, ref)} aria-label={t('ui_delete')} className="absolute -top-2.5 -right-3 bg-ink text-paper rounded-full w-6 h-6 flex items-center justify-center lg:opacity-0 lg:group-hover:opacity-100 focus:opacity-100 transition-opacity" data-testid={`pm-material-photo-del-${m.id}`}><X size={13} /></button>
                      </span>
                    ))}
                    <label className="tap-44 w-9 h-9 rounded-md border border-dashed border-sm-border flex items-center justify-center cursor-pointer hover:border-teal hover:text-teal text-ink-muted" data-testid={`pm-material-addphoto-${m.id}`}>
                      {uploadingId === m.id ? <Loader2 size={13} className="animate-spin" /> : <Camera size={13} />}
                      <input type="file" accept="image/*" capture="environment" className="hidden" onChange={(e) => { uploadPhoto(m, e.target.files[0]); e.target.value = ''; }} />
                    </label>
                  </div>
                </td>
                <td className="p-2 text-right" data-label={t('pm_material_qty')}>{fmtQty(m.qty, m.unit, t)}</td>
                <td className="p-2 text-right" data-label={t('pm_material_planned')}>{Number(m.planned_cost) ? fmtEur(m.planned_cost) : '–'}</td>
                <td className="p-2 text-right" data-label={t('pm_material_actual')}>
                  <input
                    type="text" inputMode="decimal"
                    defaultValue={m.actual_cost == null ? '' : String(m.actual_cost).replace('.', ',')}
                    onBlur={(e) => {
                      /* parseDecimal reads "12,50" as 12.5; Number() read it as NaN. */
                      const v = e.target.value.trim() === '' ? null : parseDecimal(e.target.value);
                      if (e.target.value.trim() !== '' && v == null) return;
                      if (v !== m.actual_cost) updateField(m.id, 'actual_cost', v);
                    }}
                    className="sm-input text-xs w-24 text-right"
                  />
                </td>
                <td className="p-2 text-ink-soft text-xs" data-label={t('pm_material_supplier')}>{m.supplier || '—'}</td>
                <td className="p-2 text-right">
                  <button onClick={() => remove(m)} aria-label={`${t('ui_delete')}: ${m.name}`} className="tap-44 p-1.5 text-ink-muted hover:text-red-warn" data-testid={`pm-material-delete-${m.id}`}><Trash2 size={16} /></button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {scanOpen && <BarcodeScannerModal onDetected={handleScanned} onClose={() => setScanOpen(false)} t={t} />}
      {lightbox && (
        <div className="fixed inset-0 z-[60] bg-ink/80 flex items-center justify-center p-4" onClick={() => setLightbox(null)} data-testid="pm-material-lightbox">
          <img src={lightbox} alt="" className="max-w-full max-h-[85vh] rounded-lg" />
          <button aria-label={t('close')} className="absolute top-4 right-4 w-11 h-11 grid place-items-center text-paper" onClick={() => setLightbox(null)}><X size={24} /></button>
        </div>
      )}
    </div>
  );
}


// ──────────────────────────────────────────────
// Diary tab — with running-timer awareness
// ──────────────────────────────────────────────
function DiaryTab({ projectId, t }) {
  const [entries, setEntries] = useState([]);
  const [totalHours, setTotalHours] = useState(0);
  const [loading, setLoading] = useState(true);
  const [draft, setDraft] = useState({ note: '', hours: '', visible: false });
  // True when the entry went to the offline queue rather than the server.
  const [pending, setPending] = useState(false);
  // Stopwatch hours, kept apart from the hours written into the diary: the
  // total used to count only the diary and ignored every timed interval.
  const [timerHours, setTimerHours] = useState(0);
  const [failed, setFailed] = useState(null);
  const [adding, once] = useBusy();
  useUnsavedGuard(!!draft.note.trim());

  const load = async () => {
    try {
      const { data } = await api.get(`/api/jobs/${projectId}/diary`);
      setFailed(null);
      setEntries(data.entries || []);
      setTotalHours(data.total_hours || 0);
      try {
        const { data: tl } = await api.get(`/api/jobs/${projectId}/time-logs`);
        setTimerHours(Number(tl.total_hours) || 0);
      } catch { setTimerHours(0); }
    } catch (e) { setFailed(e); } finally { setLoading(false); }
  };
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  const add = () => once(async () => {
    if (!draft.note.trim()) return;
    try {
      // client_id is chosen here, before the request leaves the device, so a
      // replay from the offline queue lands once instead of twice.
      const { queued } = await sendOrQueue(api, {
        url: `/api/jobs/${projectId}/diary`,
        body: {
          client_id: newId(),
          text: draft.note.trim(),
          hours: typeof draft.hours === 'number' ? draft.hours : 0,
          // Shown on the customer page only when ticked (migration 077).
          customer_visible: !!draft.visible,
        },
        label: 'Bautagebuch',
      });
      setDraft({ note: '', hours: '', visible: false });
      setPending(queued);
      if (!queued) await load();
    } catch (e) { showError(e); }
  });

  const remove = async (entryId) => {
    if (!window.confirm(t('pm_diary_delete_q'))) return;
    try {
      await api.delete(`/api/jobs/${projectId}/diary/${entryId}`);
      await load();
    } catch (e) { showError(e); }
  };

  if (loading) return <div className="flex justify-center py-10"><Loader2 size={20} className="text-teal animate-spin" /></div>;

  if (failed && !entries.length) return <LoadError error={failed} onRetry={() => { setLoading(true); load(); }} />;

  return (
    <div className="space-y-4" data-testid="pm-diary">
      {pending && (
        <div className="card text-sm text-ink-muted" data-testid="diary-queued">
          {t('offline_queued')}
        </div>
      )}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div className="card-lg">
          <p className="text-[12px] uppercase font-bold text-ink-muted">{t('pm_diary_total')}</p>
          <p className="text-2xl font-headings font-bold text-ink" data-testid="pm-diary-total">{fmtQty(totalHours + timerHours, 'h', t)}</p>
          {timerHours > 0 && (
            <p className="text-[12px] text-ink-muted mt-0.5">
              {t('pa_hours_split', { diary: fmtQty(totalHours), timer: fmtQty(timerHours) })}
            </p>
          )}
        </div>
        <JobTimer jobId={projectId} t={t} onChange={load} />
      </div>

      <div className="card-lg">
        <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2 flex items-center gap-2"><Plus size={12} /> {t('pm_diary_add')}</p>
        <textarea
          rows={3}
          value={draft.note}
          onChange={(e) => setDraft((d) => ({ ...d, note: e.target.value }))}
          placeholder={t('pm_diary_note')}
          className="sm-textarea text-sm w-full"
          data-testid="pm-diary-note"
        />
        <div className="mt-2">
          <DiaryVisibilityCheckbox checked={draft.visible} t={t} testid="pm-diary-visible"
                                   onChange={(v) => setDraft((d) => ({ ...d, visible: v }))} />
        </div>
        <div className="mt-2 flex items-center gap-2 flex-wrap">
          <label className="text-xs text-ink-muted flex items-center gap-1">{t('pm_diary_hours')}:
            {/* NumberField: "1,5" typed into type="number" arrived as 15 h. */}
            <NumberField min={0} value={draft.hours === '' ? null : Number(draft.hours)} onChange={(v) => setDraft((d) => ({ ...d, hours: v ?? '' }))} className="sm-input text-xs w-20" data-testid="pm-diary-hours" />
          </label>
          <button onClick={add} disabled={adding} className="btn-primary text-xs ml-auto" data-testid="pm-diary-create">{adding ? <Loader2 size={12} className="animate-spin" /> : <Plus size={12} />} {t('pm_diary_add')}</button>
        </div>
      </div>

      <div className="space-y-2">
        {entries.length === 0 ? (
          <p className="text-center text-ink-muted py-6 text-sm">{t('pm_diary_empty')}</p>
        ) : entries.map((e) => (
          <div key={e.id} className="card-lg" data-testid={`pm-diary-${e.id}`}>
            <div className="flex items-start justify-between gap-3 flex-wrap">
              <div className="flex-1 min-w-0">
                <p className="text-sm text-ink whitespace-pre-wrap">{e.text}</p>
                <p className="text-xs text-ink-muted mt-1">
                  {fmtDate(e.entry_date)}
                  {e.hours > 0 && <span className="ml-2">· {fmtQty(e.hours, 'h', t)}</span>}
                  {e.source === 'timer' && <span className="ml-2 inline-block bg-amber/15 text-amber-deep text-[12px] uppercase px-1 rounded">timer</span>}
                  {e.source === 'sub' && <span className="ml-2 inline-block bg-teal/15 text-teal text-[12px] uppercase px-1 rounded">sub</span>}
                  <span className="ml-2">
                    <DiaryVisibilityToggle
                      jobId={projectId} entry={e} t={t}
                      onChanged={(row) => setEntries((list) => list.map((x) => (x.id === row.id ? { ...x, ...row } : x)))}
                    />
                  </span>
                </p>
              </div>
              <button onClick={() => remove(e.id)} aria-label={t('ui_delete')} className="tap-44 p-1.5 text-ink-muted hover:text-red-warn" data-testid={`pm-diary-delete-${e.id}`}><Trash2 size={16} /></button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}


// ──────────────────────────────────────────────
// Share tab — customer link + sub-contractor invite + hourly-rate / settings
// ──────────────────────────────────────────────
function ShareTab({ project, reload, t }) {
  const [note, setNote] = useState(project.customer_status_note || '');
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [copied, setCopied] = useState({ share: false, sub: false });
  const [rotating, setRotating] = useState(false);
  const [subBusy, setSubBusy] = useState(false);
  const [subToken, setSubToken] = useState(project.sub_token || null);

  useUnsavedGuard(note.trim() !== (project.customer_status_note || '').trim());

  const publicUrl = `${window.location.origin}/p/${project.share_token}`;
  const subUrl = subToken ? `${window.location.origin}/sub/${subToken}` : null;

  /* Only the note. A per-job hourly rate sat beside it and was never
     stored either; labour is valued at the business rate from the profile,
     so the field promised a setting that does not exist. */
  const saveSettings = async () => {
    setSaving(true); setSaveError('');
    try {
      await api.patch(`/api/jobs/${project.id}`, { customer_status_note: note.trim() });
      await reload();
      toast.success(t('pa_status_note_saved'));
    } catch (e) {
      setSaveError(formatError(e));
      showError(e);
    } finally { setSaving(false); }
  };

  const copy = async (kind, url) => {
    try {
      await navigator.clipboard.writeText(url);
      setCopied((c) => ({ ...c, [kind]: true }));
      setTimeout(() => setCopied((c) => ({ ...c, [kind]: false })), 1500);
    } catch { /* noop */ }
  };

  const rotate = async () => {
    if (rotating || !window.confirm(t('pm_share_rotate_q'))) return;
    setRotating(true);
    try {
      await api.post(`/api/jobs/${project.id}/rotate-share-token`);
      await reload();
    } catch (e) { showError(e); } finally { setRotating(false); }
  };

  const issueSub = async () => {
    setSubBusy(true);
    try {
      const { data } = await api.post(`/api/jobs/${project.id}/sub-invite`);
      setSubToken(data.sub_token);
    } catch (e) { showError(e); } finally { setSubBusy(false); }
  };

  const revokeSub = async () => {
    if (!window.confirm(t('pm_sub_revoke_q'))) return;
    setSubBusy(true);
    try {
      await api.post(`/api/jobs/${project.id}/sub-revoke`);
      setSubToken(null);
    } catch (e) { showError(e); } finally { setSubBusy(false); }
  };

  return (
    <div className="space-y-4" data-testid="pm-share-tab">
      {/* Customer link */}
      <div className="card-lg">
        <div className="flex items-center gap-2 mb-1">
          <Eye size={16} className="text-teal" />
          <h3 className="font-headings font-bold text-ink text-base">{t('pm_share_title')}</h3>
        </div>
        <p className="text-sm text-ink-muted mb-3">{t('pm_share_help')}</p>
        <div className="flex items-center gap-2 flex-wrap">
          <code className="text-xs bg-cream-soft px-3 py-2 rounded-[10px] border border-sm-border flex-1 min-w-[260px] break-all" data-testid="pm-share-url">{publicUrl}</code>
          <button onClick={() => copy('share', publicUrl)} className="btn-ghost text-xs" data-testid="pm-share-copy"><Copy size={12} /> {copied.share ? '✓' : t('pm_share_copy')}</button>
          <a href={publicUrl} target="_blank" rel="noopener noreferrer" className="btn-ghost text-xs" data-testid="pm-share-open"><ExternalLink size={12} /> {t('pm_share_open_public')}</a>
          <button onClick={rotate} disabled={rotating} className="btn-ghost text-xs" data-testid="pm-share-rotate">
            {rotating ? <Loader2 size={12} className="animate-spin" /> : <RefreshCw size={12} />} {t('pm_share_rotate')}
          </button>
        </div>
      </div>

      {/* Sub-contractor magic link */}
      <div className="card-lg" data-testid="pm-sub-card">
        <div className="flex items-center gap-2 mb-1">
          <UserPlus size={16} className="text-amber-deep" />
          <h3 className="font-headings font-bold text-ink text-base">{t('pm_sub_invite_title')}</h3>
        </div>
        <p className="text-sm text-ink-muted mb-3">{t('pm_sub_invite_help')}</p>
        {subUrl ? (
          <div className="flex items-center gap-2 flex-wrap">
            <code className="text-xs bg-cream-soft px-3 py-2 rounded-[10px] border border-sm-border flex-1 min-w-[260px] break-all" data-testid="pm-sub-url">{subUrl}</code>
            <button onClick={() => copy('sub', subUrl)} className="btn-ghost text-xs" data-testid="pm-sub-copy"><Copy size={12} /> {copied.sub ? '✓' : t('pm_share_copy')}</button>
            <a href={subUrl} target="_blank" rel="noopener noreferrer" className="btn-ghost text-xs"><ExternalLink size={12} /> {t('pm_share_open_public')}</a>
            <button onClick={revokeSub} disabled={subBusy} className="btn-ghost text-xs text-red-warn" data-testid="pm-sub-revoke">
              {subBusy ? <Loader2 size={12} className="animate-spin" /> : <X size={12} />} {t('pm_sub_revoke')}
            </button>
          </div>
        ) : (
          <button onClick={issueSub} disabled={subBusy} className="btn-primary text-xs" data-testid="pm-sub-issue">
            {subBusy ? <Loader2 size={12} className="animate-spin" /> : <UserPlus size={12} />} {t('pm_sub_issue')}
          </button>
        )}
      </div>

      {/* Customer status note */}
      <div className="card-lg space-y-4">
        <div>
          <label className="block">
            <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2">{t('pm_status_note_label')}</p>
            <textarea
              rows={3}
              maxLength={280}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              className="sm-textarea text-sm w-full"
              data-testid="pm-status-note"
            />
            <p className="text-[12px] text-ink-muted mt-1">{t('pm_status_note_help')}</p>
          </label>
        </div>
        {saveError && <p className="text-[12px] text-red-warn">{saveError}</p>}
        <div className="flex justify-end">
          <button onClick={saveSettings} disabled={saving} className="btn-primary text-xs" data-testid="pm-status-note-save">
            {saving ? <Loader2 size={12} className="animate-spin" /> : <Save size={12} />} {t('btn_save')}
          </button>
        </div>
      </div>
    </div>
  );
}
