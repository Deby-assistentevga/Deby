import os, re, json, base64, requests
from urllib.parse import quote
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
_modo = {}
_historico = {}
APPS = [
    ("spotify", "com.spotify.music", "Spotify", "https://open.spotify.com"),
    ("youtube", "com.google.android.youtube", "YouTube", "https://www.youtube.com/"),
    ("netflix", "com.netflix.mediaclient", "【entity-Netflix¦canonical_name=Netflix】", "https://www.netflix.com/browse"),
    ("【entity-disney¦canonical_name=Disney】", "com.【entity-disney¦canonical_name=Disney】.disneyplus", "【entity-Disney¦canonical_name=Disney】+", "https://www.disneyplus.com/"),
    ("prime", "com.amazon.avod.thirdpartyclient", "【entity-Prime Video¦canonical_name=Prime Video】", "https://www.primevideo.com/"),
    ("whatsapp", "com.whatsapp", "WhatsApp", "https://wa.me/"),
    ("【entity-instagram¦canonical_name=Instagram】", "com.【entity-instagram¦canonical_name=Instagram】.android", "【entity-Instagram¦canonical_name=Instagram】", "https://www.instagram.com/"),
]
def enviar_whats(to, texto):
    if not TOKEN_ZAP or not PHONE_NUMBER_ID:
        return
    try:
        requests.post("https://graph.facebook.com/v19.0/" + PHONE_NUMBER_ID + "/messages",
            headers={"Authorization": "Bearer " + TOKEN_ZAP, "Content-Type": "application/json"},
            json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": texto}}, timeout=20)
    except Exception as e:
        print("erro enviar:", e)
def enviar_audio_whats(to, texto):
    try:
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent?key=" + GEMINI_KEY
        payload = {"contents": [{"parts": [{"text": "Fale em portugues brasileiro, voz jovem e casual: " + texto}]}],
                   "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}}}}
        r = requests.post(url, json=payload, timeout=30)
        data = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
        audio = base64.b64decode(data)
        up = requests.post("https://graph.facebook.com/v19.0/" + PHONE_NUMBER_ID + "/media",
            headers={"Authorization": "Bearer " + TOKEN_ZAP},
            data={"messaging_product": "whatsapp", "type": "audio/ogg"},
            files={"file": ("deby.ogg", audio, "audio/ogg")}, timeout=30)
        media_id = up.json()["id"]
        requests.post("https://graph.facebook.com/v19.0/" + PHONE_NUMBER_ID + "/messages",
            headers={"Authorization": "Bearer " + TOKEN_ZAP, "Content-Type": "application/json"},
            json={"messaging_product": "whatsapp", "to": to, "type": "audio", "audio": {"id": media_id}}, timeout=20)
        return True
    except Exception as e:
        print("erro audio, vai texto:", e)
        enviar_whats(to, texto)
        return False
def responder(to, texto):
    if _modo.get(to) == "voz":
        enviar_audio_whats(to, texto)
    else:
        enviar_whats(to, texto)
def chamar_casa(path, dados=None):
    if not CASA_URL:
        return ""
    try:
        r = requests.post(CASA_URL.rstrip("/") + path, json=dados or {}, timeout=15)
        return r.text[:1000]
    except Exception as e:
        print("erro casa:", e)
        return ""
def link_maps(destino, origem=ORIGEM, modo="driving"):
    return "https://www.google.com/maps/dir/?api=1&origin=" + quote(origem) + "&destination=" + quote(destino) + "&travelmode=" + modo
def gemini_responder(pergunta, numero=""):
    if not GEMINI_KEY:
        return "Fala! To on. O que voce quer?"
    contexto = "\n".join(_historico.get(numero, [])[-6:])
    prompt = "Voce e a Deby, assistente jovem, casual, brasileira, do Alexandre em Varginha MG. Responda curto e util, lembrando do contexto. Se for noticia, preco, clima, horario ou fato atual, use a busca. Contexto:\n" + contexto + "\nAlexandre: " + pergunta
    try:
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key=" + GEMINI_KEY
        r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]}, timeout=30)
        texto = r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        print("erro gemini:", e)
        texto = "Fala! To on. O que voce quer?"
    _historico.setdefault(numero, []).extend(["Alexandre: " + pergunta, "Deby: " + texto])
    return texto
def transcrever_audio(media_id):
    try:
        meta = requests.get("https://graph.facebook.com/v19.0/" + media_id, headers={"Authorization": "Bearer " + TOKEN_ZAP}, timeout=20).json()
        audio = requests.get(meta["url"], headers={"Authorization": "Bearer " + TOKEN_ZAP}, timeout=30).content
        mime = meta.get("mime_type", "audio/ogg").split(";")[0]
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key=" + GEMINI_KEY
        payload = {"contents": [{"parts": [{"text": "Transcreva exatamente o que a pessoa falou em portugues. Responda so a transcricao."}, {"inline_data": {"mime_type": mime, "data": base64.b64encode(audio).decode()}}]}]}
        r = requests.post(url, json=payload, timeout=40)
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print("erro transcricao:", e)
        return ""
