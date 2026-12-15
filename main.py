import os
import requests
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
import google.generativeai as genai

app = FastAPI()

TOKEN_ZAP = os.getenv("TOKEN_ZAP", "")
PHONE_ID = os.getenv("PHONE_NUMBER_ID") or os.getenv("PHONE_ID") or ""
VERIFY = os.getenv("VERIFY", "deby123")
CHAVE_AI = os.getenv("CHAVE_AI", "")
CASA_URL = os.getenv("CASA_URL", "")

if CHAVE_AI:
    genai.configure(api_key=CHAVE_AI)
    model = genai.GenerativeModel("gemini-2.0-flash-lite")
else:
    model = None

def enviar_zap(para, texto):
    url = f"https://graph.facebook.com/v21.0/{PHONE_ID}/messages"
    headers = {
        "Authorization": f"Bearer {TOKEN_ZAP}",
        "Content-Type": "application/json"
    }
    dados = {
        "messaging_product": "whatsapp",
        "to": para,
        "type": "text",
        "text": {"body": texto}
    }
    r = requests.post(url, headers=headers, json=dados, timeout=20)
    print(f"Zap status {r.status_code}", flush=True)
    print(f"Zap resp {r.text[:500]}", flush=True)
    return r

def perguntar_ai(pergunta):
    if not model:
        return "Oi! Sou a Deby, como posso ajudar?"
    try:
        resp = model.generate_content(f"Você é a Deby, assistente simpática e direta, fala como amiga, sem repetir menu. Usuário disse: {pergunta}")
        print(f"AI status 200", flush=True)
        return resp.text
    except Exception as e:
        print(f"AI erro {e}", flush=True)
        return "Oi! Entendi, pode me falar mais um pouco?"

@app.get("/")
def home():
    return {"status": "Deby online"}

@app.get("/webhook")
def verificar(hub_mode: str = "", hub_verify_token: str = "", hub_challenge: str = ""):
    if hub_verify_token == VERIFY:
        return PlainTextResponse(hub_challenge)
    return PlainTextResponse("erro", status_code=403)

@app.post("/webhook")
async def receber(request: Request):
    dados = await request.json()
    try:
        entry = dados["entry"][0]
        change = entry["changes"][0]
        valor = change["value"]
        if "messages" not in valor:
            return {"ok": True}
        msg = valor["messages"][0]
        de = msg["from"]
        texto = msg.get("text", {}).get("body", "")
        print(f"De {de} {texto}", flush=True)
        if not texto:
            return {"ok": True}
        # Comando de casa via CASA_URL
        if "tv" in texto.lower() and CASA_URL:
            try:
                requests.post(f"{CASA_URL}/tv/volume", json={"acao": "aumentar"}, timeout=5)
            except:
                pass
        resposta = perguntar_ai(texto)
        enviar_zap(de, resposta)
    except Exception as e:
        print(f"Erro webhook {e}", flush=True)
    return {"ok": True}
