import os, logging, httpx
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

logging.basicConfig(level=logging.INFO)
app = FastAPI()

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "deby123")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "1451514254719509")

@app.get("/")
def home():
    return {"status": "Deby online", "phone_id": PHONE_NUMBER_ID, "tem_token": bool(WHATSAPP_TOKEN)}

@app.get("/webhook/whatsapp")
async def verify(request: Request):
    p = request.query_params
    if p.get("hub.mode") == "subscribe" and p.get("hub.verify_token") == VERIFY_TOKEN:
        return PlainTextResponse(p.get("hub.challenge", ""))
    return PlainTextResponse("erro verify", status_code=403)

@app.post("/webhook/whatsapp")
async def receive(request: Request):
    data = await request.json()
    logging.info(f"CHEGOU: {data}")
    try:
        entry = data["entry"][0]["changes"][0]["value"]
        if "messages" not in entry:
            return {"ok": True}
        msg = entry["messages"][0]
        de = msg["from"]

        # CORREÇÃO DO 9 - seu WhatsApp manda sem o 9, mas a lista tem com 9
        # Se vier 553584025388 (12 dígitos), vira 5535984025388 (13 dígitos)
        if len(de) == 12 and de.startswith("55"):
            de = de[:4] + "9" + de[4:]
            logging.info(f"NUMERO CORRIGIDO PARA: {de}")

        texto = msg.get("text", {}).get("body", "").strip().lower()
        logging.info(f"DE {de} TEXTO {texto}")

        if "oi" in texto or "ola" in texto or "olá" in texto or "deby" in texto:
            resposta = "Oi! Eu sou a Deby 🐶✨ Finalmente estou online! O que você quer que eu faça? Posso ajudar com agenda, finanças, lembretes e muito mais."
        else:
            resposta = f"Entendi! Você disse: {texto}. Já estou aprendendo com você 🐶"

        if not WHATSAPP_TOKEN:
            logging.error("FALTA WHATSAPP_TOKEN no Render Environment!")
            return {"ok": False, "erro": "sem token"}

        url = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"
        headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
        payload = {"messaging_product": "whatsapp", "to": de, "type": "text", "text": {"body": resposta}}
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(url, headers=headers, json=payload)
            logging.info(f"RESPOSTA META: {r.status_code} {r.text}")
    except Exception as e:
        logging.exception(f"ERRO: {e}")
    return {"ok": True}
