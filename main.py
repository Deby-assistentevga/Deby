import os
import requests
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

app = FastAPI()

TOKEN_ZAP = os.getenv("TOKEN_ZAP", "")
PHONE_ID = os.getenv("PHONE_NUMBER_ID") or os.getenv("PHONE_ID") or ""
VERIFY = os.getenv("VERIFY", "deby123")
CHAVE_AI = os.getenv("CHAVE_AI", "")
CASA_URL = os.getenv("CASA_URL", "")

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
    if not CHAVE_AI:
        return "Oi! Sou a Deby, como posso ajudar?"
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-lite:generateContent?key={CHAVE_AI}"
        dados = {
            "contents": [{"parts": [{"text": f"Você é a Deby, assistente simpática e direta, fala como amiga, sem repetir menu. Usuário disse: {pergunta}"}]}]
        }
        r = requests.post(url, json=dados, timeout=20)
        print(f"AI status {r.status_code}", flush=True)
        if r.status_code == 200:
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        return "Oi! Entendi, pode me falar mais um pouco?"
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
