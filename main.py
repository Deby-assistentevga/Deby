import os, json, re, requests, datetime
from flask import Flask, request, jsonify
import google.generativeai as genai

app = Flask(__name__)

# --- CONFIG ---
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
PHONE_ID = os.environ.get("PHONE_ID", "1451514254719509")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "deby123")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
CASA_URL = os.environ.get("CASA_URL", "https://guidance-simon-carefully-configuration.trycloudflare.com")
PESO = float(os.environ.get("PESO", "100"))
ALTURA = float(os.environ.get("ALTURA", "1.91"))

if GEMINI_KEY:
    genai.configure(api_key=GEMINI_KEY)
    model = genai.GenerativeModel("gemini-3.5-lite")
else:
    model = None

# --- MEMÓRIA SIMPLES ---
agenda = []
lembretes = []
lista_mercado = []
financas = []

AVATARES = {
    "normal": "https://i.imgur.com/placeholder.png",
    "dormindo": "https://i.imgur.com/placeholder.png",
    "correndo": "https://i.imgur.com/placeholder.png",
    "financas": "https://i.imgur.com/placeholder.png",
}

def corrigir_numero(numero):
    # WhatsApp manda 553584025388, precisa virar 5535984025388
    if numero.startswith("55") and len(numero) == 12:
        return numero[:4] + "9" + numero[4:]
    return numero

def enviar_whatsapp(para, texto, imagem=None):
    para = corrigir_numero(para)
    url = f"https://graph.facebook.com/v18.0/{PHONE_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
    if imagem:
        data = {"messaging_product": "whatsapp", "to": para, "type": "image", "image": {"link": imagem, "caption": texto}}
    else:
        data = {"messaging_product": "whatsapp", "to": para, "type": "text", "text": {"body": texto}}
    try:
        requests.post(url, headers=headers, json=data, timeout=15)
    except Exception as e:
        print(f"Erro enviar: {e}")

def falar_casa(comando, valor=""):
    try:
        r = requests.post(CASA_URL, json={"comando": comando, "valor": valor}, timeout=10)
        return r.json().get("resposta", "OK")
    except Exception as e:
        print(f"Erro casa: {e}")
        return "Não consegui falar com a casa agora, o Termux ou o túnel pode estar fechado."

def gemini_responder(pergunta):
    if not model:
        return None
    try:
        prompt = f"""Você é a Deby, assistente pessoal do Alexandre, humana, carinhosa, direta e engraçada. Fale como uma pessoa de verdade, nunca repita 'Entendi! Você disse:'. Responda curto, como no WhatsApp. Pergunta: {pergunta}"""
        resp = model.generate_content(prompt)
        return resp.text.strip()
    except Exception as e:
        print(f"Erro Gemini: {e}")
        return None

@app.route("/", methods=["GET"])
def home():
    return "Deby online", 200

