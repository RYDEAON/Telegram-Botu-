# telegram botu - hava durumu, hatirlatici, kur, mini oyunlar
# token .env dosyasinda: TELEGRAM_BOT_TOKEN=...
import logging
import os
import random
import re
from pathlib import Path

import httpx
import truststore
from telegram import Update
from telegram.helpers import escape_markdown
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# windows sertifika deposunu kullansin (yoksa ssl hatasi veriyor)
truststore.inject_into_ssl()

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("bot")

HTTP_TIMEOUT = 15
GRAM_PER_OUNCE = 31.1035


# Ayarlar

def load_token():
    env_file = Path(__file__).with_name(".env")
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() and not key.strip().startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN bulunamadi! .env dosyasina TELEGRAM_BOT_TOKEN=... satirini ekle."
        )
    return token


def tr_number(value, decimals=0):
    # 5897.4 -> 5.897 , 51.656 -> 51,66
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "X").replace(".", ",").replace("X", ".")


def temp(value):
    # -0 yazmasin diye +0
    return round(value) + 0


async def get_json(url, params=None):
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        r = await client.get(url, params=params)
        r.raise_for_status()
        return r.json()


# Genel komutlar

HELP_TEXT = (
    "Merhaba! Yapabildiklerim:\n\n"
    "🌤 *Hava durumu*\n"
    "/hava İstanbul\n\n"
    "⏰ *Hatırlatıcı*\n"
    "/hatirlat 10dk Çay demle\n"
    "/hatirlatmalar - bekleyenleri listele\n"
    "/iptal 1 - hatırlatmayı iptal et\n"
    "Süreler: 30sn, 10dk, 2sa, 1g\n\n"
    "💱 *Döviz ve altın*\n"
    "/kur\n\n"
    "🎲 *Mini oyunlar*\n"
    "/zar - zar at\n"
    "/yazitura - yazı tura at\n"
    "/tahmin - 1-100 arası sayı tahmin oyunu\n\n"
    "/yardim - bu mesaj"
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP_TEXT, parse_mode="Markdown")


# Hava durumu (Open-Meteo, anahtar gerektirmez)

WEATHER_CODES = {
    0: ("Açık", "☀️"),
    1: ("Az bulutlu", "🌤"), 2: ("Parçalı bulutlu", "⛅"), 3: ("Kapalı", "☁️"),
    45: ("Sisli", "🌫"), 48: ("Kırağılı sis", "🌫"),
    51: ("Hafif çiseleme", "🌦"), 53: ("Çiseleme", "🌦"), 55: ("Yoğun çiseleme", "🌧"),
    56: ("Dondurucu çiseleme", "🌧"), 57: ("Dondurucu çiseleme", "🌧"),
    61: ("Hafif yağmur", "🌦"), 63: ("Yağmur", "🌧"), 65: ("Kuvvetli yağmur", "🌧"),
    66: ("Dondurucu yağmur", "🌧"), 67: ("Dondurucu yağmur", "🌧"),
    71: ("Hafif kar", "🌨"), 73: ("Kar", "🌨"), 75: ("Yoğun kar", "❄️"), 77: ("Kar taneleri", "🌨"),
    80: ("Hafif sağanak", "🌦"), 81: ("Sağanak", "🌧"), 82: ("Şiddetli sağanak", "⛈"),
    85: ("Kar sağanağı", "🌨"), 86: ("Yoğun kar sağanağı", "❄️"),
    95: ("Gök gürültülü fırtına", "⛈"), 96: ("Dolulu fırtına", "⛈"), 99: ("Şiddetli dolu", "⛈"),
}


