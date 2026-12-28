/* Wave E P01 (calc_tool-18): drafts on the server behind calcDrafts.js.
   A fake API stands in for /api/calc/drafts: the browser writes first, the
   server gets what it does not have, the newer change wins, a draft deleted
   on another device goes here too, and what was changed offline is sent
   once there is a connection. */
import { setScopeUser } from '../utils/userScope';
import { listDrafts, saveDraft, removeDraft, getDraft, connectDraftServer, syncDrafts,
         flushDrafts, pendingDraftSync, currentDraftId, setCurrentDraft } from '../utils/calcDrafts';

function fakeServer() {
  const rows = new Map();
  let down = false;
  const fail = () => Promise.reject(Object.assign(new Error('offline'), { response: undefined }));
  return {
    rows,
    setDown(v) { down = v; },
    get: () => (down ? fail() : Promise.resolve({ data: { drafts: [...rows.values()] } })),
    put: (url, body) => {
      if (down) return fail();
      const id = url.split('/').pop();
      const mine = rows.get(id);
      if (!mine || new Date(mine.updatedAt) <= new Date(body.updated_at)) {
        rows.set(id, { ...body.entry, id, kind: body.kind, updatedAt: body.updated_at });
      }
      return Promise.resolve({ data: rows.get(id) });
    },
    delete: (url) => { if (down) return fail(); rows.delete(url.split('/').pop()); return Promise.resolve({}); },
  };
}

const server = fakeServer();
connectDraftServer(server);

beforeEach(() => {
  localStorage.clear();
  server.rows.clear();
  server.setDown(false);
  setScopeUser('A');
});

test('a draft written here reaches the server, and another device reads it', async () => {
  saveDraft({ id: 'd_a', kind: 'estimate', trade: 'maler', title: 'Maler · 2 Positionen', net: 900 });
  await flushDrafts();
  expect(server.rows.get('d_a').title).toBe('Maler · 2 Positionen');
  expect(pendingDraftSync()).toBe(0);

  localStorage.clear();                       // device B: nothing local yet
  expect(listDrafts()).toEqual([]);
  expect(await syncDrafts()).toBe(true);
  expect(getDraft('d_a').net).toBe(900);
});

test('the newer change wins, either way round', async () => {
  saveDraft({ id: 'd_b', kind: 'estimate', title: 'alt', net: 1 });
  await flushDrafts();
  // another device changed it later
  server.rows.set('d_b', { ...server.rows.get('d_b'), title: 'neu', updatedAt: new Date(Date.now() + 60000).toISOString() });
  await syncDrafts();
  expect(getDraft('d_b').title).toBe('neu');
  // a change here stamped before the other device's: the server keeps its
  // copy and hands it back, and that is what this device then shows
  saveDraft({ ...getDraft('d_b'), title: 'zu alt' });
  await flushDrafts();
  expect(server.rows.get('d_b').title).toBe('neu');
  expect(getDraft('d_b').title).toBe('neu');
  // later on, this device changes it again: sent, and the server takes it
  server.rows.set('d_b', { ...server.rows.get('d_b'), updatedAt: new Date(Date.now() - 1000).toISOString() });
  saveDraft({ ...getDraft('d_b'), title: 'neuer' });
  await flushDrafts();
  expect(server.rows.get('d_b').title).toBe('neuer');
});

test('deleted on another device: gone here; deleted here: gone there', async () => {
  saveDraft({ id: 'd_c', kind: 'estimate', title: 'x' });
  saveDraft({ id: 'd_d', kind: 'estimate', title: 'y' });
  await flushDrafts();
  await syncDrafts();
  server.rows.delete('d_c');
  await syncDrafts();
  expect(getDraft('d_c')).toBeNull();
  removeDraft('d_d');
  await flushDrafts();
  expect(server.rows.has('d_d')).toBe(false);
});

test('offline: kept here and queued, sent when the connection is back', async () => {
  server.setDown(true);
  saveDraft({ id: 'd_e', kind: 'estimate', title: 'offline' });
  await flushDrafts();
  expect(getDraft('d_e').title).toBe('offline');
  expect(pendingDraftSync()).toBe(1);
  expect(await syncDrafts()).toBe(false);
  server.setDown(false);
  await flushDrafts();
  expect(server.rows.get('d_e').title).toBe('offline');
  expect(pendingDraftSync()).toBe(0);
});

test('another account sees none of it, and one calculation for every trade', async () => {
  saveDraft({ id: 'd_f', kind: 'estimate', trade: 'maler', title: 'A' });
  setCurrentDraft('d_f');
  expect(currentDraftId()).toBe('d_f');
  setScopeUser('B');
  expect(listDrafts()).toEqual([]);
  expect(currentDraftId()).toBeNull();
  expect(pendingDraftSync()).toBe(0);
});

test('a pointer from before P01 (one per trade) still opens its draft', () => {
  saveDraft({ id: 'd_old', kind: 'estimate', trade: 'fliesen', title: 'Fliesen' });
  localStorage.setItem('sm_est_current_v1:A', JSON.stringify({ fliesen: 'd_old' }));
  expect(currentDraftId()).toBe('d_old');
  setCurrentDraft('d_old');
  expect(JSON.parse(localStorage.getItem('sm_est_current_v1:A'))).toEqual({ _calc: 'd_old' });
});
