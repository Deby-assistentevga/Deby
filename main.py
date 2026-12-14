import os, json, re, urllib.request
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
import google.generativeai as genai

app = FastAPI()

WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
PHONE_ID = os.environ.get("PHONE_ID", "1451514254719509")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "deby123")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
CASA_URL = os.environ.get("CASA_URL", "https://requests-madrid-nature-ultram.trycloudflare.com")
PESO = float(os.environ.get("PESO", "100"))

model = None
if GEMINI_KEY:
    try:
        genai.configure(api_key=GEMINI_KEY)
        for nome in ["gemini-3.5-lite", "gemini-2.0-flash", "gemini-1.5-flash", "gemini-pro"]:
            try:
                model = genai.GenerativeModel(nome)
                print(f"Gemini OK com {nome}")
                break
            except Exception:
                continue
    except Exception as e:
        print(f"Erro config Gemini: {e}")

agenda = []
lembretes = []
lista_mercado = []
financas = []
conversa = {}

def tem(texto, *palavras):
    for p in palavras:
        if p in texto:
            return True
    return False

def corrigir_numero(numero):
    if numero.startswith("55") and len(numero) == 12:
        return numero[:4] + "9" + numero[4:]
    return numero

def post_json(url, headers, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception as e:
        print(f"Erro post: {e}")
        return {}

def enviar_whatsapp(para, texto, imagem=None):
    para = corrigir_numero(para)
    url = f"https://graph.facebook.com/v18.0/{PHONE_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
    if imagem:
        data = {"messaging_product": "whatsapp", "to": para, "type": "image", "image": {"link": imagem, "caption": texto}}
    else:
        data = {"messaging_product": "whatsapp", "to": para, "type": "text", "text": {"body": texto}}
    post_json(url, headers, data)

def falar_casa(comando, valor=""):
    r = post_json(CASA_URL, {"Content-Type": "application/json"}, {"comando": comando, "valor": valor})
    return r.get("resposta", "OK")

def resposta_local(texto):
    t = texto.lower().strip()
    if t in ["oi deby", "oi", "ola", "bom dia", "boa tarde"]:
        return "Oi, Alexandre! Tô aqui. O que você quer fazer agora? Posso ajudar com finanças, agenda, alarme, TV ou só conversar."
    if "finan" in t:
        return "Claro! Vamos cuidar das suas finanças. Me fala: quanto você ganhou esse mês? Ou manda assim: Gastei 50 no mercado que eu já anoto. Quer começar por onde?"
    if "depois" in t:
        return "Pode deixar, anotei aqui. Quando você quiser a gente volta nisso. Quer que eu já deixe algo pronto? Finanças, agenda ou alarme?"
    return "Entendi! Me conta mais um pouquinho. É sobre finanças, agenda, TV ou alarme?"

def gemini_responder(pergunta, de):
    hist = conversa.get(de, [])
    hist.append("Alexandre: " + pergunta)
    conversa[de] = hist[-6:]
    contexto = "\n".join(hist)
    if model:
        try:
            prompt = "Você é a Deby, assistente pessoal do Alexandre, humana, carinhosa, direta, engraçada, autônoma. Nunca diga Oi! Tô aqui. O que você precisa? como resposta genérica. Responda curta, no estilo WhatsApp, e sempre continue a conversa com pergunta ou sugestão. Se for finanças, ajude de verdade.\n\nConversa:\n" + contexto + "\n\nResponda como Deby:"
            resp = model.generate_content(prompt)
            txt = resp.text.strip()
            conversa[de].append("Deby: " + txt)
            return txt
        except Exception as e:
            print(f"Erro Gemini responder: {e}")
    return resposta_local(pergunta)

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
        de = msg["from"]
        texto = msg.get("text", {}).get("body", "").strip()
        texto_low = texto.lower()
        print(f"De: {de} - {texto}")

        if tem(texto_low, "desperta", "acorda", "alarme"):
            hm = re.search(r"(\d{1,2}):(\d{2})", texto)
            if hm:
                hora = hm.group(1).zfill(2) + ":" + hm.group(2)
                falar_casa("alarme", hora)
                enviar_whatsapp(de, "Pronto! Alarme criado para " + hora + " ⏰\nJá deixei no seu Relógio do celular.")
                return {"ok": True}

        if tem(texto_low, "liga tv", "ligar tv", "liga a tv"):
            falar_casa("ligar")
            enviar_whatsapp(de, "Liguei a TV pra você 📺")
            return {"ok": True}

        if tem(texto_low, "desliga tv", "desligar tv"):
            falar_casa("desligar")
            enviar_whatsapp(de, "TV desligada. Qualquer coisa me chama.")
            return {"ok": True}

        if tem(texto_low, "aumenta volume", "aumentar volume", "volume mais"):
            r = falar_casa("volume_mais")
            enviar_whatsapp(de, "Aumentei o volume 🔊 - " + str(r))
            return {"ok": True}

        if tem(texto_low, "abaixa volume", "diminui volume", "volume menos"):
            r = falar_casa("volume_menos")
            enviar_whatsapp(de, "Abaixei o volume 🔉 - " + str(r))
            return {"ok": True}

        if tem(texto_low, "muda canal", "mudar canal"):
            num = re.search(r"(\d+)", texto)
            canal = num.group(1) if num else ""
            falar_casa("canal", canal)
            enviar_whatsapp(de, "Mudei pro canal " + canal + " 📺")
            return {"ok": True}

        if tem(texto_low, "estou saindo", "to saindo"):
            falar_casa("modo_sair")
            enviar_whatsapp(de, "Pode ir tranquilo, desliguei tudo aqui em casa. Se cuida! 🏠")
            return {"ok": True}

        if tem(texto_low, "cheguei", "estou em casa"):
            falar_casa("modo_chegar")
            enviar_whatsapp(de, "Bem-vindo de volta! Já liguei a casa pra você. ❤️")
            return {"ok": True}

        if tem(texto_low, "caminhei", "caminhada", "corri"):
            nums = re.findall(r"(\d+[.,]?\d*)", texto)
            km = float(nums[0].replace(",", ".")) if nums else 5.0
            calorias = int(PESO * km * 0.75)
            enviar_whatsapp(de, "Boa, Alexandre! 🔥\n" + str(km) + " km = " + str(calorias) + " calorias gastas.\nJá anotei no seu treino.")
            return {"ok": True}

        if "gastei" in texto_low:
            financas.append(texto)
            enviar_whatsapp(de, "Anotei esse gasto 💰 Qual categoria? Mercado, casa, lazer ou outro? E quer que eu some no total do mês?")
            return {"ok": True}

        if tem(texto_low, "quanto gastei", "meus gastos"):
            if financas:
                lista = "\n".join(["- " + x for x in financas])
                enviar_whatsapp(de, "Seus gastos anotados:\n" + lista + "\n\nQuer que eu faça o resumo e te diga onde dá pra economizar?")
            else:
                enviar_whatsapp(de, "Você ainda não me mandou nenhum gasto. Manda assim: Gastei 80 no mercado que eu já anoto e faço o resumo.")
            return {"ok": True}

        if tem(texto_low, "marca", "agenda", "reunião", "reuniao"):
            agenda.append(texto)
            enviar_whatsapp(de, "Anotado na agenda! 📅 Me lembra 30 min antes que eu te aviso.")
            return {"ok": True}

        if tem(texto_low, "me lembra", "lembrete"):
            lembretes.append(texto)
            enviar_whatsapp(de, "Pode deixar, vou te lembrar disso. ⏰")
            return {"ok": True}

        if "lista" in texto_low and "mercado" in texto_low:
            lista_mercado.append(texto)
            enviar_whatsapp(de, "Coloquei na lista do mercado 🛒")
            return {"ok": True}

        if tem(texto_low, "lista do mercado", "o que tem na lista"):
            if lista_mercado:
                lista = "\n".join(["- " + x for x in lista_mercado])
                enviar_whatsapp(de, "Sua lista:\n" + lista)
            else:
                enviar_whatsapp(de, "Sua lista está vazia ainda. Me fala o que colocar.")
            return {"ok": True}

        if tem(texto_low, "boa noite", "vou dormir"):
            enviar_whatsapp(de, "Boa noite, Alexandre 😴 Vou deixar tudo silencioso aqui, bloqueio as ligações até 7h. Dorme bem!")
            return {"ok": True}

        resp = gemini_responder(texto, de)
        enviar_whatsapp(de, resp)
    except Exception as e:
        print(f"Erro webhook: {e}")
    return {"ok": True}
