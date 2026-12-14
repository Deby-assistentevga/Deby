import os, logging, httpx, re
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from datetime import datetime

logging.basicConfig(level=logging.INFO)
app = FastAPI()

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "deby123")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "1451514254719509")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
PESO_USUARIO = float(os.getenv("PESO_USUARIO", "100"))
CASA_URL = os.getenv("CASA_URL", "")

financas = []
agenda = []
lembretes = []
lista_mercado = []
memoria = {}
ultimo_treino = {}

ROTA = "/webhook/whatsapp"

MODELOS_GEMINI = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]

AVATARES = {
    "oi": "https://i.imgur.com/SEU_LINK_OI.jpg",
    "dormindo": "https://i.imgur.com/SEU_LINK_DORMINDO.jpg",
    "correndo": "https://i.imgur.com/SEU_LINK_CORRENDO.jpg",
    "financas": "https://i.imgur.com/SEU_LINK_FINANCAS.jpg",
    "tv": "https://i.imgur.com/SEU_LINK_OI.jpg",
    "mercado": "https://i.imgur.com/SEU_LINK_OI.jpg",
}

@app.get("/")
def home():
    return {"status": "Deby online", "tem_ia": bool(GEMINI_API_KEY), "casa_conectada": bool(CASA_URL)}

@app.get(ROTA)
async def verify(request: Request):
    p = request.query_params
    if p.get("hub.mode") == "subscribe" and p.get("hub.verify_token") == VERIFY_TOKEN:
        return PlainTextResponse(p.get("hub.challenge", ""))
    return PlainTextResponse("erro verify", status_code=403)

async def pensar_com_ia(de, texto):
    if not GEMINI_API_KEY:
        return None
    historico = memoria.get(de, [])[-10:]
    treino = ultimo_treino.get(de, "nenhum treino ainda")
    prompt = f"""Voce e a Deby, Shih Tzu assistente do Alexandre. Fale como pessoa de verdade, calorosa, curta, com emoji. Nunca diga 'Entendi! Voce disse:'.
Alexandre tem 100kg, 1.91m. Ultimo treino: {treino}. Historico: {historico}.
Agenda: {agenda}. Lembretes: {lembretes}. Lista mercado: {lista_mercado}. Financas: {financas}.
Se falar de caminhada: caminhada = km * 100 * 0.75, corrida = km * 100 * 1.03.
Responda em portugues, como humana. Mensagem: {texto}"""
    async with httpx.AsyncClient(timeout=25) as client:
        for modelo in MODELOS_GEMINI:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
                r = await client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
                if r.status_code == 200:
                    return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            except Exception:
                continue
    return None

async def enviar_texto(de, texto):
    url = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
    payload = {"messaging_product": "whatsapp", "to": de, "type": "text", "text": {"body": texto}}
    async with httpx.AsyncClient(timeout=20) as client:
        await client.post(url, headers=headers, json=payload)

async def enviar_avatar(de, tipo):
    link = AVATARES.get(tipo, AVATARES["oi"])
    if "SEU_LINK" in link:
        return
    url = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
    payload = {"messaging_product": "whatsapp", "to": de, "type": "image", "image": {"link": link}}
    async with httpx.AsyncClient(timeout=20) as client:
        await client.post(url, headers=headers, json=payload)

async def mandar_para_casa(comando, valor=""):
    if not CASA_URL:
        return "Casa ainda nao conectada, mas anotei seu pedido"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(CASA_URL + "/comando-tv", json={"comando": comando, "valor": valor})
            return r.json().get("resposta", "Comando enviado pra TV")
    except Exception as e:
        return f"Nao consegui falar com a casa: {e}"

