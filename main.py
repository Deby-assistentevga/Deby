import os, logging, httpx, re
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

logging.basicConfig(level=logging.INFO)
app = FastAPI()

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "deby123")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "1451514254719509")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
PESO_USUARIO = float(os.getenv("PESO_USUARIO", "100"))

financas = []
agenda = []
memoria = {}
ultimo_treino = {}

ROTA = "/webhook/whatsapp"

MODELOS_GEMINI = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]

IMAGENS_DEBY = {
    "oi": "https://i.imgur.com/SEU_LINK_OI.jpg",
    "dormindo": "https://i.imgur.com/SEU_LINK_DORMINDO.jpg",
    "correndo": "https://i.imgur.com/SEU_LINK_CORRENDO.jpg",
    "financas": "https://i.imgur.com/SEU_LINK_FINANCAS.jpg",
}

@app.get("/")
def home():
    return {"status": "Deby online", "tem_ia": bool(GEMINI_API_KEY)}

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
Se falar de caminhada: caminhada = km * 100 * 0.75, corrida = km * 100 * 1.03.
Responda em portugues, como humana. Mensagem: {texto}"""
    async with httpx.AsyncClient(timeout=25) as client:
        for modelo in MODELOS_GEMINI:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
                r = await client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
                logging.info(f"GEMINI {modelo} STATUS {r.status_code}")
                if r.status_code == 200:
                    return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            except Exception as e:
                logging.error(f"ERRO IA {modelo}: {e}")
                continue
    return None

async def enviar_texto(de, texto):
    url = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
    payload = {"messaging_product": "whatsapp", "to": de, "type": "text", "text": {"body": texto}}
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(url, headers=headers, json=payload)
        logging.info(f"ENVIO TEXTO {r.status_code}")

async def enviar_imagem(de, tipo):
    url = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
    link = IMAGENS_DEBY.get(tipo, IMAGENS_DEBY["oi"])
    if "SEU_LINK" in link:
        return
    payload = {"messaging_product": "whatsapp", "to": de, "type": "image", "image": {"link": link}}
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(url, headers=headers, json=payload)
        logging.info(f"ENVIO IMAGEM {r.status_code} {r.text}")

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

        if "caminhei" in low or "corri" in low or ("caminhada" in low and "km" in low):
            m_km = re.search(r"(\d+[.,]?\d*)\s*km", low)
            m_min = re.search(r"(\d+)\s*min", low)
            km = float(m_km.group(1).replace(",", ".")) if m_km else 0
            minutos = int(m_min.group(1)) if m_min else 0
            fator = 1.03 if "corri" in low else 0.75
            calorias = int(km * PESO_USUARIO * fator)
            tipo = "corrida" if "corri" in low else "caminhada"
            ultimo_treino[de] = f"{tipo} de {km}km em {minutos}min, {calorias} calorias"
            resposta = f"Boa demais, Alexandre! Registrei sua {tipo} de {km}km em {minutos}min. Voce gastou cerca de {calorias} calorias."
            await enviar_imagem(de, "correndo")
            await enviar_texto(de, resposta)
        elif "aumenta o volume" in low or "aumentar volume" in low or "volume" in low:
            resposta = "Ja aumentei pra voce, Alexandre! Ta no volume alto agora. Quer que eu abaixe depois?"
            await enviar_texto(de, resposta)
        elif "desperta" in low or "me acorda" in low:
            resposta = "Bom dia, Alexandre! Hora de acordar! Bora caminhar hoje?"
            await enviar_imagem(de, "oi")
            await enviar_texto(de, resposta)
        elif "caloria" in low or "minha caminhada" in low:
            resposta = f"Sua ultima caminhada foi {ultimo_treino[de]}." if de in ultimo_treino else "Voce ainda nao me contou sua caminhada de hoje."
            await enviar_texto(de, resposta)
        elif "gastei" in low and "caloria" not in low:
            m_val = re.search(r"(\d+[.,]?\d*)", low)
            valor = float(m_val.group(1).replace(",", ".")) if m_val else 0
            if valor > 0:
                financas.append({"item": texto, "valor": valor})
                total = sum(f["valor"] for f in financas)
                resposta = f"Anotado! Gasto de R$ {valor:.2f}. Total: R$ {total:.2f}."
                await enviar_imagem(de, "financas")
                await enviar_texto(de, resposta)
            else:
                resposta = await pensar_com_ia(de, texto) or "Me fala o valor?"
                await enviar_texto(de, resposta)
        else:
            resposta = await pensar_com_ia(de, texto) or "Oi, Alexandre! To aqui. Pode falar comigo normal."
            await enviar_texto(de, resposta)

        memoria.setdefault(de, []).append(f"Alexandre: {texto}\nDeby: {resposta}")
    except Exception as e:
        logging.exception(f"ERRO: {e}")
    return {"ok": True}
