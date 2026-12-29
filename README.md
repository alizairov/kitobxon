# Kitobxon

Inglizcha EPUB kitoblarni o‘zbekcha tarjima bilan o‘qish uchun ilova: https://alizairov.github.io/kitobxon/

- Kursorni so‘z ustiga olib borsangiz, so‘z va gapning tarjimasi chiqadi.
- Matnni tanlab, “Ta’sir qildi” yoki “Iqtibos” deb belgilash mumkin; ular tarjimasi bilan ro‘yxatda yig‘iladi.
- Tushunmagan gapni tanlab, “Tushuntir” bosilsa, Gemini uni oldingi matnga bog‘lab, sodda o‘zbekchada izohlaydi.
- So‘zni bosib “Shu yerdan o‘qib ber” desangiz, ilova ovoz chiqarib o‘qiydi va aytilayotgan so‘zning tarjimasini ko‘rsatib boradi.
- Kitoblar serverga yuborilmaydi, faqat brauzerda saqlanadi. Tarjima kutmasdan chiqishi uchun ochiq va keyingi sahifa matni Google Translate'ga (zaxirada MyMemory'ga) yuboriladi.
- Adabiy tarjima ixtiyoriy: sozlamalarda o‘z bepul Gemini kalitingizni qo‘yasiz. Kalit repoda emas, faqat brauzerda saqlanadi.

## O‘zgartirish

Kod `src/index.html` ichida. `index.html` undan yig‘iladi:

```
npm install
npm run build
```

## Server (Cloudflare Worker)

`server/worker.js`: Telegram orqali kirish, kitoblar va o‘qilgan joyni qurilmalar orasida sinxronlash, adabiy tarjima. Birinchi kirgan Telegram hisobi kutubxona egasi bo‘ladi, boshqalar kira olmaydi.

- `BOT_TOKEN` (Secret): BotFather dagi bot tokeni, faqat Cloudflare panelida turadi. `wrangler.jsonc` dagi `BOT_ID` shu bot raqamiga mos bo‘lishi kerak.
- `GEMINI_KEY`: maxfiy, faqat Cloudflare panelida Secret sifatida qo‘yiladi.
- Jadvallar: `server/schema.sql`.