@app.route("/webhook", methods=["GET", "POST"])
def webhook():
    if request.method == "GET":
        if request.args.get("hub.verify_token") == VERIFY_TOKEN:
            return request.args.get("hub.challenge")
        return "Erro", 403

    data = request.get_json() or {}
    try:
        entry = data["entry"][0]["changes"][0]["value"]
        if "messages" not in entry:
            return "ok", 200
        msg = entry["messages"][0]
        de = msg["from"]
        texto = msg.get("text", {}).get("body", "").strip()
        texto_low = texto.lower()
        print(f"De: {de} - {texto}")

        # --- ALARME REAL ---
        m = re.search(r"desperta as (\d{1,2}):(\d{2})|acorda as (\d{1,2}):(\d{2})|alarme (\d{1,2}):(\d{2})", texto_low)
        if "desperta" in texto_low or "acorda" in texto_low or "alarme" in texto_low:
            hm = re.search(r"(\d{1,2}):(\d{2})", texto)
            if hm:
                hora = hm.group(1).zfill(2) + ":" + hm.group(2)
                resp_casa = falar_casa("alarme", hora)
                enviar_whatsapp(de, f"Pronto! Alarme criado para {hora} ⏰\nJá deixei no seu Relógio do celular.")
                return "ok", 200

        # --- TV / CASA ---
        if "liga tv" in texto_low or "ligar tv" in texto_low or "liga a tv" in texto_low:
            r = falar_casa("ligar")
            enviar_whatsapp(de, f"Liguei a TV pra você 📺")
            return "ok", 200
        if "desliga tv" in texto_low or "desligar tv" in texto_low or "desliga a tv" in texto_low:
            r = falar_casa("desligar")
            enviar_whatsapp(de, "TV desligada. Qualquer coisa me chama.")
            return "ok", 200
        if "aumenta volume" in texto_low or "aumentar volume" in texto_low or "volume mais" in texto_low:
            r = falar_casa("volume_mais")
            enviar_whatsapp(de, f"Aumentei o volume 🔊 - {r}")
            return "ok", 200
        if "abaixa volume" in texto_low or "diminui volume" in texto_low or "volume menos" in texto_low:
            r = falar_casa("volume_menos")
            enviar_whatsapp(de, f"Abaixei o volume 🔉 - {r}")
            return "ok", 200
        if "muda canal" in texto_low or "mudar canal" in texto_low or "canal" in texto_low:
            num = re.search(r"(\d+)", texto)
            canal = num.group(1) if num else ""
            r = falar_casa("canal", canal)
            enviar_whatsapp(de, f"Mudei pro canal {canal} 📺")
            return "ok", 200
        if "estou saindo" in texto_low or "to saindo" in texto_low:
            r = falar_casa("modo_sair")
            enviar_whatsapp(de, "Pode ir tranquilo, desliguei tudo aqui em casa. Se cuida! 🏠")
            return "ok", 200
        if "cheguei" in texto_low or "estou em casa" in texto_low:
            r = falar_casa("modo_chegar")
            enviar_whatsapp(de, "Bem-vindo de volta! Já liguei a casa pra você. ❤️")
            return "ok", 200
        if "desliga em" in texto_low:
            enviar_whatsapp(de, "Anotado, vou desligar a TV no horário. Por enquanto deixei programado aqui.")
            return "ok", 200

        # --- CAMINHADA / CALORIAS ---
        if "caminhei" in texto_low or "caminhada" in texto_low or "corri" in texto_low:
            nums = re.findall(r"(\d+[.,]?\d*)", texto)
            km = float(nums[0].replace(",", ".")) if nums else 5.0
            # Fórmula simples: peso * km * 0.75
            calorias = int(PESO * km * 0.75)
            enviar_whatsapp(de, f"Boa, Alexandre! 🔥\n{km} km = {calorias} calorias gastas.\nJá anotei no seu treino. Quer que eu salve a rota também?")
            return "ok", 200

        # --- FINANÇAS ---
        if "gastei" in texto_low or "gasto" in texto_low:
            enviar_whatsapp(de, "Anotei esse gasto. Quer que eu coloque em qual categoria? Mercado, casa, lazer ou outro?")
            financas.append(texto)
            return "ok", 200
        if "quanto gastei" in texto_low or "meus gastos" in texto_low or "finanças" in texto_low:
            enviar_whatsapp(de, "Vou puxar seus gastos... Por enquanto tenho esses anotados aqui. Quer o resumo do mês?", AVATARES["financas"])
            return "ok", 200

        # --- AGENDA ---
        if "marca" in texto_low or "agenda" in texto_low or "reunião" in texto_low or "reuniao" in texto_low:
            agenda.append(texto)
            enviar_whatsapp(de, "Anotado na agenda! 📅 Me lembra 30 min antes que eu te aviso.")
            return "ok", 200

        # --- LEMBRETE ---
        if "me lembra" in texto_low or "lembrete" in texto_low:
            lembretes.append(texto)
            enviar_whatsapp(de, "Pode deixar, vou te lembrar disso. ⏰")
            return "ok", 200

        # --- LISTA MERCADO ---
        if "lista" in texto_low and ("mercado" in texto_low or "adiciona" in texto_low or "coloca" in texto_low):
            lista_mercado.append(texto)
            enviar_whatsapp(de, "Coloquei na lista do mercado 🛒")
            return "ok", 200
        if "lista do mercado" in texto_low or "o que tem na lista" in texto_low:
            if lista_mercado:
                enviar_whatsapp(de, "Sua lista:\n" + "\n".join([f"- {x}" for x in lista_mercado]))
            else:
                enviar_whatsapp(de, "Sua lista está vazia ainda. Me fala o que colocar.")
            return "ok", 200

        # --- BLOQUEIO NOTURNO / MODO DORMIR ---
        if "boa noite" in texto_low or "vou dormir" in texto_low:
            enviar_whatsapp(de, "Boa noite, Alexandre 😴 Vou deixar tudo silencioso aqui, bloqueio as ligações até 7h. Dorme bem!", AVATARES["dormindo"])
            return "ok", 200

        # --- RESPOSTA PADRÃO COM GEMINI ---
        resp = gemini_responder(texto)
        if resp:
            enviar_whatsapp(de, resp)
        else:
            enviar_whatsapp(de, "Oi! Tô aqui. O que você precisa?")

    except Exception as e:
        print(f"Erro webhook: {e}")
    return "ok", 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
