# Yangi kitob xabari (bildirishnoma)

## Maqsad
O‘quvchi Kutubxonaga yangi kitob qo‘shilganini bilsin, lekin bezovta bo‘lmasin: umumiy sanoq (tillar bo‘yicha), bitta bo‘lsa kitob nomi.

## Nima qilinmaydi
- O‘zi ochiladigan oyna, ovoz, toast.
- Har bir kitobga alohida xabar, brauzer push-xabarlari, takroriy so‘rov (polling).

## Yondashuvlar
1. Faqat sayt ichida: eng sokin, lekin saytga kirmagan odam bilmaydi.
2. Sayt + kuniga bitta Telegram xulosasi (tanlangan): yangilik yetib boradi, kuniga ko‘pi bilan bitta xabar, o‘chirsa bo‘ladi.
3. Har safar darhol Telegram: kitoblar to‘plab ochilganda o‘nlab xabar, bezovta qiladi.

## Tuzilish
- "Yangi kitob": `library` dagi `hidden = 0` qatorlar, vaqti `COALESCE(opened, created)`; o‘zi yuklagani va Kutubxonasi yopilgan odam hisobga kirmaydi.
- `users.news_seen` (saytda ko‘rilgan vaqt), `users.tg_news` (0: o‘chiq).
- `GET /news`, `POST /news/seen`, `POST /news/tg`; matnni server tayyorlaydi (sayt va Telegramda bir xil).
- Cron: 19:00 Toshkentda oraliq ochiladi, `state.news = {from, to, after}`; har ishda 30 kishigacha.
- Takror yo‘q: belgi xabardan oldin, solishtirib yoziladi (uzilsa, ko‘pi bilan 5 kishi o‘sha kungisini olmaydi). 403: `tg_news = 0`.
- Birinchi ishga tushishda faqat vaqt yoziladi, hech narsa yuborilmaydi.
