import os, re, json, base64, requests, random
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
APPS = [
    ("spotify", "com.spotify.music", "Spotify", "https://open.spotify.com"),
    ("youtube", "com.google.android.youtube", "YouTube", "https://www.youtube.com/"),
    ("netflix", "com.netflix.mediaclient", "Netflix", "https://www.netflix.com/browse"),
    ("disney", "com.disney.disneyplus", "Disney+", "https://www.disneyplus.com/"),
    ("prime", "com.amazon.avod.thirdpartyclient", "Prime Video", "https://www.primevideo.com/"),
    ("whatsapp", "com.whatsapp", "WhatsApp", "https://wa.me/"),
    ("instagram", "com.instagram.android", "Instagram", "https://www.instagram.com/"),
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
        audio = base64.b64decode(r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        up = requests.post("https://graph.facebook.com/v19.0/" + PHONE_NUMBER_ID + "/media",
            headers={"Authorization": "Bearer " + TOKEN_ZAP},
            data={"messaging_product": "whatsapp", "type": "audio/ogg"},
            files={"file": ("deby.ogg", audio, "audio/ogg")}, timeout=30)
        media_id = up.json()["id"]
        requests.post("https://graph.facebook.com/v19.0/" + PHONE_NUMBER_ID + "/messages",
            headers={"Authorization": "Bearer " + TOKEN_ZAP, "Content-Type": "application/json"},
            json={"messaging_product": "whatsapp", "to": to, "type": "audio", "audio": {"id": media_id}}, timeout=20)
    except Exception as e:
        print("erro audio, vai texto:", e)
        enviar_whats(to, texto)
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
        print("casa respondeu", path, r.status_code)
        return r.text[:2000]
    except Exception as e:
        print("erro casa:", e)
        return ""
def ler_memoria():
    try:
        return requests.get(CASA_URL.rstrip("/") + "/memoria", timeout=10).json()
    except Exception:
        return {"conversas": [], "fatos": []}
def salvar_memoria(texto):
    chamar_casa("/memoria", {"texto": texto})
def link_maps(destino, origem=ORIGEM, modo="driving", paradas=None):
    link = "https://www.google.com/maps/dir/?api=1&origin=" + quote(origem) + "&destination=" + quote(destino) + "&travelmode=" + modo
    if paradas:
        link += "&waypoints=" + quote("|".join(paradas))
    return link
def gemini_responder(pergunta, numero=""):
    if not GEMINI_KEY:
        return "Fala! To on. O que voce quer?"
    mem = ler_memoria()
    contexto = "\n".join(mem.get("fatos", []) + mem.get("conversas", [])[-20:])
    prompt = "Voce e a Deby, assistente jovem, casual, brasileira, do Alexandre em Varginha MG. Aprenda com o contexto, lembre gostos, rotina e pedidos anteriores. Responda curto e util. Contexto salvo:\n" + contexto + "\nAlexandre: " + pergunta
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key=" + GEMINI_KEY
    for payload in [
        {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]},
        {"contents": [{"parts": [{"text": prompt}]}]},
    ]:
        try:
            r = requests.post(url, json=payload, timeout=30)
            texto = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            salvar_memoria("Alexandre: " + pergunta)
            salvar_memoria("Deby: " + texto)
            return texto
        except Exception as e:
            print("erro gemini, tentando outro jeito:", e)
    return "Fala! To on. O que voce quer?"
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
def extrair_musica(t):
    app_musica = "youtube" if "youtube" in t else "spotify"
    busca = t
    for p in ["deby,", "deby", "alarme", "tocando", "toca", "tocar", "play", "ouvir", "musica", "no spotify", "no youtube", "spotify", "youtube", "com"]:
        busca = busca.replace(p, " ")
    busca = re.sub(r"\d{1,2}[:h]\d{2}", " ", busca)
    busca = re.sub(r"\d+\s*min\w*", " ", busca)
    busca = re.sub(r"\s+", " ", busca).strip(" ,.!?")
    return app_musica, busca
def processar(texto, numero):
    t = texto.lower().strip()

    if t in ["deby", "oi deby", "ola deby", "ei deby"] or "deby aparece" in t or "vem ca deby" in t or "cadê voce deby" in t or "cade voce deby" in t:
        frase = random.choice(["Oi Alexandre! Cheguei nadando!", "Oiii! A Deby tartaruga chegou!", "Oi oi! Sentiu saudade de mim?", "Cheguei! Pode pedir, Alexandre!", "Oi! Tava nadando por ai e vim te ver!"])
        chamar_casa("/tartaruga", {"frase": frase})
        return frase + " 🐢"
    if "tchau deby" in t or "ate mais deby" in t or "boa noite deby" in t:
        frase = random.choice(["Tchau Alexandre! Vou nadar um pouquinho!", "Até mais! Me chama que eu volto nadando!", "Tchau tchau! Não esquece de mim, viu?", "Boa noite! Vou descansar no fundo do mar!"])
        chamar_casa("/tartaruga", {"frase": frase})
        return frase + " 🐢"
    if "responder por voz" in t or "modo voz" in t:
        _modo[numero] = "voz"
        return "Beleza, agora respondo por voz. Pra voltar: Deby, responder por texto"
    if "responder por texto" in t or "modo texto" in t:
        _modo[numero] = "texto"
        return "Beleza, agora respondo por texto."
    if "alarme" in t or "me acorda" in t:
        app_musica, musica = extrair_musica(t)
        if musica in ["", "para", "em"]:
            musica = ""
        m = re.search(r"(\d{1,2})[:h](\d{2})", t)
        if m:
            chamar_casa("/alarme", {"hora": int(m.group(1)), "minuto": int(m.group(2)), "musica": musica, "app": app_musica})
            return "Alarme confirmado para " + m.group(1) + ":" + m.group(2) + ((" tocando " + musica + " no " + app_musica) if musica else "")
        m2 = re.search(r"(\d+)\s*min", t)
        if m2:
            chamar_casa("/alarme", {"segundos": int(m2.group(1)) * 60, "musica": musica, "app": app_musica})
            return "Alarme confirmado em " + m2.group(1) + " minuto" + ((" tocando " + musica + " no " + app_musica) if musica else "")
        return "Me fala a hora: Deby, alarme para 7:18 com musica Queen no Spotify"
    if ("toca" in t or "tocar" in t or "play" in t or "ouvir" in t) and "tv" not in t:
        app_musica, busca = extrair_musica(t)
        if busca:
            chamar_casa("/musica", {"app": app_musica, "busca": busca})
            salvar_memoria("Alexandre pediu musica: " + busca + " no " + app_musica)
            if app_musica == "youtube":
                return "Procurando " + busca + " no YouTube: https://www.youtube.com/results?search_query=" + quote(busca)
            return "Procurando " + busca + " no Spotify: https://open.spotify.com/search/" + quote(busca)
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
    if "mapa" in t or "rota" in t or "como chego" in t or "como chegar" in t or "ir para" in t or "ir pra" in t:
        paradas = []
        mp = re.search(r"passando por\s+(.+)$", t)
        if mp:
            paradas = [mp.group(1).strip(" ,.!?").title()]
            t_sem_parada = t[:mp.start()].strip()
        else:
            t_sem_parada = t
        destino = ""
        origem = ORIGEM
        m = re.search(r"(?:de|saindo de)\s+(.+?)\s+(?:para|pra|ate)\s+(.+)", t_sem_parada)
        if m and ("mapa" in t or "rota" in t):
            origem = m.group(1).strip(" ,.!?").title()
            destino = m.group(2).strip(" ,.!?").title()
        else:
            for sep in [" para ", " pra ", " ate "]:
                if sep in t_sem_parada:
                    destino = t_sem_parada.split(sep)[-1].strip(" ,.!?").title()
                    break
        modo = "walking" if "a pe" in t else "transit" if "onibus" in t else "driving"
        if destino:
            chamar_casa("/mapa", {"destino": destino, "origem": origem, "modo": modo, "paradas": paradas})
            salvar_memoria("Alexandre pediu rota de " + origem + " para " + destino)
            return "Rota planejada de " + origem + " pra " + destino + ((" passando por " + paradas[0]) if paradas else "") + ". Toque aqui que abre o Maps ja configurado: " + link_maps(destino, origem, modo, paradas)
        return "Pra onde? Exemplo: Deby, rota de Varginha para Ubatuba passando por Tres Coracoes"
    for chave, pacote, nome, link in APPS:
        if chave in t:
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
    if "abasteci" in t or "litros" in t:
        nums = re.findall(r"\d+[.,]?\d*", t)
        if len(nums) >= 2:
            litros = float(nums[0].replace(",", ".")); km = float(nums[1].replace(",", "."))
            salvar_memoria("Abastecimento: " + str(litros) + " litros, " + str(km) + " km")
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
