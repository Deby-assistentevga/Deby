import os, re, json, requests
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

app = FastAPI()
TOKEN_ZAP = os.getenv("TOKEN_ZAP", "")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "")
VERIFY = os.getenv("VERIFY", "deby123")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "") or os.getenv("CHAVE_AI", "")
CASA_URL = os.getenv("CASA_URL", "")
ORIGEM = "Varginha, MG"
_vistos = set()

def enviar_whats(to, texto):
    if not TOKEN_ZAP or not PHONE_NUMBER_ID:
        return
    try:
        requests.post(
            f"https://graph.facebook.com/v19.0/{PHONE_NUMBER_ID}/messages",
            headers={"Authorization": f"Bearer {TOKEN_ZAP}", "Content-Type": "application/json"},
            json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": texto}},
            timeout=20)
    except Exception as e:
        print("erro enviar:", e)

def chamar_casa(path, dados=None):
    if not CASA_URL:
        return "casa offline"
    try:
        url = CASA_URL.rstrip("/") + path
        r = requests.post(url, json=dados or {}, timeout=15)
        return r.text[:500]
    except Exception as e:
        print("erro casa:", e)
        return "casa offline"

def link_maps(destino):
    from urllib.parse import quote
    return f"https://www.google.com/maps/dir/{quote(ORIGEM)}/{quote(destino)}/"

def gemini_responder(pergunta):
    if not GEMINI_KEY:
        return "Fala! To on. O que voce quer? Pode pedir 【entity-Spotify¦canonical_name=Spotify】, YouTube, rota, TV."
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_KEY}"
        r = requests.post(url, json={"contents": [{"parts": [{"text": f"Voce e a Deby, assistente jovem, casual, brasileira. Responda curto: {pergunta}"}]}]}, timeout=20)
        j = r.json()
        return j["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        print("erro gemini:", e)
        return "Fala! To on. O que voce quer? Pode pedir 【entity-Spotify¦canonical_name=Spotify】, YouTube, rota, TV."

def processar(texto, numero):
    t = texto.lower().strip()
    if "spotify" in t:
        chamar_casa("/abrir", {"app": "com.spotify.music"})
        return "Abrindo o Spotify pra voce. Toque aqui pra abrir na hora: https://open.spotify.com"
    if "youtube" in t:
        chamar_casa("/abrir", {"app": "com.google.android.youtube"})
        return "Abrindo o YouTube pra voce. Toque aqui pra abrir na hora: https://youtube.com"
    if "【entity-netflix¦canonical_name=Netflix】" in t:
        chamar_casa("/abrir", {"app": "com.【entity-netflix¦canonical_name=Netflix】.mediaclient"})
        return "Abrindo a 【entity-Netflix¦canonical_name=Netflix】. Toque aqui: https://netflix.com"
    if "disney" in t:
        chamar_casa("/abrir", {"app": "com.disney.disneyplus"})
        return "Abrindo o Disney+. Toque aqui: https://disneyplus.com"
    if "prime" in t:
        chamar_casa("/abrir", {"app": "com.amazon.avod"})
        return "Abrindo o 【entity-Prime Video¦canonical_name=Prime Video】. Toque aqui: https://primevideo.com"
    if "liga" in t and "tv" in t:
        chamar_casa("/tv/ligar", {})
        return "Ligando a TV"
    if "desliga" in t and "tv" in t:
        chamar_casa("/tv/desligar", {})
        return "Desligando a TV"
    if "aumenta" in t and ("tv" in t or "volume" in t):
        chamar_casa("/tv/volume_mais", {})
        return "Aumentei o volume"
    if "abaixa" in t and ("tv" in t or "volume" in t):
        chamar_casa("/tv/volume_menos", {})
        return "Abaixei o volume"
    if "canal" in t:
        nums = re.findall(r"\d+", t)
        if nums:
            chamar_casa("/tv/canal", {"canal": int(nums[0])})
            return f"Indo pro canal {nums[0]}"
        return "Qual canal?"
    if "rota" in t or "ir para" in t or "ir pra" in t:
        destino = texto
        for p in ["rota", "ir para", "ir pra", "deby", "daqui a", "daqui para"]:
            destino = re.sub(p, "", destino, flags=re.I)
        destino = destino.strip(" ,.!?").strip()
        if not destino:
            return "Pra onde? Me fala o destino."
        return f"Rota de {ORIGEM} pra {destino}: {link_maps(destino)}"
    if "abasteci" in t or "litros" in t:
        nums = re.findall(r"\d+[.,]?\d*", t)
        if len(nums) >= 2:
            litros = float(nums[0].replace(",", "."))
            km = float(nums[1].replace(",", "."))
            return f"Anotado! {litros} litros, {km} km = {km/litros:.1f} km/l"
    return gemini_responder(texto)

@app.get("/webhook")
async def verificar(request: Request):
    q = dict(request.query_params)
    if q.get("hub.verify_token") == VERIFY:
        return PlainTextResponse(q.get("hub.challenge", ""))
    return PlainTextResponse("erro", status_code=403)

@app.post("/webhook")
async def receber(request: Request):
    try:
        body = await request.json()
    except:
        return {"ok": True}
    try:
        entry = body.get("entry", [{}])[0]
        change = entry.get("changes", [{}])[0]
        value = change.get("value", {})
        msgs = value.get("messages", [])
        if not msgs:
            return {"ok": True}
        m = msgs[0]
        mid = m.get("id", "")
        if mid in _vistos:
            return {"ok": True}
        _vistos.add(mid)
        numero = m.get("from", "")
        texto = m.get("text", {}).get("body", "") if m.get("type") == "text" else ""
        if not texto:
            return {"ok": True}
        resposta = processar(texto, numero)
        enviar_whats(numero, resposta)
    except Exception as e:
        print("erro webhook:", e)
    return {"ok": True}

@app.get("/")
async def home():
    return {"status": "Deby on"}
