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

try:
    import google.generativeai as genai
    if GEMINI_KEY:
        genai.configure(api_key=GEMINI_KEY)
    HAS_GEMINI = bool(GEMINI_KEY)
except:
    HAS_GEMINI = False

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
    # Conversa livre - entende qualquer frase
    if not HAS_GEMINI:
        return None
    hist = MEM["conversas"][-5:]
    ctx = "\n".join([h["texto"] for h in hist])
    prompt = f"""Voce e a Deby, assistente pessoal do Alexandre, mulher, carinhosa, humana, fala como no WhatsApp, curta, sem repetir 'Entendi, voce disse'.
Nunca diga que e IA. Nunca use frase generica.
Conversa anterior: {ctx}
Alexandre disse: {pergunta}
Responda como Deby, com empatia, e se for sobre academia, treino, cansaço, trabalho, responda incentivando e perguntando como foi:"""
    for modelo in ["gemini-2.0-flash", "gemini-1.5-flash", "gemini-2.0-flash-lite"]:
        try:
            m = genai.GenerativeModel(modelo)
            r = m.generate_content(prompt)
            txt = r.text.strip()
            if txt and len(txt) > 5:
                print(f"Gemini OK {modelo}")
                return txt
        except Exception as e:
            print(f"Gemini falhou {modelo}: {e}")
            continue
    return None

@app.get("/")
def home():
    return {"status": "Deby online", "casa": CASA_URL, "gemini": HAS_GEMINI}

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

        # 1 - SAUDAÇÃO
        if low in ["oi", "oi deby", "ola", "opa", "e ai", "eai", "bom dia", "boa tarde", "boa noite"]:
            enviar(de, "Oi, Alexandre! Que bom falar com você. Como foi seu dia? Quer que eu veja finanças, Wi-Fi, TV ou alarme?")
            return {"ok": True}
        if any(x in low for x in ["como esta", "como vc", "como voce", "tudo bem", "como passou", "como foi"]):
            enviar(de, "Estou bem, Alexandre! Passei o dia aqui te esperando. E você, como passou? Foi corrido no trabalho hoje?")
            return {"ok": True}
        if any(x in low for x in ["vou dormir", "vou deitar", "boa noite"]):
            enviar(de, "Boa noite, Alexandre 😴 Descansa bem. Deixei tudo anotado aqui, amanhã a gente continua.")
            return {"ok": True}
        if any(x in low for x in ["obrigado", "valeu", "brigado"]):
            enviar(de, "Por nada! É pra isso que eu estou aqui. Precisando, é só chamar.")
            return {"ok": True}

        # 2 - WI-FI - entende qualquer jeito
        if any(x in low for x in ["wifi", "wi-fi", "wi fi", "conectado", "quem esta", "quem ta"]):
            r = falar_casa("wifi", "")
            enviar(de, "Olhei aqui no seu Wi-Fi 📶\n" + str(r) + "\n\nQuer que eu bloqueie alguém? Me fala o IP ou o nome que aparece na lista.")
            return {"ok": True}

        # 3 - TV - entende AUMENTE, AUMENTA, GOSTARIA DE AUMENTAR, SOBE, etc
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
            enviar(de, "O que você quer fazer na TV? Liga, desliga, aumenta o volume ou abaixa? Manda assim: Aumenta o volume da tv")
            return {"ok": True}

        # 4 - ACADEMIA / TREINO / CORRIDA - entende frase livre
        if any(x in low for x in ["academia", "treino", "treinar", "malhar", "caminhei", "corri", "corrida"]):
            if any(x in low for x in ["vou na", "vou pra", "indo", "vou"]):
                enviar(de, "Boa, Alexandre! 💪 Bora treinar forte! Quando terminar me conta como foi que eu anoto. Vai de perna, peito ou cardio hoje?")
                return {"ok": True}
            if any(x in low for x in ["terminei", "acabei", "voltei", "depois"]):
                enviar(de, "E aí, como foi o treino? 💪 Foi pesado? Me conta quantos km ou quanto tempo que eu já calculo as calorias pra você.")
                return {"ok": True}
            nums = re.findall(r"(\d+[.,]?\d*)", texto)
            if nums:
                km = float(nums[0].replace(",", "."))
                cal = int(PESO * km * 0.75)
                enviar(de, f"Boa, Alexandre! 🔥 {km} km = {cal} calorias. Orgulho de você!")
                return {"ok": True}
            enviar(de, "Boa! Conta pra mim como foi o treino que eu anoto tudo.")
            return {"ok": True}

        # 5 - ALARME
        if any(x in low for x in ["desperta", "acorda", "alarme"]):
            hm = re.search(r"(\d{1,2}):(\d{2})", texto)
            if hm:
                hora = hm.group(1).zfill(2) + ":" + hm.group(2)
                r = falar_casa("alarme", hora)
                enviar(de, "Pronto! ⏰ " + str(r))
                return {"ok": True}
            mmin = re.search(r"em (\d+) minuto", low)
            if mmin:
                mins = int(mmin.group(1))
                agora = datetime.datetime.now() + datetime.timedelta(minutes=mins)
                hora = agora.strftime("%H:%M")
                r = falar_casa("alarme", hora)
                enviar(de, "Pronto! Vou te despertar em " + str(mins) + " min, às " + hora + " ⏰ " + str(r))
                return {"ok": True}
            enviar(de, "Que horas você quer acordar? Manda assim: Me acorda às 07:30")
            return {"ok": True}

        # 6 - CASA
        if any(x in low for x in ["estou saindo", "to saindo", "vou sair"]):
            r = falar_casa("modo_sair", "")
            enviar(de, "Pode ir tranquilo, desliguei a TV aqui 🏠 " + str(r))
            return {"ok": True}
        if any(x in low for x in ["cheguei", "estou em casa"]):
            r = falar_casa("modo_chegar", "")
            enviar(de, "Bem-vindo de volta! ❤️ " + str(r))
            return {"ok": True}

        # 7 - FINANÇAS
        if "gastei" in low:
            MEM["financas"].append(texto)
            salvar(MEM)
            enviar(de, "Anotei! 💰 Qual categoria? Mercado, casa, lazer ou outro?")
            return {"ok": True}
        if any(x in low for x in ["quanto gastei", "meus gastos", "salario"]):
            enviar(de, f"Você tem {len(MEM['financas'])} gastos anotados. Me fala quanto ganhou esse mês que eu fecho o resumo pra você.")
            return {"ok": True}
        if any(x in low for x in ["abasteci", "gasolina", "combustivel"]):
            nums = re.findall(r"(\d+[.,]?\d*)", texto)
            if len(nums) >= 2:
                litros = float(nums[0].replace(",", "."))
