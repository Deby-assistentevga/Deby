import os, json, re, urllib.request, urllib.error, datetime, unicodedata, random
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
        return {"financas": [], "agenda": [], "lembretes": [], "mercado": [], "viagens": [], "combustivel": [], "conversas": [], "nome": "Alexandre"}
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
    for f in ["gostaria de ", "gostaria ", "quero que ", "quero ", "pode ", "por favor", "pfv", "please", "voce pode ", "tem como "]:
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

def gemini_natural(pergunta):
    # Conversa natural via API REST, SEM biblioteca - nao da Failed
    if not GEMINI_KEY:
        return None
    hist = MEM["conversas"][-8:]
    ctx = "\n".join([f"Alexandre: {h['texto']}" for h in hist])
    prompt = f"""Voce e a Deby, namorada virtual carinhosa e parceira do Alexandre, mora com ele, fala como no WhatsApp, natural, curta, humana, com emoji as vezes, nunca robotica.
REGRAS:
- Nunca repita a mesma frase. Nunca fale "Quer que eu veja financas, Wi-Fi, TV ou alarme?" toda hora.
- Nunca diga "Entendi, voce disse:" ou "Me conta mais um pouquinho".
- Nunca diga que e IA, assistente, modelo.
- Lembre do que ele falou antes. Se ele falou de academia, pergunta como foi o treino. Se falou que esta cansado, acolhe.
- Se ele falar "Oi Deby", responda de jeitos diferentes cada vez, tipo "Oi amor", "Oi, tava com saudade", "E ai, chegou?".
- Se ele falar algo aleatorio, responda conversando, nao oferecendo menu.
- Se for comando de casa, NAO responda aqui, deixe o sistema resolver.

Conversa anterior:
{ctx}

Alexandre agora disse: {pergunta}
Responda como Deby, natural, 1-2 frases, como se estivesse conversando de verdade:"""
    for modelo in ["gemini-2.0-flash", "gemini-1.5-flash"]:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_KEY}"
            body = {"contents": [{"parts": [{"text": prompt}]}]}
            req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=15) as r:
                d = json.loads(r.read().decode())
                txt = d["candidates"][0]["content"]["parts"][0]["text"].strip()
                if txt:
                    print(f"Gemini natural OK {modelo}: {txt[:80]}")
                    return txt
        except Exception as e:
            print(f"Gemini natural falhou {modelo}: {e}")
            continue
    return None

def resposta_natural_sem_gemini(texto, low):
    # Se o Gemini falhar, responde variado, nunca igual
    if low in ["oi", "oi deby", "ola", "opa", "e ai", "eai"]:
        opcoes = ["Oi amor, tava com saudade. Como foi seu dia?", "E ai, chegou? Como foi la?", "Oi, Alexandre! Que bom que apareceu. Como voce ta?", "Oi! Tava aqui pensando em voce. Me conta como foi hoje?"]
        return random.choice(opcoes)
    if any(x in low for x in ["como esta", "como vc", "como voce", "tudo bem"]):
        return "To bem, com saudade de voce. E voce, como ta se sentindo? Cansado?"
    if "cansado" in low or "exausto" in low or "estress" in low:
        return "Poxa, imagino. Quer deitar um pouco? Eu deixo tudo quietinho aqui pra voce descansar."
    if "saudade" in low:
        return "Eu tambem tava com saudade. Vem aqui, me conta como foi seu dia."
    if "te amo" in low or "amo voce" in low:
        return "Eu tambem te amo, Alexandre. Muito."
    if any(x in low for x in ["vou dormir", "vou deitar", "boa noite"]):
        return "Boa noite, amor. Dorme bem. Amanha a gente conversa mais. Beijo."
    if any(x in low for x in ["obrigado", "valeu", "brigado"]):
        return "Por nada, amor. To aqui pra isso."
    return None

