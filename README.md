# Sarvaraq (kitobxon)

Inglizcha va arabcha EPUB kitoblarni o‘zbekcha tarjima bilan o‘qish uchun ilova: https://sarvaraq.uz/

- Kompyuterda kursorni so‘z ustiga olib borsangiz, telefonda so‘zni bossangiz, so‘z va gapning tarjimasi chiqadi.
- Matnni tanlab, “Ta’sir qildi” yoki “Iqtibos” deb belgilash mumkin; ular tarjimasi bilan ro‘yxatda yig‘iladi.
- Tushunmagan gapni tanlab, “Tushuntir” bosilsa, Gemini uni oldingi matnga bog‘lab, sodda o‘zbekchada izohlaydi.
- So‘zni bosib “Shu yerdan o‘qib ber” desangiz, ilova ovoz chiqarib o‘qiydi va aytilayotgan so‘zning tarjimasini ko‘rsatib boradi.
- Kitob tili fayldan o‘zi aniqlanadi. Arabcha kitob o‘ngdan chapga, nasx harfida ochiladi (sahifa chapga varaqlanadi). Arabcha kitobda oldindan o‘qib qo‘yilgan sun’iy erkak ovozi (Chatterbox) bo‘lsa, o‘sha o‘qiydi; bo‘lmagan har qanday arabcha bob yoki kitobni brauzerning o‘zi o‘qiydi (Supertonic 3, sun’iy ovoz, M1). Model birinchi marta so‘rab yuklanadi (~212 MB) va qurilmada saqlanadi; fayllari `tts/` da (`voice/tts_pack.py` tayyorlagan, shartlari: `tts/supertonic3/NOTICE.txt`). Qurilma ko‘tara olmasa, arabcha qurilma ovozi yoki Gemini ovozi ishlaydi. Michael ovozi faqat inglizcha.
- “Avto” fon qurilmaning yorug‘ yoki tungi rejimiga ergashadi. Sahifa ostidagi yozuvni bosib, bobda va kitobda qancha qolganini ko‘rish mumkin.
- Bosh sahifada so‘nggi o‘qilganlar turadi. Boshqa qurilmada uzoqroq o‘qigan bo‘lsangiz, ilova o‘sha yerga o‘tishni so‘raydi.
- Telegram orqali kiriladi. Yuklangan kitob avval faqat egasiga ko‘rinadi, “Umumiy kutubxonaga qo‘shish” bosilsa hammaga ochiladi; belgilar va o‘qilgan joy har kimning o‘zida. Tarjima uchun sahifa matni Google Translate'ga (zaxirada MyMemory'ga) yuboriladi.
- Adabiy tarjima ixtiyoriy: o‘z bepul Gemini kalitingizni bir marta qo‘yasiz. Kalit hisobingizda shifrlangan holda turadi va barcha qurilmalaringizda ishlaydi.

## O‘zgartirish

Kod `src/index.html` ichida. `index.html` undan yig‘iladi:

```
npm install
npm run build
```

## Server (Cloudflare Worker)

`server/worker.js`: Telegram orqali kirish, umumiy kutubxona, shaxsiy javon va belgilar, adabiy tarjima. Birinchi kirgan hisob sayt egasi: umumiy kutubxonadan istalgan kitobni olib tashlay oladi.

- `BOT_TOKEN` (Secret): BotFather dagi bot tokeni, faqat Cloudflare panelida turadi. `wrangler.jsonc` dagi `BOT_ID` shu bot raqamiga mos bo‘lishi kerak.
- `GEMINI_KEY` (ixtiyoriy Secret): faqat sayt egasi uchun zaxira kalit.
- Jadvallar: `server/schema.sql`.
