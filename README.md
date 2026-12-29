# telegram-bot

Python ile yazdığım Türkçe Telegram botu.

## Komutlar

- `/hava <şehir>` - hava durumu
- `/hatirlat <süre> <mesaj>` - hatırlatıcı (örn. `/hatirlat 10dk çay demle`)
- `/hatirlatmalar` - bekleyen hatırlatmalar
- `/iptal <no>` - hatırlatmayı iptal et
- `/kur` - dolar, euro, sterlin, altın
- `/zar`, `/yazitura`
- `/tahmin` - sayı tahmin oyunu (`/pes` ile çıkılır)

Süreler: `30sn`, `10dk`, `2sa`, `1g`, `1sa30dk`

## Kurulum

```
pip install -r requirements.txt
```

BotFather'dan aldığın token'ı `.env` dosyasına yaz:

```
TELEGRAM_BOT_TOKEN=...
```

Çalıştır:

```
python bot.py
```

Hava durumu için Open-Meteo, kur için open.er-api.com ve gold-api.com kullanılıyor (ücretsiz, key gerekmiyor).
Hatırlatmalar bellekte tutuluyor, bot kapanınca silinir.