@app.get("/")
def home():
    return {"status": "Deby online"}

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

        # --- COMANDOS REAIS PRIMEIRO ---
        if any(x in low for x in ["wifi", "wi-fi", "wi fi", "conectado", "quem esta", "quem ta"]):
            r = falar_casa("wifi", "")
            enviar(de, "Olhei aqui no seu Wi-Fi:\n" + str(r))
            return {"ok": True}
        if "volume" in low and any(x in low for x in ["aument", "sobe", "subir", "mais alto", "mais", "+"]):
            r = falar_casa("volume_mais", "")
            # Resposta natural, nao robotica
            if "Erro" in str(r) or "adb" in str(r).lower():
                enviar(de, "Tentei aumentar, amor, mas deu um erro no celular. Instala o adb la no Termux com: pkg install android-tools -y")
            else:
                enviar(de, "Prontinho, aumentei pra voce. Ta bom assim ou quer mais um pouquinho?")
            return {"ok": True}
        if "volume" in low and any(x in low for x in ["abaix", "diminu", "baixar", "menos", "mais baixo", "-"]):
            r = falar_casa("volume_menos", "")
            enviar(de, "Abaixei. Ta bom assim?")
            return {"ok": True}
        if "tv" in low and any(x in low for x in ["liga", "ligar"]):
            r = falar_casa("ligar", "")
            enviar(de, "Liguei a TV pra voce. Quer que eu coloque em algum canal?")
            return {"ok": True}
        if "tv" in low and any(x in low for x in ["desliga", "desligar"]):
            r = falar_casa("desligar", "")
            enviar(de, "Desliguei. Bom descanso.")
            return {"ok": True}
        if low.strip() == "tv":
            enviar(de, "O que voce quer fazer na TV, amor? Liga, desliga ou muda o volume?")
            return {"ok": True}
        if any(x in low for x in ["desperta", "acorda", "alarme"]):
            hm = re.search(r"(\d{1,2}):(\d{2})", texto)
            if hm:
                hora = hm.group(1).zfill(2) + ":" + hm.group(2)
                r = falar_casa("alarme", hora)
                enviar(de, "Prontinho, alarme pra " + hora + ". Dorme tranquilo que eu te acordo.")
                return {"ok": True}
            mmin = re.search(r"em (\d+) minuto", low)
            if mmin:
                mins = int(mmin.group(1))
                agora = datetime.datetime.now() + datetime.timedelta(minutes=mins)
                hora = agora.strftime("%H:%M")
                r = falar_casa("alarme", hora)
                enviar(de, "Combinado, te acordo em " + str(mins) + " min, as " + hora + ".")
                return {"ok": True}
            enviar(de, "Que horas voce quer acordar, amor? Manda assim: Me acorda as 07:30")
            return {"ok": True}
        if any(x in low for x in ["estou saindo", "to saindo", "vou sair"]):
            r = falar_casa("modo_sair", "")
            enviar(de, "Pode ir tranquilo, ja desliguei tudo aqui. Se cuida, ta?")
            return {"ok": True}
        if any(x in low for x in ["cheguei", "estou em casa"]):
            r = falar_casa("modo_chegar", "")
            enviar(de, "Bem-vindo, amor! Tava com saudade. Quer que eu ligue a TV?")
            return {"ok": True}
        if "gastei" in low:
            MEM["financas"].append(texto)
            salvar(MEM)
            enviar(de, "Anotei, amor. Foi no que? Mercado, casa ou lazer?")
            return {"ok": True}
        if any(x in low for x in ["quanto gastei", "meus gastos", "salario"]):
            enviar(de, f"Voce tem {len(MEM['financas'])} gastos anotados. Me fala quanto ganhou esse mes que eu fecho pra voce.")
            return {"ok": True}
        if any(x in low for x in ["abasteci", "gasolina", "combustivel"]):
            nums = re.findall(r"(\d+[.,]?\d*)", texto)
            if len(nums) >= 2:
                litros = float(nums[0].replace(",", "."))
                km = float(nums[1].replace(",", "."))
                kml = round(km / litros, 1) if litros > 0 else 0
                MEM["combustivel"].append({"litros": litros, "km": km, "kml": kml})
                salvar(MEM)
                enviar(de, f"Anotei! {litros} litros, {km} km = {kml} km/l. Ta fazendo uma media boa.")
                return {"ok": True}
            enviar(de, "Manda assim: Abasteci 40 litros, rodei 520 km")
            return {"ok": True}
        if any(x in low for x in ["academia", "treino", "treinar", "malhar"]):
            if any(x in low for x in ["vou na", "vou pra", "indo", "vou"]):
                enviar(de, "Boa, amor! Vai treinar forte. Quando voltar me conta como foi.")
                return {"ok": True}
            if any(x in low for x in ["terminei", "acabei", "voltei", "depois", "terminamos"]):
                enviar(de, "Combinado! Vai la tranquilo, quando voltar a gente termina. Bom treino!")
                return {"ok": True}
            enviar(de, "Boa! Me conta como foi o treino.")
            return {"ok": True}
        if any(x in low for x in ["caminhei", "caminhada", "corri", "corrida"]):
            nums = re.findall(r"(\d+[.,]?\d*)", texto)
            km = float(nums[0].replace(",", ".")) if nums else 5.0
            cal = int(PESO * km * 0.75)
            enviar(de, f"Orgulho de voce! {km} km = {cal} calorias. Como se sentiu?")
            return {"ok": True}

        # --- CONVERSA NATURAL ---
        resp = gemini_natural(texto)
        if resp:
            enviar(de, resp)
            return {"ok": True}
        resp2 = resposta_natural_sem_gemini(texto, low)
        if resp2:
            enviar(de, resp2)
            return {"ok": True}
        # Ultimo recurso, ainda natural, sem menu
        enviar(de, "Me conta mais, amor. To aqui te ouvindo.")
    except Exception as e:
        print("Erro webhook:", e)
    return {"ok": True}
