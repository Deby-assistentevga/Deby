import os, json, re, urllib.request, datetime
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

app = FastAPI()
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
PHONE_ID = os.environ.get("PHONE_ID", "1451514254719509")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "deby123")
CASA_URL = os.environ.get("CASA_URL", "https://festival-practitioners-jazz-limit.trycloudflare.com")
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

def tem(t, *ps):
    return any(p in t for p in ps)

def corrigir(numero):
    if numero.startswith("55") and len(numero) == 12:
        return numero[:4] + "9" + numero[4:]
    return numero

def post_json(url, headers, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception as e:
        print("Erro post:", e)
        return {}

def enviar(para, texto):
    para = corrigir(para)
    url = f"https://graph.facebook.com/v18.0/{PHONE_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
    data = {"messaging_product": "whatsapp", "to": para, "type": "text", "text": {"body": texto}}
    return post_json(url, headers, data)

def falar_casa(comando, valor=""):
    url = CASA_URL.rstrip("/") + "/"
    # casa.py espera POST sem path, só /
    try:
        req = urllib.request.Request(url, data=json.dumps({"comando": comando, "valor": valor}).encode(), headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=25) as r:
            d = json.loads(r.read().decode() or "{}")
            return d.get("resposta", "OK")
    except Exception as e:
        print("Erro casa:", e)
        return "Não consegui falar com sua casa agora. Confere se o casa.py e o túnel estão abertos."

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
        low = texto.lower()
        print(f"De {de}: {texto}")
        MEM["conversas"].append({"data": datetime.datetime.now().isoformat(), "texto": texto})
        salvar(MEM)

        # --- CONVERSA HUMANA, SEM GEMINI, SEM GENERICO ---
        if low.strip() in ["oi", "oi deby", "ola", "olá", "opa", "e ai", "e aí"]:
            enviar(de, "Oi, Alexandre! Que bom falar com você. Como foi seu dia? Quer que eu veja finanças, Wi-Fi, TV ou alarme?")
            return {"ok": True}
        if tem(low, "como está", "como esta", "como vc", "como você", "como voce", "tudo bem", "como passou", "como foi"):
            enviar(de, "Estou bem, Alexandre! Passei o dia aqui te esperando. E você, como passou? Foi corrido no trabalho hoje?")
            return {"ok": True}
        if tem(low, "boa noite", "vou dormir", "vou deitar"):
            enviar(de, "Boa noite, Alexandre 😴 Descansa bem. Deixei tudo anotado aqui, amanhã a gente continua.")
            return {"ok": True}
        if tem(low, "obrigado", "obrigada", "valeu", "brigado"):
            enviar(de, "Por nada! É pra isso que eu estou aqui. Precisando, é só chamar.")
            return {"ok": True}

        # --- WI-FI - ESSE QUE FALTAVA ---
        if tem(low, "quem está no", "quem esta no", "wifi", "wi-fi", "wi fi", "conectado"):
            r = falar_casa("wifi", "")
            enviar(de, "Olhei aqui no seu Wi-Fi 📶\n" + str(r) + "\n\nQuer que eu bloqueie alguém? Me fala o IP ou o nome que aparece na lista que eu te passo como bloquear no roteador.")
            return {"ok": True}

        # --- TV ---
        if tem(low, "liga tv", "ligar tv", "liga a tv"):
            r = falar_casa("ligar", "")
            enviar(de, "Tentei ligar 📺 - " + str(r))
            return {"ok": True}
        if tem(low, "desliga tv", "desligar tv", "desliga a tv"):
            r = falar_casa("desligar", "")
            enviar(de, "Tentei desligar - " + str(r))
            return {"ok": True}
        if tem(low, "aumenta volume", "aumentar volume", "volume mais", "aumenta o volume"):
            r = falar_casa("volume_mais", "")
            enviar(de, "Aumentei 🔊 - " + str(r))
            return {"ok": True}
        if tem(low, "abaixa volume", "diminui volume", "abaixar volume", "volume menos"):
            r = falar_casa("volume_menos", "")
            enviar(de, "Abaixei 🔉 - " + str(r))
            return {"ok": True}

        # --- ALARME ---
        if tem(low, "desperta", "acorda", "alarme"):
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

        # --- CASA ---
        if tem(low, "estou saindo", "to saindo", "vou sair"):
            r = falar_casa("modo_sair", "")
            enviar(de, "Pode ir tranquilo, desliguei a TV aqui 🏠 " + str(r))
            return {"ok": True}
        if tem(low, "cheguei", "estou em casa"):
            r = falar_casa("modo_chegar", "")
            enviar(de, "Bem-vindo de volta! ❤️ " + str(r))
            return {"ok": True}

        # --- FINANÇAS / COMBUSTIVEL / ETC ---
        if "gastei" in low:
            MEM["financas"].append(texto)
            salvar(MEM)
            enviar(de, "Anotei! 💰 Qual categoria? Mercado, casa, lazer ou outro?")
            return {"ok": True}
        if tem(low, "quanto gastei", "meus gastos", "salario", "salário"):
            enviar(de, f"Você tem {len(MEM['financas'])} gastos anotados. Me fala quanto ganhou esse mês que eu fecho o resumo pra você.")
            return {"ok": True}
        if tem(low, "abasteci", "gasolina", "combustivel"):
            nums = re.findall(r"(\d+[.,]?\d*)", texto)
            if len(nums) >= 2:
                litros = float(nums[0].replace(",", "."))
                km = float(nums[1].replace(",", "."))
                kml = round(km / litros, 1) if litros > 0 else 0
                MEM["combustivel"].append({"litros": litros, "km": km, "kml": kml})
                salvar(MEM)
                enviar(de, f"Anotei! ⛽ {litros} litros, {km} km = {kml} km/l")
                return {"ok": True}
            enviar(de, "Manda assim: Abasteci 40 litros, rodei 520 km")
            return {"ok": True}
        if tem(low, "caminhei", "caminhada", "corri"):
            nums = re.findall(r"(\d+[.,]?\d*)", texto)
            km = float(nums[0].replace(",", ".")) if nums else 5.0
            cal = int(PESO * km * 0.75)
            enviar(de, f"Boa, Alexandre! 🔥 {km} km = {cal} calorias.")
            return {"ok": True}

        # --- FALLBACK HUMANO, NUNCA GENERICO ---
        enviar(de, "Entendi, você disse: " + texto + ". Me conta mais um pouquinho, é sobre Wi-Fi, TV, alarme ou finanças que eu já resolvo na hora?")
    except Exception as e:
        print("Erro webhook:", e)
    return {"ok": True}