async def hava(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Hangi şehir? Örnek: /hava Ankara")
        return
    city = " ".join(context.args)
    try:
        geo = await get_json(
            "https://geocoding-api.open-meteo.com/v1/search",
            {"name": city, "count": 1, "language": "tr"},
        )
        if not geo.get("results"):
            await update.message.reply_text(f"'{city}' diye bir yer bulamadım 🤔")
            return
        place = geo["results"][0]
        data = await get_json(
            "https://api.open-meteo.com/v1/forecast",
            {
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
                           "wind_speed_10m,weather_code",
                "daily": "temperature_2m_max,temperature_2m_min",
                "timezone": "auto",
                "forecast_days": 1,
            },
        )
    except httpx.HTTPError:
        log.exception("Hava durumu alinamadi")
        await update.message.reply_text("Hava durumu servisine ulaşamadım, biraz sonra tekrar dene.")
        return

    cur = data["current"]
    desc, emoji = WEATHER_CODES.get(cur["weather_code"], ("Bilinmiyor", "🌡"))
    name = escape_markdown(place["name"] + (f", {place['country']}" if place.get("country") else ""))
    text = (
        f"{emoji} *{name}*\n"
        f"{desc}\n\n"
        f"🌡 Sıcaklık: {temp(cur['temperature_2m'])}°C (hissedilen {temp(cur['apparent_temperature'])}°C)\n"
        f"📈 Bugün: en düşük {temp(data['daily']['temperature_2m_min'][0])}°C, "
        f"en yüksek {temp(data['daily']['temperature_2m_max'][0])}°C\n"
        f"💧 Nem: %{cur['relative_humidity_2m']}\n"
        f"💨 Rüzgar: {cur['wind_speed_10m']:.0f} km/s"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# Hatirlatici

UNITS = {
    "sn": 1, "s": 1, "saniye": 1,
    "dk": 60, "m": 60, "dakika": 60,
    "sa": 3600, "h": 3600, "saat": 3600,
    "g": 86400, "gun": 86400, "gün": 86400, "d": 86400,
}


def parse_duration(text):
    # 10dk, 2sa, 1g30dk -> saniye
    parts = re.findall(r"(\d+)\s*([a-z]+)", text.lower())
    if not parts or "".join(n + u for n, u in parts) != re.sub(r"\s", "", text.lower()):
        return None
    total = 0
    for number, unit in parts:
        if unit not in UNITS:
            return None
        total += int(number) * UNITS[unit]
    return total or None


def format_duration(seconds):
    out = []
    for name, size in (("gün", 86400), ("saat", 3600), ("dakika", 60), ("saniye", 1)):
        if seconds >= size:
            out.append(f"{seconds // size} {name}")
            seconds %= size
    return " ".join(out)


async def send_reminder(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    await context.bot.send_message(job.chat_id, f"⏰ Hatırlatma: {job.data}")


async def hatirlat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("Kullanım: /hatirlat 10dk Çay demle")
        return
    seconds = parse_duration(context.args[0])
    if seconds is None:
        await update.message.reply_text("Süreyi anlayamadım. Örnekler: 30sn, 10dk, 2sa, 1g, 1sa30dk")
        return
    if seconds > 30 * 86400:
        await update.message.reply_text("En fazla 30 gün sonrası için hatırlatabilirim.")
        return
    message = " ".join(context.args[1:])
    chat_id = update.effective_chat.id
    context.job_queue.run_once(
        send_reminder, seconds, chat_id=chat_id, name=str(chat_id), data=message
    )
    await update.message.reply_text(f"Tamam! {format_duration(seconds)} sonra hatırlatacağım: {message}")


def chat_jobs(context, chat_id):
    jobs = context.job_queue.get_jobs_by_name(str(chat_id))
    return sorted(jobs, key=lambda j: j.next_t)


async def hatirlatmalar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    jobs = chat_jobs(context, update.effective_chat.id)
    if not jobs:
        await update.message.reply_text("Bekleyen hatırlatman yok.")
        return
    now = update.message.date
    lines = []
    for i, job in enumerate(jobs, 1):
        left = max(1, round((job.next_t - now).total_seconds()))
        if left >= 60:
            left = round(left / 60) * 60
        lines.append(f"{i}. {job.data} ({format_duration(left)} sonra)")
    await update.message.reply_text("Bekleyen hatırlatmalar:\n" + "\n".join(lines))


async def iptal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    jobs = chat_jobs(context, update.effective_chat.id)
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Kullanım: /iptal 1  (numaralar için /hatirlatmalar)")
        return
    index = int(context.args[0])
    if not 1 <= index <= len(jobs):
        await update.message.reply_text("Bu numarada bir hatırlatma yok.")
        return
    job = jobs[index - 1]
    job.schedule_removal()
    await update.message.reply_text(f"İptal edildi: {job.data}")


# Doviz ve altin

async def kur(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        rates = (await get_json("https://open.er-api.com/v6/latest/USD"))["rates"]
        gold = await get_json("https://api.gold-api.com/price/XAU")
    except (httpx.HTTPError, KeyError):
        log.exception("Kur alinamadi")
        await update.message.reply_text("Kur servisine ulaşamadım, biraz sonra tekrar dene.")
        return

    usd_try = rates["TRY"]

    def to_try(code):
        return usd_try / rates[code]

    gram_gold = gold["price"] / GRAM_PER_OUNCE * usd_try
    text = (
        "💱 *Güncel kurlar*\n\n"
        f"🇺🇸 Dolar: {tr_number(usd_try, 2)} TL\n"
        f"🇪🇺 Euro: {tr_number(to_try('EUR'), 2)} TL\n"
        f"🇬🇧 Sterlin: {tr_number(to_try('GBP'), 2)} TL\n\n"
        f"🥇 Gram altın: {tr_number(gram_gold)} TL\n"
        f"🥇 Ons altın: {tr_number(gold['price'])} $\n\n"
        "_Gram altın ons fiyatından hesaplanır, kuyumcu fiyatından farklı olabilir._"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# Mini oyunlar

DICE_FACES = "⚀⚁⚂⚃⚄⚅"


async def zar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    n = random.randint(1, 6)
    await update.message.reply_text(f"🎲 {DICE_FACES[n - 1]}  {n} geldi!")


async def yazitura(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(random.choice(["🪙 Yazı!", "🪙 Tura!"]))


async def tahmin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["secret"] = random.randint(1, 100)
    context.user_data["tries"] = 0
    await update.message.reply_text(
        "1 ile 100 arasında bir sayı tuttum 🤫 Tahminini yaz!\n(Vazgeçmek için: /pes)"
    )


async def pes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    secret = context.user_data.pop("secret", None)
    if secret is None:
        await update.message.reply_text("Devam eden bir oyun yok. Başlatmak için: /tahmin")
    else:
        await update.message.reply_text(f"Pes ettin! Sayı {secret} idi 😄")


async def guess(update: Update, context: ContextTypes.DEFAULT_TYPE):
    secret = context.user_data.get("secret")
    if secret is None:
        await update.message.reply_text("Ne yapabildiğimi görmek için /yardim yaz.")
        return
    text = update.message.text.strip()
    if not text.isdigit():
        await update.message.reply_text("Bir sayı yazmalısın (ya da /pes).")
        return
    number = int(text)
    context.user_data["tries"] += 1
    if number < secret:
        await update.message.reply_text("⬆️ Daha büyük")
    elif number > secret:
        await update.message.reply_text("⬇️ Daha küçük")
    else:
        tries = context.user_data["tries"]
        context.user_data.pop("secret")
        await update.message.reply_text(f"🎉 Bildin! Sayı {secret} idi. {tries} denemede buldun.")



def main():
    app = Application.builder().token(load_token()).build()

    app.add_handler(CommandHandler(["start", "yardim", "help"], start))
    app.add_handler(CommandHandler("hava", hava))
    app.add_handler(CommandHandler("hatirlat", hatirlat))
    app.add_handler(CommandHandler("hatirlatmalar", hatirlatmalar))
    app.add_handler(CommandHandler("iptal", iptal))
    app.add_handler(CommandHandler("kur", kur))
    app.add_handler(CommandHandler("zar", zar))
    app.add_handler(CommandHandler("yazitura", yazitura))
    app.add_handler(CommandHandler("tahmin", tahmin))
    app.add_handler(CommandHandler("pes", pes))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, guess))

    log.info("Bot calisiyor. Durdurmak icin Ctrl+C")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
