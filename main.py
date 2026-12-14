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

# Tenta configurar Gemini, mas não trava se falhar
model = None
if GEMINI_KEY:
    try:
        genai.configure(api_key=GEMINI_KEY)
        # Tenta vários nomes, porque gemini-3.5-lite muda de nome na API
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
conversa = {}  # memória por número

AVATARES = {
    "normal": "https://i.imgur.com/placeholder.png",
    "dormindo": "https://i.imgur.com/placeholder.png",
    "correndo": "https://i.imgur.com/placeholder.png",
    "financas": "https://i.imgur.com/placeholder.png",
}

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

def resposta_inteligente_local(texto, de):
    # Quando o Gemini falha, ela ainda conversa, não fica burra
    t = texto.lower()
    if t.strip() in ["oi deby", "oi", "olá", "ola", "bom dia", "boa tarde", "boa noite"]:
        return "Oi, Alexandre! Tô aqui 😊 O que você quer fazer agora? Posso ajudar com finanças, agenda, alarme, TV ou só conversar."
    if "finan" in t:
        return "Claro! Vamos cuidar das suas finanças 💰\nMe fala:\n1 - Quanto você ganhou esse mês?\n2 - Quanto gastou?\nOu manda assim: 'Gastei 50 no mercado' que eu já anoto pra você.\nQuer começar por onde?"
    if "depois" in t:
        return "Pode deixar, anotei aqui. Quando você quiser a gente volta nisso. Enquanto isso, quer que eu já deixe algo pronto? Finanças, agenda ou alarme?"
    if "?" in t:
        return "Boa pergunta! Me explica um pouquinho mais que eu te ajudo. É sobre finanças, casa, treino ou outra coisa?"
    return None

def gemini_responder(pergunta, de):
    # Memória: lembra últimas 4 mensagens
    hist = conversa.get(de, [])
    hist.append(f"Alexandre: {pergunta}")
    conversa[de] = hist[-6:]
    contexto = "\n".join(hist)
    if model:
        try:
            prompt = f"""Você é a Deby, assistente pessoal do Alexandre, humana, carinhosa, direta, engraçada, autônoma. Você lembra do contexto. Nunca diga 'Oi! Tô aqui. O que você precisa?' como resposta genérica. Responda como uma pessoa de verdade, curta, no estilo WhatsApp, e sempre continue a conversa com uma pergunta ou sugestão. Se for sobre finanças, ajude de verdade: pergunte valores, sugira economia, faça conta.

Conversa:
{contexto}

Responda como Deby:"""
            resp = model.generate_content(prompt)
            txt = resp.text.strip()
            conversa[de].append(f"Deby: {txt}")
            return txt
        except Exception as e:
            print(f"Erro Gemini responder: {e}")
    # Se Gemini falhou, usa resposta local inteligente
    local = resposta_inteligente_local(pergunta, de)
    if local:
        return local
    return "Entendi! Me conta mais um pouquinho que eu já te ajudo. É sobre finanças, agenda, TV ou alarme?"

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

        if "desperta" in texto_low or "acorda" in texto_low or "alarme" in texto_low:
            hm = re.search(r"(\d{1,2}):(\d{2})", texto)
            if hm:
                hora = hm.group(1).zfill(2) + ":" + hm.group(2)
                falar_casa("alarme", hora)
                enviar_whatsapp(de, f"Pronto! Alarme criado para {hora} ⏰\nJá deixei no seu Relógio do celular.")
                return {"ok": True}

        if "liga tv" in texto_low or "ligar tv" in texto_low or "liga a tv" in texto_low:
            falar_casa("ligar")
            enviar_whatsapp(de, "Liguei a TV pra você 📺")
            return {"ok": True}
        if "desliga tv" in texto_low or "desligar tv" in texto_low:
            falar_casa("desligar")
            enviar_whatsapp(de, "TV desligada. Qualquer coisa me chama.")
            return {"ok": True}
        if "aumenta volume" in texto_low or "aumentar volume" in texto_low or "volume mais" in texto_low:
            r = falar_casa("volume_mais")
            enviar_whatsapp(de, f"Aumentei o volume 🔊 - {r}")
            return {"ok": True}
        if "abaixa volume" in texto_low or "diminui volume" in texto_low or "volume menos" in texto_low:
            r = falar_casa("volume_menos")
            enviar_whatsapp(de, f"Abaixei o volume 🔉 - {r}")
            return {"ok": True}
        if "muda canal" in texto_low or "mudar canal" in texto_low:
            num = re.search(r"(\d+)", texto)
            canal = num.group(1) if num else ""
            falar_casa("canal", canal)
            enviar_whatsapp(de, f"Mudei pro canal {canal} 📺")
            return {"ok": True}
        if "estou saindo" in texto_low or "to saindo" in texto_low:
            falar_casa("modo_sair")
            enviar_whatsapp(de, "Pode ir tranquilo, desliguei tudo aqui em casa. Se cuida! 🏠")
            return {"ok": True}
        if "cheguei" in texto_low or "estou em casa" in texto_low:
            falar_casa("modo_chegar")
            enviar_whatsapp(de, "Bem-vindo de volta! Já liguei a casa pra você. ❤️")
            return {"ok": True}

        if "caminhei" in texto_low or "caminhada" in texto_low or "corri" in texto_low:
            nums = re.findall(r"(\d+[.,]?\d*)", texto)
            km = float(nums[0].replace(",", ".")) if nums else 5.0
            calorias = int(PESO * km * 0.75)
            enviar_whatsapp(de, f"Boa, Alexandre! 🔥\n{km} km = {calorias} calorias gastas.\nJá anotei no seu treino.")
            return {"ok": True}

        if "gastei" in texto_low:
            financas.append(texto)
            enviar_whatsapp(de, "Anotei esse gasto 💰 Qual categoria? Mercado, casa, lazer ou outro? E quer que eu some no total do mês?")
            return {"ok": True}
        if "quanto gastei" in texto_low or "meus gastos" in texto_low:
            if financas:
                enviar_whatsapp(de, "Seus gastos anotados:\n" + "\n".join([f"- {x}" for x in financas]) + "\n\nQuer que eu faça o resumo e te diga onde dá pra economizar?", AVATARES["financas"])
            else:
                enviar_whatsapp(de, "Você ainda não me mandou nenhum gasto. Manda assim: 'Gastei 80 no mercado' que eu já anoto e faço o resumo.", AVATARES["financas"])
            return {"ok": True}

        if "marca" in texto_low or "agenda" in texto_low or "reunião" in texto_low or "reuniao" in texto_low:
            agenda.append(texto)
            enviar_whatsapp(de, "Anotado na agenda! 📅 Me lembra 30 min antes que eu te aviso.")
            return {"ok": True}
        if "me lembra" in texto_low or "lembrete" in texto_low:
            lembretes.append(texto)
            enviar_whatsapp(de, "Pode deixar, vou te lembrar disso. ⏰")
            return {"ok": True}
        if "lista" in texto_low and ("mercado" in texto_low or "adiciona" in texto_low or "coloca" in texto_low):
            lista_mercado.append(texto)
            enviar_whatsapp(de, "Coloquei na lista do mercado 🛒")
            return {"ok": True}
        if "lista do mercado" in
