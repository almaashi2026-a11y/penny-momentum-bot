import os
import time
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()  # اختياري لحماية الرابط
COOLDOWN_SECONDS = int(os.getenv("COOLDOWN_SECONDS", "300"))

last_alerts = {}


def send_telegram(message: str) -> bool:
    if not TELEGRAM_TOKEN or not CHAT_ID:
        print("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID")
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        resp = requests.post(url, json=payload, timeout=8)
        return resp.ok
    except Exception as exc:
        print(f"Telegram Error: {exc}")
        return False


@app.route("/", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "penny-momentum-bot"}), 200


@app.route("/webhook", methods=["POST"])
def webhook():
    if WEBHOOK_SECRET:
        provided = request.headers.get("X-Webhook-Secret") or request.args.get("secret", "")
        if provided != WEBHOOK_SECRET:
            return jsonify({"error": "unauthorized"}), 401

    data = request.get_json(silent=True) or {}
    symbol = str(data.get("symbol", "UNKNOWN")).upper()
    sig_type = str(data.get("type", "ALERT")).upper()
    price = data.get("price", "N/A")
    rvol = data.get("rvol", "N/A")
    vwap = data.get("vwap", "N/A")
    buy_pct = data.get("buy_pct", "N/A")

    now = time.time()
    key = f"{symbol}_{sig_type}"
    if now - last_alerts.get(key, 0) < COOLDOWN_SECONDS:
        return jsonify({"status": "skipped_cooldown"}), 200
    last_alerts[key] = now

    headers_map = {
        "EXPLOSIVE": "🚀 <b>سهم قابل للانفجار (Squeeze + BO)</b>",
        "VWAP_CROSS": "⚡ <b>تقاطع قوي فوق VWAP + سيولة</b>",
        "MOMENTUM_BO": "🔥 <b>زخم وسيولة داخلة (اختراق)</b>",
    }
    title = headers_map.get(sig_type, "📈 <b>تنبيه سهم</b>")
    tv_link = f"https://www.tradingview.com/chart/?symbol={symbol}"

    msg = (
        f"{title}\n\n"
        f"• <b>السهم:</b> ${symbol}\n"
        f"• <b>السعر الحالي:</b> ${price}\n"
        f"• <b>الـ VWAP:</b> ${vwap}\n"
        f"• <b>قوة الحجم (RVOL):</b> {rvol}x\n"
        f"• <b>سيولة الشراء:</b> {buy_pct}%\n\n"
        f"🔗 <a href='{tv_link}'>فتح الشارت على TradingView</a>"
    )

    ok = send_telegram(msg)
    return jsonify({"status": "sent" if ok else "telegram_failed"}), 200 if ok else 502


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
