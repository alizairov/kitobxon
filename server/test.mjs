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
const net = { tgWebhook: { ok: true }, gemini: null };
globalThis.fetch = async (url, opt = {}) => {
  url = String(url);
  if (url.includes('api.telegram.org')) return Response.json(url.endsWith('/setWebhook') ? net.tgWebhook : { ok: true });
  if (url.includes('pageSize=1000')) return Response.json({ models: [{ name: 'models/gemini-3-flash', supportedGenerationMethods: ['generateContent'] }] });
  if (url.endsWith('/interactions')) return new Response(new Uint8Array(30000));
  if (url.includes(':generateContent')) return Response.json({ candidates: [{ content: { parts: [{ text: JSON.stringify(net.gemini) }] } }] });
  throw Error('kutilmagan so‘rov ' + url);
};

async function world(extra = {}) {
  const worker = (await import(tmp + '?' + Math.random())).default; // har sinovga toza xotira
  const db = new DatabaseSync(':memory:'); db.exec(schema);
  const log = [], kv = new Map(), kvPuts = [], hooks = {};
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
    },
    AI: { run: async () => ({ audio: Buffer.alloc(400).toString('base64') }) },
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
  return { env, db, kv, kvPuts, log, hooks, call, user, waits };
}
const epub = (n, size = 100) => { const a = new Uint8Array(size); a.set([0x50, 0x4b, 3, 4]); a[10] = n; return a };
const P = id => encodeURIComponent(id);
const add = async (w, token, id, data) => {
  await w.call('PUT', '/books/' + P(id), { token, body: { title: id, size: data.length } });
  return w.call('PUT', '/books/' + P(id) + '/file', { token, raw: data });
};

const tests = {
  async 'oddiy oqim: kirish, yuklash, ulashish, olish, joy, belgi, yopilgandan keyin ham o‘qish'() {
    const w = await world(), a = await w.user(1), b = await w.user(2), id = 'x.epub|100';
    const me = await w.call('GET', '/me', { token: a }), me2 = await w.call('GET', '/me', { token: b });
    if (!me.json.user.owner || me2.json.user.owner) return 'ega noto‘g‘ri';
    if ((await add(w, a, id, epub(1))).status !== 200) return 'yuklanmadi';
    if ((await w.call('GET', `/books/${P(id)}/file`, { token: a })).status !== 200) return 'o‘z fayli ochilmadi';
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
  async 'Gemini: kalit, tarjima, tushuntirish, ovoz (egasining kaliti)'() {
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
  async 'GEMINI_KEY zaxirasi faqat egaga'() {
    const w = await world({ GEMINI_KEY: 'A'.repeat(39) }), a = await w.user(1), b = await w.user(2); net.gemini = [{ i: 0, t: 'salom' }];
    if ((await w.call('POST', '/translate', { token: a, body: { list: ['a'] } })).status !== 200) return 'ega';
    if ((await w.call('POST', '/translate', { token: b, body: { list: ['b'] } })).status !== 501) return 'boshqa odamga berildi';
    if ((await w.call('POST', '/voice', { token: b, body: { text: 'hello' } })).status !== 200) return 'ovoz';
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
    const w = await world(), a = await w.user(1); let bad = 0;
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
};

let bad = 0;
for (const [name, f] of Object.entries(tests)) {
  const keepAlive = setTimeout(() => { say('HANG ' + name); process.exit(2) }, 30000);
  let why; try { why = await f() } catch (e) { why = 'xato: ' + e.message }
  clearTimeout(keepAlive); if (why) bad++;
  say((why ? 'FAIL ' : 'PASS ') + name + (why ? '  (' + why + ')' : ''));
}
say(`${Object.keys(tests).length - bad}/${Object.keys(tests).length}`); process.exit(bad ? 1 : 0);
