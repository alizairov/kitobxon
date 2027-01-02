// Worker sinovi (tarmoqsiz): D1 o'rnida node:sqlite, KV/AI/fetch soxta. Ishga tushirish: node server/test.mjs
// Boshqa nusxani tekshirish: node server/test.mjs /yo'l/worker.mjs
import { DatabaseSync } from 'node:sqlite';
import { readFileSync, copyFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const tmp = join(mkdtempSync(join(tmpdir(), 'w-')), 'worker.mjs');
copyFileSync(resolve(process.argv[2] || join(here, 'worker.js')), tmp);
const schema = readFileSync(join(here, 'schema.sql'), 'utf8').replace(/^--.*$/gm, '');

const LOG = console.log, quiet = () => {}; const say = (...a) => LOG(...a); // worker o'z loglarini yozmasin
console.log = console.error = quiet;
const net = { tgWebhook: { ok: true }, gemini: null, sent: [], calls: [], alt: null, altCalls: [], cf: null, streamBad: 0, tgSend: { ok: true }, fail: {} }; // fail[kalit]: Google shu kalitga qaytaradigan xato kodi (400: yaroqsiz, 429: limit)
globalThis.fetch = async (url, opt = {}) => {
  url = String(url);
  if (url.includes('api.telegram.org')) {
    const method = url.split('/').pop(), body = JSON.parse(opt.body); if (method !== 'setWebhook') net.sent.push({ method, ...body });
    return Response.json(method === 'setWebhook' ? net.tgWebhook : method === 'sendMessage' ? net.tgSend : { ok: true });
  }
  if (/api\.groq\.com|api\.mistral\.ai|openrouter\.ai/.test(url)) { // zaxira xizmatlar: net.alt[host] = { models, reply(body) → matn yoki xato kodi }
    const host = new URL(url).host, a = net.alt?.[host]; net.altCalls.push({ url, auth: opt.headers?.authorization, body: opt.body });
    if (!a) return new Response('yo‘q', { status: 401 });
    if (url.endsWith('/models')) return Response.json({ data: a.models.map(id => ({ id })) });
    const out = a.reply(JSON.parse(opt.body)); return typeof out === 'number' ? new Response('xato', { status: out }) : Response.json({ choices: [{ message: { content: out } }], usage: a.usage });
  }
  net.calls.push({ url, key: opt.headers?.['x-goog-api-key'], body: opt.body });
  const bad = net.fail[opt.headers?.['x-goog-api-key']];
  if (bad && (bad === 400 || !url.includes('pageSize=1000'))) return new Response('xato: ' + opt.headers['x-goog-api-key'], { status: bad });
  if (url.includes('pageSize=1000')) return Response.json({ models: [{ name: 'models/gemini-3-flash', supportedGenerationMethods: ['generateContent'] }] });
  if (url.endsWith('/interactions')) return new Response(net.voice || new Uint8Array(30000));
  if (url.includes(':streamGenerateContent')) { // oqim: javob uch bo'lakda keladi; net.streamBad: birinchi model yarim yo'lda uziladi
    if (net.streamEmpty) return new Response('', { headers: { 'content-type': 'text/event-stream' } });
    const all = JSON.stringify(net.gemini), n = Math.ceil(all.length / 3), parts = [all.slice(0, n), all.slice(n, 2 * n), all.slice(2 * n)], cut = net.streamBad-- > 0;
    const sse = (cut ? parts.slice(0, 1) : parts).map(x => 'data: ' + JSON.stringify({ candidates: [{ content: { parts: [{ text: x }] } }], usageMetadata: net.usage }) + '\r\n\r\n').join('');
    return new Response(sse, { headers: { 'content-type': 'text/event-stream' } });
  }
  if (url.includes(':generateContent') && net.slow) await new Promise(f => setTimeout(f, net.slow));
  if (url.includes(':generateContent')) return Response.json({ candidates: [{ content: { parts: [{ text: JSON.stringify(net.gemini) }] } }], usageMetadata: net.usage });
  throw Error('kutilmagan so‘rov ' + url);
};

async function world(extra = {}) {
  const worker = (await import(tmp + '?' + Math.random())).default; // har sinovga toza xotira
  const db = new DatabaseSync(':memory:'); db.exec(schema);
  const log = [], kv = new Map(), kvPuts = [], hooks = {}, r2 = new Map(), r2obj = o => o && { size: o.v.byteLength, customMetadata: o.m || {}, body: new Response(o.v).body, arrayBuffer: async () => o.v.slice(0) };
  const stmt = (sql, args = []) => ({
    sql, bind: (...a) => stmt(sql, a),
    async first() { log.push(sql); await hooks.before?.(sql); return db.prepare(sql).get(...args) ?? null },
    async all() { log.push(sql); await hooks.before?.(sql); return { results: db.prepare(sql).all(...args) } },
    async run() { log.push(sql); await hooks.before?.(sql); const r = db.prepare(sql).run(...args); return { meta: { changes: Number(r.changes) } } },
  });
  const read = async (v, type) => v == null ? null : type === 'stream' ? new Response(v).body : v.slice(0);
  const env = {
    ORIGINS: 'https://sarvaraq.uz', APP_URL: 'https://sarvaraq.uz/', BOT_NAME: 'bot', BOT_ID: '1', BOT_TOKEN: '1:test', ...extra,
    DB: { prepare: s => stmt(s), batch: async l => { const o = []; for (const s of l) o.push(await s.run()); return o } },
    FILES: {
      get: (k, type) => read(kv.get(k)?.v, type),
      getWithMetadata: async (k, type) => ({ value: await read(kv.get(k)?.v, type), metadata: kv.get(k)?.m ?? null }),
      put: async (k, v, o) => { if (hooks.kvFail) throw Error('KV put() limit exceeded for the day'); kvPuts.push(k); kv.set(k, { v: typeof v === 'string' ? new TextEncoder().encode(v).buffer : v.slice(0), m: o?.metadata }) },
      delete: async k => void kv.delete(k),
      list: async () => ({ keys: [...kv.keys()].sort().map(name => ({ name })), list_complete: true }),
    },
    ...(extra.BUCKET ? { BUCKET: { // R2 ning soxta nusxasi
      get: async k => r2obj(r2.get(k)) || null, head: async k => { const o = r2obj(r2.get(k)); o?.body.cancel(); return o || null },
      put: async (k, v, o) => { if (hooks.r2Fail) throw Error('r2'); const x = { v: v.buffer ? v.buffer.slice(v.byteOffset, v.byteOffset + v.byteLength) : v.slice(0), m: o?.customMetadata }; r2.set(k, x); return { size: x.v.byteLength } },
      delete: async k => void r2.delete(k),
    } } : {}),
    AI: { run: async (m, q) => q?.messages ? (net.cf ? { response: net.cf(m, q) } : {}) : { audio: Buffer.alloc(400).toString('base64') } },
  };
  const waits = [], ctx = { waitUntil: p => waits.push(p) };
  const call = async (method, path, { token, body, raw, headers = {} } = {}) => {
    const h = { ...headers }; if (token) h.authorization = 'Bearer ' + token;
    const b = raw ?? (body === undefined ? undefined : JSON.stringify(body));
    if (b !== undefined && typeof b !== 'object') h['content-length'] = String(Buffer.byteLength(b));
    if (b instanceof Uint8Array) h['content-length'] = String(b.byteLength);
    const r = await worker.fetch(new Request('https://w.test' + path, { method, headers: h, body: b }), env, ctx);
    const buf = await r.arrayBuffer(); let json; try { json = JSON.parse(new TextDecoder().decode(buf)) } catch {}
    return { status: r.status, json, buf: new Uint8Array(buf), headers: r.headers };
  };
  let t = 1000;
  const user = async id => { // haqiqiy kirish oqimi: start -> botda "Ha" -> check
    const s = await call('POST', '/auth/start'); if (s.status !== 200) throw Error('start ' + s.status);
    const link = s.json.link.split('=')[1];
    const { createHash } = await import('node:crypto');
    const secret = createHash('sha256').update('kitobxon-hook:' + env.BOT_TOKEN).digest('hex');
    await call('POST', '/bot', { headers: { 'x-telegram-bot-api-secret-token': secret }, body: { callback_query: { id: 'q', data: 'ok:' + link, from: { id, first_name: 'u' + id }, message: { message_id: 1, chat: { id, type: 'private' } } } } });
    const c = await call('POST', '/auth/check', { body: { poll: s.json.poll } });
    db.prepare('UPDATE users SET created = ? WHERE id = ?').run(t++, String(id));
    return c.json.token;
  };
  return { env, db, kv, r2, kvPuts, log, hooks, call, user, waits, cron: () => worker.scheduled({}, env, ctx) };
}
import { createHash as hashOf } from 'node:crypto';
const hook = w => ({ 'x-telegram-bot-api-secret-token': hashOf('sha256').update('kitobxon-hook:' + w.env.BOT_TOKEN).digest('hex') });
const epub = (n, size = 100) => { const a = new Uint8Array(size); a.set([0x50, 0x4b, 3, 4]); a[10] = n; return a };
const P = id => encodeURIComponent(id);
const add = async (w, token, id, data) => {
  await w.call('PUT', '/books/' + P(id), { token, body: { title: id, size: data.length } });
  return w.call('PUT', '/books/' + P(id) + '/file', { token, raw: data });
};

let bookNo = 0; // Kutubxonaga hammaga ochiq kitob qo'yadi
const newBook = (w, id, { title = id, author = '', lang = 'uz', at = Date.now() - 100, user = '9', hidden = 0 } = {}) =>
  w.db.prepare('INSERT INTO library (id, title, author, hash, user, created, hidden, lang) VALUES (?, ?, ?, ?, ?, ?, ?, ?)').run(id, title, author, 'h' + ++bookNo, user, at, hidden, lang);
const EVE = Date.UTC(2030, 5, 10, 14); // 19:00 Toshkent
async function clocked(f) { const real = Date.now; try { return await f(t => { Date.now = () => t }) } finally { Date.now = real } } // soatni sinov boshqaradi

const tests = {
  async 'kuniga cheklangan miqdorda kitob fayli; egasiga chegara yo‘q'() {
    const w = await world({ USER_FILES: 2 }), a = await w.user(1), b = await w.user(2);
    for (const [t, n] of [[a, 10], [b, 20]]) for (let i = 0; i < 3; i++) await add(w, t, 'k' + (n + i), epub(n + i));
    const get = (t, id) => w.call('GET', '/books/' + id + '/file', { token: t }).then(r => r.status);
    if (await get(b, 'k20') !== 200 || await get(b, 'k21') !== 200) return 'chegara ichida berilmadi';
    if (await get(b, 'k22') !== 429) return 'chegaradan oshdi';
    for (let i = 0; i < 3; i++) if (await get(a, 'k1' + i) !== 200) return 'egasi cheklandi';
  },
  async 'ko‘plab yuklash: faqat ega; yopiq tushadi; bori va nusxasi tanilaqoladi; joy tugasa 507; 1000 dan ko‘pi bo‘lib beriladi'() {
    const w = await world({ BUCKET: 1 }), a = await w.user(1), b = await w.user(2), H = c => c.repeat(64);
    const pack = (x, cover, file) => { const j = new TextEncoder().encode(JSON.stringify({ ...x, cover: cover.length })), o = new Uint8Array(4 + j.length + cover.length + file.length); new DataView(o.buffer).setUint32(0, j.length, true); o.set(j, 4); o.set(cover, 4 + j.length); o.set(file, 4 + j.length + cover.length); return o };
    const put = (t, id, x, cover = new Uint8Array([9, 8, 7]), file = epub(1)) => w.call('PUT', '/bulk/' + P(id), { token: t, raw: pack(x, cover, file) });
    if ((await put(b, 'x', { title: 'X', hash: H('a') })).status !== 403 || (await w.call('POST', '/bulk', { token: b, body: { list: [] } })).status !== 403) return 'begona yukladi';
    const r = await put(a, 'k.epub|5', { title: 'Kitob', author: 'M', lang: 'en', hash: H('a'), type: 'image/jpeg' }); if (r.status !== 200 || r.json.dup) return 'yuklash ' + JSON.stringify(r.json);
    const row = w.db.prepare('SELECT * FROM library').get(); if (row.hidden !== 1 || row.size !== 103 || row.cover !== 1 || row.lang !== 'en' || row.hash !== H('a')) return 'qator ' + JSON.stringify(row);
    if (w.db.prepare('SELECT COUNT(*) AS n FROM books').get().n) return 'javonga tushdi';
    const sizes = [...w.r2.values()].map(x => x.v.byteLength).sort((x, y) => x - y).join(); if (sizes !== '3,100') return 'fayllar ' + sizes;
    if (!(await put(a, 'k.epub|5', { title: 'K', hash: H('a') })).json.dup) return 'qayta yuklash';
    const h = (await w.call('POST', '/bulk', { token: a, body: { list: [{ id: 'yangi', hash: H('b') }, { id: 'k.epub|5', hash: H('c') }, { id: 'boshqa nom', hash: H('a') }] } })).json.have; if (h.join() !== '1,2') return 'bori ' + h;
    const g = (await w.call('GET', '/bulk', { token: a })).json; if (g.t !== 'a'.repeat(16) + 'k.epub|5' || g.next || (await w.call('GET', '/bulk', { token: b })).status !== 403) return 'bor ro‘yxati ' + JSON.stringify(g);
    for (const bad of [{ title: 'x' }, { title: 'x', hash: 'zz' }]) if ((await put(a, 'y', bad)).status !== 400) return 'hash tekshirilmadi';
    if ((await put(a, 'y', { title: 'x', hash: H('d') }, undefined, new Uint8Array(50))).status !== 400 || (await put(a, 'hindawi:5', { title: 'x', hash: H('d') })).status !== 400) return 'EPUB emas';
    const mine = (await w.call('GET', '/library', { token: a })).json.books, other = (await w.call('GET', '/library', { token: b })).json.books;
    if (mine.length !== 1 || !mine[0].priv || 'n' in mine[0] || other.length) return 'kutubxona ' + JSON.stringify([mine, other]);
    if ((await w.call('POST', '/library/' + P('k.epub|5'), { token: b })).status !== 404 || (await w.call('POST', '/library/' + P('k.epub|5'), { token: a })).status !== 200) return 'ochish';
    for (let i = 0; i < 2100; i++) newBook(w, 'p' + i, { user: '1', hidden: 1 });
    let n = 0, next, seen = new Set(), x = (await w.call('GET', '/library', { token: a })).json; for (;;) { x.books.forEach(q => seen.add(q.id)); n++; if (!(next = x.next)) break; x = (await w.call('GET', '/library?own=' + next, { token: a })).json }
    if (seen.size !== 2101 || n !== 3) return 'sahifalar ' + seen.size + ' ' + n;
    if ((await w.call('GET', '/library?own=5', { token: b })).json.books.length) return 'begona yopiqlarni ko‘rdi';
    const f = await world({ BUCKET: 1 }), o = await f.user(1); newBook(f, 'katta', { user: '1' }); f.db.prepare('UPDATE library SET size = ?').run(100 * 1024 ** 3 - 50);
    const q = await f.call('PUT', '/bulk/z', { token: o, raw: pack({ title: 'z', hash: H('e') }, new Uint8Array(0), epub(2)) }); if (q.status !== 507 || f.r2.size) return 'joy ' + q.status;
  },
  async 'tokenlar: har xizmat javobidagi son yoziladi; faqat ega ko‘radi; jadval bo‘lmasa ham hammasi ishlaydi'() {
    const w = await world({ GROQ_KEY: 'gk', GEMINI_KEY: 'G'.repeat(39) }), a = await w.user(1), b = await w.user(2);
    net.usage = { promptTokenCount: 100, candidatesTokenCount: 20, thoughtsTokenCount: 5, cachedContentTokenCount: 30 };
    net.voice = '{"data":"' + 'A'.repeat(30000) + '","usage":{"total_input_tokens": 7,"total_output_tokens":900}}';
    try {
      const tr = (t, x) => w.call('POST', '/translate', { token: t, body: { list: [x] } });
      net.gemini = [{ i: 0, t: 'salom', p: [] }]; await tr(a, 'hello'); await tr(b, 'hello two');
      await w.call('PUT', '/key', { token: b, body: { key: 'B'.repeat(39) } }); await tr(b, 'hello three');
      net.gemini = { meaning: 'm', link: '', words: [] };
      await w.call('POST', '/explain', { token: a, body: { passage: 'p', title: 'Alisa', lang: 'ru', stream: 1 } }); await w.call('POST', '/voice', { token: a, body: { text: 'hello there', title: 'Alisa' } });
      net.fail['G'.repeat(39)] = 429; net.alt = { 'api.groq.com': { models: ['openai/gpt-oss-120b'], reply: () => '{"r":[{"i":0,"t":"x"}]}', usage: { prompt_tokens: 50, completion_tokens: 30, completion_tokens_details: { reasoning_tokens: 10 } } } };
      await tr(a, 'hello four'); await Promise.all(w.waits);
      if ((await w.call('GET', '/admin/tokens', { token: b })).status !== 403) return 'begona ko‘rdi';
      const s = (await w.call('GET', '/admin/tokens', { token: a })).json, f = (svc, kind, src) => { const r = s.rows.find(r => r.svc === svc && r.kind === kind && r.src === src); return r && [r.ago, r.n, r.bad, r.inp, r.out, r.think].join() };
      const got = [f('gemini', 't', 'site'), f('gemini', 't', 'own'), f('gemini', 'e', 'site'), f('gemini', 'g', 'site'), f('groq', 't', 'site')].join(' | ');
      if (got !== '0,3,1,200,40,10 | 0,1,0,100,20,5 | 0,1,0,100,20,5 | 0,1,0,7,900,0 | 0,1,0,50,20,10') return got;
      for (const span of [1, 0]) {
        const d = (dim, k) => s.by[span].filter(x => x.dim === dim).map(x => [x[k] , x.n, x.inp + x.out + x.think, x.cached].join()).join(' ');
        if (d('u', 'name') !== 'u1,5,1237,60 u2,2,250,60') return 'odam ' + d('u', 'name');
        if (d('b', 'id') !== 'Alisa,2,1032,30') return 'kitob ' + d('b', 'id');
        if (d('l', 'id') !== 'en,6,1362,90 ru,1,125,30') return 'til ' + d('l', 'id');
        if (s.by[span].filter(x => x.dim === 'h').reduce((n, x) => n + x.n, 0) !== 7) return 'soat';
      }
      if (s.by[1].some(x => x.dim === 'u' && x.id)) return 'hisob raqami chiqdi';
      w.db.prepare('UPDATE tokens SET day = day - 50').run(); const old = (await w.call('GET', '/admin/tokens', { token: a })).json; if (!old.rows.length || old.rows.some(x => x.ago !== 30)) return 'eski davr';
      await w.call('DELETE', '/account', { token: b }); if (w.db.prepare("SELECT 1 FROM tokens_by WHERE dim = 'u' AND id = '2'").get()) return 'hisob o‘chganda sarfi qoldi';
      if (!s.on.gemini || !s.on.groq || s.on.mistral || !s.since || s.days.length !== 30) return 'holat ' + JSON.stringify(s.on);
      w.db.exec('DROP TABLE tokens'); net.fail = {}; net.gemini = [{ i: 0, t: 'yana', p: [] }];
      const o = await world({ GEMINI_KEY: 'H'.repeat(39) }), x = await o.user(1); o.db.exec('DROP TABLE tokens');
      if ((await o.call('POST', '/translate', { token: x, body: { list: ['hi'] } })).json.list?.[0] !== 'yana') return 'jadvalsiz tarjima';
      const z = await o.call('GET', '/admin/tokens', { token: x }); if (z.status !== 200 || z.json.ready) return 'jadvalsiz bo‘lim';
    } finally { net.usage = net.voice = undefined; net.alt = null; net.fail = {} }
  },
  async 'oddiy oqim: kirish, yuklash, ulashish, olish, joy, belgi, yopilgandan keyin ham o‘qish'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), id = 'x.epub|100';
    const me = await w.call('GET', '/me', { token: a }), me2 = await w.call('GET', '/me', { token: b });
    if (!me.json.user.owner || me2.json.user.owner) return 'ega noto‘g‘ri';
    if (me.json.user.bot !== 'bot') return 'bot nomi yo‘q';
    if ((await add(w, a, id, epub(1))).status !== 200) return 'yuklanmadi';
    if ((await w.call('GET', `/books/${P(id)}/file`, { token: a })).status !== 200) return 'o‘z fayli ochilmadi';
    { const l = (await w.call('GET', '/library', { token: a })).json.books; if (l.length !== 1 || !l[0].priv) return 'egasi yopiq kitobini Kutubxonada ko‘rmadi';
      if ((await w.call('GET', '/library', { token: b })).json.books.length) return 'yopiq kitob boshqaga ko‘rindi';
      if ((await w.call('POST', '/library/' + P(id), { token: b })).status !== 404) return 'yopiq kitobni boshqa odam oldi' }
    await w.call('PUT', '/library/' + P(id), { token: a, body: { shared: true } });
    if ((await w.call('GET', '/library', { token: b })).json.books.length !== 1) return 'kutubxonada yo‘q';
    if ((await w.call('POST', '/library/' + P(id), { token: b })).status !== 200) return 'olinmadi';
    await w.call('PUT', '/library/' + P(id), { token: a, body: { shared: false } });
    if ((await w.call('GET', `/books/${P(id)}/file`, { token: b })).status !== 200) return 'javonidagi odam o‘qiy olmadi';
    const local = { title: 'x', n: 2, at: 3, pct: 4, last: Date.now(), marks: [], cover: { buf: {} } };
    if ((await w.call('PUT', `/books/${P(id)}/pos`, { token: b, body: local })).status !== 200) return 'joy yozilmadi';
    if ((await w.call('PUT', `/books/${P(id)}/marks`, { token: b, body: [{ id: 'm', n: 0, a: 0, b: 1, c: 'o', t: 'y', ts: 5 }] })).status !== 200) return 'belgi yozilmadi';
    const l = (await w.call('GET', '/books', { token: b })).json.books[0];
    if (l.pct !== 4 || l.marks.length !== 1) return 'javon noto‘g‘ri';
    await w.call('POST', '/auth/logout', { token: b });
    if ((await w.call('GET', '/me', { token: b })).status !== 401) return 'chiqish ishlamadi';
  },
  async 'javon: til va “O‘qimoqchiman” belgisi (ustunlar bor): yuklashda va to‘plab yoziladi, yangiroq belgi qoladi, begonaniki o‘zgarmaydi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), id = 'x.epub|1', two = 'kitob 2', get = async (t, i = id) => (await w.call('GET', '/books', { token: t })).json.books.find(x => x.id === i);
    const put = (t, i, body) => w.call('PUT', '/books/' + P(i), { token: t, body: { title: i, size: 1, ...body } }), tag = (t, tags) => w.call('PUT', '/books', { token: t, body: { tags } });
    await put(a, id, { lang: 'uz', wish: 5 }); await put(a, two, { lang: 'EN<script>', wish: 'x' }); await put(b, id, {});
    let x = await get(a), y = await get(a, two); if (x.lang !== 'uz' || x.wish !== 5 || y.lang !== '' || y.wish !== 0) return 'yuklashda ' + JSON.stringify([x.lang, x.wish, y.lang, y.wish]);
    await put(a, id, { lang: '', wish: 9 }); x = await get(a); if (x.lang !== 'uz' || x.wish !== 5) return 'qayta yuklashda ' + x.lang + x.wish;
    await put(a, id, { lang: 'ru' }); if ((await get(a)).lang !== 'ru') return 'qayta yuklashda yangi til yozilmadi';
    let r = await tag(a, [{ id, lang: '', wish: -20 }, { id: two, lang: 'tr', wish: 30 }, null, { id: 5 }, { id: 'y'.repeat(301), lang: 'en' }, { id: 'yo‘q', lang: 'en' }]);
    if (r.status !== 200 || !r.json.ok || r.json.off) return 'to‘plab ' + r.status + JSON.stringify(r.json);
    x = await get(a); y = await get(a, two); if (x.lang !== 'ru' || x.wish !== -20 || y.lang !== 'tr' || y.wish !== 30) return 'to‘plab yozilgani ' + JSON.stringify([x.lang, x.wish, y.lang, y.wish]);
    await tag(a, [{ id, lang: ['en'], wish: 10 }]); x = await get(a); if (x.lang !== 'ru' || x.wish !== -20) return 'eski belgi yoki noto‘g‘ri til o‘tdi';
    await tag(a, [{ id, lang: 'english', wish: 1e300 }]); x = await get(a); if (x.lang !== 'ru' || x.wish !== -20) return 'noto‘g‘ri qiymat o‘tdi';
    const o = await get(b); if (o.lang !== '' || o.wish !== 0) return 'begona javon o‘zgardi';
    if ((await tag(a, Array(201).fill({ id }))).status !== 400 || (await tag(a, 'x')).status !== 400 || (await tag(a, [])).status !== 200) return 'chegara';
    if ((await tag(undefined, [])).status !== 401) return 'kirmagan odam';
  },
  async 'javon: lang va wish ustunlari yo‘q bazada hammasi eskicha ishlaydi; ustunlar qo‘shilsa, bir daqiqada o‘zi yoqiladi'() {
    const w = await world(), a = await w.user(1), id = 'x.epub|100', now = Date.now;
    w.db.exec('ALTER TABLE books DROP COLUMN lang'); w.db.exec('ALTER TABLE books DROP COLUMN wish');
    const get = async () => (await w.call('GET', '/books', { token: a })).json.books[0], tag = () => w.call('PUT', '/books', { token: a, body: { tags: [{ id, lang: 'uz', wish: 7 }] } });
    if ((await w.call('PUT', '/books/' + P(id), { token: a, body: { title: 'x', size: 100, lang: 'uz', wish: 7 } })).status !== 200) return 'yuklanmadi';
    if ((await w.call('PUT', '/books/' + P(id), { token: a, body: { title: 'x2', size: 100, lang: 'uz' } })).status !== 200) return 'qayta yuklanmadi';
    let x = await get(); if (x.title !== 'x2' || x.lang !== '' || x.wish !== 0) return 'javon ' + JSON.stringify(x);
    let r = await tag(); if (r.status !== 200 || !r.json.ok || !r.json.off) return 'to‘plab ' + r.status + JSON.stringify(r.json);
    await w.call('PUT', '/books/' + P(id) + '/file', { token: a, raw: epub(1) }); await w.call('PUT', '/library/' + P(id), { token: a, body: { shared: true } });
    const b = await w.user(2), t = await w.call('POST', '/library/' + P(id), { token: b }); if (t.status !== 200 || t.json.book.lang !== '' || t.json.book.wish !== 0) return 'kutubxonadan olish ' + t.status;
    try {
      w.db.exec("ALTER TABLE books ADD COLUMN lang TEXT DEFAULT ''"); w.db.exec('ALTER TABLE books ADD COLUMN wish INTEGER DEFAULT 0');
      if (!(await tag()).json.off) return '“yo‘q” javobi eslab qolinmadi';
      const later = now() + 61e3; Date.now = () => later;
      r = await tag(); x = await get(); if (r.json.off || x.lang !== 'uz' || x.wish !== 7) return 'o‘zi yoqilmadi ' + JSON.stringify([r.json, x.lang, x.wish]);
    } finally { Date.now = now }
  },
  async 'Gemini: kalit, tarjima, tushuntirish, ovoz (o‘z kaliti)'() {
    const w = await world(), a = await w.user(1), b = await w.user(2);
    for (const t of [a, b]) if ((await w.call('PUT', '/key', { token: t, body: { key: 'A'.repeat(39) } })).status !== 200) return 'kalit';
    net.gemini = [{ i: 0, t: 'salom', p: [] }];
    if ((await w.call('POST', '/translate', { token: b, body: { list: ['hello'] } })).json.list?.[0] !== 'salom') return 'tarjima';
    net.gemini = { meaning: 'm', link: '', words: [] };
    if ((await w.call('POST', '/explain', { token: b, body: { passage: 'p' } })).json.meaning !== 'm') return 'tushuntirish';
    if ((await w.call('POST', '/voice', { token: b, body: { text: 'hello there' } })).status !== 200) return 'ovoz';
    await Promise.all(w.waits);
    const me = await w.call('GET', '/me', { token: b }); if (!me.json.own || !me.json.literary) return 'profil';
  },
  async 'boshqa odamning yopiq kitobi va muqovasi yuklab olinmaydi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), id = 'maxfiy.epub|100';
    await add(w, a, id, epub(7));
    await w.call('PUT', `/books/${P(id)}/cover`, { token: a, raw: new Uint8Array([1, 2, 3]), headers: { 'content-type': 'image/png' } });
    await w.call('PUT', '/books/' + P(id), { token: b, body: { title: 'x' } }); // faqat nomini bilish yetarli edi
    for (const part of ['file', 'cover']) if ((await w.call('GET', `/books/${P(id)}/${part}`, { token: b })).status === 200) return part + ' berildi';
  },
  async 'kutubxonadan butunlay o‘chgan nom qayta ishlatilsa, eski belgi bilan ochilmaydi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), c = await w.user(3), id = 'n.epub|100';
    await add(w, b, id, epub(1)); await w.call('DELETE', '/books/' + P(id), { token: b });
    await w.call('DELETE', '/library/' + P(id), { token: b });
    await add(w, c, id, epub(2));
    await w.call('PUT', '/books/' + P(id), { token: b, body: { title: 'x' } });
    if ((await w.call('GET', `/books/${P(id)}/file`, { token: b })).status === 200) return 'yangi yopiq kitob berildi';
  },
  async 'egani topish har so‘rovda users jadvalini o‘qimaydi'() {
    const w = await world(), a = await w.user(1); w.log.length = 0;
    for (let i = 0; i < 20; i++) await w.call('GET', '/me', { token: a });
    const n = w.log.filter(s => /FROM users ORDER BY created/.test(s)).length; if (n > 1) return n + ' marta o‘qildi';
  },
  async 'OWNER_ID berilsa, ega o‘sha bo‘ladi'() {
    const w = await world({ OWNER_ID: '2' }), a = await w.user(1), b = await w.user(2);
    if ((await w.call('GET', '/me', { token: a })).json.user.owner || !(await w.call('GET', '/me', { token: b })).json.user.owner) return 'OWNER_ID ishlamadi';
  },
  async 'xatolar kundaligi: COUNT yo‘q, to‘lsa yangilari qoladi'() {
    const w = await world(), a = await w.user(1);
    for (let i = 0; i < 2000; i++) w.db.prepare("INSERT INTO keylog VALUES (0, 'z', 'old')").run();
    w.log.length = 0; await w.call('POST', '/log', { token: a, body: { why: 'yangi' } });
    if (w.log.some(s => /COUNT\(\*\) FROM keylog/.test(s))) return 'COUNT ishlatildi';
    if (!w.db.prepare("SELECT 1 x FROM keylog WHERE why = 'sayt: yangi'").get()) return 'yangi xato yozilmadi';
    for (let i = 0; i < 100; i++) await w.call('POST', '/log', { token: a, body: { why: 'spam' } });
    if (w.db.prepare("SELECT COUNT(*) n FROM keylog WHERE why = 'sayt: spam'").get().n > 30) return 'spam cheklanmadi';
    if (w.db.prepare('SELECT COUNT(*) n FROM keylog').get().n > 2000) return 'jadval o‘sdi';
  },
  async 'noto‘g‘ri kalit bilan urinish cheklanadi va kundalikni cheksiz to‘ldirmaydi'() {
    const w = await world(), a = await w.user(1); let last;
    for (let i = 0; i < 40; i++) last = await w.call('PUT', '/key', { token: a, body: { key: 'bad' } });
    if (last.status !== 429) return 'status ' + last.status;
  },
  async '/auth/start bitta IP’dan cheksiz emas va har safar tozalash yurmaydi'() {
    const w = await world(), h = { 'cf-connecting-ip': '1.2.3.4' }; let ok = 0; w.log.length = 0;
    for (let i = 0; i < 200; i++) if ((await w.call('POST', '/auth/start', { headers: h })).status === 200) ok++;
    if (ok > 60) return ok + ' ta o‘tdi';
    if (w.log.filter(s => s.startsWith('DELETE FROM logins WHERE expires')).length > 1) return 'har safar tozalandi';
    if ((await w.call('POST', '/auth/start', { headers: { 'cf-connecting-ip': '5.6.7.8' } })).status !== 200) return 'boshqa IP bloklandi';
  },
  async 'setWebhook 429 bo‘lsa ham kirish ishlaydi'() {
    const w = await world(); net.tgWebhook = { ok: false, error_code: 429 };
    const r = await w.call('POST', '/auth/start'); net.tgWebhook = { ok: true }; if (r.status !== 200) return 'status ' + r.status;
  },
  async 'buzuq so‘rov 400/413 beradi, 500 emas'() {
    const w = await world(), a = await w.user(1);
    const cases = [['POST', '/translate', { raw: '{x' }], ['POST', '/translate', { raw: 'null' }], ['GET', '/books/%E0%A4%A', {}],
      ['POST', '/auth/check', { raw: '"' + 'a'.repeat(5000) + '"' }], ['POST', '/explain', { raw: '{"passage":"' + 'a'.repeat(200000) + '"}' }]];
    for (const [m, p, o] of cases) { const r = await w.call(m, p, { token: a, ...o }); if (![400, 413].includes(r.status)) return p + ' -> ' + r.status }
  },
  async 'content-length’siz katta fayl o‘rtada to‘xtatiladi'() {
    const w = await world(), a = await w.user(1); await w.call('PUT', '/books/big', { token: a, body: {} });
    let sent = 0; const stream = new ReadableStream({ pull(c) { if (sent >= 80) return c.close(); sent++; c.enqueue(new Uint8Array(1 << 20)) } });
    const worker = w; const req = new Request('https://w.test/books/big/file', { method: 'PUT', headers: { authorization: 'Bearer ' + a }, body: stream, duplex: 'half' });
    const r = await (await import(tmp)).default.fetch(req, worker.env, {});
    if (r.status !== 413 || sent > 30) return `status ${r.status}, ${sent} MB o‘qildi`;
  },
  async 'bir nom, ikki xil fayl bir vaqtda: fayl va hash mos qoladi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), id = 'r.epub|100';
    for (const t of [a, b]) await w.call('PUT', '/books/' + P(id), { token: t, body: {} });
    let n = 0, free; const gate = new Promise(r => free = r);
    w.hooks.before = async sql => { if (/INSERT OR IGNORE INTO library/.test(sql)) { if (++n === 2) free(); await Promise.race([gate, new Promise(r => setTimeout(r, 200))]) } };
    const rs = await Promise.all([[a, 1], [b, 2]].map(([t, x]) => w.call('PUT', `/books/${P(id)}/file`, { token: t, raw: epub(x) })));
    const row = w.db.prepare('SELECT hash FROM library').get(), file = [...w.kv].find(([k]) => k.endsWith('/file'))[1].v;
    const { createHash } = await import('node:crypto');
    if (createHash('sha256').update(new Uint8Array(file)).digest('hex') !== row.hash) return 'fayl boshqa, hash boshqa (' + rs.map(r => r.status) + ')';
    if (!rs.some(r => r.status === 409)) return 'ikkinchisiga 409 yo‘q';
  },
  async 'KV yozilmasa bo‘sh qator qolmaydi; yarim yuklash keyin tuzaladi'() {
    const w = await world(), a = await w.user(1), id = 'h.epub|100';
    w.hooks.kvFail = true; await add(w, a, id, epub(1)); w.hooks.kvFail = false;
    if (w.db.prepare('SELECT COUNT(*) n FROM library').get().n) return 'bo‘sh qator qoldi';
    await add(w, a, id, epub(1)); w.kv.clear(); await add(w, a, id, epub(1));
    if ((await w.call('GET', `/books/${P(id)}/file`, { token: a })).status !== 200) return 'fayl tiklanmadi';
  },
  async 'parallel yuklash bilan kitob soni chegarasi aylanib o‘tilmaydi'() {
    const w = await world({ USER_BOOKS: '2' }), a = await w.user(1), b = await w.user(2);
    for (let i = 0; i < 6; i++) await w.call('PUT', '/books/q' + i, { token: b, body: {} });
    const rs = await Promise.all([...Array(6)].map((_, i) => w.call('PUT', `/books/q${i}/file`, { token: b, raw: epub(i) })));
    const n = w.db.prepare('SELECT COUNT(*) n FROM library').get().n; if (n > 2) return n + ' ta yuklandi';
    if (rs.filter(r => r.status === 507).length !== 4) return rs.map(r => r.status).join();
  },
  async 'muqova hajmi ham umumiy xotiraga sanaladi'() {
    const w = await world(), a = await w.user(1); await add(w, a, 'c', epub(1));
    await w.call('PUT', '/books/c/cover', { token: a, raw: new Uint8Array(5000) });
    const s = w.db.prepare('SELECT size FROM library').get().size; if (s !== 5100) return 'size ' + s;
  },
  async 'javonda cheksiz qator ochib bo‘lmaydi'() {
    const w = await world(); await w.user(1); const a = await w.user(2); let bad = 0;
    for (let i = 0; i < 1005; i++) if ((await w.call('PUT', '/books/k' + i, { token: a, body: {} })).status === 507) bad++;
    if (bad !== 5) return bad + ' ta rad etildi';
    if ((await w.call('PUT', '/books/k1', { token: a, body: { title: 'yangi' } })).status !== 200) return 'mavjudini yangilab bo‘lmadi';
  },
  async 'belgilar: ikki qurilma bir vaqtda yozsa ikkalasi ham qoladi'() {
    const w = await world(), a = await w.user(1); await w.call('PUT', '/books/m', { token: a, body: {} });
    let n = 0, free; const gate = new Promise(r => free = r);
    w.hooks.before = async sql => { if (/^SELECT marks FROM books/.test(sql) && n < 2) { if (++n === 2) free(); await Promise.race([gate, new Promise(r => setTimeout(r, 200))]) } };
    await Promise.all(['d1', 'd2'].map(id => w.call('PUT', '/books/m/marks', { token: a, body: [{ id, ts: 1, c: 'o' }] })));
    const m = JSON.parse(w.db.prepare('SELECT marks FROM books').get().marks); if (m.length !== 2) return m.length + ' ta qoldi';
  },
  async 'belgilar: buzuq element, 2 MB dan katta qator, hisob bo‘yicha jami chegara'() {
    const w = await world(), a = await w.user(1); await w.call('PUT', '/books/m', { token: a, body: {} });
    if ((await w.call('PUT', '/books/m/marks', { token: a, body: [null, { id: 'z', ts: 1 }] })).status !== 200) return 'null element';
    const big = n => [...Array(n)].map((_, i) => ({ id: 'b' + i, ts: 1, t: 'ب'.repeat(5000) }));
    const r = await w.call('PUT', '/books/m/marks', { token: a, body: big(250) }); if (r.status !== 413) return '2 MB: ' + r.status;
    let last;
    for (let k = 0; k < 12; k++) { await w.call('PUT', '/books/t' + k, { token: a, body: {} }); last = await w.call('PUT', `/books/t${k}/marks`, { token: a, body: [...Array(200)].map((_, i) => ({ id: 'x' + i, ts: 1, t: 'a'.repeat(5000) })) }) }
    if (last.status !== 413) return 'jami: ' + last.status;
  },
  async '/speak boshqalar uchun KV yozuv kvotasini yemaydi'() {
    const w = await world(); await w.user(1); const b = await w.user(2);
    for (let i = 0; i < 20; i++) await w.call('POST', '/speak', { token: b, body: { text: 'hello ' + i } });
    const n = w.kvPuts.filter(k => k.startsWith('tts:')).length; if (n) return n + ' ta yozildi';
  },
  async 'model javobida null bo‘lsa 500 bo‘lmaydi'() {
    const w = await world({ GEMINI_KEY: 'A'.repeat(39) }), a = await w.user(1); net.gemini = [{ i: 0, t: 'x' }, null];
    const r = await w.call('POST', '/translate', { token: a, body: { list: ['a'] } }); if (r.status !== 200) return 'status ' + r.status;
  },
  async 'javob sarlavhalari: nosniff va no-store, CORS faqat ruxsat etilganga'() {
    const w = await world(), r = await w.call('GET', '/', { headers: { origin: 'https://evil.example' } });
    if (r.headers.get('x-content-type-options') !== 'nosniff' || r.headers.get('cache-control') !== 'no-store') return 'sarlavha yo‘q';
    if (r.headers.get('access-control-allow-origin')) return 'begona originga CORS';
  },
  /* ---------- 1. Bir kishining yuklama joyi ---------- */
  async 'joy chegarasi: 413 va xabar, ega ozod, yopiq kitoblar ham sanaladi'() {
    const w = await world({ USER_SIZE: '1000' }), a = await w.user(1), b = await w.user(2);
    if ((await add(w, b, 'q1', epub(1, 600))).status !== 200) return 'birinchi';
    const r = await add(w, b, 'q2', epub(2, 600));
    if (r.status !== 413 || !/Sizning joyingiz to‘ldi: .* MB dan .* MB/.test(r.json.error)) return 'status ' + r.status + ' ' + r.json.error;
    if (w.db.prepare('SELECT COUNT(*) n FROM library').get().n !== 1 || [...w.kv.keys()].length !== 1) return 'rad etilgan fayl qoldi';
    for (const i of [1, 2]) if ((await add(w, a, 'o' + i, epub(i + 5, 900))).status !== 200) return 'ega cheklandi';
  },
  async 'joy chegarasi parallel yuklashda ham aylanib o‘tilmaydi; muqova ham sanaladi'() {
    const w = await world({ USER_SIZE: '1000' }); await w.user(1); const b = await w.user(2);
    for (let i = 0; i < 6; i++) await w.call('PUT', '/books/p' + i, { token: b, body: {} });
    const rs = await Promise.all([...Array(6)].map((_, i) => w.call('PUT', `/books/p${i}/file`, { token: b, raw: epub(i, 400) })));
    const sum = w.db.prepare('SELECT SUM(size) n FROM library').get().n; if (sum > 1000 || rs.filter(r => r.status === 413).length !== 4) return sum + ' ' + rs.map(r => r.status);
    const id = w.db.prepare('SELECT id FROM library').get().id;
    const c = await w.call('PUT', `/books/${id}/cover`, { token: b, raw: new Uint8Array(500) });
    if (c.status !== 200 || !c.json.full) return 'muqova ' + c.status;
    if (w.db.prepare('SELECT SUM(size) n FROM library').get().n !== 800 || [...w.kv.keys()].some(k => k.endsWith('/cover'))) return 'muqova chegaradan o‘tdi';
  },
  /* ---------- 2. Javondan o'chirish joyni bo'shatadi ---------- */
  async 'yopiq kitobni o‘chirish qator va fayllarni o‘chiradi; qayta yuklasa bo‘ladi'() {
    const w = await world({ USER_SIZE: '1000' }); await w.user(1); const b = await w.user(2);
    await add(w, b, 'y', epub(1, 900)); await w.call('PUT', '/books/y/cover', { token: b, raw: new Uint8Array(50) });
    await w.call('DELETE', '/books/y', { token: b });
    if (w.db.prepare('SELECT COUNT(*) n FROM library').get().n || w.kv.size) return 'qoldi: ' + [...w.kv.keys()];
    if ((await add(w, b, 'z', epub(2, 900))).status !== 200) return 'joy bo‘shamadi';
    await w.call('DELETE', '/books/z', { token: b }); if ((await add(w, b, 'y', epub(1, 900))).status !== 200) return 'qayta yuklanmadi';
    if ((await w.call('GET', '/books/y/file', { token: b })).status !== 200) return 'fayl yo‘q';
  },
  async 'boshqa odam javonida turgan yoki umumiy kitob o‘chirilmaydi'() {
    const w = await world(); await w.user(1); const b = await w.user(2), c = await w.user(3);
    await add(w, b, 's', epub(1)); w.db.prepare('UPDATE library SET hidden = 0 WHERE id = ?').run('s');
    await add(w, b, 't', epub(2)); w.db.prepare('UPDATE library SET hidden = 0 WHERE id = ?').run('t');
    await w.call('POST', '/library/s', { token: c }); await w.call('PUT', '/library/s', { token: b, body: { shared: false } });
    await w.call('DELETE', '/books/s', { token: b }); await w.call('DELETE', '/books/t', { token: b });
    if (w.db.prepare('SELECT COUNT(*) n FROM library').get().n !== 2) return 'qator o‘chdi';
    if ((await w.call('GET', '/books/s/file', { token: c })).status !== 200) return 'boshqaning kitobi buzildi';
    await w.call('DELETE', '/books/s', { token: c }); await w.call('DELETE', '/books/s', { token: c });
    await w.call('DELETE', '/books/s', { token: b });
    if (w.db.prepare("SELECT 1 x FROM library WHERE id = 's'").get()) return 'tayanuvchi yo‘q bo‘lganda ham qoldi';
  },
  async 'oldin o‘chirilib qolib ketgan yopiq yuklama joy kerak bo‘lganda bo‘shatiladi'() {
    const w = await world({ USER_SIZE: '1000' }); await w.user(1); const b = await w.user(2);
    await add(w, b, 'eski', epub(1, 900)); w.db.prepare('UPDATE books SET deleted = 1').run(); // avvalgi kod qoldirgan holat
    if ((await add(w, b, 'yangi', epub(2, 900))).status !== 200) return 'joy bo‘shatilmadi';
    if (w.db.prepare("SELECT 1 x FROM library WHERE id = 'eski'").get() || w.kv.size !== 1) return 'eski qoldi';
  },
  /* ---------- 3. Sayt egasi olib tashlashi ---------- */
  async 'ega olib tashlagani (hidden = 2): yuklagan qayta ulasha olmaydi, ega qaytaradi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), c = await w.user(3);
    await add(w, b, 'k', epub(1)); w.db.prepare('UPDATE library SET hidden = 0 WHERE id = ?').run('k');
    await w.call('POST', '/library/k', { token: c });
    const l = (await w.call('GET', '/library', { token: a })).json.books[0]; if (!l.can || l.mine) return 'ega belgisi';
    if ((await w.call('PUT', '/library/k', { token: c, body: { shared: false } })).status !== 403) return 'begona yopdi';
    await w.call('PUT', '/library/k', { token: a, body: { shared: false } });
    const hidden = () => w.db.prepare("SELECT hidden h FROM library WHERE id = 'k'").get()?.h;
    if (hidden() !== 2) return 'hidden ' + hidden();
    const r = await w.call('PUT', '/library/k', { token: b, body: { shared: true } });
    if (r.status !== 403 || r.json.error !== 'Bu kitob sayt egasi tomonidan olib tashlangan') return 'qayta ulashdi ' + r.status;
    await w.call('PUT', '/library/k', { token: b, body: { shared: false } }); if (hidden() !== 2) return 'yopish bilan 1 ga tushdi';
    if ((await w.call('DELETE', '/library/k', { token: b })).status !== 403 || hidden() !== 2) return 'DELETE bilan aylanib o‘tdi';
    if ((await w.call('GET', '/library', { token: b })).json.books.length) return 'ro‘yxatda ko‘rindi';
    if ((await w.call('POST', '/library/k', { token: c })).status !== 404) return 'olib bo‘ldi';
    if ((await w.call('GET', '/books/k/file', { token: b })).status !== 200) return 'yuklagan o‘qiy olmadi';
    if ((await w.call('GET', '/books/k/file', { token: c })).status !== 404) return 'boshqaga berildi';
    if ((await w.call('GET', '/books', { token: b })).json.books[0].shared) return 'shared = 1';
    await add(w, b, 'k2', epub(1)); if ((await w.call('PUT', '/library/k2', { token: b, body: { shared: true } })).status !== 403) return 'boshqa nom bilan ulashdi';
    await w.call('DELETE', '/books/k', { token: b }); if (hidden() !== 2) return 'javondan o‘chirish taqiqni o‘chirdi';
    if ((await w.call('PUT', '/library/k', { token: a, body: { shared: true } })).status !== 200 || hidden() !== 0) return 'qaytarilmadi';
    if ((await w.call('GET', '/books/k/file', { token: c })).status !== 200) return 'qaytgach ochilmadi';
    await w.call('DELETE', '/library/k', { token: a }); if (hidden() !== 2) return 'egasi DELETE: ' + hidden();
  },
  /* ---------- 4, 5. Bot ---------- */
  async 'botga yozilgan xabar egaga boradi: kunda 5 ta, uzunligi cheklangan, /start o‘zgarmagan'() {
    const w = await world(), a = await w.user(1); await w.user(2);
    const say_ = async (id, text) => { net.sent = []; await w.call('POST', '/bot', { headers: hook(w), body: { message: { text, from: { id, first_name: 'Vali', username: 'vali' }, chat: { id, type: 'private' } } } }); return net.sent };
    let s = await say_(2, 'Bu kitob meniki');
    if (s.length !== 2 || s[0].chat_id !== '1' || !/Vali @vali \(id 2\)\n\nBu kitob meniki/.test(s[0].text)) return 'uzatilmadi ' + JSON.stringify(s);
    if (s[1].chat_id !== 2 || s[1].text !== 'Xabaringiz sayt egasiga yetkazildi. Rahmat!') return 'javob';
    for (const t of ['/start', '/help', '/start abc', undefined]) { s = await say_(2, t); if (s.length !== 1 || !/^Kitob o‘qish uchun saytni oching/.test(s[0].text)) return 'buyruq: ' + t }
    s = await say_(1, 'o‘zimga'); if (s.length !== 1 || !/^Kitob o‘qish/.test(s[0].text)) return 'egasiga o‘zining xabari';
    s = await say_(9, 'x'.repeat(4000)); if (s[0].text.length > 1100) return 'uzun';
    for (let i = 0; i < 4; i++) await say_(2, 'yana');
    s = await say_(2, 'oltinchi'); if (s.length !== 1 || !/Ertaga/.test(s[0].text)) return 'chegara ' + JSON.stringify(s);
    net.tgSend = { ok: false, description: 'blocked' }; s = await say_(3, 'salom'); net.tgSend = { ok: true };
    if (!/yetkazilmadi/.test(s[1].text)) return 'xato yashirildi';
  },
  async 'kirish: ogohlantirish bor; "Ha" ikki marta (oldin va keyin check) eskirgan demaydi'() {
    const w = await world(); const s = (await w.call('POST', '/auth/start')).json, id = s.link.split('=')[1];
    const from = { id: 5, first_name: 'u' }, chat = { id: 5, type: 'private' };
    const send = async body => { net.sent = []; await w.call('POST', '/bot', { headers: hook(w), body }); return net.sent };
    const tap = (f = from) => send({ callback_query: { id: 'q', data: 'ok:' + id, from: f, message: { message_id: 1, chat: { id: f.id, type: 'private' } } } });
    const ask = await send({ message: { text: '/start ' + id, from, chat } });
    if (!ask[0].text.includes('Agar bu havolani sizga boshqa odam yuborgan bo‘lsa, bosmang: u sizning hisobingizga kirib oladi.') || ask[0].reply_markup.inline_keyboard[0][0].text !== 'Ha, kiraman') return 'matn';
    const ok = async () => (await tap()).find(x => x.method === 'editMessageText').text.startsWith('✅');
    if (!await ok() || !await ok()) return 'ikkinchi bosish';
    if (!(await w.call('POST', '/auth/check', { body: { poll: s.poll } })).json.token) return 'kirmadi';
    if (!await ok()) return 'kirgandan keyin bosish';
    const again = (await w.call('POST', '/auth/check', { body: { poll: s.poll } })).json.token; // birinchi javob yo'qolgan telefon
    if (!again || (await w.call('GET', '/me', { token: again })).status !== 200) return 'javob yo‘qolsa qayta bermadi';
    if ((await w.call('POST', '/auth/check', { body: { poll: 'x' + id } })).status !== 410) return 'belgi bilan kirdi';
    if ((await tap({ id: 6, first_name: 'v' })).find(x => x.method === 'editMessageText').text.startsWith('✅')) return 'begonaga ✅';
    if (!(await send({ message: { text: '/start ' + id, from: { id: 6, first_name: 'v' }, chat: { id: 6, type: 'private' } } }))[0].text.includes('eskirgan')) return 'begona /start';
    const key = m => /^https:\/\/sarvaraq\.uz\/#kir=([0-9a-f]{64})$/.exec(m?.reply_markup?.inline_keyboard[0][0].url)?.[1];
    const who = async k => { const t = (await w.call('POST', '/auth/check', { body: { poll: k } })).json.token; return t && (await w.call('GET', '/me', { token: t })).json.user.name };
    const re = (await send({ message: { text: '/start ' + id, from, chat } }))[0]; if (!re.text.startsWith('✅') || await who(key(re)) !== 'u') return 'START ikkinchi marta';
    const ed = (await tap()).find(x => x.method === 'editMessageText'), k = key(ed); if (await who(k) !== 'u') return 'tasdiqdan keyingi tugma';
    const bare = (await send({ message: { text: '/start', from: { id: 7, first_name: 'yangi' }, chat: { id: 7, type: 'private' } } }))[0]; if (await who(key(bare)) !== 'yangi') return 'oddiy /start tugmasi';
    if ((await tap({ id: 6, first_name: 'v' })).find(x => x.method === 'editMessageText').reply_markup) return 'begonaga tugma';
    const t = (await w.call('POST', '/auth/check', { body: { poll: k } })).json.token; await w.call('POST', '/auth/logout-all', { token: t });
    if ((await w.call('POST', '/auth/check', { body: { poll: k } })).status !== 410) return 'hamma joydan chiqqach ham kirdi';
    w.db.prepare('UPDATE logins SET expires = 1').run(); if ((await w.call('POST', '/auth/check', { body: { poll: key(bare) } })).status !== 410) return 'muddati o‘tgan';
  },
  /* ---------- 6. Gemini ovozi ---------- */
  /* ---------- Umumiy kalit ---------- */
  async 'kalitsiz yangi hisob: tarjima, tushuntirish va ovoz egasining kaliti bilan; kalit javobda yo‘q'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), OWN = 'O'.repeat(39), seen = [];
    if ((await w.call('GET', '/me', { token: b })).json.literary) return 'egada kalit yo‘q, literary bo‘lmasligi kerak';
    if ((await w.call('POST', '/translate', { token: b, body: { list: ['x'] } })).status !== 501) return 'kalitsiz saytda 501';
    await w.call('PUT', '/key', { token: a, body: { key: OWN } });
    const me = await w.call('GET', '/me', { token: b }); seen.push(me);
    if (!me.json.literary || me.json.own) return 'profil ' + JSON.stringify(me.json);
    net.calls = []; net.gemini = [{ i: 0, t: 'salom', p: [] }];
    let r = await w.call('POST', '/translate', { token: b, body: { list: ['hello'] } }); seen.push(r); if (r.json.list?.[0] !== 'salom') return 'tarjima ' + r.status;
    net.gemini = { meaning: 'm', link: '', words: [] };
    r = await w.call('POST', '/explain', { token: b, body: { passage: 'x' } }); seen.push(r); if (r.json.meaning !== 'm') return 'tushuntirish ' + r.status;
    r = await w.call('POST', '/voice', { token: b, body: { text: 'brand new' } }); seen.push(r); if (r.status !== 200) return 'ovoz ' + r.status;
    await Promise.all(w.waits);
    if (net.calls.some(x => x.key !== OWN)) return 'boshqa kalit';
    const { createHash } = await import('node:crypto');
    if (!w.kv.has('gv:' + createHash('sha256').update('gv1:brand new').digest('hex'))) return 'ovoz kesh kaliti o‘zgardi';
    if (seen.some(x => new TextDecoder().decode(x.buf).includes(OWN) || JSON.stringify([...x.headers]).includes(OWN))) return 'kalit javobda';
    if (w.db.prepare('SELECT why FROM keylog').all().some(x => x.why.includes(OWN))) return 'kalit kundalikda';
  },
  async 'GEMINI_KEY zaxirasi ham hammaga umumiy kalit bo‘ladi'() {
    const w = await world({ GEMINI_KEY: 'R'.repeat(39) }), a = await w.user(1), b = await w.user(2); net.gemini = [{ i: 0, t: 'salom' }];
    if (!(await w.call('GET', '/me', { token: b })).json.literary) return 'literary';
    net.calls = []; for (const t of [a, b]) if ((await w.call('POST', '/translate', { token: t, body: { list: ['a'] } })).status !== 200) return 'tarjima';
    if (net.calls.some(x => x.key !== 'R'.repeat(39))) return 'boshqa kalit';
  },
  async 'o‘z kaliti birinchi; limiti tugasa yoki yaroqsiz bo‘lsa egasiniki'() {
    const w = await world(), a = await w.user(1), OWN = 'O'.repeat(39);
    await w.call('PUT', '/key', { token: a, body: { key: OWN } });
    for (const [i, status] of [429, 400].entries()) {
      const b = await w.user(10 + i), MINE = String(i).repeat(39); await w.call('PUT', '/key', { token: b, body: { key: MINE } });
      net.calls = []; net.gemini = [{ i: 0, t: 'o‘z' }];
      await w.call('POST', '/translate', { token: b, body: { list: ['one'] } });
      if (net.calls.some(x => x.key !== MINE)) return 'o‘z kaliti ishlatilmadi';
      if (w.db.prepare('SELECT COUNT(*) n FROM usage').get().n && !i) return 'o‘z kaliti sanaldi';
      net.fail = { [MINE]: status }; net.calls = [];
      let r = await w.call('POST', '/translate', { token: b, body: { list: ['two' + i] } });
      if (r.status !== 200 || !net.calls.some(x => x.key === OWN)) { net.fail = {}; return status + ' tarjima ' + r.status }
      net.gemini = { meaning: 'm', link: '', words: [] };
      r = await w.call('POST', '/explain', { token: b, body: { passage: 'p' + i } }); if (r.status !== 200) { net.fail = {}; return status + ' tushuntirish ' + r.status }
      r = await w.call('POST', '/voice', { token: b, body: { text: 'voice ' + i } }); net.fail = {}; if (r.status !== 200) return status + ' ovoz ' + r.status + JSON.stringify(r.json);
    }
  },
  async 'kunlik chegara har odamga va umumiy; tayyor javob chegaradan keyin ham beriladi; ega cheklanmaydi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), c = await w.user(3), OWN = 'O'.repeat(39), day = Math.floor(Date.now() / 86400e3);
    await w.call('PUT', '/key', { token: a, body: { key: OWN } });
    await add(w, a, 'pub', epub(1)); await w.call('PUT', '/library/pub', { token: a, body: { shared: true } });
    const set = (user, n) => w.db.prepare('INSERT OR REPLACE INTO usage (user, day, n) VALUES (?, ?, ?)').run(user, day, n);
    const tr = (t, text) => w.call('POST', '/translate', { token: t, body: { id: 'pub', list: [text] } }), ex = (t, x) => w.call('POST', '/explain', { token: t, body: { passage: x } }), vo = (t, x) => w.call('POST', '/voice', { token: t, body: { text: x } });
    net.gemini = [{ i: 0, t: 'salom' }]; await tr(b, 'cached'); net.gemini = { meaning: 'm', link: '', words: [] }; await ex(b, 'cached'); await vo(b, 'cached'); await Promise.all(w.waits);
    for (const [kind, n] of [['t', 150], ['e', 30], ['g', 40]]) set('2#' + kind, n);
    net.calls = [];
    for (const [name, r] of [['tarjima', await tr(b, 'new')], ['tushuntirish', await ex(b, 'new')], ['ovoz', await vo(b, 'new')]]) if (r.status !== 429 || r.json.code !== 'cap' || !/kalitingizni qo‘shing/.test(r.json.error)) return name + ' ' + r.status + JSON.stringify(r.json);
    if (net.calls.some(x => !x.url.includes('pageSize'))) return 'chegaradan keyin Google’ga so‘rov';
    if ((await tr(b, 'cached')).json.list?.[0] !== 'salom' || (await ex(b, 'cached')).status !== 200 || (await vo(b, 'cached')).status !== 200) return 'tayyor javob berilmadi';
    const mixed = await w.call('POST', '/translate', { token: b, body: { id: 'pub', list: ['cached', 'new'] } }); if (mixed.status !== 200 || mixed.json.list[0] !== 'salom' || mixed.json.list[1] !== null) return 'aralash ' + mixed.status;
    if (w.db.prepare("SELECT n FROM usage WHERE user = '*#t'").get().n !== 1) return 'chegaradagi odam umumiy hisobni oshirdi';
    net.gemini = [{ i: 0, t: 'x' }]; if ((await tr(c, 'other')).status !== 200) return 'boshqa odamning o‘z chegarasi bor';
    set('*#t', 1000); const r = await tr(c, 'global'); if (r.status !== 429 || r.json.code !== 'cap') return 'umumiy chegara ' + r.status;
    if ((await tr(a, 'owner')).status !== 200 || (await vo(a, 'owner voice')).status !== 200) return 'ega cheklandi';
    // o'z kaliti bor odam ham chegarasiz
    await w.call('PUT', '/key', { token: b, body: { key: 'B'.repeat(39) } }); if ((await tr(b, 'with own key')).status !== 200) return 'o‘z kaliti bilan';
  },
  async 'egasining kaliti limitga urilsa: code busy, kalit ko‘rinmaydi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), OWN = 'Q'.repeat(39);
    await w.call('PUT', '/key', { token: a, body: { key: OWN } }); net.fail = { [OWN]: 429 };
    const out = [await w.call('POST', '/translate', { token: b, body: { list: ['x'] } }), await w.call('POST', '/explain', { token: b, body: { passage: 'x' } }), await w.call('POST', '/voice', { token: b, body: { text: 'x y' } })];
    net.fail = {};
    for (const r of out) if (r.status !== 429 || r.json.code !== 'busy' || r.json.error.includes(OWN)) return r.status + JSON.stringify(r.json);
    if (w.db.prepare('SELECT why FROM keylog').all().some(x => x.why.includes(OWN))) return 'kalit kundalikda';
  },
  /* ---------- Sayt egasining ro'yxati ---------- */
  async 'ega barcha yuklangan kitoblarni ko‘radi va ochadi; boshqalarga bu yo‘l yopiq'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), c = await w.user(3);
    net.sent = []; await add(w, b, 'priv', epub(1)); await add(w, b, 'pub', epub(2)); await add(w, a, 'mine', epub(3)); await Promise.all(w.waits);
    if (net.sent.length !== 2 || net.sent.some(m => m.chat_id !== '1') || !/^Yangi kitob yuklandi: priv — u2/.test(net.sent[0].text)) return 'xabar ' + JSON.stringify(net.sent);
    await w.call('PUT', '/books/priv/cover', { token: b, raw: new Uint8Array([1, 2, 3]), headers: { 'content-type': 'image/png' } });
    w.db.prepare('UPDATE library SET hidden = 0 WHERE id = ?').run('pub'); await w.call('POST', '/library/pub', { token: c });
    const l = (await w.call('GET', '/admin/books', { token: a })).json;
    if (l.total !== 3 || l.books.length !== 3 || l.more) return 'ro‘yxat ' + JSON.stringify(l);
    const by = Object.fromEntries(l.books.map(x => [x.id, x]));
    if (by.priv.state !== 'private' || by.pub.state !== 'shared' || by.pub.shelves !== 2 || by.priv.name !== 'u2' || !by.mine.mine || by.priv.mine) return 'maydonlar ' + JSON.stringify(l);
    for (const part of ['file', 'cover']) {
      if ((await w.call('GET', `/admin/books/priv/${part}`, { token: a })).status !== 200) return 'ega ' + part;
      for (const t of [b, c]) if ((await w.call('GET', `/admin/books/priv/${part}`, { token: t })).status !== 403) return 'boshqaga ' + part;
    }
    if ((await w.call('GET', '/admin/books', { token: c })).status !== 403 || (await w.call('GET', '/admin/books', {})).status !== 401) return 'ro‘yxat ochiq';
    // C1 o'zgarmagan: nomni bilgan begona ham, egasining oddiy yo'li ham yopiq kitobni bermaydi
    for (const t of [c, a]) { await w.call('PUT', '/books/priv', { token: t, body: { title: 'x' } }); if ((await w.call('GET', '/books/priv/file', { token: t })).status === 200) return '/books orqali berildi' }
    if ((await w.call('POST', '/library/priv', { token: c })).status !== 404) return 'yopiq kitob olindi';
  },
  async 'ega kitob faylini tozalangan nusxaga almashtiradi; asl nusxa zaxirada, boshqalarga yopiq'() {
    const w = await world(), a = await w.user(1), b = await w.user(2);
    await add(w, a, 'mine', epub(1)); const put = (t, raw, id = 'mine') => w.call('PUT', `/admin/books/${id}/file`, { token: t, raw });
    const hash = w.db.prepare('SELECT hash FROM library WHERE id = ?').get('mine').hash;
    if ((await put(b, epub(2))).status !== 403) return 'begona almashtirdi';
    if ((await put(a, new Uint8Array([1, 2, 3, 4]))).status !== 400) return 'EPUB emas';
    if ((await put(a, epub(2), 'yoq')).status !== 404) return 'yo‘q kitob';
    for (const n of [2, 3]) { const r = await put(a, epub(n)); if (r.status !== 200) return 'almashmadi ' + r.status }
    const r = w.db.prepare('SELECT hash, size FROM library WHERE id = ?').get('mine');
    if (r.hash !== hash || r.size !== epub(3).byteLength) return 'yozuv ' + JSON.stringify(r);
    if ((await w.call('PUT', '/books/mine/file', { token: a, raw: epub(1) })).status !== 200) return 'asl faylni qayta yuklash';
    if ((await w.call('GET', '/admin/books/mine/file', { token: a })).status !== 200) return 'o‘qilmadi';
  },
  async 'umumiy kutubxona faqat egaga: kim yuklagan, kim qancha o‘qigan; hammaga faqat ega ochadi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), c = await w.user(3);
    await add(w, a, 'mine', epub(1)); await add(w, b, 'theirs', epub(2)); await add(w, b, 'gutenberg:5', epub(3));
    if ((await w.call('PUT', '/library/theirs', { token: b, body: { shared: true } })).status !== 403) return 'oddiy odam ochdi';
    if ((await w.call('GET', '/library', { token: c })).json.books.length) return 'yopiq kitob ko‘rindi';
    if ((await w.call('PUT', '/library/mine', { token: a, body: { shared: true } })).status !== 200) return 'ega ocholmadi';
    const l = (await w.call('GET', '/library', { token: c })).json; if (l.books.length !== 1 || l.books[0].id !== 'mine' || /readers|u1/.test(JSON.stringify(l))) return 'ochilgani ' + JSON.stringify(l);
    await w.call('POST', '/library/mine', { token: c }); await w.call('PUT', '/books/mine/pos', { token: c, body: { n: 1, pct: 40, last: Date.now() + 9 } });
    await w.call('PUT', '/books/mine/marks', { token: c, body: [{ id: 'm', ts: 1, c: 'o', t: 'maxfiy-belgi' }] });
    const r = await w.call('GET', '/admin/books', { token: a }), m = r.json.books.find(x => x.id === 'mine');
    if (m.shelves !== 2 || m.readers.length !== 2 || m.readers[0].name !== 'u3' || m.readers[0].pct !== 40 || !m.readers[0].last) return 'o‘quvchilar ' + JSON.stringify(m);
    if (/maxfiy-belgi/.test(JSON.stringify(r.json))) return 'belgi chiqdi';
    const ids = async k => (await w.call('GET', '/admin/books?kind=' + k, { token: a })).json.books.map(x => x.id).sort().join();
    if (await ids('up') !== 'mine,theirs' || await ids('cat') !== 'gutenberg:5') return 'filtr ' + await ids('up') + ' ' + await ids('cat');
    const u = (await w.call('POST', '/admin/users', { token: a, body: {} })).json.users.find(x => x.name === 'u3'); if (u.list.length !== 1 || u.list[0].title !== 'mine' || u.list[0].pct !== 40) return 'odam ro‘yxati ' + JSON.stringify(u);
    w.db.prepare('UPDATE users SET kat = 0 WHERE id = ?').run('3');
    if ((await w.call('GET', '/library', { token: c })).json.books.length || (await w.call('POST', '/library/mine', { token: c })).status !== 403) return 'yopilgan odamga ochiq';
    if ((await w.call('GET', '/books/mine/file', { token: c })).status !== 200) return 'javonidagi o‘qilmay qoldi';
  },
  async 'ro‘yxatdan olib tashlash va qaytarish: yopiq kitob hammaga ochilib qolmaydi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), state = async id => (await w.call('GET', '/admin/books', { token: a })).json.books.find(x => x.id === id)?.state;
    await add(w, b, 'priv', epub(1)); await add(w, b, 'pub', epub(2)); w.db.prepare('UPDATE library SET hidden = 0 WHERE id = ?').run('pub');
    for (const [id, was] of [['priv', 'private'], ['pub', 'shared']]) {
      await w.call('PUT', '/library/' + id, { token: a, body: { shared: false } }); if (await state(id) !== 'down') return id + ' olinmadi';
      if ((await w.call('PUT', '/library/' + id, { token: b, body: { shared: true } })).status !== 403) return 'yuklagan qayta ulashdi';
      await w.call('PUT', '/library/' + id, { token: b, body: { shared: false } }); if (await state(id) !== 'down') return 'yuklagan taqiqni oldi';
      if ((await w.call('DELETE', '/library/' + id, { token: b })).status !== 403) return 'yuklagan o‘chirdi';
      await w.call('PUT', '/library/' + id, { token: a, body: { shared: true } }); if (await state(id) !== was) return id + ' qaytgach ' + await state(id);
    }
    if ((await w.call('PUT', '/library/priv', { token: a, body: { shared: true } })).status !== 403) return 'ega begona yopiq kitobni ochdi';
  },
  async 'ro‘yxat sahifalanadi; o‘chirilgan hisob va taqiq belgilari'() {
    const w = await world(), a = await w.user(1), b = await w.user(2);
    const put = w.db.prepare('INSERT INTO library (id, title, size, hash, user, created, hidden) VALUES (?, ?, ?, ?, ?, ?, ?)');
    for (let i = 0; i < 45; i++) put.run('k' + i, 'k' + i, 10, 'h' + i, '', i, 1);
    put.run('down:abc', '', 0, 'z', '', 99, 2);
    w.log.length = 0; const p0 = (await w.call('GET', '/admin/books', { token: a })).json, q = w.log.filter(s => /AS n FROM books WHERE deleted = 0 AND id IN/.test(s)).length;
    const p1 = (await w.call('GET', '/admin/books?page=1', { token: a })).json;
    if (p0.total !== 45 || p0.books.length !== 40 || !p0.more || p1.books.length !== 5 || p1.more || p0.books[0].id !== 'k44' || p0.books[0].name !== '') return 'sahifa';
    if (q !== 1) return 'javonlar soni ' + q + ' so‘rovda';
  },
  async 'admin yo‘llari: oddiy foydalanuvchiga 403, kirmaganga 401'() {
    const w = await world(), a = await w.user(1), b = await w.user(2);
    for (const [m, path] of [['GET', '/admin/books'], ['GET', '/admin/books/x/file'], ['POST', '/admin/users'], ['GET', '/admin/stats'], ['GET', '/admin/space'], ['GET', '/admin/nima']]) {
      const o = { body: m === 'POST' ? {} : undefined };
      if ((await w.call(m, path, { ...o, token: b })).status !== 403) return '403: ' + path;
      if ((await w.call(m, path, o)).status !== 401) return '401: ' + path;
    }
    if ((await w.call('GET', '/admin/stats', { token: a })).status !== 200 || (await w.call('POST', '/admin/users', { token: a, body: {} })).status !== 200) return 'ega';
  },
  async 'foydalanuvchilar: maydonlar, sahifalash, qidiruv, saralash; maxfiy narsa chiqmaydi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), day = Math.floor(Date.now() / 86400e3), OWN = 'K'.repeat(39);
    await w.call('PUT', '/key', { token: b, body: { key: OWN } }); await add(w, b, 'sirli-kitob', epub(1, 500));
    await w.call('PUT', '/books/sirli-kitob/marks', { token: b, body: [{ id: 'm', ts: 1, c: 'o', t: 'maxfiy-belgi' }, { id: 'n', ts: 1, del: 1 }] });
    w.db.prepare('INSERT INTO usage (user, day, n) VALUES (?, ?, ?)').run('2#t', day, 7);
    const ins = w.db.prepare('INSERT INTO users (id, name, username, created, seen) VALUES (?, ?, ?, ?, ?)');
    for (let i = 0; i < 40; i++) ins.run('x' + i, 'Odam ' + i, 'odam' + i, 10 + i, i === 0 ? 9e12 : null);
    const get = async body => (await w.call('POST', '/admin/users', { token: a, body }));
    const p0 = await get({}), p1 = await get({ page: 1 });
    if (p0.json.users.length !== 30 || !p0.json.more || p1.json.users.length !== 12 || p1.json.more || !p0.json.tracked) return 'sahifa ' + p0.json.users.length + ' ' + p1.json.users.length;
    const u = p0.json.users.find(x => x.name === 'u2');
    if (!u || u.books !== 1 || u.marks !== 1 || u.uploads !== 1 || u.size !== 500 || u.key !== true || u.used.t !== 7 || u.used.e !== 0) return 'maydonlar ' + JSON.stringify(u);
    const text = new TextDecoder().decode(p0.buf); if (text.includes(OWN) || /maxfiy-belgi|"id"/.test(text)) return 'maxfiy narsa chiqdi';
    if ((await get({ sort: 'active' })).json.users[0].name !== 'Odam 0') return 'faollik bo‘yicha';
    if ((await get({ q: '@odam7' })).json.users.length !== 1 || (await get({ q: 'u2' })).json.users.length !== 1 || (await get({ q: '%' })).json.users.length !== 0) return 'qidiruv';
  },
  async 'statistika sonlari'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), c = await w.user(3), now = Date.now(), D = 86400e3, day = Math.floor((now + 5 * 3600e3) / D), utc = Math.floor(now / D);
    w.db.prepare('UPDATE users SET created = ? WHERE id = ?').run(now, '2'); w.db.prepare('UPDATE users SET created = ? WHERE id = ?').run(now - 5 * D, '3'); w.db.prepare('UPDATE users SET created = ? WHERE id = ?').run(now - 100 * D, '1');
    await add(w, a, 'pub', epub(1, 300)); await add(w, a, 'priv', epub(2, 200)); await add(w, b, 'gone', epub(3, 100)); await w.call('PUT', '/library/pub', { token: a, body: { shared: true } });
    await w.call('POST', '/library/pub', { token: c }); await w.call('PUT', '/library/gone', { token: a, body: { shared: false } });
    for (const [u, d, n] of [['*#t', utc, 12], ['*#t', utc - 3, 5], ['*#t', utc - 9, 99], ['*#g', utc, 2]]) w.db.prepare('INSERT INTO usage (user, day, n) VALUES (?, ?, ?)').run(u, d, n);
    await Promise.all(w.waits);
    w.db.prepare('INSERT INTO daily (day, user) VALUES (?, ?)').run(day - 3, '3');
    const s = (await w.call('GET', '/admin/stats', { token: a })).json;
    if (s.users.total !== 3 || s.users.d1 !== 1 || s.users.d7 !== 2 || s.users.d30 !== 2) return 'users ' + JSON.stringify(s.users);
    if (s.active.d1 !== 3 || s.active.d30 !== 3) return 'faol ' + JSON.stringify(s.active);
    if (s.days.length !== 30 || s.days[29].active !== 3 || s.days[29].new !== 1 || s.days[26].active !== 1 || s.days[0].active !== null) return 'kunlar ' + JSON.stringify(s.days.slice(25));
    if (s.library.shared !== 1 || s.library.private !== 1 || s.library.down !== 1 || s.library.size !== 600) return 'kutubxona ' + JSON.stringify(s.library);
    if (s.top[0].title !== 'pub' || s.top[0].shelves !== 2) return 'top ' + JSON.stringify(s.top);
    if (s.gemini.t.today !== 12 || s.gemini.t.week !== 17 || s.gemini.g.today !== 2 || s.gemini.t.max !== 1000) return 'gemini ' + JSON.stringify(s.gemini);
    w.log.length = 0; const s2 = (await w.call('GET', '/admin/stats', { token: a })).json; if (s2.at !== s.at || w.log.some(q => /FROM daily|FROM library/.test(q))) return 'kesh ishlamadi';
    w.db.prepare('INSERT INTO voice (hash, bytes, at) VALUES (?, ?, ?)').run('h1', 50, 1);
    const j = (await w.call('GET', '/admin/space', { token: a })).json; // band joy: kitoblar + ovoz
    if (j.library.size !== 600 || j.library.n !== 3 || j.voice.size !== 50 || j.voice.n !== 1 || j.used !== 650 || j.by.reduce((a, r) => a + r.size, 0) !== 600 || j.by.reduce((a, r) => a + r.n, 0) !== 3 || j.max !== 1024 ** 3 || j.r2 || j.db.max !== 500 * 1024 * 1024) return 'band joy ' + JSON.stringify(j);
    w.log.length = 0; const j2 = (await w.call('GET', '/admin/space', { token: a })).json; if (j2.at !== j.at || w.log.some(q => /FROM voice/.test(q))) return 'band joy keshi';
  },
  async 'faollik yozuvi soatiga bir marta; ustun va jadval bo‘lmasa ham sayt ishlaydi'() {
    const w = await world(), a = await w.user(1), n = re => w.log.filter(q => re.test(q)).length;
    w.log.length = 0; for (let i = 0; i < 20; i++) await w.call('GET', '/me', { token: a }); await Promise.all(w.waits);
    if (n(/UPDATE users SET seen/) !== 1 || n(/INSERT OR IGNORE INTO daily/) !== 1) return 'yozuv ' + n(/UPDATE users SET seen/);
    const o = await world(), x = await o.user(1), y = await o.user(2); o.db.exec('DROP TABLE daily; DROP INDEX users_seen; ALTER TABLE users DROP COLUMN seen');
    const o2 = await world(); o2.db.exec('DROP TABLE daily; DROP INDEX users_seen; ALTER TABLE users DROP COLUMN seen');
    const z = await o2.user(1), q = await o2.user(2);
    for (const [wd, own, other] of [[o, x, y], [o2, z, q]]) {
      if ((await wd.call('GET', '/me', { token: other })).status !== 200) return 'oddiy so‘rov';
      const s = await wd.call('GET', '/admin/stats', { token: own }); if (s.status !== 200 || s.json.active !== null || s.json.since !== null || s.json.days[29].active !== null) return 'statistika ' + s.status + JSON.stringify(s.json).slice(0, 200);
      const u = await wd.call('POST', '/admin/users', { token: own, body: { sort: 'active' } }); if (u.status !== 200 || u.json.tracked || u.json.users.length !== 2) return 'foydalanuvchilar ' + u.status;
      if ((await wd.call('DELETE', '/account', { token: other })).status !== 200) return 'hisob o‘chirish';
    }
  },
  async 'saytdagi vaqt: yig‘iladi, ikki qurilmada ikki marta sanalmaydi, egasiga ko‘rinadi, jadvalsiz ham ishlaydi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), T = (t, body) => w.call('POST', '/time', { token: t, body }), real = Date.now;
    const users = async body => (await w.call('POST', '/admin/users', { token: a, body: body || {} })).json;
    if ((await T(undefined, { s: 5 })).status !== 401) return 'kirmagan';
    try {
      let now = real(); const noon = Math.floor(now / 86400e3) * 86400e3 + 6 * 3600e3; now = noon; Date.now = () => now;
      w.db.prepare('UPDATE sessions SET expires = ?').run(now + 9e9);
      await T(b, { s: 20, r: 50 }); now += 120e3; await T(b, { s: 120, r: 60 }); await T(b, { s: 120, r: 120 }); // oxirgisi: ikkinchi qurilma, shu zahoti
      await T(b, { s: 'x' }); await T(b, { s: -5 });
      let u = (await users()).users.find(x => x.name === 'u2'); if (u.time.total !== 142 || u.time.d1 !== 142 || u.time.read !== 82 || !u.time.on || u.seen < now) return 'yig‘indi ' + JSON.stringify(u.time);
      w.db.prepare('INSERT INTO spent (user, day, sec, read, at) VALUES (?, ?, ?, ?, ?)').run('2', Math.floor((now + 5 * 3600e3) / 86400e3) - 10, 600, 0, 1);
      now += 600e3; const l = await users({ sort: 'time' }); u = l.users[0]; if (u.name !== 'u2' || u.time.total !== 742 || u.time.d7 !== 142 || u.time.on || l.online !== 0 || l.users[1].time.total !== 0) return 'saralash ' + JSON.stringify(l.users.map(x => x.time));
      const s = (await w.call('GET', '/admin/stats', { token: a })).json; if (s.time.d1 !== 142 || s.time.d30 !== 742 || s.days[29].min !== 2 || s.days[19].min !== 10 || s.days[18].min !== null) return 'statistika ' + JSON.stringify(s.time);
    } finally { Date.now = real }
    await w.call('DELETE', '/account', { token: b }); if (w.db.prepare("SELECT COUNT(*) AS n FROM spent WHERE user = '2'").get().n) return 'hisob bilan o‘chmadi';
    const o = await world(), x = await o.user(1); o.db.exec('DROP TABLE spent');
    if ((await o.call('POST', '/time', { token: x, body: { s: 9 } })).status !== 200) return 'jadvalsiz yozuv';
    const q = await o.call('POST', '/admin/users', { token: x, body: { sort: 'time' } }), z = await o.call('GET', '/admin/stats', { token: x });
    if (q.status !== 200 || q.json.users[0].time !== null || !q.json.tracked || z.status !== 200 || z.json.time !== null) return 'jadvalsiz ' + q.status + z.status;
  },
  /* ---------- 7. Hisob ---------- */
  async 'barcha qurilmalardan chiqish'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), b2 = await w.user(2);
    if ((await w.call('POST', '/auth/logout-all', { token: b })).status !== 200) return 'so‘rov';
    for (const t of [b, b2]) if ((await w.call('GET', '/me', { token: t })).status !== 401) return 'sessiya qoldi';
    if ((await w.call('GET', '/me', { token: a })).status !== 200) return 'boshqaniki o‘chdi';
  },
  async 'hisobni o‘chirish: shaxsiy narsalar o‘chadi, boshqalar o‘qiyotgani qoladi, ega o‘chmaydi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), c = await w.user(3);
    if ((await w.call('DELETE', '/account', { token: a })).status !== 403) return 'ega o‘chdi';
    if ((await w.call('DELETE', '/account', {})).status !== 401) return 'kirmagan';
    await w.call('PUT', '/key', { token: b, body: { key: 'B'.repeat(39) } });
    for (const [i, id] of ['priv', 'used', 'lonely', 'down'].entries()) { await add(w, b, id, epub(i)); await w.call('PUT', `/books/${id}/cover`, { token: b, raw: new Uint8Array(9) }); if (id !== 'priv') w.db.prepare('UPDATE library SET hidden = 0 WHERE id = ?').run(id) }
    await w.call('POST', '/library/used', { token: c }); await w.call('PUT', '/library/down', { token: a, body: { shared: false } });
    await w.call('PUT', '/books/priv/marks', { token: b, body: [{ id: 'm', ts: 1, c: 'o' }] });
    await w.call('POST', '/log', { token: b, body: { why: 'x' } }); await w.call('POST', '/speak', { token: b, body: { text: 'hello' } });
    const r = await w.call('DELETE', '/account', { token: b }); if (r.status !== 200 || r.json.more) return 'javob ' + r.status + JSON.stringify(r.json);
    for (const [t, col] of [['users', 'id'], ['sessions', 'user'], ['keys', 'user'], ['books', 'user'], ['usage', 'user'], ['keylog', 'user'], ['library', 'user'], ['logins', 'user']])
      if (w.db.prepare(`SELECT COUNT(*) n FROM ${t} WHERE ${col} = '2' OR ${col} LIKE '2#%'`).get().n) return t + ' da qoldi';
    const rows = w.db.prepare('SELECT id, user, hidden, title, size FROM library ORDER BY id').all();
    if (rows.length !== 2 || rows[1].id !== 'used' || rows[1].user !== '' || rows[1].hidden !== 0) return 'kutubxona ' + JSON.stringify(rows);
    if (!rows[0].id.startsWith('down:') || rows[0].title || rows[0].size) return 'taqiq izi ' + JSON.stringify(rows[0]);
    if (w.kv.size !== 2) return 'fayllar: ' + w.kv.size;
    if ((await w.call('GET', '/books/used/file', { token: c })).status !== 200) return 'boshqaning kitobi buzildi';
    if ((await w.call('GET', '/me', { token: b })).status !== 401) return 'sessiya';
    const b2 = await w.user(2); await add(w, b2, 'again', epub(3));
    if ((await w.call('PUT', '/library/again', { token: b2, body: { shared: true } })).status !== 403) return 'taqiq unutildi';
    // egasiz qolgan kitob: ega olib tashlay oladi, oxirgi o‘quvchi yopiqini o‘chirsa joy bo‘shaydi
    await w.call('PUT', '/library/used', { token: a, body: { shared: false } });
    if (w.db.prepare("SELECT hidden h FROM library WHERE id = 'used'").get().h !== 2) return 'egasiz kitob';
  },
  async 'hisobni o‘chirish bo‘lib bajariladi (bitta so‘rovda xizmat murojaatlari cheklangan)'() {
    const w = await world(); await w.user(1); const b = await w.user(2);
    for (let i = 0; i < 12; i++) await add(w, b, 'n' + i, epub(i));
    let calls = 0, r, worst = 0;
    do { w.log.length = 0; let kvN = 0; const d = w.env.FILES.delete; w.env.FILES.delete = async k => { kvN++; return d(k) };
      r = await w.call('DELETE', '/account', { token: b }); w.env.FILES.delete = d; worst = Math.max(worst, kvN + w.log.length); calls++ } while (r.json?.more && calls < 9);
    if (r.status !== 200 || calls !== 3) return r.status + ' ' + calls;
    if (worst > 50) return 'bitta so‘rovda ' + worst + ' murojaat';
    if (w.db.prepare('SELECT COUNT(*) n FROM library').get().n || w.kv.size) return 'qoldi';
  },
  /* ---------- Katalog: Project Gutenberg ---------- */
  async 'gutenberg: kirgan odam oladi; yo‘q bo‘lsa keyingi turi, katta bo‘lsa rasmsizi; xatolar'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), real = globalThis.fetch;
    let seen = [], plan = {};
    globalThis.fetch = async (url, o) => { url = String(url); const mirror = url.startsWith('https://gutenberg.pglaf.org/'); if (!mirror && !url.startsWith('https://www.gutenberg.org/')) return real(url, o);
      const kind = url.replace(/^.*\/pg\d+/, ''); seen.push(kind); if (o.headers['user-agent'] !== 'Sarvaraq/1.0 (+https://sarvaraq.uz)') throw Error('ua');
      const p = (mirror ? plan.mirror ?? 503 : plan[kind]) ?? 404; if (p === 'timeout') throw new DOMException('t', 'TimeoutError');
      return typeof p === 'number' ? new Response('x', { status: p }) : new Response(p.body ?? p, { headers: p.length ? { 'content-length': String(p.length) } : {} }) };
    const get = async (p, token = a, id = '11') => { plan = p; seen = []; return w.call('GET', '/admin/gutenberg/' + id, { token }) };
    const big = 24 * 1024 * 1024 + 1;
    try {
      let r = await get({ '-images-3.epub': epub(1) });
      if (r.status !== 200 || r.headers.get('content-type') !== 'application/epub+zip' || r.headers.get('cache-control') !== 'private, no-store' || r.buf.length !== 100 || seen.length !== 1) return 'ega ' + r.status;
      r = await get({ '.epub': epub(2) }); if (r.status !== 200 || seen.join() !== '-images-3.epub,-images.epub,.epub') return 'zaxira ' + seen;
      r = await get({ '-images-3.epub': { body: epub(1), length: big }, '.epub': epub(3) }); if (r.status !== 200 || r.buf[10] !== 3 || seen.join() !== '-images-3.epub,.epub') return 'katta (sarlavha) ' + seen;
      r = await get({ '-images-3.epub': { body: epub(1, big) }, '.epub': epub(3) }); if (r.status !== 200 || r.buf[10] !== 3) return 'katta (hajm) ' + r.status;
      r = await get({ '-images-3.epub': epub(1, big), '.epub': epub(1, big) }); if (r.status !== 413) return 'ikkalasi katta ' + r.status;
      r = await get({}); if (r.status !== 404 || r.json.error !== 'Bu kitobning EPUB fayli yo‘q') return '404: ' + r.status;
      for (const p of [403, 429, 503, 'timeout', new TextEncoder().encode('<html>')]) { r = await get({ '-images-3.epub': p }); if (r.status !== 502 || !r.json.error.startsWith('Kitobni hozir olib')) return '502: ' + p + ' ' + r.status }
      r = await get({ '-images-3.epub': 403, mirror: epub(7) }); if (r.status !== 200 || r.buf[10] !== 7) return 'nusxa server ' + r.status;
      r = await get({ '-images-3.epub': epub(1, 9 * 1024 * 1024), '.epub': epub(3) }); if (r.status !== 200 || r.buf[10] !== 3) return 'og‘ir rasmli';
      if ((await get({ '-images-3.epub': epub(1) }, b)).status !== 200) return 'oddiy odam ololmadi';
      w.db.prepare("UPDATE users SET kat = 0 WHERE name = 'u2' OR username = 'u2'").run(); if ((await get({}, b)).status !== 403 || seen.length) return '403';
      if ((await get({}, '')).status !== 401 || seen.length) return '401';
      for (const id of ['0', '012', 'abc', '12345678', '1.5']) if ((await get({}, a, id)).status !== 400 || seen.length) return '400: ' + id;
      let last; for (let i = 0; i < 31; i++) last = await get({ '-images-3.epub': epub(1) }); if (last.status !== 429) return 'chegara ' + last.status;
    } finally { globalThis.fetch = real }
  },
  async 'arabcha katalog: faqat o‘z domeni, EPUB tekshiriladi, Hindawi ulashilmaydi'() {
    const w = await world(), a = await w.user(1), real = globalThis.fetch;
    let seen = [], plan;
    globalThis.fetch = async (url, o) => { url = String(url); if (!/hindawi\.org|wmcloud\.org|evil\.test/.test(url)) return real(url, o); seen.push(url); return plan(url) };
    const get = id => { seen = []; return w.call('GET', '/catalog/' + encodeURIComponent(id), { token: a }) };
    try {
      plan = () => new Response(epub(1));
      let r = await get('hindawi:13808161'); if (r.status !== 200 || seen.join() !== 'https://downloads.hindawi.org/books/13808161.epub') return 'hindawi ' + r.status;
      r = await get('wikisource:مقدمة ابن خلدون'); if (r.status !== 200 || seen[0] !== 'https://ws-export.wmcloud.org/?lang=ar&format=epub&page=' + encodeURIComponent('مقدمة ابن خلدون')) return 'vikimanba ' + r.status;
      for (const id of ['shamela:1', 'hindawi:../1', 'hindawi:abc', 'wikisource:a|b', 'boshqa:1']) if ((await get(id)).status !== 400 || seen.length) return '400: ' + id;
      plan = () => new Response('<html>'); r = await get('hindawi:1'); if (r.status !== 502 || !r.json.error.startsWith('Kitobni hozir')) return 'html ' + r.status;
      if ((await w.call('GET', '/catalog/hindawi:13808161', { token: await w.user(2) })).status !== 502) return 'oddiy odamga yopiq'; // 502: soxta manba javobi, ruxsat bor
      plan = () => new Response(null, { status: 302, headers: { location: 'https://evil.test/x.epub' } });
      r = await get('hindawi:2'); if (r.status !== 502 || seen.length !== 1) return 'begona domenga yo‘naltirildi';
      await w.call('PUT', '/books/hindawi:3', { token: a, body: { title: 'x' } });
      if ((await w.call('PUT', '/books/hindawi:3/file', { token: a, raw: epub(3) })).status !== 200) return 'saqlanmadi';
      if ((await w.call('PUT', '/library/hindawi:3', { token: a, body: { shared: true } })).status !== 403) return 'ulashildi';
    } finally { globalThis.fetch = real }
  },
  async 'katalog kirgan hammaga ochiq; egasi yopgan odam ololmaydi va yuklay olmaydi, qayta ochsa bo‘ladi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), c = await w.user(3), real = globalThis.fetch;
    globalThis.fetch = async (u, o) => String(u).includes('gutenberg.') ? new Response(epub(1)) : real(u, o);
    try {
      const me = async t => (await w.call('GET', '/me', { token: t })).json.user, get = t => w.call('GET', '/catalog/11', { token: t });
      const uid = (await w.call('POST', '/admin/users', { token: a, body: { q: 'u2' } })).json.users[0].uid, set = (t, cat) => w.call('PUT', '/admin/access', { token: t, body: { uid, cat } });
      const users = async () => (await w.call('POST', '/admin/users', { token: a, body: {} })).json.users;
      if ((await get(b)).status !== 200 || (await get(c)).status !== 200 || (await get('')).status !== 401 || !(await me(b)).cat || !(await me(a)).cat || !(await users()).every(u => u.cat)) return 'boshida yopiq';
      if ((await set(c, false)).status !== 403) return 'begona yopa oldi';
      if ((await set(a, false)).status !== 200 || (await me(b)).cat || (await get(b)).status !== 403 || (await users()).filter(u => !u.cat).length !== 1) return 'yopilmadi';
      if ((await set(b, true)).status !== 403) return 'o‘ziga ocha oldi';
      if ((await set(a, true)).status !== 200 || !(await me(b)).cat || (await get(b)).status !== 200) return 'ochilmadi';
      if ((await w.call('GET', '/admin/books', { token: b })).status !== 403) return 'ortiqcha ruxsat';
      w.db.prepare("UPDATE users SET kat = 0 WHERE name = 'u3' OR username = 'u3'").run(); if ((await get(c)).status !== 403) return 'c yopilmadi';
      const put = async (t, x) => { await w.call('PUT', '/books/gutenberg:11', { token: t, body: { title: 'x' } }); return (await w.call('PUT', '/books/gutenberg:11/file', { token: t, raw: x })).status };
      net.sent = [];
      if (await put(c, epub(9)) !== 403) return 'begona yukladi';
      if (await put(a, epub(1)) !== 200 || await put(b, epub(2)) !== 200) return 'ikkinchi odam ololmadi';
      await Promise.all(w.waits); if (net.sent.length) return 'keraksiz xabar';
      if ((await w.call('GET', '/books/gutenberg:11/file', { token: b })).buf[10] !== 1) return 'birinchi nusxa qoladi';
      { let asked = ''; const prev = globalThis.fetch; globalThis.fetch = async (u, o) => String(u).startsWith('https://s3.amazonaws.com/') ? (asked = String(u), new Response(epub(5))) : prev(u, o);
        const r = await w.call('GET', '/catalog/' + encodeURIComponent('bloom:a@b.org/0a-1/Kitob nomi 2'), { token: a }); globalThis.fetch = prev;
        if (r.status !== 200 || asked !== 'https://s3.amazonaws.com/bloomharvest/a%40b.org%2F0a-1/epub/Kitob%20nomi%202.epub') return 'bloom manzili: ' + r.status + ' ' + asked;
        if ((await w.call('GET', '/catalog/' + encodeURIComponent('bloom:yolgiz'), { token: a })).status !== 400) return 'bloom: noto‘g‘ri id o‘tdi' }
      const putU = async (tk, x) => { await w.call('PUT', '/books/vikimanba:otkan-kunlar', { token: tk, body: { title: 'x' } }); return (await w.call('PUT', '/books/vikimanba:otkan-kunlar/file', { token: tk, raw: x })).status };
      if (await putU(a, epub(3)) !== 200 || await putU(a, epub(4)) !== 200) return 'o‘zbekcha katalog kitobi: qayta yig‘ilgan nusxa rad etilmasin';
      if ((await w.call('GET', '/books/vikimanba:otkan-kunlar/file', { token: a })).buf[10] !== 3) return 'o‘zbekcha katalog kitobi: birinchi nusxa qoladi';
      const oi = '/books/openiti:0001AbuTalibCabdManaf.Diwan.JK007501-ara1', putO = async (tk, x) => { await w.call('PUT', oi, { token: tk, body: { title: 'x' } }); return (await w.call('PUT', oi + '/file', { token: tk, raw: x })).status };
      if (await putO(c, epub(5)) !== 403) return 'openiti: begona yukladi';
      if (await putO(a, epub(5)) !== 200 || await putO(a, epub(6)) !== 200) return 'openiti: qayta yig‘ilgan nusxa rad etilmasin';
      if ((await w.call('GET', oi + '/file', { token: a })).buf[10] !== 5) return 'openiti: birinchi nusxa qoladi';
      if ((await w.call('GET', '/catalog/openiti:0001AbuTalibCabdManaf.Diwan.JK007501-ara1', { token: a })).status !== 400) return 'openiti serverdan olinmaydi';
      if ((await w.call('PUT', '/library/openiti:0001AbuTalibCabdManaf.Diwan.JK007501-ara1', { token: a, body: { shared: true } })).status !== 200) return 'openiti ulashilmadi';
      await set(a, false); if ((await get(b)).status !== 403 || (await me(b)).cat) return 'yopilmadi';
    } finally { globalThis.fetch = real }
  },
  /* ---------- R2 ombori ---------- */
  async 'R2 ulangan: fayl va muqova R2 ga yoziladi, o‘qiladi, o‘chadi; chegara kattaroq'() {
    const w = await world({ BUCKET: true, GEMINI_KEY: 'E'.repeat(39) }), a = await w.user(1), b = await w.user(2), id = 'r.epub|100';
    if ((await add(w, b, id, epub(4))).status !== 200) return 'yuklanmadi';
    if ((await w.call('PUT', `/books/${P(id)}/cover`, { token: b, raw: new Uint8Array(50), headers: { 'content-type': 'image/png' } })).status !== 200) return 'muqova';
    const old = () => [...w.kv.keys()].filter(k => k !== 'r2:moved').length; // KV da faqat ko‘chirish belgisi
    if (w.r2.size !== 2 || old()) return 'joyi: r2 ' + w.r2.size + ', kv ' + w.kv.size;
    const f = await w.call('GET', `/books/${P(id)}/file`, { token: b }), c = await w.call('GET', `/books/${P(id)}/cover`, { token: b });
    if (f.status !== 200 || f.buf[10] !== 4 || f.buf.length !== 100) return 'fayl o‘qilmadi';
    if (c.status !== 200 || c.headers.get('content-type') !== 'image/png' || c.buf.length !== 50) return 'muqova turi: ' + c.headers.get('content-type');
    if ((await w.call('GET', '/admin/stats', { token: a })).json.library.max !== 100 * 1024 ** 3) return 'chegara';
    if ((await w.call('POST', '/voice', { token: a, body: { text: 'brand new' } })).status !== 200) return 'ovoz'; await Promise.all(w.waits);
    if (![...w.r2.keys()].some(k => k.startsWith('gv:')) || old()) return 'ovoz R2 da emas';
    if ((await w.call('DELETE', '/books/' + P(id), { token: b })).status !== 200) return 'o‘chmadi'; await Promise.all(w.waits);
    if ([...w.r2.keys()].some(k => !k.startsWith('gv:'))) return 'R2 da qoldi: ' + [...w.r2.keys()];
  },
  async 'KV dagi eski fayllar: o‘qiladi, cron R2 ga ko‘chiradi, tts keshi joyida, keyin KV so‘ralmaydi'() {
    const w = await world({ BUCKET: true, NO_AUTO_MOVE: 1 }), a = await w.user(1), ids = [...Array(10)].map((_, i) => 'k' + i);
    for (const [i, id] of ids.entries()) await add(w, a, id, epub(i));
    await w.call('PUT', '/books/k0/cover', { token: a, raw: new Uint8Array(50), headers: { 'content-type': 'image/jpeg' } });
    for (const [k, v] of w.r2) w.kv.set(k, v); w.r2.clear(); w.kv.set('tts:x', { v: new ArrayBuffer(5) }); // ko‘chirishdan oldingi holat
    let r = await w.call('GET', '/books/k3/file', { token: a }); if (r.status !== 200 || r.buf[10] !== 3) return 'eski fayl o‘qilmadi';
    if (w.r2.size !== 1) return 'o‘qilganda ko‘chmadi';
    w.hooks.r2Fail = true; await w.cron(); w.hooks.r2Fail = false; if (w.kv.size !== 12 || w.kv.has('r2:moved')) return 'R2 yozmasa ham KV dan o‘chdi';
    await w.cron(); if (w.kv.size !== 12 - 8 || w.kv.has('r2:moved')) return 'birinchi bo‘lak: ' + w.kv.size;
    await w.cron(); if (w.kv.size !== 2 || !w.kv.has('tts:x') || !w.kv.has('r2:moved') || w.r2.size !== 11) return 'tugamadi: kv ' + [...w.kv.keys()] + ', r2 ' + w.r2.size;
    for (const [i, id] of ids.entries()) { r = await w.call('GET', `/books/${id}/file`, { token: a }); if (r.status !== 200 || r.buf[10] !== i) return 'ko‘chgandan keyin ' + id }
    r = await w.call('GET', '/books/k0/cover', { token: a }); if (r.headers.get('content-type') !== 'image/jpeg') return 'muqova turi yo‘qoldi';
    const get = w.env.FILES.getWithMetadata; let asked = 0; w.env.FILES.getWithMetadata = (...x) => { asked++; return get(...x) };
    w.r2.delete([...w.r2.keys()][0]); for (const id of ids) await w.call('GET', `/books/${id}/file`, { token: a }); if (asked) return 'ko‘chgandan keyin ham KV so‘raldi';
    if (await w.cron(), w.kv.size !== 2) return 'qayta ishga tushganda o‘zgardi';
  },
  async 'ko‘chirishni oddiy so‘rovlar ham suradi; holat bosh manzilda ko‘rinadi'() {
    const w = await world({ BUCKET: true, NO_AUTO_MOVE: 1 }), a = await w.user(1);
    for (let i = 0; i < 4; i++) await add(w, a, 'm' + i, epub(i));
    for (const [k, v] of w.r2) w.kv.set(k, v); w.r2.clear(); delete w.env.NO_AUTO_MOVE;
    let r = await w.call('GET', '/'); await Promise.all(w.waits); if (r.json.files !== 'r2+kv' || w.r2.size !== 3 || w.kv.size !== 1) return 'birinchi so‘rov: ' + w.r2.size;
    await w.call('GET', '/'); await Promise.all(w.waits); if (w.r2.size !== 3) return 'tez-tez ishga tushdi';
    w.env.NO_AUTO_MOVE = 1; await w.cron(); r = await w.call('GET', '/'); if (r.json.files !== 'r2' || w.r2.size !== 4 || !w.kv.has('r2:moved')) return 'tugamadi';
    if (w.db.prepare("SELECT COUNT(*) n FROM keylog WHERE user = 'r2'").get().n !== 2) return 'hisobot yozilmadi';
    if ((await (await world()).call('GET', '/')).json.files !== 'kv') return 'R2 siz holat';
  },
  /* ---------- 8. Tarjima keshi ---------- */
  async 'tarjima keshi faqat umumiy kutubxonadagi kitob uchun'() {
    const w = await world({ GEMINI_KEY: 'E'.repeat(39) }), a = await w.user(1); await add(w, a, 'pub', epub(1)); await add(w, a, 'priv', epub(2));
    await w.call('PUT', '/library/pub', { token: a, body: { shared: true } });
    const rows = () => w.db.prepare('SELECT COUNT(*) n FROM translations').get().n;
    const tr = async (id, text) => { net.calls = []; const r = await w.call('POST', '/translate', { token: a, body: { id, title: 'SOXTA', list: [text] } }); return [r.json.list?.[0], net.calls.filter(x => x.url.includes(':generateContent'))] };
    net.gemini = [{ i: 0, t: 'yopiq' }];
    for (const id of ['priv', undefined, 'yoq']) { const [t, c] = await tr(id, 'secret'); if (t !== 'yopiq' || c.length !== 1) return 'yopiq: ' + id }
    if (rows()) return 'yopiq matn keshga tushdi';
    net.gemini = [{ i: 0, t: 'ochiq' }];
    let [t, c] = await tr('pub', 'hello'); if (c.length !== 1 || rows() !== 1) return 'yozilmadi';
    if (c[0].body.includes('SOXTA') || !c[0].body.includes('Kitob: pub')) return 'kitob nomi mijozdan olindi';
    [t, c] = await tr('pub', 'hello'); if (t !== 'ochiq' || c.length) return 'keshdan o‘qilmadi';
    net.gemini = [{ i: 0, t: 'o‘zimniki' }]; [t, c] = await tr('priv', 'hello'); if (t !== 'o‘zimniki' || c.length !== 1) return 'yopiq kitob keshdan o‘qidi';
    await w.call('PUT', '/library/pub', { token: a, body: { shared: false } }); [t, c] = await tr('pub', 'hello'); if (c.length !== 1) return 'yopilgan kitob';
  },
  async 'har til o‘z ko‘rsatmasi va o‘z keshi bilan; noma’lum til inglizcha; ro‘yxat saytdagi bilan bir xil'() {
    const w = await world({ GEMINI_KEY: 'E'.repeat(39) }), a = await w.user(1); await add(w, a, 'pub', epub(1)); await w.call('PUT', '/library/pub', { token: a, body: { shared: true } });
    const ask = async (path, body, answer) => { net.calls = []; net.gemini = answer; const r = await w.call('POST', path, { token: a, body }); const c = net.calls.filter(x => x.url.includes(':generateContent')); return r.status === 200 ? c[0]?.body || 'kesh' : 'status ' + r.status };
    const tr = lang => ask('/translate', { id: 'pub', list: ['bir xil matn'], lang }, [{ i: 0, t: 'x' }]), ex = lang => ask('/explain', { title: 'k', passage: 'parcha', lang }, { meaning: 'm', link: '', words: [] });
    for (const [lang, t, e] of [[undefined, 'Ingliz tilidagi', 'inglizcha kitob'], ['ru', 'rus adabiyotini asl tilida', "ruscha kitob o'qiyotgan"], ['de', 'Nemis tilidagi', 'nemis tilidagi kitobni'], ['tr', 'Turk tilidagi', 'turk tilidagi kitobni'], ['ar', 'mumtoz arab', 'mumtoz arab']]) {
      if (!(await tr(lang)).includes(t)) return 'tarjima ' + lang; if (!(await ex(lang)).includes(e)) return 'tushuntirish ' + lang; if (lang !== 'ar' && await tr(lang) !== 'kesh' || await ex(lang) !== 'kesh') return 'kesh ' + lang }
    if (!(await ex('uz')).includes("o'zbekcha kitob o'qiyotgan")) return 'o‘zbekcha';
    for (const x of ['constructor', 'xx']) if (await tr(x) !== 'kesh') return 'noma’lum til: ' + x;
    const til = f => readFileSync(join(here, f), 'utf8').match(/^const TIL=.*$/m)[0]; if (til('worker.js') !== til('../src/index.html')) return 'TIL ro‘yxati farq qiladi';
  },
  async 'arabcha: har so‘zga tahlil ulanadi; chala saqlangan tahlil qayta so‘raladi, to‘liqrog‘i qoladi, ikki urinishdan keyin to‘xtaydi'() {
    const cut = f => { const s = readFileSync(join(here, f), 'utf8'), a = s.indexOf('/*ARFIT*/'), b = s.indexOf('/*ARFIT-END*/'); return a < 0 || b < 0 ? '' : s.slice(a, b) };
    const blk = cut('worker.js'); if (!blk || blk !== cut('../src/index.html')) return 'ARFIT bo‘lagi ikki faylda har xil';
    const { arFit, arFull, arWords } = new Function(blk + ';return {arFit,arFull,arWords}')();
    const T = 'بل ينبغي أن يدلَّ بتلك الأسماء الكثيرة على جوهر واحد ووجود واحد غير منقسم أصلًا.';
    const one = v => ({ v, u: 'ma’no', g: 'e’rob' }), V = ['بَلْ', 'يَنْبَغِي', 'أَنْ', 'يُدَلَّ', 'بِتِلْكَ', 'الْأَسْمَاءِ', 'الْكَثِيرَةِ', 'عَلَى', 'جَوْهَرٍ', 'وَاحِدٍ', 'وَوُجُودٍ', 'وَاحِدٍ', 'غَيْرِ', 'مُنْقَسِمٍ', 'أَصْلًا'];
    const FULL = V.map(one), MERGED = [...V.slice(0, 2).map(one), one('أَنْ يُدَلَّ'), ...V.slice(4).map(one)], POOR = V.slice(0, 5).map(one);
    if (arWords(T).length !== 15) return 'so‘zlar soni ' + arWords(T).length;
    if (!arFull(T, FULL) || arFit(arWords(T), FULL)[3]?.v !== 'يُدَلَّ') return 'to‘liq tahlil ulanmadi';
    const m = arFit(arWords(T), MERGED); // birlashtirilgan element: ikkala so'z harakatini oladi, ma'no oxirgisida; bo'lak chala sanaladi
    if (m[2]?.v !== 'أَنْ' || m[3]?.v !== 'يُدَلَّ' || !m[3].u || m[2].u || arFull(T, MERGED) || m.some(x => !x)) return 'birlashtirilgan element ' + JSON.stringify(m.slice(2, 4));
    if (arFit(['الى', 'مدينة'], [one('إِلَى'), one('مَدِينَةٍ')]).some(x => !x?.u)) return 'hamza farqi tahlilni yo‘qotdi';
    if (arFull(T, undefined) || arFit(arWords(T), [{ v: 5 }, null, one('غَيْرِ')]).filter(Boolean).length !== 1) return 'buzuq ro‘yxat';
    const w = await world(), a = await w.user(1);
    await w.call('PUT', '/key', { token: a, body: { key: 'O'.repeat(39) } });
    await add(w, a, 'pub', epub(1)); await w.call('PUT', '/library/pub', { token: a, body: { shared: true } });
    const tr = async () => { net.calls = []; const r = await w.call('POST', '/translate', { token: a, body: { id: 'pub', lang: 'ar', list: [T] } }); return [r.json, net.calls.filter(x => x.url.includes(':generateContent'))] };
    net.gemini = [{ i: 0, t: 'birinchi', p: [], w: MERGED }]; let [j, c] = await tr();
    if (c.length !== 1 || j.words?.[0]?.length !== 14) return 'birinchi so‘rov';
    const sent = JSON.parse(JSON.parse(c[0].body).contents[0].parts[0].text.split('\n').slice(1).join('\n'));
    if (sent[0].s?.length !== 15 || sent[0].s[3] !== 'يدلَّ') return 'modelga so‘zlar ro‘yxati yuborilmadi';
    net.gemini = [{ i: 0, t: 'yomonroq', p: [], w: POOR }]; [j, c] = await tr(); // qayta so'raldi, lekin yomonroq keldi: eskisi qoladi
    if (c.length !== 1 || j.list[0] !== 'birinchi' || j.words[0].length !== 14) return 'yomonroq javob eskisini bosib ketdi';
    net.gemini = [{ i: 0, t: 'to‘liq', p: [], w: FULL }]; [j, c] = await tr();
    if (c.length !== 1 || j.list[0] !== 'to‘liq' || !arFull(T, j.words[0])) return 'to‘liq javob saqlanmadi';
    [j, c] = await tr(); if (c.length || j.list[0] !== 'to‘liq') return 'to‘liq tahlil yana so‘raldi';
    const w2 = await world(), b = await w2.user(1); // model har safar chala bersa: birinchi + ikki qayta urinish, keyin bori qaytadi
    await w2.call('PUT', '/key', { token: b, body: { key: 'O'.repeat(39) } });
    await add(w2, b, 'pub', epub(1)); w2.db.prepare('UPDATE library SET hidden = 0 WHERE id = ?').run('pub');
    net.gemini = [{ i: 0, t: 'chala', p: [], w: MERGED }]; let n = 0;
    for (let k = 0; k < 5; k++) { net.calls = []; const r = await w2.call('POST', '/translate', { token: b, body: { id: 'pub', lang: 'ar', list: [T] } }); if (r.json.list?.[0] !== 'chala') return 'chala javob berilmadi'; n += net.calls.filter(x => x.url.includes(':generateContent')).length }
    if (n !== 3) return 'qayta urinishlar soni ' + n;
  },
  async 'zaxira modellar: Gemini tugasa navbat bilan ulanadi, belgilanadi, keyin Gemini javobi bilan almashadi; o‘z chegarasi tugaganga berilmaydi'() {
    const OWN = 'O'.repeat(39), now = Date.now, reset = () => { net.alt = null; net.altCalls = []; net.cf = null; delete net.fail[OWN]; Date.now = now };
    let skew = 0; Date.now = () => now() + skew; const later = () => { skew += 2 * 36e5 }; // band deb belgilangan modellar vaqt o'tib bo'shaydi
    try {
      const w = await world({ GROQ_KEY: 'gk', MISTRAL_KEY: 'mk', OPENROUTER_KEY: 'ok' }), a = await w.user(1), b = await w.user(2);
      await w.call('PUT', '/key', { token: a, body: { key: OWN } });
      await add(w, a, 'pub', epub(1)); await w.call('PUT', '/library/pub', { token: a, body: { shared: true } });
      const tr = async (t, text) => { net.calls = []; net.altCalls = []; const r = await w.call('POST', '/translate', { token: t, body: { id: 'pub', list: [text] } }); return r };
      const gem = () => net.calls.filter(x => x.url.includes(':generateContent')).length, chat = () => net.altCalls.filter(x => x.url.endsWith('/chat/completions'));
      net.fail[OWN] = 429; // Gemini limiti tugagan
      net.alt = { 'api.groq.com': { models: ['whisper-large', 'openai/gpt-oss-120b'], reply: () => 429 },
        'api.mistral.ai': { models: ['mistral-small-latest', 'mistral-large-latest'], reply: q => '```json\n{"r":[{"i":0,"t":"zaxira","p":[]}]}\n```' },
        'openrouter.ai': { models: ['paid/model', 'qwen/qwen3:free'], reply: () => '{"r":[{"i":0,"t":"uchinchi"}]}' } };
      let r = await tr(b, 'hello'), c = chat();
      if (r.status !== 200 || r.json.list?.[0] !== 'zaxira' || r.json.alt?.[0] !== true) return 'zaxira javob ' + r.status + JSON.stringify(r.json);
      if (c.length !== 2 || !c[0].url.includes('groq') || JSON.parse(c[0].body).model !== 'openai/gpt-oss-120b' || c[0].auth !== 'Bearer gk' || JSON.parse(c[1].body).model !== 'mistral-large-latest') return 'navbat ' + c.map(x => x.url + ' ' + JSON.parse(x.body).model);
      if (!/"r"/.test(JSON.parse(c[1].body).messages[0].content) || JSON.parse(c[1].body).response_format?.type !== 'json_object') return 'JSON ko‘rsatmasi yo‘q';
      r = await tr(b, 'hello'); if (r.json.list[0] !== 'zaxira' || r.json.alt[0] !== true || chat().length) return 'saqlangan zaxira javob qayta so‘raldi';
      delete net.fail[OWN]; net.gemini = [{ i: 0, t: 'asl' }]; later();
      r = await tr(a, 'hello'); // Gemini bo'shadi (ega so'radi): zaxira javob almashadi
      if (r.json.list[0] !== 'asl' || r.json.alt[0] !== false || chat().length) return 'Gemini javobi bilan almashmadi ' + JSON.stringify(r.json);
      r = await tr(b, 'hello'); if (r.json.list[0] !== 'asl' || gem()) return 'almashgan javob yana so‘raldi';
      net.fail[OWN] = 429; later(); net.alt['api.mistral.ai'].reply = () => 503; // groq va mistral yiqilgan: openrouter, faqat bepul modeli
      r = await tr(b, 'world'); c = chat();
      if (r.json.list?.[0] !== 'uchinchi' || JSON.parse(c.at(-1).body).model !== 'qwen/qwen3:free') return 'openrouter ' + JSON.stringify(r.json) + c.map(x => JSON.parse(x.body).model);
      w.db.prepare('INSERT OR REPLACE INTO usage (user, day, n) VALUES (?, ?, ?)').run('2#t', Math.floor(Date.now() / 86400e3), 150);
      r = await tr(b, 'again'); if (r.status !== 429 || r.json.code !== 'cap' || chat().length) return 'chegarasi tugaganga zaxira berildi ' + r.status;
      net.alt['openrouter.ai'].reply = () => 429; net.cf = (m, q) => /JSON/.test(q.messages[0].content) ? 'Mana javob: [{"i":0,"t":"cf"}]' : '';
      r = await tr(a, 'last'); if (r.json?.list?.[0] !== 'cf' || r.json.alt[0] !== true) return 'Workers AI ' + r.status + JSON.stringify(r.json);
      net.gemini = { meaning: 'x' }; net.cf = () => '{"r":{"meaning":"zaxira izoh","link":"","words":[]}}';
      const ex = t => w.call('POST', '/explain', { token: t, body: { passage: 'p' } });
      r = await ex(a); if (r.json?.meaning !== 'zaxira izoh' || r.json.alt !== 1) return 'zaxira izoh ' + r.status + JSON.stringify(r.json);
      delete net.fail[OWN]; later(); net.gemini = { meaning: 'asl izoh', link: '', words: [] };
      r = await ex(a); if (r.json?.meaning !== 'asl izoh' || r.json.alt) return 'izoh almashmadi';
      const w3 = await world(), d = await w3.user(1); await w3.call('PUT', '/key', { token: d, body: { key: OWN } }); // zaxira sozlanmagan, Workers AI ham javob bermasa: eskidek xato
      net.fail[OWN] = 429; net.alt = null; net.cf = null;
      r = await w3.call('POST', '/translate', { token: d, body: { list: ['x'] } }); if (r.status !== 429) return 'zaxirasiz holat ' + r.status;
    } finally { reset() }
  },
  async 'bosilgan bo‘lak (fast): Gemini 1,5 soniyada javob bermasa zaxira yonma-yon so‘raladi; Gemini’ning kechikkan javobi keshga yoziladi'() {
    const OWN = 'O'.repeat(39);
    try {
      const w = await world({ GROQ_KEY: 'gk' }), a = await w.user(1);
      await w.call('PUT', '/key', { token: a, body: { key: OWN } });
      await add(w, a, 'pub', epub(1)); await w.call('PUT', '/library/pub', { token: a, body: { shared: true } });
      const tr = (text, fast) => { net.altCalls = []; return w.call('POST', '/translate', { token: a, body: { id: 'pub', list: [text], ...(fast ? { fast: 1 } : {}) } }) };
      net.alt = { 'api.groq.com': { models: ['openai/gpt-oss-120b'], reply: () => '{"r":[{"i":0,"t":"tez"}]}' } };
      net.gemini = [{ i: 0, t: 'asl' }];
      let r = await tr('quick', true); if (r.json.list?.[0] !== 'asl' || net.altCalls.length) return 'Gemini tez javob berganda zaxira chaqirildi';
      net.slow = 2600; let t0 = Date.now(); r = await tr('slow one', true); const ms = Date.now() - t0;
      if (r.json.list?.[0] !== 'tez' || r.json.alt?.[0] !== true || ms > 2300) return 'zaxira yutmadi: ' + JSON.stringify(r.json) + ' ' + ms + ' ms';
      await Promise.all(w.waits); net.slow = 0; net.calls = [];
      r = await tr('slow one'); if (r.json.list[0] !== 'asl' || r.json.alt[0] !== false || net.calls.some(x => x.url.includes(':generateContent'))) return 'kechikkan Gemini javobi saqlanmadi ' + JSON.stringify(r.json);
      net.slow = 2600; t0 = Date.now(); r = await tr('no hurry'); if (r.json.list[0] !== 'asl' || Date.now() - t0 < 2500 || net.altCalls.length) return 'fast so‘ralmaganda ham zaxira yonma-yon ketdi';
    } finally { net.slow = 0; net.alt = null; net.altCalls = [] }
  },
  async 'izoh oqim bilan: bo‘laklar ketma-ket keladi, oxirida to‘liq javob saqlanadi; uzilgan model qayta boshlanadi; xato oqimda qaytadi'() {
    const OWN = 'O'.repeat(39), w = await world(), a = await w.user(1), b = await w.user(2);
    await w.call('PUT', '/key', { token: a, body: { key: OWN } });
    const ex = async (t, passage) => { net.calls = []; const r = await w.call('POST', '/explain', { token: t, body: { passage, stream: 1 } }); await Promise.all(w.waits);
      const ev = new TextDecoder().decode(r.buf).split('\n\n').filter(Boolean).map(x => JSON.parse(x.replace(/^data: /, ''))); return { r, ev, type: r.headers.get('content-type') || '' } };
    try {
      net.gemini = { meaning: 'Bu gap bilan muallif "sabr" haqida aytmoqchi.', link: 'oldingi', words: [{ en: 'a', uz: 'b' }] };
      let x = await ex(a, 'birinchi'), d = x.ev.filter(e => e.d).map(e => e.d).join(''), done = x.ev.at(-1).done;
      if (!/event-stream/.test(x.type) || x.ev.filter(e => e.d).length !== 3 || d !== JSON.stringify(net.gemini) || done?.meaning !== net.gemini.meaning) return 'oqim ' + x.type + ' ' + JSON.stringify(x.ev).slice(0, 300);
      if (!x.r.headers.get('x-content-type-options')) return 'sarlavhalar yo‘q';
      x = await ex(a, 'birinchi'); if (!/json/.test(x.type) || x.r.json?.meaning !== net.gemini.meaning || net.calls.length) return 'saqlangan izoh yana so‘raldi';
      net.streamBad = 1; x = await ex(a, 'ikkinchi'); // model yarim yo'lda uzildi: reset; model band, zaxira ham yo'q: xato oqimda keladi
      if (!x.ev.some(e => e.reset) || !x.ev.at(-1).err || x.ev.at(-1).status !== 429) return 'uzilgan oqim ' + JSON.stringify(x.ev).slice(0, 300);
      net.streamEmpty = 1; const w5 = await world(), c5 = await w5.user(1); await w5.call('PUT', '/key', { token: c5, body: { key: OWN } }); // oqim bo'sh keldi (protokol mos emas): oddiy so'rov javob beradi
      const r5 = await w5.call('POST', '/explain', { token: c5, body: { passage: 'x', stream: 1 } }); await Promise.all(w5.waits); net.streamEmpty = 0;
      if (!new TextDecoder().decode(r5.buf).includes('"done"')) return 'bo‘sh oqimdan keyin oddiy so‘rov ishlamadi ' + new TextDecoder().decode(r5.buf).slice(0, 200);
      w.db.prepare('INSERT OR REPLACE INTO usage (user, day, n) VALUES (?, ?, ?)').run('2#e', Math.floor(Date.now() / 86400e3), 30);
      x = await ex(b, 'uchinchi'); if (x.ev.at(-1).code !== 'cap') return 'chegara xatosi oqimda kelmadi ' + JSON.stringify(x.ev);
    } finally { net.streamBad = 0; net.streamEmpty = 0 }
  },
  async 'yangi kitob (/news): tillar bo‘yicha sanoq, bitta kitob nomi bilan, o‘ziniki va yopig‘i sanalmaydi, ko‘rilgach nol'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), news = async t => (await w.call('GET', '/news', { token: t })).json;
    let x = await news(b); if (x.n !== 0 || x.text !== 'Yangi kitob yo‘q' || x.one !== null || x.tg !== true) return 'bo‘sh ' + JSON.stringify(x);
    const now = Date.now(); newBook(w, 'k1', { title: 'O‘tkan kunlar', author: 'Abdulla Qodiriy', lang: 'uz', at: now - 5000 });
    x = await news(b); if (x.n !== 1 || x.text !== '«O‘tkan kunlar» (Abdulla Qodiriy) qo‘shildi, o‘zbekcha' || x.one.title !== 'O‘tkan kunlar' || x.langs.uz !== 1) return 'bitta ' + JSON.stringify(x);
    w.db.prepare("UPDATE library SET author = ''").run(); if ((await news(b)).text !== '«O‘tkan kunlar» qo‘shildi, o‘zbekcha') return 'muallifsiz';
    newBook(w, 'k2', { lang: 'ru' }); newBook(w, 'k3', { lang: 'uz' }); newBook(w, 'k4', { lang: 'en' }); newBook(w, 'k5', { lang: 'en' }); newBook(w, 'k6', { lang: 'uz' });
    newBook(w, 'k7', { lang: 'tr' }); newBook(w, 'k8', { lang: null }); newBook(w, 'k9', { lang: 'ar', hidden: 1 }); newBook(w, 'k10', { lang: 'ar', hidden: 2 }); newBook(w, 'own', { lang: 'ar', user: '2' });
    newBook(w, 'old', { at: 500 }); // hisob ochilishidan oldingi
    x = await news(b);
    if (x.n !== 8 || x.text !== 'Kutubxonaga 8 ta yangi kitob qo‘shildi: 3 ta o‘zbekcha, 2 ta inglizcha, 2 ta boshqa tilda, 1 ta ruscha') return 'sanoq ' + x.n + ' ' + x.text;
    if (JSON.stringify([x.langs.uz, x.langs.en, x.langs.ru, x.langs.boshqa, x.langs.ar, x.one]) !== '[3,2,1,2,null,null]') return 'langs ' + JSON.stringify(x.langs);
    // yaratilgani eski, lekin endi ochilgan kitob yangi sanaladi
    w.db.prepare("UPDATE library SET created = 1, opened = ? WHERE id = 'old'").run(Date.now() - 1000); if ((await news(b)).n !== 9) return 'opened';
    await w.call('POST', '/news/seen', { token: b }); x = await news(b); if (x.n !== 0) return 'ko‘rilgandan keyin ' + x.n;
    if ((await news(a)).n !== 10) return 'boshqa odamga ta’sir qildi';
    newBook(w, 'z', { lang: 'ar', at: Date.now() + 5 }); x = await news(b); if (x.n !== 1 || x.one.lang !== 'ar') return 'yangisi ' + x.n;
    w.db.prepare("UPDATE users SET kat = 0 WHERE id = '2'").run(); if ((await news(b)).n !== 0) return 'Kutubxonasi yopiq odamga';
    w.db.prepare("UPDATE users SET kat = 1 WHERE id = '2'").run();
    await w.call('POST', '/news/tg', { token: b, body: { on: false } }); if ((await news(b)).tg !== false) return 'o‘chirilmadi';
    await w.call('POST', '/news/tg', { token: b, body: { on: true } }); if ((await news(b)).tg !== true) return 'yoqilmadi';
    if ((await w.call('GET', '/news')).status !== 401) return 'kirmagan';
  },
  async 'yangi kitob: ustunlar hali qo‘shilmagan bazada xato chiqmaydi'() {
    const w = await world(), a = await w.user(1);
    w.db.exec('DROP INDEX IF EXISTS users_seen; ALTER TABLE users DROP COLUMN news_seen; ALTER TABLE users DROP COLUMN tg_news'); newBook(w, 'k');
    const x = await w.call('GET', '/news', { token: a }); if (x.status !== 200 || x.json.n !== 0) return 'news ' + x.status;
    if ((await w.call('POST', '/news/seen', { token: a })).status !== 200) return 'seen';
    const t = await w.call('POST', '/news/tg', { token: a, body: { on: false } }); if (t.status !== 200 || !t.json.off) return 'tg';
    net.sent = []; await w.call('POST', '/bot', { headers: hook(w), body: { message: { text: '/jim', from: { id: 1 }, chat: { id: 1, type: 'private' } } } });
    if (!/bajarilmadi/.test(net.sent[0]?.text)) return 'jim ' + net.sent[0]?.text;
    await clocked(async set => { set(EVE - 3600e3); await w.cron(); newBook(w, 'k2', { at: EVE - 60e3 }); set(EVE); net.sent = []; await w.cron() });
    if (net.sent.length) return 'yuborildi';
  },
  async 'kunlik xulosa: birinchi ishda jim, faqat 19:00 (Toshkent) da, kuniga bir marta, o‘z kitobi sanalmaydi'() {
    const w = await world(); await w.user(1); await w.user(2); await w.user(3);
    newBook(w, 'eski', { at: EVE - 5 * 3600e3 });
    return clocked(async set => {
      const run = async t => { set(t); net.sent = []; await w.cron(); return net.sent.filter(m => m.method === 'sendMessage') };
      if ((await run(EVE + 600e3)).length) return 'birinchi ishga tushishda yubordi';
      newBook(w, 'a', { title: 'Alisa', author: 'Carroll', lang: 'en', at: EVE + 3600e3, user: '2' });
      if ((await run(EVE + 7200e3)).length) return '19:00 dan keyin shu kuni yubordi';
      if ((await run(EVE + 86400e3 - 60e3)).length) return '18:59 da yubordi';
      let s = await run(EVE + 86400e3);
      if (s.map(m => m.chat_id).join() !== '1,3') return 'kimga ' + s.map(m => m.chat_id);
      if (s[0].text !== '«Alisa» (Carroll) qo‘shildi, inglizcha\nhttps://sarvaraq.uz/#kutubxona\n\nXabarni o‘chirish: /jim') return 'matn ' + s[0].text;
      for (const t of [300e3, 3600e3, 4 * 3600e3]) if ((await run(EVE + 86400e3 + t)).length) return 'ikki marta';
      if ((await run(EVE + 2 * 86400e3)).length) return 'yangi kitobsiz kunda yubordi';
      newBook(w, 'b', { lang: 'uz', at: EVE + 2 * 86400e3 + 3600e3 }); newBook(w, 'c', { lang: 'ru', at: EVE + 2 * 86400e3 + 3600e3, user: '3' }); newBook(w, 'd', { lang: 'uz', at: EVE + 2 * 86400e3 + 3600e3 });
      if ((await run(EVE + 3 * 86400e3 + 5 * 3600e3)).length) return '00:00 da yubordi';
      s = await run(EVE + 4 * 86400e3); // o'tkazib yuborilgan kun keyingi 19:00 ga qo'shiladi
      const to = id => s.find(m => m.chat_id === id)?.text.split('\n')[0];
      if (to('1') !== 'Kutubxonaga 3 ta yangi kitob qo‘shildi: 2 ta o‘zbekcha, 1 ta ruscha' || to('3') !== 'Kutubxonaga 2 ta yangi kitob qo‘shildi: 2 ta o‘zbekcha') return 'sanoq ' + to('1') + ' | ' + to('3');
    });
  },
  async 'kunlik xulosa: 30 tadan bo‘lib yuboriladi, uzilsa ham hech kimga ikki marta bormaydi, murojaatlar soni chegarada'() {
    const w = await world(); for (let i = 1; i <= 72; i++) w.db.prepare('INSERT INTO users (id, name, created) VALUES (?, ?, ?)').run(String(1000 + i), 'u', i);
    return clocked(async set => {
      const got = []; const run = async () => { net.sent = []; w.log.length = 0; await w.cron(); got.push(...net.sent.map(m => m.chat_id)); return net.sent.length };
      set(EVE - 3600e3); await run(); newBook(w, 'a', { at: EVE - 60e3 }); set(EVE);
      const first = await run(); if (first !== 30) return 'birinchi ' + first;
      if (first + w.log.length > 45) return 'murojaat ' + (first + w.log.length);
      // ikkinchi ish yarmida uziladi: belgi yozilganidan keyin baza yiqiladi
      let n = 0; w.hooks.before = async sql => { if (/UPDATE state/.test(sql) && ++n === 3) throw Error('uzildi') };
      set(EVE + 300e3); const second = await run(); w.hooks.before = null; if (second !== 10) return 'uzilgan ish ' + second;
      set(EVE + 600e3); const third = await run(); set(EVE + 900e3); const fourth = await run(); set(EVE + 1200e3); const fifth = await run();
      if (new Set(got).size !== got.length) return 'takror yuborildi';
      if (got.length !== 72 || fifth) return 'jami ' + got.length + ' ' + [third, fourth, fifth];
    });
  },
  async 'kunlik xulosa: bir vaqtda ikki ish ham ikki marta yubormaydi; 403 va o‘chirganlar, Kutubxonasi yopiqlar'() {
    const w = await world(); await w.user(1); await w.user(2); await w.user(3); await w.user(4);
    w.db.prepare("UPDATE users SET tg_news = 0 WHERE id = '2'").run(); w.db.prepare("UPDATE users SET kat = 0 WHERE id = '3'").run();
    return clocked(async set => {
      set(EVE - 3600e3); await w.cron(); newBook(w, 'a', { at: EVE - 60e3 }); set(EVE); net.sent = [];
      await Promise.all([w.cron(), w.cron()]);
      if (net.sent.map(m => m.chat_id).join() !== '1,4') return 'kimga ' + net.sent.map(m => m.chat_id);
      net.tgSend = { ok: false, error_code: 403, description: 'Forbidden: bot was blocked by the user' };
      try { newBook(w, 'b', { at: EVE + 60e3 }); set(EVE + 86400e3); await w.cron() } finally { net.tgSend = { ok: true } }
      const off = w.db.prepare('SELECT group_concat(id) x FROM (SELECT id FROM users WHERE tg_news = 0 ORDER BY id)').get().x;
      if (off !== '1,2,4') return '403 dan keyin ' + off;
    });
  },
  async 'bot: /jim o‘chiradi, /xabar yoqadi, egasiga uzatilmaydi'() {
    const w = await world(); await w.user(1); await w.user(2);
    const send = async text => { net.sent = []; await w.call('POST', '/bot', { headers: hook(w), body: { message: { text, from: { id: 2, first_name: 'Vali' }, chat: { id: 2, type: 'private' } } } }); return net.sent };
    const v = () => w.db.prepare("SELECT tg_news v FROM users WHERE id = '2'").get().v;
    let s = await send('/jim'); if (v() !== 0 || s.length !== 1 || s[0].chat_id !== 2 || s[0].text !== 'Kutubxona yangiliklari o‘chirildi. Qayta yoqish: /xabar') return 'jim ' + JSON.stringify(s);
    s = await send('/xabar'); if (v() !== 1 || s.length !== 1 || s[0].chat_id !== 2 || s[0].text !== 'Kutubxona yangiliklari yoqildi: kuniga ko‘pi bilan bitta xabar.') return 'xabar ' + JSON.stringify(s);
    await send('/jim@bot'); if (v() !== 0) return '@bot bilan';
  },
  async 'faollik: kirdi, qo‘shdi, ochdi, o‘chirdi, yukladi yoziladi; nom serverdan; sahifalash va filtr; faqat ega'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), feed = async (q = '', t = a) => (await w.call('GET', '/admin/activity' + q, { token: t })).json;
    const kinds = async q => (await feed(q)).events.map(e => e.kind).join();
    if (await kinds('?me=0') !== 'in') return 'kirish ' + await kinds('?me=0');
    await add(w, b, 'alisa', epub(1)); await add(w, b, 'alisa', epub(1));
    if (await kinds('?me=0') !== 'up,add,in') return 'qo‘shish va yuklash ' + await kinds('?me=0');
    await w.call('POST', '/seen', { token: b, body: { w: 'reader', b: 'alisa', p: 12, t: 'soxta nom' } }); await w.call('POST', '/seen', { token: b, body: { w: 'reader', b: 'alisa', p: 13 } });
    let f = await feed('?me=0');
    if (f.events[0].kind !== 'open' || f.events[0].title !== 'alisa' || f.events.filter(e => e.kind === 'open').length !== 1) return 'ochish ' + JSON.stringify(f.events[0]);
    const o = f.online[0]; if (f.online.length !== 1 || o.place !== 'reader' || o.title !== 'alisa' || o.pct !== 13 || o.name !== 'u2' || !o.uid || o.uid === '2' || 'user' in o || f.events.some(e => 'user' in e)) return 'hozir ' + JSON.stringify(f.online);
    await w.call('POST', '/seen', { token: b, body: { w: 'home' } }); await w.call('POST', '/seen', { token: b, body: { w: 'reader', b: 'alisa' } });
    if ((await feed('?me=0&kind=open')).events.length !== 2) return 'qayta ochish';
    await w.call('PUT', '/books/alisa/pos', { token: b, body: { n: 1, at: 1, pct: 34, last: Date.now() + 5 } });
    await w.call('DELETE', '/books/alisa', { token: b }); await w.call('DELETE', '/books/alisa', { token: b });
    f = await feed('?me=0&kind=del'); if (f.events.length !== 1 || f.events[0].n !== 34 || f.events[0].title !== 'alisa') return 'o‘chirish ' + JSON.stringify(f.events);
    await w.call('PUT', '/books/alisa', { token: b, body: { title: 'alisa', size: 100 } });
    if ((await feed('?me=0&kind=add')).events.length !== 2) return 'qaytadan qo‘shish';
    const uid = o.uid; if ((await feed('?uid=' + uid)).events.some(e => e.uid !== uid) || !(await feed('?uid=owner')).events.every(e => e.uid === 'owner')) return 'odam filtri';
    if (!(await feed('')).events.some(e => e.uid === 'owner') || (await feed('?me=0')).events.some(e => e.uid === 'owner')) return 'egani yashirish';
    const ins = w.db.prepare("INSERT INTO events (at, user, kind) VALUES (?, '2', 'in')"); for (let i = 0; i < 60; i++) ins.run(Date.now());
    const p1 = await feed('?me=0'), p2 = await feed('?me=0&before=' + p1.events.at(-1).id);
    if (p1.events.length !== 50 || !p1.more || p2.more || !p2.events.length || p2.events[0].id >= p1.events.at(-1).id) return 'sahifalash ' + p1.events.length + ' ' + p2.events.length;
    if ((await w.call('GET', '/admin/activity', { token: b })).status !== 403 || (await w.call('GET', '/admin/person?uid=owner', { token: b })).status !== 403 || (await w.call('POST', '/seen', {})).status !== 401) return 'begona';
    w.db.prepare('UPDATE live SET at = at - 300000').run(); if ((await feed()).online.length) return 'eski odam hozir saytda';
    // kutubxonadan javonga olish ham "qo'shdi"
    await add(w, a, 'umumiy', epub(2)); await w.call('PUT', '/library/umumiy', { token: a, body: { shared: true } }); await w.call('POST', '/library/umumiy', { token: b });
    if ((await feed('?me=0&kind=add')).events[0].book !== 'umumiy') return 'kutubxonadan olish';
  },
  async 'faollik: kitob ichidagi vaqt yig‘iladi va ikki marta sanalmaydi; odam sahifasida o‘chirilgan kitob ham; belgi matni chiqmaydi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), T = body => w.call('POST', '/time', { token: b, body }), real = Date.now;
    await add(w, b, 'alisa', epub(1)); await add(w, b, 'emma', epub(2));
    await w.call('PUT', '/books/alisa/marks', { token: b, body: [{ id: 'm', t: 'MAXFIY-BELGI', ts: 5 }] });
    let now = real(); Date.now = () => now;
    try {
      await T({ s: 100, r: 60, b: 'alisa', w: 'reader', p: 20 }); await T({ s: 100, r: 60, b: 'alisa', w: 'reader', p: 21 }); // ikkinchi qurilma: vaqt o'tmagan
      const sec = () => w.db.prepare("SELECT sec FROM reading WHERE user = '2' AND book = 'alisa'").get().sec;
      if (sec() !== 62) return 'ikki marta ' + sec();
      now += 120e3; await T({ s: 120, r: 120, b: 'alisa', w: 'reader', p: 25 }); if (sec() !== 182) return 'qo‘shilmadi ' + sec();
      let l = w.db.prepare("SELECT * FROM live WHERE user = '2'").get(); if (l.since !== now - 120e3 || l.title !== 'alisa' || l.pct !== 25) return 'since ' + JSON.stringify(l);
      now += 60e3; await T({ s: 30, r: 30, b: 'emma' }); l = w.db.prepare("SELECT * FROM live WHERE user = '2'").get(); if (l.book !== 'alisa') return 'w siz joy o‘zgardi';
      await T({ s: 5, r: 0, w: 'kutubxona' }); l = w.db.prepare("SELECT * FROM live WHERE user = '2'").get(); if (l.place !== 'kutubxona' || l.book || l.since !== now) return 'kutubxona ' + JSON.stringify(l);
      await T({ s: 5, r: 5, b: 'x'.repeat(301), w: 'oshxona' }); if (w.db.prepare('SELECT COUNT(*) AS n FROM reading').get().n !== 2) return 'noto‘g‘ri kitob yozildi';
      await w.call('DELETE', '/books/alisa', { token: b });
      const uid = (await w.call('POST', '/admin/users', { token: a, body: { q: 'u2' } })).json.users[0].uid, r = await w.call('GET', '/admin/person?uid=' + uid, { token: a }), p = r.json;
      const x = p.books.find(k => k.id === 'alisa'), y = p.books.find(k => k.id === 'emma');
      if (!x?.deleted || x.sec !== 182 || x.d7 !== 182 || y.deleted || y.sec !== 30 || x.title !== 'alisa' || x.state === undefined) return 'kitoblar ' + JSON.stringify(p.books);
      if (p.user.uid !== uid || p.user.name !== 'u2' || !p.time.total || !p.live || p.events[0].kind !== 'del') return 'odam ' + JSON.stringify(p).slice(0, 300);
      if (/MAXFIY|marks/.test(JSON.stringify(p))) return 'belgi chiqdi';
      if ((await w.call('GET', '/admin/person?uid=yoq', { token: a })).status !== 404) return 'yo‘q odam';
    } finally { Date.now = real }
  },
  async 'faollik: hisob o‘chsa shaxsiy yozuvlar ketadi, bitta "bye" qoladi; jadvallar bo‘lmasa ham sayt ishlaydi'() {
    const w = await world(), a = await w.user(1), b = await w.user(2);
    await add(w, b, 'alisa', epub(1)); await w.call('POST', '/seen', { token: b, body: { w: 'reader', b: 'alisa' } }); await w.call('POST', '/time', { token: b, body: { s: 60, r: 60, b: 'alisa', w: 'reader' } });
    await w.call('DELETE', '/account', { token: b });
    for (const t of ['events', 'reading', 'live']) if (w.db.prepare(`SELECT COUNT(*) AS n FROM ${t} WHERE user = '2'`).get().n) return t + ' qoldi';
    const e = (await w.call('GET', '/admin/activity?me=0', { token: a })).json.events;
    if ((await w.call('GET', '/admin/activity?me=0&kind=del', { token: a })).json.events[0]?.kind !== 'bye') return 'o‘chirdi filtrida bye yo‘q';
    if (e.length !== 1 || e[0].kind !== 'bye' || e[0].who !== 'u2' || e[0].n !== 1 || e[0].uid !== '') return 'bye ' + JSON.stringify(e);
    const o = await world(), x = await o.user(1), y = await o.user(2); for (const t of ['events', 'reading', 'live']) o.db.exec('DROP TABLE ' + t);
    await add(o, y, 'k', epub(3));
    for (const [m, path, body] of [['POST', '/seen', { w: 'reader', b: 'k' }], ['POST', '/time', { s: 9, r: 9, b: 'k', w: 'reader' }], ['DELETE', '/books/k'], ['DELETE', '/account']])
      if ((await o.call(m, path, { token: y, body })).status !== 200) return 'jadvalsiz ' + path;
    const f = await o.call('GET', '/admin/activity', { token: x }); if (f.status !== 200 || f.json.ready !== false || f.json.events.length) return 'jadvalsiz tasma ' + f.status;
    const p = await o.call('GET', '/admin/person?uid=owner', { token: x }); if (p.status !== 200 || p.json.ready !== false) return 'jadvalsiz odam ' + p.status;
  },
  '18+ kitob: belgini faqat ega qo‘yadi; ochib bo‘lmaydi; ochiq kitob belgilansa yopiladi va boshqalarga ko‘rinmaydi; SQL bilan ham ochilmaydi': async () => {
    const w = await world(), a = await w.user(1), b = await w.user(2), P = encodeURIComponent, id = 'x.epub|1';
    const hidden = () => w.db.prepare('SELECT hidden h FROM library WHERE id = ?').get(id)?.h, lib = async t => (await w.call('GET', '/library', { token: t })).json.books;
    if ((await add(w, a, id, epub(1))).status !== 200) return 'yuklanmadi';
    await w.call('PUT', '/library/' + P(id), { token: a, body: { shared: true } }); if (hidden() !== 0) return 'ochilmadi';
    if ((await w.call('POST', '/library/' + P(id), { token: b })).status !== 200) return 'olinmadi';
    if ((await w.call('PUT', '/library/' + P(id), { token: b, body: { adult: true } })).status !== 403) return 'begona belgiladi';
    const r = await w.call('PUT', '/library/' + P(id), { token: a, body: { adult: true } }); if (r.status !== 200 || r.json.genre !== 'adult') return 'belgilanmadi ' + r.status;
    if (hidden() !== 1) return 'belgilangach yopilmadi';
    if ((await lib(b)).length) return 'boshqaga ko‘rindi';
    { const l = await lib(a); if (l.length !== 1 || !l[0].priv || l[0].genre !== 'adult') return 'egasi ko‘rmadi' }
    if ((await w.call('GET', `/books/${P(id)}/file`, { token: b })).status !== 404) return 'javonidagi begona o‘qidi';
    if ((await w.call('GET', `/library/${P(id)}/cover`, { token: b })).status === 200) return 'muqova berildi';
    const o = await w.call('PUT', '/library/' + P(id), { token: a, body: { shared: true } }); if (o.status !== 403 || hidden() !== 1) return 'ochildi ' + o.status;
    w.db.prepare('UPDATE library SET hidden = 0').run(); if (hidden() !== 1) return 'SQL bilan ochildi';
    await w.call('PUT', '/library/' + P(id), { token: a, body: { adult: false } });
    if ((await w.call('PUT', '/library/' + P(id), { token: a, body: { shared: true } })).status !== 200 || hidden() !== 0 || (await lib(b)).length !== 1) return 'belgi olingach ochilmadi';
  },
};

let bad = 0;
for (const [name, f] of Object.entries(tests)) {
  const keepAlive = setTimeout(() => { say('HANG ' + name); process.exit(2) }, 30000);
  let why; try { why = await f() } catch (e) { why = 'xato: ' + e.message }
  clearTimeout(keepAlive); if (why) bad++;
  say((why ? 'FAIL ' : 'PASS ') + name + (why ? '  (' + why + ')' : ''));
}
say(`${Object.keys(tests).length - bad}/${Object.keys(tests).length}`); process.exit(bad ? 1 : 0);
