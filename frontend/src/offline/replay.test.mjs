import test from 'node:test';
import assert from 'node:assert/strict';
import { belongsTo, isAuthWait, isPermanent, replay } from './replay.js';

const http = (status, code) => Object.assign(new Error(String(status)), { response: { status, data: code ? { detail: { code } } : { detail: 'x' } } });
const offline = () => new Error('Network Error');

/* A queue in memory; `answers[seq]` is what the server says to that entry:
   nothing for "taken", an error to throw, or a function. */
function world(entries, answers = {}) {
  const w = { list: entries.map((e, i) => ({ seq: i + 1, ...e })), asked: [], calls: 0 };
  w.run = (extra = {}) => replay({
    list: async () => w.list,
    send: async (e) => {
      w.asked.push(e.seq);
      const a = typeof answers[e.seq] === 'function' ? answers[e.seq](w) : answers[e.seq];
      if (a instanceof Error) throw a;
      return a;
    },
    sent: async (e) => { w.list = w.list.filter((x) => x !== e); },
    rejected: async (e, err) => { w.list = w.list.map((x) => (x === e ? { ...e, rejected: { status: err.response.status } } : x)); },
    failed: async () => {},
    ...extra,
  });
  return w;
}

test('everything goes out once, oldest first', async () => {
  const w = world([{ group: 'time' }, { group: 'n' }, { group: 'time' }]);
  assert.deepEqual(await w.run(), { sent: 3, rejected: 0, waiting: false });
  assert.deepEqual(w.asked, [1, 2, 3]);
  assert.deepEqual(w.list, []);
});

test('no connection stops at once and keeps everything', async () => {
  const w = world([{}, {}, {}], { 2: offline() });
  await w.run();
  assert.deepEqual(w.asked, [1, 2]);
  assert.deepEqual(w.list.map((e) => e.seq), [2, 3]);
});

test('a refused entry is kept with the reason and does not block the next', async () => {
  const w = world([{}, {}], { 1: http(409) });
  assert.deepEqual(await w.run(), { sent: 1, rejected: 1, waiting: false });
  assert.deepEqual(w.list, [{ seq: 1, rejected: { status: 409 } }]);
  await w.run();
  assert.deepEqual(w.asked, [1, 2], 'and is not sent again by itself');
});

test('a server error holds back only what depends on it', async () => {
  const w = world([{ group: 'photo:1' }, { group: 'time' }, { group: 'photo:1' }], { 1: http(503) });
  await w.run();
  assert.deepEqual(w.asked, [1, 2]);
  assert.deepEqual(w.list.map((e) => e.seq), [1, 3]);
});

test('entries of the older screens keep waiting for each other', async () => {
  const w = world([{}, {}], { 1: http(500) });
  await w.run();
  assert.deepEqual(w.asked, [1]);
});

test('a session that is over, or somebody else\'s, keeps everything', async () => {
  for (const err of [http(401), http(403, 'other_account')]) {
    const w = world([{}, { group: 'x' }], { 1: err });
    assert.equal((await w.run()).waiting, true);
    assert.deepEqual(w.asked, [1]);
    assert.equal(w.list.length, 2);
  }
});

test('what the role no longer allows is refused, and the hours behind it still go', async () => {
  const w = world([{}, { group: 'time' }], { 1: http(403) });
  assert.deepEqual(await w.run(), { sent: 1, rejected: 1, waiting: false });
  assert.deepEqual(w.list, [{ seq: 1, rejected: { status: 403 } }]);
});

test('deleting what is already gone counts as done', async () => {
  const w = world([{ gone_ok: true }, {}], { 1: http(404), 2: http(404) });
  assert.deepEqual(await w.run(), { sent: 1, rejected: 1, waiting: false });
});

test('an entry added while sending goes along', async () => {
  const w = world([{}], { 1: (x) => { x.list = [...x.list, { seq: 2 }]; } });
  await w.run();
  assert.deepEqual(w.asked, [1, 2]);
});

test('it stops when the person changes', async () => {
  let who = 'a';
  const w = world([{}, {}], { 1: () => { who = 'b'; } });
  await w.run({ mine: () => who === 'a' });
  assert.deepEqual(w.asked, [1]);
});

test('whose entry, and what counts as refused', () => {
  assert.equal(belongsTo({ user_id: 'a' }, 'b'), false);
  assert.equal(belongsTo({ user_id: 'a' }, 'a'), true);
  assert.equal(belongsTo({ user_id: 'a' }, null), false);
  assert.deepEqual([400, 404, 409, 422].map(isPermanent), [true, true, true, true]);
  assert.deepEqual([401, 403, 408, 429, 500].map((s) => isPermanent(s)), [false, true, false, false, false]);
  assert.deepEqual([401, 403, 409].map((s) => isAuthWait(s)), [true, false, false]);
  assert.equal(isAuthWait(403, 'other_account'), true);
});