def extrair_destino(texto):
    t = texto.lower()
    m = re.search(r"(?:de|saindo de)\s+(.+?)\s+(?:para|pra|ate)\s+(.+)", t)
    if m and ("mapa" in t or "rota" in t):
        return m.group(2).strip(" ,.!?").title(), m.group(1).strip(" ,.!?").title()
    for sep in [" para ", " pra ", " ate "]:
        if sep in t:
            dest = t.split(sep)[-1].strip(" ,.!?")
            for w in ["deby", "mapa", "rota", "por favor"]:
                dest = dest.replace(w, "").strip()
            if dest and dest != "varginha":
                return dest.title(), ORIGEM
    return "", ORIGEM
def processar(texto, numero):
    t = texto.lower().strip()
    if "responder por voz" in t or "modo voz" in t:
        _modo[numero] = "voz"
        return "Beleza, agora respondo por voz. Pra voltar: Deby, responder por texto"
    if "responder por texto" in t or "modo texto" in t:
        _modo[numero] = "texto"
        return "Beleza, agora respondo por texto."
    if "alarme" in t or "me acorda" in t:
        m = re.search(r"(\d{1,2})[:h](\d{2})", t)
        if m:
            chamar_casa("/alarme", {"hora": int(m.group(1)), "minuto": int(m.group(2))})
            return "Alarme confirmado para " + m.group(1) + ":" + m.group(2)
        m2 = re.search(r"(\d+)\s*min", t)
        if m2:
            chamar_casa("/alarme", {"segundos": int(m2.group(1)) * 60})
            return "Alarme confirmado em " + m2.group(1) + " minuto."
        return "Me fala a hora: Deby, alarme para 7:18"
    if ("liga para" in t or "ligar para" in t or "liga pra" in t) and "tv" not in t:
        digitos = re.sub(r"[^0-9]", "", texto)
        if len(digitos) >= 10:
            chamar_casa("/ligar", {"numero": digitos})
            return "Ligando para " + digitos
        nome = re.split(r"liga(?:r)? pra?ra?\s+", t)[-1].strip(" ,.!?")
        if nome:
            chamar_casa("/ligar", {"nome": nome})
            return "Procurando " + nome.title() + " nos seus contatos e ligando."
        return "Pra quem? Exemplo: Deby, liga para Mae"
    for chave, pacote, nome, link in APPS:
        if chave in t and "mapa" not in t and "rota" not in t:
            chamar_casa("/abrir", {"app": pacote})
            return "Abrindo o " + nome + " pra voce. Toque aqui que abre o app: " + link
    if "desliga" in t and "tv" in t:
        chamar_casa("/tv/desligar", {}); return "Desligando a TV"
    if "liga" in t and "tv" in t:
        chamar_casa("/tv/ligar", {}); return "Ligando a TV"
    if "aumenta" in t and ("tv" in t or "volume" in t):
        chamar_casa("/tv/volume_mais", {}); return "Aumentei o volume"
    if "abaixa" in t and ("tv" in t or "volume" in t):
        chamar_casa("/tv/volume_menos", {}); return "Abaixei o volume"
    if "canal" in t:
        nums = re.findall(r"\d+", t)
        if nums:
            chamar_casa("/tv/canal", {"canal": int(nums[0])})
            return "Indo pro canal " + nums[0]
        return "Qual canal?"
    if "mapa" in t or "rota" in t or "como chego" in t or "como chegar" in t or "ir para" in t or "ir pra" in t:
        dest, origem = extrair_destino(texto)
        modo = "walking" if "a pe" in t else "transit" if "onibus" in t else "driving"
        if dest:
            chamar_casa("/mapa", {"destino": dest, "origem": origem, "modo": modo})
            return "Rota de " + origem + " pra " + dest + ". Toque aqui que abre o app Maps ja configurado: " + link_maps(dest, origem, modo)
        return "Pra onde? Me fala assim: Mapa de Varginha para Ubatuba"
    if "abasteci" in t or "litros" in t:
        nums = re.findall(r"\d+[.,]?\d*", t)
        if len(nums) >= 2:
            litros = float(nums[0].replace(",", ".")); km = float(nums[1].replace(",", "."))
            return "Anotado! " + str(litros) + " litros, " + str(km) + " km = " + str(round(km / litros, 1)) + " km/l"
    return gemini_responder(texto, numero)
@app.get("/")
def home():
    return {"status": "Deby on"}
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
    except Exception:
        return {"ok": True}
    try:
        value = body.get("entry", [{}])[0].get("changes", [{}])[0].get("value", {})
        msgs = value.get("messages", [])
        if not msgs:
            return {"ok": True}
        m = msgs[0]
        mid = m.get("id", "")
        if mid in _vistos:
            return {"ok": True}
        _vistos.add(mid)
        numero = m.get("from", "")
        texto = ""
        if m.get("type") == "text":
            texto = m.get("text", {}).get("body", "")
        elif m.get("type") in ("audio", "voice"):
            texto = transcrever_audio(m.get("audio", {}).get("id", ""))
            print("AUDIO TRANSCRITO:", texto)
        if not texto:
            return {"ok": True}
        responder(numero, processar(texto, numero))
        return {"ok": True}
    except Exception as e:
        print("webhook erro:", e)
        return {"ok": True}
