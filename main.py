import os, json, re, urllib.request, datetime, unicodedata
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

app = FastAPI()
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
PHONE_ID = os.environ.get("PHONE_ID", "1451514254719509")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "deby123")
CASA_URL = os.environ.get("CASA_URL", "https://festival-practitioners-jazz-limit.trycloudflare.com")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
PESO = 100
ARQUIVO = "memoria_deby.json"
JA_RESPONDIDOS = set()

def carregar():
    try:
        with open(ARQUIVO, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {"financas": [], "agenda": [], "lembretes": [], "mercado": [], "viagens": [], "combustivel": [], "conversas": []}
def salvar(mem):
    try:
        with open(ARQUIVO, "w", encoding="utf-8") as f:
            json.dump(mem, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(e)
MEM = carregar()

def normalizar(s):
    s = s.lower()
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    for f in ["gostaria de ", "gostaria ", "quero que ", "quero ", "pode ", "por favor", "pfv", "please", "voce pode "]:
        s = s.replace(f, "")
    return s.strip()

def corrigir(numero):
    if numero.startswith("55") and len(numero) == 12:
        return numero[:4] + "9" + numero[4:]
    return numero

def enviar(para, texto):
    para = corrigir(para)
    url = f"https://graph.facebook.com/v18.0/{PHONE_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
    data = {"messaging_product": "whatsapp", "to": para, "type": "text", "text": {"body": texto}}
    req = urllib.request.Request(url, data=json.dumps(data).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception as e:
        print("Erro enviar:", e)
        return {}

def falar_casa(comando, valor=""):
    url = CASA_URL.rstrip("/") + "/"
    try:
        req = urllib.request.Request(url, data=json.dumps({"comando": comando, "valor": valor}).encode(), headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=25) as r:
            d = json.loads(r.read().decode() or "{}")
            return d.get("resposta", "OK")
    except Exception as e:
        print("Erro casa:", e)
        return "Nao consegui falar com sua casa agora. Confere se o casa.py e o tunel estao abertos."

def gemini_falar(pergunta):
    # So tenta se tiver chave E biblioteca. Se nao tiver, retorna None e usa resposta humana.
    if not GEMINI_KEY:
        return None
    try:
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_KEY)
        hist = MEM["conversas"][-5:]
        ctx = "\n".join([h["texto"] for h in hist])
        prompt = f"""Voce e a Deby, assistente do Alexandre, humana, carinhosa, fala curto como WhatsApp. Nunca diga 'Entendi, voce disse'. Nunca diga que e IA.
Conversa: {ctx}
Alexandre: {pergunta}
Responda como Deby:"""
        for modelo in ["gemini-2.0-flash", "gemini-1.5-flash"]:
            try:
                m = genai.GenerativeModel(modelo)
                r = m.generate_content(prompt)
                txt = r.text.strip()
                if txt and len(txt) > 5:
                    return txt
            except Exception as e:
                print(f"Gemini falhou {modelo}: {e}")
                continue
    except Exception as e:
        print(f"Gemini indisponivel: {e}")
    return None

@app.get("/")
def home():
    return {"status": "Deby online", "casa": CASA_URL}

@app.get("/webhook")
@app.get("/webhook/whatsapp")
def verificar(hub_mode: str = "", hub_verify_token: str = "", hub_challenge: str = ""):
    if hub_verify_token == VERIFY_TOKEN:
        return PlainTextResponse(hub_challenge)
    return PlainTextResponse("Erro", status_code=403)

@app.post("/webhook")
@app.post("/webhook/whatsapp")
async def webhook(request: Request):
    data = await request.json()
    try:
        entry = data["entry"][0]["changes"][0]["value"]
        if "messages" not in entry:
            return {"ok": True}
        msg = entry["messages"][0]
        msg_id = msg.get("id", "")
        if msg_id in JA_RESPONDIDOS:
            return {"ok": True}
        JA_RESPONDIDOS.add(msg_id)
        de = msg["from"]
        texto = msg.get("text", {}).get("body", "").strip()
        low = normalizar(texto)
        print(f"De {de}: {texto} -> {low}")
        MEM["conversas"].append({"data": datetime.datetime.now().isoformat(), "texto": texto})
        salvar(MEM)

        if low in ["oi", "oi deby", "ola", "opa", "e ai", "eai", "bom dia", "boa tarde", "boa noite"]:
            enviar(de, "Oi, Alexandre! Que bom falar com voce. Como foi seu dia? Quer que eu veja financas, Wi-Fi, TV ou alarme?")
            return {"ok": True}
        if any(x in low for x in ["como esta", "como vc", "como voce", "tudo bem", "como passou", "como foi"]):
            enviar(de, "Estou bem, Alexandre! Passei o dia aqui te esperando. E voce, como passou? Foi corrido no trabalho hoje?")
            return {"ok": True}
        if any(x in low for x in ["vou dormir", "vou deitar", "boa noite"]):
            enviar(de, "Boa noite, Alexandre 😴 Descansa bem. Deixei tudo anotado aqui, amanha a gente continua.")
            return {"ok": True}
        if any(x in low for x in ["obrigado", "valeu", "brigado"]):
            enviar(de, "Por nada! E pra isso que eu estou aqui. Precisando, e so chamar.")
            return {"ok": True}

        if any(x in low for x in ["wifi", "wi-fi", "wi fi", "conectado", "quem esta", "quem ta"]):
            r = falar_casa("wifi", "")
            enviar(de, "Olhei aqui no seu Wi-Fi 📶\n" + str(r) + "\n\nQuer que eu bloqueie alguem? Me fala o IP ou o nome que aparece na lista.")
            return {"ok": True}

        if "volume" in low and any(x in low for x in ["aument", "sobe", "subir", "mais alto", "mais", "+"]):
            r = falar_casa("volume_mais", "")
            enviar(de, "Aumentei 🔊 - " + str(r))
            return {"ok": True}
        if "volume" in low and any(x in low for x in ["abaix", "diminu", "baixar", "menos", "mais baixo", "-"]):
            r = falar_casa("volume_menos", "")
            enviar(de, "Abaixei 🔉 - " + str(r))
            return {"ok": True}
        if "tv" in low and any(x in low for x in ["liga", "ligar"]):
            r = falar_casa("ligar", "")
            enviar(de, "Tentei ligar 📺 - " + str(r))
            return {"ok": True}
        if "tv" in low and any(x in low for x in ["desliga", "desligar"]):
            r = falar_casa("desligar", "")
            enviar(de, "Tentei desligar - " + str(r))
            return {"ok": True}
        if low.strip() == "tv":
            enviar(de, "O que voce quer fazer na TV? Liga, desliga, aumenta o volume ou abaixa? Manda assim: Aumenta o volume da tv")
            return {"ok": True}

        if any(x in low for x in ["academia", "treino", "treinar", "malhar"]):
            if any(x in low for x in ["vou na", "vou pra", "indo", "vou"]):
                enviar(de, "Boa, Alexandre! 💪 Bora treinar forte! Quando terminar me conta como foi que eu anoto. Vai de perna, peito ou cardio hoje?")
                return {"ok": True}
            if any(x in low for x in ["terminei", "acabei", "voltei", "depois"]):
                enviar(de, "E ai, como foi o treino? 💪 Foi pesado? Me conta quantos km ou quanto tempo que eu ja calculo as calorias pra voce.")
                return {"ok": True}
