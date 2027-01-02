# Sarvaraq (kitobxon)

Inglizcha va arabcha EPUB kitoblarni o‘zbekcha tarjima bilan o‘qish uchun ilova: https://sarvaraq.uz/

- Kompyuterda kursorni so‘z ustiga olib borsangiz, telefonda so‘zni bossangiz, so‘z va gapning tarjimasi chiqadi.
- Matnni tanlab, “Ta’sir qildi” yoki “Iqtibos” deb belgilash mumkin; ular tarjimasi bilan ro‘yxatda yig‘iladi.
- Tushunmagan gapni tanlab, “Tushuntir” bosilsa, Gemini uni oldingi matnga bog‘lab, sodda o‘zbekchada izohlaydi.
- So‘zni bosib “Shu yerdan o‘qib ber” desangiz, ilova ovoz chiqarib o‘qiydi va aytilayotgan so‘zning tarjimasini ko‘rsatib boradi.
- Hamma funksiya katalogdan olingan va odam o‘zi yuklagan har qanday EPUB’da ishlaydi. Kitob tili matnning o‘zidan aniqlanadi (fayldagi til yozuvi noto‘g‘ri bo‘lsa ham); inglizcha, arabcha va o‘zbekchadan boshqa tillar ro‘yxati `TIL` da (`src/index.html` va `server/worker.js`, bir xil bo‘lsin). Eski kodlash (windows-1251, UTF-16) va buzuq OPF ham ochiladi. Tekshirish: `npm run build && python3 tools/sinov_kitob.py`.
- Kitob tili fayldan o‘zi aniqlanadi. Arabcha kitob o‘ngdan chapga, nasx harfida ochiladi (sahifa chapga varaqlanadi). Arabcha kitobda oldindan o‘qib qo‘yilgan sun’iy erkak ovozi (Chatterbox) bo‘lsa, o‘sha o‘qiydi; bo‘lmagan har qanday arabcha bob yoki kitobni brauzerning o‘zi o‘qiydi (Supertonic 3, sun’iy ovoz, M1). Model birinchi marta so‘rab yuklanadi (~212 MB) va qurilmada saqlanadi; fayllari `tts/` da (`voice/tts_pack.py` tayyorlagan, shartlari: `tts/supertonic3/NOTICE.txt`). Qurilma ko‘tara olmasa, arabcha qurilma ovozi yoki Gemini ovozi ishlaydi. Michael ovozi faqat oldindan o‘qib qo‘yilgan inglizcha boblarda (`voice/michael/`); qolgan inglizcha va boshqa tildagi boblarni ham Supertonic o‘qiydi. O‘zbekchada avval Gemini ovozi, chegara tugasa Supertonic (u o‘zbekchaga maxsus o‘rgatilmagan).
- “Avto” fon qurilmaning yorug‘ yoki tungi rejimiga ergashadi. Sahifa ostidagi yozuvni bosib, bobda va kitobda qancha qolganini ko‘rish mumkin.
- Bosh sahifada so‘nggi o‘qilganlar turadi. Boshqa qurilmada uzoqroq o‘qigan bo‘lsangiz, ilova o‘sha yerga o‘tishni so‘raydi.
- Telegram orqali kiriladi. Yuklangan kitob boshqa o‘quvchilarga ko‘rinmaydi (sayt egasi tartib uchun yuklangan kitoblarni ko‘ra oladi), “Umumiy kutubxonaga qo‘shish” bosilsa hammaga ochiladi; belgilar va o‘qilgan joy har kimning o‘zida. Tarjima uchun sahifa matni Google Translate'ga (zaxirada MyMemory'ga) yuboriladi.
- Adabiy tarjima, “Tushuntir” va Gemini ovozi kirgan har bir o‘quvchida kalitsiz ishlaydi: sayt egasining kaliti orqali, kunlik chegara bilan (tarjima matni Google’ga yuboriladi). Chegara tugasa yoki xizmat band bo‘lsa, oddiy tarjima va boshqa ovoz davom etadi. O‘z bepul Gemini kalitingizni qo‘shsangiz, kunlik chegara bo‘lmaydi; kalit hisobingizda shifrlangan holda turadi.
- Ro‘yxatdan o‘tgan hamma uchun “Katalog” (`#katalog`), uch tilda; sayt egasi uni “Boshqaruv → Foydalanuvchilar”da istalgan odamga yopib qo‘ya oladi. Inglizcha: Project Gutenberg (daraja, hajm filtri va saralash bilan). Arabcha: [Hindawi Foundation](https://www.safahat.org/), [arabcha Vikimanba](https://ar.wikisource.org/) va [OpenITI](https://github.com/OpenITI) mumtoz matnlar korpusi — jami 6 760 kitob (Hindawi 1 850, Vikimanba 11, OpenITI 4 899); janr, davr, manba filtri; o‘ngdan chapga. Bir bosishda javonga qo‘shiladi yoki o‘qiladi. Ro‘yxatlar `catalog/` da, EPUB faqat tugma bosilganda olinadi: Hindawi va Vikimanbadan server orqali, OpenITI matni esa brauzerning o‘zida GitHub’dan yuklanib EPUB qilinadi (`src/index.html` dagi `oiBook`; litsenziya CC BY-NC-SA 4.0, manba kitob ichida yoziladi, notijorat ulashish mumkin). Olingan kitob shaxsiy bo‘lib qoladi (Hindawi kitobini umumiy kutubxonaga qo‘shib bo‘lmaydi, ularning shartlari shunday). Arabcha diniy kitoblar ham hammasi kiradi (egasining qarori: “hammasini olamiz, keyin tozalaymiz”); faqat `tools/ar/taqiq.txt` dagilar va shia, zaydiy, ibodiy to‘plamlar chiqariladi, katalog hali qo‘lda tekshirilmagan: `tools/ar/policy.md`. Arabchada ham hajm, daraja, filtr va saralash bor: ularni `katalog-ar.yml` workflow o‘lchaydi (`tools/ar/qiyinlik.md`; OpenITI kitoblarining darajasi o‘lchanmaydi). Arabcha ro‘yxatni qayta yig‘ish: `python3 tools/ar/openiti.py` (OpenITI ro‘yxati `tools/ar/openiti.tsv` ni yangilaydi; internet va git kerak), keyin `python3 tools/katalog_ar.py`, keyin `npm run build` (katalogdagi kitoblar soni uchun).
- Katalogda “O‘zbekcha” bo‘limi: Vikimanbadagi (wikisource.org) o‘zbekcha matnlar — “O‘tkan kunlar”, “Kecha va kunduz”, mumtoz va jadid mualliflar. Faqat 1956-yil va undan oldin vafot etgan mualliflar kiradi (himoya muddati: umr + 70 yil). Ro‘yxat ham, EPUB ham brauzerning o‘zida Vikimanba API’sidan yig‘iladi (`src/index.html` dagi `uzMake`, `uzBook`); ro‘yxat qurilmada 3 kun saqlanadi. O‘zbekcha kitobda tarjima oynalari chiqmaydi; “Tushuntir” eskirgan so‘zlarni hozirgi o‘zbekchada izohlaydi.
- Kitoblarda o‘quvchilar bahosi ko‘rinadi: yulduzchalar, o‘rtacha baho, baholar soni va “Bestseller” (500 mingdan ortiq baho), “Yuqori baho” (4,15 va undan baland), “Mashhur” (150 mingdan ortiq baho) belgilari. Katalogda, kitob oynasida, javonda va umumiy kutubxonada chiqadi; katalogda “O‘quvchilar eng yuqori baholaganlar” qatori va baho bo‘yicha saralash bor. Manba: Goodreads o‘quvchilari baholari, [goodbooks-10k](https://github.com/zygmuntz/goodbooks-10k) ochiq to‘plami (eng ko‘p baholangan 10 ming kitob, 2017-yil holati). Ro‘yxatda yo‘q kitobda baho ko‘rsatilmaydi. Qayta yig‘ish: `python3 tools/baho.py books.csv` (`catalog/baho.json`, `catalog/baho-nom.json`).
- Sayt egasi “Boshqaruv” bo‘limida yuklangan kitoblar, ro‘yxatdan o‘tganlar va foydalanish statistikasini ko‘radi (belgi matni, kalit va o‘qilgan joy ko‘rsatilmaydi).

## O‘zgartirish

Kod `src/index.html` ichida. `index.html` undan yig‘iladi:

```
npm install
npm run build
```

## Server (Cloudflare Worker)

`server/worker.js`: Telegram orqali kirish, umumiy kutubxona, shaxsiy javon va belgilar, adabiy tarjima. Birinchi kirgan hisob sayt egasi: istalgan yuklangan kitobni ko‘radi, olib tashlaydi va qaytaradi. Umumiy kalitning kunlik chegaralari: `worker.js` dagi `SHARED`.

- `BOT_TOKEN` (Secret): BotFather dagi bot tokeni, faqat Cloudflare panelida turadi. `wrangler.jsonc` dagi `BOT_ID` shu bot raqamiga mos bo‘lishi kerak.
- `GEMINI_KEY` (ixtiyoriy Secret): egasi saytda kalit kiritmagan bo‘lsa ishlatiladigan zaxira kalit (egasi va o‘z kaliti yo‘q o‘quvchilar uchun).
- Fayllar ombori: kitob, muqova va Gemini ovozi Cloudflare R2 da (`kitobxon` ombori, `BUCKET`; bepul 10 GB, sayt 9 GB dan oshirmaydi). Avvalgi KV dagi fayllar har 5 daqiqada ishlaydigan ko‘chirish bilan R2 ga o‘tadi, tugagach KV da faqat vaqtinchalik ovoz keshi qoladi. `BUCKET` bo‘lmasa, eskidek KV ishlaydi (chegara 520 MB).
- Jadvallar: `server/schema.sql`.
