import os, re, json, time, requests
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

app = FastAPI()

TOKEN_ZAP = os.getenv("TOKEN_ZAP", "")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "")
VERIFY = os.getenv("VERIFY", "deby123")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "") or os.getenv("CHAVE_AI", "")
CASA_URL = os.getenv("CASA_URL", "")
ORIGEM = "Varginha, MG"

_memoria = {"modo_voz": False, "ultimas": {}}
_vistos = set()

def enviar_whats(to, texto):
    if not TOKEN_ZAP or not PHONE_NUMBER_ID:
        return
    try:
        requests.post(
            f"https://graph.facebook.com/v19.0/{PHONE_NUMBER_ID}/messages",
            headers={"Authorization": f"Bearer {TOKEN_ZAP}", "Content-Type": "application/json"},
            json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": texto}},
            timeout=20,
        )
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
        return "Fala! Tô on, mas minha chave do Gemini tá vazia no Render. Confere GEMINI_API_KEY lá."
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-lite:generateContent?key={GEMINI_KEY}"
        r = requests.post(url, json={"contents": [{"parts": [{"text": f"Você é a Deby, assistente jovem, casual, relaxada, brasileira, fala como amiga. Responda curto e direto: {pergunta}"}]}]}, timeout=20)
        j = r.json()
        return j["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        print("erro gemini:", e)
        return "Opa, deu um bugzinho aqui na minha cabeça, tenta de novo?"

def processar(texto, numero):
    t = texto.lower().strip()

    # MODO VOZ / TEXTO - dentro da função, sem erro
    if "responder por voz" in t or "fala comigo por voz" in t or "modo voz" in t:
        _memoria["modo_voz"] = True
        return "Fechou! Agora vou responder por voz 🎙️"
    if "responder por texto" in t or "modo texto" in t or "só texto" in t:
        _memoria["modo_voz"] = False
        return "Fechou! Agora vou responder só por texto ✍️"

    # TV
    if "liga" in t and "tv" in t:
        chamar_casa("/tv/ligar", {})
        return "Ligando a TV pra você 📺"
    if "desliga" in t and "tv" in t:
        chamar_casa("/tv/desligar", {})
        return "Desligando a TV 📺"
    if "aumenta" in t and ("tv" in t or "volume" in t or "som" in t):
        chamar_casa("/tv/volume_mais", {})
        return "Aumentei o volume 🔊"
    if "abaixa" in t and ("tv" in t or "volume" in t or "som" in t):
        chamar_casa("/tv/volume_menos", {})
        return "Abaixei o volume 🔉"
    if "canal" in t:
        nums = re.findall(r"\d+", t)
        if nums:
            chamar_casa("/tv/canal", {"canal": int(nums[0])})
            return f"Indo pro canal {nums[0]} 📺"
        return "Qual canal?"

    # 【entity-SPOTIFY¦canonical_name=SPOTIFY】 / YOUTUBE / STREAMING
    if "【entity-spotify¦canonical_name=SPOTIFY】" in t:
        chamar_casa("/abrir", {"app": "com.【entity-spotify¦canonical_name=SPOTIFY】.music"})
        return "Abrindo o 【entity-Spotify¦canonical_name=SPOTIFY】 pra você 🎵"
    if "youtube" in t:
        chamar_casa("/abrir", {"app": "com.google.android.youtube"})
        return "Abrindo o YouTube pra você ▶️"
    if "【entity-netflix¦canonical_name=Netflix】" in t:
        chamar_casa("/abrir", {"app": "com.【entity-netflix¦canonical_name=Netflix】.mediaclient"})
        return "Abrindo a 【entity-Netflix¦canonical_name=Netflix】 🍿"
    if "disney" in t:
        chamar_casa("/abrir", {"app": "com.disney.disneyplus"})
        return "Abrindo o Disney+ ✨"
    if "prime" in t:
        chamar_casa("/abrir", {"app": "com.amazon.avod"})
        return "Abrindo o 【entity-Prime Video¦canonical_name=Prime Video】 🎬"

    # MAPS / ROTA - genérico, qualquer lugar
    if "rota" in t or "como chego" in t or "ir para" in t or "ir pra" in t:
        destino = texto
        for p in ["rota", "como chego", "ir para", "ir pra", "deby", "pode me passar a", "me passa a", "daqui a", "daqui para", "daqui pra"]:
            destino = re.sub(p, "", destino, flags=re.I)
        destino = destino.strip(" ,.!?").strip()
        if not destino:
            return "Pra onde? Me fala o destino que eu já te passo a rota."
        link = link_maps(destino)
        return f"Rota de {ORIGEM} pra {destino}:\n{link}\nJá deixei configurado, é só abrir e ir 🚗"

    # COMBUSTÍVEL - 40 litros 520 km = 13 km/l
    if "abasteci" in t or "litros" in t:
        nums = re.findall(r"\d+[.,]?\d*", t)
        if len(nums) >= 2:
            litros = float(nums[0].replace(",", "."))
            km = float(nums[1].replace(",", "."))
            if litros > 0:
                media = km / litros
                return f"Anotado! {litros} litros, {km} km = {media:.1f} km/l ⛽ Bora economizar!"
        return "Me fala assim: abasteci 40 litros rodei 520 km"

    # APP
    if "abre o app" in t or "abrir o app" in t or "abre o aplicativo" in t:
        return "Abre aí: Deby Base De Dados - tá com seus gastos, TV, alarmes e tudo 📱"

    # Conversa geral com Gemini
    resp = gemini_responder(texto)
    if _memoria.get("modo_voz"):
        resp = resp + "\n\n🎙️ Modo voz ligado - se quiser só texto, fala 'responder por texto'"
    return resp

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
        print(f"MSG {numero}: {texto}")
        resposta = processar(texto, numero)
        enviar_whats(numero, resposta)
    except Exception as e:
        print("erro webhook:", e)
    return {"ok": True}

@app.get("/")
async def home():
    return {"status": "Deby on", "live": True}
