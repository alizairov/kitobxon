# Arabcha kitoblar: hajm va qiyinlik

`tools/ar/olchov.py` har kitobning EPUB faylini yuklab o‘lchaydi va `hajm.tsv` ga yozadi; `katalog_ar.py` shundan `catalog/ar.json` ni yig‘adi. GitHub Actions: `katalog-ar.yml`.

**Hajm:** bet = so‘z / 250 (inglizchada 275; arabcha so‘z zichroq). O‘qish vaqti: daqiqasiga 130 so‘z.

OpenITI kitoblari (`openiti:`) yuklab o‘lchanmaydi: beti metama’lumotdagi so‘z sonidan (`tok_length` / 250, `openiti.py`), darajasi noma’lum.

**Qiyinlik:** arabcha uchun Flesch kabi tayyor o‘lchov yo‘q, shuning uchun bu **o‘zimiz tuzgan taxminiy baho**; insonlar bahosi bilan tekshirilmagan.

| Belgi | Nima | Vazn |
|---|---|---|
| `sent` | gapdagi o‘rtacha so‘z (`. ! ? ؟ ۔` va abzas bo‘yicha) | 0,30 |
| `rare` | eng ko‘p uchraydigan 5000 so‘zga kirmaydigan so‘zlar ulushi | 0,30 |
| `wlen` | so‘zdagi o‘rtacha harf | 0,15 |
| `ttr` | so‘z boyligi: 1000 so‘zlik bo‘laklarda turli so‘zlar ulushi (birinchi 20 ming so‘z) | 0,15 |
| `long` | 9 va undan ko‘p harfli so‘zlar ulushi | 0,10 |

- Harakat va cho‘zgich olib tashlanadi. So‘z chastotasida أ إ آ → ا, “ال” li old qo‘shimchalar va و/ف olinadi (oddiy qoida, morfologik tahlil emas).
- Har belgi barcha kitoblar bo‘yicha z-ballga aylantiriladi (±3 bilan cheklanadi): `yengillik = 50 − 20 × Σ vazn×z`, keyin she’riyat −15, klassik −10, bolalar kitobi +5; 0–100.
- Daraja nisbiy: yengilligi yuqori ~30% “Boshlang‘ich”, o‘rtadagi ~40% “O‘rta”, quyi ~30% “Yuqori” (chegaralar `ar.json` dagi `cut`). Ya’ni daraja shu katalogdagi kitoblarga nisbatan; CEFR darajasi emas.
- So‘z chastotasi ro‘yxati (`chastota.txt`) birinchi katta yig‘ishda (kamida 100 kitob) tuziladi. Qayta ishga tushirilsa, faqat o‘lchanmagan kitoblar yuklanadi. Hammasini qayta o‘lchash: `hajm.tsv` va `chastota.txt` ni o‘chiring.
