import os
import re
import requests
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

app = FastAPI()

# Limpa token e IDs - tira espaço e caractere invisível que vem do copiar do 【entity-Meta¦canonical_name=Meta】
TOKEN_ZAP = (os.getenv("TOKEN_ZAP") or "").strip()
_bruto_phone = os.getenv("PHONE_NUMBER_ID") or os.getenv("PHONE_ID") or ""
PHONE_ID = "".join(c for c in _bruto_phone if c.isdigit())
VERIFY = (os.getenv("VERIFY") or "deby123").strip()
CHAVE_AI = (os.getenv("CHAVE_AI") or "").strip()
CASA_URL = (os.getenv("CASA_URL") or "").strip().rstrip("/")

print(f"Deby iniciada - PHONE_ID limpo: {PHONE_ID} - CASA: {CASA_URL}", flush=True)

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
            "contents": [{"parts": [{"text": f"Você é a Deby, assistente simpática e direta, fala como amiga, sem repetir menu, sem dizer 'Entendi, você disse'. Usuário disse: {pergunta}"}]}]
        }
        r = requests.post(url, json=dados, timeout=20)
        print(f"AI status {r.status_code}", flush=True)
        if r.status_code == 200:
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        print(f"AI erro corpo {r.text[:500]}", flush=True)
        return "Oi! Entendi, pode me falar mais um pouco?"
    except Exception as e:
        print(f"AI erro {e}", flush=True)
        return "Oi! Entendi, pode me falar mais um pouco?"

@app.get("/")
def home():
    return {"status": "Deby online", "phone_id": PHONE_ID}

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

        # Comando de TV via casa
        if "tv" in texto.lower() and CASA_URL:
            try:
                if "aumenta" in texto.lower() or "mais" in texto.lower():
                    requests.post(f"{CASA_URL}/tv/volume", json={"acao": "aumentar"}, timeout=5)
                elif "abaixa" in texto.lower() or "diminui" in texto.lower():
                    requests.post(f"{CASA_URL}/tv/volume", json={"acao": "abaixar"}, timeout=5)
            except Exception as e:
                print(f"Erro casa {e}", flush=True)

        resposta = perguntar_ai(texto)
        enviar_zap(de, resposta)
    except Exception as e:
        print(f"Erro webhook {e}", flush=True)
    return {"ok": True}
