CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, name TEXT, username TEXT, picture TEXT, created INTEGER, key_from TEXT, seen INTEGER, kat INTEGER, news_seen INTEGER, tg_news INTEGER);
CREATE TABLE IF NOT EXISTS sessions (hash TEXT PRIMARY KEY, user TEXT NOT NULL, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS logins (id TEXT PRIMARY KEY, poll TEXT NOT NULL UNIQUE, code TEXT NOT NULL, user TEXT, name TEXT, username TEXT, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS books (user TEXT NOT NULL, id TEXT NOT NULL, title TEXT, author TEXT, art INTEGER DEFAULT 0, size INTEGER DEFAULT 0, file INTEGER DEFAULT 0, cover INTEGER DEFAULT 0, n INTEGER DEFAULT 0, at INTEGER DEFAULT 0, pct INTEGER DEFAULT 0, chapter TEXT DEFAULT '', last INTEGER DEFAULT 0, deleted INTEGER DEFAULT 0, marks TEXT DEFAULT '[]', dev TEXT DEFAULT '', lang TEXT DEFAULT '', wish INTEGER DEFAULT 0, PRIMARY KEY (user, id));
CREATE TABLE IF NOT EXISTS translations (hash TEXT PRIMARY KEY, t TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS library (id TEXT PRIMARY KEY, title TEXT, author TEXT, art INTEGER DEFAULT 0, size INTEGER DEFAULT 0, hash TEXT NOT NULL, cover INTEGER DEFAULT 0, user TEXT NOT NULL, created INTEGER, hidden INTEGER DEFAULT 0, cover_file TEXT, book_file TEXT, opened INTEGER, lang TEXT, genre TEXT);
-- genre: o'zbekcha kitobning Kutubxonadagi janrlari (src/index.html dagi UZ_G kalitlari, vergul bilan; boshidagi * mashhur kitob). Mavjud baza uchun: ALTER TABLE library ADD COLUMN genre TEXT;
CREATE TABLE IF NOT EXISTS keys (user TEXT PRIMARY KEY, key TEXT NOT NULL, at INTEGER);
CREATE TABLE IF NOT EXISTS usage (user TEXT NOT NULL, day INTEGER NOT NULL, n INTEGER DEFAULT 0, PRIMARY KEY (user, day));
CREATE TABLE IF NOT EXISTS keylog (at INTEGER, user TEXT, why TEXT);
CREATE TABLE IF NOT EXISTS voice (hash TEXT PRIMARY KEY, bytes INTEGER, at INTEGER);
-- sayt egasini tez topish uchun (ixtiyoriy, kod busiz ham ishlaydi)
CREATE INDEX IF NOT EXISTS users_created ON users (created);
-- kunlik faollar (egasining statistikasi)
CREATE TABLE IF NOT EXISTS daily (day INTEGER NOT NULL, user TEXT NOT NULL, PRIMARY KEY (day, user)) WITHOUT ROWID;
-- mavjud bazada avval: ALTER TABLE users ADD COLUMN seen INTEGER; ALTER TABLE users ADD COLUMN kat INTEGER; (kat: 0 bo'lsa katalog shu odamga yopiq, qolganida ochiq)
CREATE INDEX IF NOT EXISTS users_seen ON users (seen);
-- mavjud baza uchun: ALTER TABLE users ADD COLUMN news_seen INTEGER; ALTER TABLE users ADD COLUMN tg_news INTEGER; (yangi kitob xabari; news_seen: saytda ko'rgan vaqti, tg_news: 0 bo'lsa Telegram xulosasi o'chiq)
-- mavjud baza uchun: ALTER TABLE books ADD COLUMN dev TEXT DEFAULT '';
-- mavjud baza uchun: ALTER TABLE books ADD COLUMN lang TEXT DEFAULT ''; ALTER TABLE books ADD COLUMN wish INTEGER DEFAULT 0;
-- kichik holat yozuvlari (masalan, KV dan R2 ga ko'chirish qayergacha kelgani)
CREATE TABLE IF NOT EXISTS state (k TEXT PRIMARY KEY, v TEXT);
-- saytda o'tkazilgan vaqt, soniyada: har odamga kuniga bitta qator (sec jami, read shundan kitob ochiq turgani, at oxirgi yozuv)
CREATE TABLE IF NOT EXISTS spent (user TEXT NOT NULL, day INTEGER NOT NULL, sec INTEGER NOT NULL DEFAULT 0, read INTEGER NOT NULL DEFAULT 0, at INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (user, day)) WITHOUT ROWID;
-- token sarfi (egasining "Tokenlar" bo'limi): day Toshkent sutkasi, n so'rovlar, bad shundan muvaffaqiyatsizi, inp kirish, out chiqish, think o'ylash
CREATE TABLE IF NOT EXISTS tokens (day INTEGER NOT NULL, svc TEXT NOT NULL, model TEXT NOT NULL, kind TEXT NOT NULL, src TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0, bad INTEGER NOT NULL DEFAULT 0, inp INTEGER NOT NULL DEFAULT 0, out INTEGER NOT NULL DEFAULT 0, think INTEGER NOT NULL DEFAULT 0, cached INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, svc, model, kind, src)) WITHOUT ROWID;
-- o'sha sarf boshqa kesimda: dim u odam, b kitob nomi, l kitob tili, h kun soati; cached: kirishning xizmat keshidan o'qilgan qismi
CREATE TABLE IF NOT EXISTS tokens_by (day INTEGER NOT NULL, dim TEXT NOT NULL, id TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0, bad INTEGER NOT NULL DEFAULT 0, inp INTEGER NOT NULL DEFAULT 0, out INTEGER NOT NULL DEFAULT 0, think INTEGER NOT NULL DEFAULT 0, cached INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, dim, id)) WITHOUT ROWID;
-- faollik (egasining "Faollik" bo'limi): harakatlar tasmasi. kind: in kirdi, open kitob ochdi, add javonga qo'shdi, del javondan o'chirdi (n o'qilgan foiz),
-- up saytga yukladi, bye hisobini o'chirdi (user bo'sh, who = "Ism @username", n kitoblari soni). at millisoniyada; 180 kundan eskisi o'chadi
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, user TEXT NOT NULL, kind TEXT NOT NULL, book TEXT DEFAULT '', title TEXT DEFAULT '', n INTEGER DEFAULT 0, who TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS events_at ON events (at);
CREATE INDEX IF NOT EXISTS events_user ON events (user, at);
-- har kitob ichida o'tkazilgan vaqt, soniyada: odam, kitob va kunga bitta qator (at oxirgi yozuv); 400 kundan eskisi o'chadi
CREATE TABLE IF NOT EXISTS reading (user TEXT NOT NULL, book TEXT NOT NULL, day INTEGER NOT NULL, sec INTEGER NOT NULL DEFAULT 0, title TEXT DEFAULT '', at INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (user, book, day)) WITHOUT ROWID;
-- hozir kim nima qilyapti: place home | kutubxona | reader | boshqaruv; since shu joy (yoki kitob)da qachondan beri
CREATE TABLE IF NOT EXISTS live (user TEXT PRIMARY KEY, at INTEGER NOT NULL, place TEXT DEFAULT '', book TEXT DEFAULT '', title TEXT DEFAULT '', pct INTEGER DEFAULT 0, since INTEGER DEFAULT 0) WITHOUT ROWID;
-- minglab yopiq kitob bo'lganda ham ochiqlari va egasiniki tez topilsin, takror fayl hash bo'yicha aniqlansin
CREATE INDEX IF NOT EXISTS library_hidden ON library (hidden, user);
CREATE INDEX IF NOT EXISTS library_hash ON library (hash);
-- 18+ kitob (genre ichida "adult" kaliti) hech qachon hammaga ochiq bo'lmaydi: ochishga urinish e'tiborsiz qoladi, ochiq kitobga 18+ qo'yilsa yopiladi.
-- Kalitlar: Kutubxonadagi "Mening kitoblarim" kategoriyalari (src/index.html dagi MY_G) ham shu ustunda turadi
CREATE TRIGGER IF NOT EXISTS library_adult_open BEFORE UPDATE OF hidden ON library WHEN NEW.hidden = 0 AND instr(',' || COALESCE(NEW.genre, '') || ',', ',adult,') > 0 BEGIN SELECT RAISE(IGNORE); END;
CREATE TRIGGER IF NOT EXISTS library_adult_mark AFTER UPDATE OF genre ON library WHEN NEW.hidden = 0 AND instr(',' || COALESCE(NEW.genre, '') || ',', ',adult,') > 0 BEGIN UPDATE library SET hidden = 1 WHERE id = NEW.id; END;
CREATE TRIGGER IF NOT EXISTS library_adult_new AFTER INSERT ON library WHEN NEW.hidden = 0 AND instr(',' || COALESCE(NEW.genre, '') || ',', ',adult,') > 0 BEGIN UPDATE library SET hidden = 1 WHERE id = NEW.id; END;
