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

PARTE1 = "/webhook/"
PARTE2 = "whatsapp"
ROTA = PARTE1 + PARTE2

# SEU MODELO - 3.5 Lite em primeiro
MODELOS_GEMINI = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-lite",
    "gemini-3-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]

@app.get("/")
def home():
    return {"status": "Deby online", "tem_ia": bool(GEMINI_API_KEY), "modelo": MODELOS_GEMINI[0]}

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
    prompt = f"""Voce e a Deby, assistente pessoal do Alexandre. Fale como uma pessoa de verdade, calorosa, engracada, curta, como no WhatsApp. Nunca diga 'Entendi! Voce disse:'.
Alexandre tem 100kg, 1.91m.
Ultimo treino dele: {treino}
Ultimas conversas: {historico}
Se ele perguntar sobre caminhada, use o ultimo treino e calcule: caminhada = km * 100 * 0.75, corrida = km * 100 * 1.03.
Se ele falar de gasto em dinheiro, anote. Se falar de caloria, NAO confunda com dinheiro.
Responda em portugues, com emoji, como humana.
Mensagem do Alexandre agora: {texto}
"""
    async with httpx.AsyncClient(timeout=25) as client:
        for modelo in MODELOS_GEMINI:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
                r = await client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
                logging.info(f"GEMINI {modelo} STATUS {r.status_code}")
                if r.status_code == 200:
                    logging.info(f"GEMINI USOU {modelo}")
                    return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            except Exception as e:
                logging.error(f"ERRO IA {modelo}: {e}")
                continue
    return None

@app.post(ROTA)
async def receive
