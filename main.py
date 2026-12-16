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
            "https://graph.facebook.com/v19.0/" + PHONE_NUMBER_ID + "/messages",
            headers={"Authorization": "Bearer " + TOKEN_ZAP, "Content-Type": "application/json"},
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
    return "https://www.google.com/maps/dir/" + quote(ORIGEM) + "/" + quote(destino) + "/"

def gemini_responder(pergunta):
    if not GEMINI_KEY:
        return "Fala! To on. O que voce quer?"
    try:
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key=" + GEMINI_KEY
        r = requests.post(url, json={"contents": [{"parts": [{"text": "Voce e a Deby, assistente jovem, casual, brasileira. Responda curto: " + pergunta}]}]}, timeout=20)
        j = r.json()
        return j["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        print("erro gemini:", e)
        return "Fala! To on. O que voce quer?"

def extrair_destino(texto):
    t = texto.lower()
    for sep in [" para ", " pra ", " ate ", " daqui a ", " daqui para ", " daqui pra "]:
        if sep in t:
            dest = t.split(sep)[-1].strip(" ,.!?").strip()
            for w in ["deby", "mapa", "rota", "me passa", "pode", "por favor"]:
                dest = dest.replace(w, "").strip()
            if dest and dest != "varginha":
                return dest.title()
    return ""

def processar(texto, numero):
    t = texto.lower().strip()
    if "spotify" in t:
        chamar_casa("/abrir", {"app": "com.spotify.music"})
        return "Abrindo o Spotify pra voce. Toque aqui que abre o app: https://open.spotify.com"
    if "youtube" in t:
        chamar_casa("/abrir", {"app": "com.google.android.youtube"})
        return "Abrindo o YouTube pra voce. Toque aqui que abre o app: https://www.youtube.com/"
    if "netflix" in t:
        chamar_casa("/abrir", {"app": "com.netflix.mediaclient"})
        return "Abrindo a Netflix. Toque aqui que abre o app: https://www.netflix.com/browse"
    if "【entity-disney¦canonical_name=Disney】" in t:
        chamar_casa("/abrir", {"app": "com.【entity-disney¦canonical_name=Disney】.disneyplus"})
        return "Abrindo o 【entity-Disney¦canonical_name=Disney】+. Toque aqui que abre o app: https://www.disneyplus.com/"
    if "prime" in t:
        chamar_casa("/abrir", {"app": "com.amazon.avod"})
        return "Abrindo o Prime Video. Toque aqui que abre o app: https://www.primevideo.com/"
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
            return "Indo pro canal " + nums[0]
        return "Qual canal?"
    if "mapa" in t or "rota" in t or "como chego" in t or "ir para" in t or "ir pra" in t or "para" in t:
        dest = extrair_destino(texto)
        if dest:
            chamar_casa("/mapa", {"destino": dest})
            link = link_maps(dest)
            return "Rota de " + ORIGEM + " pra " + dest + ". Toque aqui que abre o app Maps ja configurado: " + link
        if "mapa" in t or "rota" in t:
            return "Pra onde? Me fala assim: Mapa de Varginha para Ubatuba"
    if "abasteci" in t or "litros" in t:
        nums = re.findall(r"\d+[.,]?\d*", t)
        if len(nums) >= 2:
            litros = float(nums[0].replace(",", "."))
            km = float(nums[1].replace(",", "."))
            media = km / litros
            return "Anotado! " + str(litros) + " litros, " + str(km) + " km = " + str(round(media, 1)) + " km/l"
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