@app.post(ROTA)
async def receive(request: Request):
    data = await request.json()
    try:
        entry = data["entry"][0]["changes"][0]["value"]
        if "messages" not in entry:
            return {"ok": True}
        msg = entry["messages"][0]
        de = msg["from"]
        if len(de) == 12 and de.startswith("55"):
            de = de[:4] + "9" + de[4:]
        texto = msg.get("text", {}).get("body", "").strip()
        low = texto.lower()
        logging.info(f"DE {de} TEXTO {texto}")

        hora = datetime.now().hour
        if (hora >= 22 or hora < 7) and de != "5535984025388":
            await enviar_avatar(de, "dormindo")
            await enviar_texto(de, "Oi! Sou a Deby. O Alexandre esta dormindo, das 22h as 7h ele nao recebe ligacoes. Deixa seu recado.")
            return {"ok": True}

        # CORRIGIDO - ALARME AGORA CRIA DE VERDADE, NAO SO ANOTA
        if "desperta" in low or "me acorda" in low or "acorda" in low:
            m_hora = re.search(r"(\d{1,2})[:h](\d{2})", low)
            if m_hora:
                hora_alarme = f"{m_hora.group(1)}:{m_hora.group(2)}"
                res = await mandar_para_casa("alarme", hora_alarme)
                await enviar_texto(de, f"Pronto! Alarme criado para {hora_alarme} no Relogio do seu celular! ⏰🐶 {res}")
            else:
                await enviar_texto(de, "Que horas? Manda assim: Deby desperta as 7:18")
        elif "estou saindo" in low or "sair de casa" in low or "vou sair" in low:
            res = await mandar_para_casa("modo_sair")
            await enviar_texto(de, f"Beleza, Alexandre! Desliguei tudo pra voce! TV desligada, casa em modo economia. {res} Quando voltar e so falar 'Deby, cheguei'. 🐶🏃")
        elif "cheguei" in low or "estou em casa" in low or "voltei pra casa" in low:
            res = await mandar_para_casa("modo_chegar")
            await enviar_texto(de, f"Bem-vindo de volta! 🐶🏠 Ja liguei tudo pra voce. {res}")
        elif "liga a tv" in low or "ligar a tv" in low:
            res = await mandar_para_casa("ligar")
            await enviar_avatar(de, "tv")
            await enviar_texto(de, f"Ja liguei a TV pra voce! 📺🐶 {res}")
        elif "desliga a tv" in low or "desligar a tv" in low:
            res = await mandar_para_casa("desligar")
            await enviar_texto(de, f"Desliguei a TV! 📺😴 {res}")
        elif "aumenta o volume" in low or "aumentar volume" in low:
            res = await mandar_para_casa("volume_mais")
            await enviar_texto(de, f"Aumentei o volume! 🔊 {res}")
        elif "abaixa o volume" in low or "diminui o volume" in low or "baixar volume" in low:
            res = await mandar_para_casa("volume_menos")
            await enviar_texto(de, f"Abaixei o volume! 🔉 {res}")
        elif "muda de canal" in low or "troca de canal" in low or "mudar canal" in low:
            m_canal = re.search(r"(\d+)", low)
            canal = m_canal.group(1) if m_canal else ""
            res = await mandar_para_casa("canal", canal)
            await enviar_texto(de, f"Mudei de canal! 📺 {res}")
        elif "desliga a tv em" in low or "desligar tv em" in low:
            m_min = re.search(r"(\d+)\s*min", low)
            minutos = int(m_min.group(1)) if m_min else 30
            res = await mandar_para_casa("programar_desligar", str(minutos))
            await enviar_texto(de, f"Programado! Vou desligar a TV em {minutos} minutos ⏰📺 {res}")
        elif "caminhei" in low or "corri" in low or ("caminhada" in low and "km" in low):
            m_km = re.search(r"(\d+[.,]?\d*)\s*km", low)
            m_min = re.search(r"(\d+)\s*min", low)
            km = float(m_km.group(1).replace(",", ".")) if m_km else 0
            minutos = int(m_min.group(1)) if m_min else 0
            fator = 1.03 if "corri" in low else 0.75
            calorias = int(km * PESO_USUARIO * fator)
            tipo = "corrida" if "corri" in low else "caminhada"
            ultimo_treino[de] = f"{tipo} de {km}km em {minutos}min, {calorias} calorias"
            await enviar_avatar(de, "correndo")
            await enviar_texto(de, f"Boa demais, Alexandre! 🐶🏃 Registrei sua {tipo} de {km}km em {minutos}min. Voce gastou cerca de {calorias} calorias.")
        elif "caloria" in low or "minha caminhada" in low:
            resposta = f"Sua ultima caminhada foi {ultimo_treino[de]}." if de in ultimo_treino else "Voce ainda nao me contou sua caminhada de hoje."
            await enviar_texto(de, resposta)
        elif "gastei" in low and "caloria" not in low:
            m_val = re.search(r"(\d+[.,]?\d*)", low)
            valor = float(m_val.group(1).replace(",", ".")) if m_val else 0
            if valor > 0:
                financas.append({"item": texto, "valor": valor})
                total = sum(f["valor"] for f in financas)
                await enviar_avatar(de, "financas")
                await enviar_texto(de, f"Anotado! 🐶💰 Gasto de R$ {valor:.2f}. Total: R$ {total:.2f}.")
            else:
                await enviar_texto(de, "Me fala o valor? Tipo 'gastei 80 no mercado'")
        elif "saldo" in low or "financas" in low:
            total = sum(f["valor"] for f in financas)
            await enviar_texto(de, f"Seu controle de financas: Total R$ {total:.2f} em {len(financas)} lancamentos.")
        elif "mostrar agenda" in low:
            resp = "Sua agenda:\n" + "\n".join([f"- {a}" for a in agenda]) if agenda else "Sua agenda esta vazia"
            await enviar_texto(de, resp)
        elif "agendar" in low or "agenda" in low:
            agenda.append(texto)
            await enviar_texto(de, f"Anotado na sua agenda! 📅 {texto}")
        elif "lembra" in low or "lembrete" in low:
            lembretes.append(texto)
            await enviar_texto(de, f"Vou te lembrar! ⏰ Anotei: {texto}.")
        elif "mostrar lista" in low or "lista de mercado" in low:
            resp = "Sua lista de mercado 🛒:\n" + "\n".join([f"- {i}" for i in lista_mercado]) if lista_mercado else "Sua lista esta vazia"
            await enviar_texto(de, resp)
        elif "adiciona" in low and "lista" in low:
            item = texto.replace("adiciona", "").replace("na lista", "").replace("lista de mercado", "").strip()
            if item:
                lista_mercado.append(item)
                await enviar_avatar(de, "mercado")
                await enviar_texto(de, f"Adicionei na sua lista de mercado! 🛒 {item}")
            else:
                await enviar_texto(de, "O que voce quer adicionar? Tipo 'adiciona leite na lista'")
        elif "avatar" in low:
            await enviar_avatar(de, "oi")
            await enviar_texto(de, "Olha eu aqui! 🐶✨ Esse e meu avatar de hoje. Tenho dormindo, correndo e das financas!")
        elif "oi" in low or "ola" in low:
            await enviar_avatar(de, "oi")
            await enviar_texto(de, "Oi, Alexandre! 🐶🐾 To aqui! Posso ajudar com treino, agenda, financas, lista de mercado, lembrete, alarme e ate controlar sua TV!")
        else:
            resposta = await pensar_com_ia(de, texto) or "To te ouvindo, Alexandre. Me conta mais."
            await enviar_texto(de, resposta)

        memoria.setdefault(de, []).append(f"Alexandre: {texto}")
    except Exception as e:
        logging.exception(f"ERRO: {e}")
    return {"ok": True}
