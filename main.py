import os
import io
import requests
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
import google.generativeai as genai
from gtts import gTTS

app = FastAPI()

TOKEN_ZAP = (os.getenv("TOKEN_ZAP") or os.getenv("WHATSAPP_TOKEN") or "").strip()
_bruto = os.getenv("PHONE_NUMBER_ID") or os.getenv("PHONE_ID") or ""
PHONE_ID = "".join(c for c in _bruto if c.isdigit())
VERIFY = (os.getenv("VERIFY") or os.getenv("VERIFY_TOKEN") or "deby123").strip()
CHAVE_AI = (os.getenv("CHAVE_AI") or os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI") or "").strip()
CASA_URL = (os.getenv("CASA_URL") or "").strip().rstrip("/")

if CHAVE_AI:
    genai.configure(api_key=CHAVE_AI)
    model = genai.GenerativeModel("gemini-2.0-flash-lite")
else:
    model = None

print(f"Deby iniciada - PHONE_ID: {PHONE_ID} - CASA: {CASA_URL}", flush=True)

def enviar_texto(para, texto):
    url = f"https://graph.facebook.com/v21.0/{PHONE_ID}/messages"
    r = requests.post(url, headers={"Authorization": f"Bearer {TOKEN_ZAP}", "Content-Type": "application/json"}, json={
        "messaging_product": "whatsapp",
        "to": para,
        "type": "text",
        "text": {"body": texto}
    }, timeout=20)
    print(f"Zap status {r.status_code}", flush=True)
    print(f"Zap resp {r.text[:500]}", flush=True)
    return r

def enviar_audio(para, texto):
    try:
        # Gera áudio da resposta da Deby
        tts = gTTS(text=texto[:500], lang='pt')
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)
        # Sobe o áudio pro WhatsApp
        url_media = f"https://graph.facebook.com/v21.0/{PHONE_ID}/media"
        files = {"file": ("deby.mp3", buf, "audio/mpeg")}
        data = {"messaging_product": "whatsapp"}
        r1 = requests.post(url_media, headers={"Authorization": f"Bearer {TOKEN_ZAP}"}, files=files, data=data, timeout=30)
        print(f"Upload audio {r1.status_code} {r1.text[:300]}", flush=True)
        if r1.status_code != 200:
            return enviar_texto(para, texto)
        media_id = r1.json().get("id")
        url = f"https://graph.facebook.com/v21.0/{PHONE_ID}/messages"
        r2 = requests.post(url, headers={"Authorization": f"Bearer {TOKEN_ZAP}", "Content-Type": "application/json"}, json={
            "messaging_product": "whatsapp",
            "to": para,
            "type": "audio",
            "audio": {"id": media_id}
        }, timeout=20)
        print(f"Zap audio status {r2.status_code} {r2.text[:300]}", flush=True)
        return r2
    except Exception as e:
        print(f"Erro audio {e}", flush=True)
        return enviar_texto(para, texto)

def baixar_audio_whatsapp(media_id):
    # Pega URL do áudio no Meta
    r = requests.get(f"https://graph.facebook.com/v21.0/{media_id}", headers={"Authorization": f"Bearer {TOKEN_ZAP}"}, timeout=20)
    url = r.json().get("url")
    if not url:
        return None
    r2 = requests.get(url, headers={"Authorization": f"Bearer {TOKEN_ZAP}"}, timeout=20)
    return r2.content

def transcrever_audio(audio_bytes):
    # Gemini entende áudio direto
    try:
        if not model:
            return ""
        resp = model.generate_content([
            "Transcreva esse áudio em português, só o texto falado, sem explicação.",
            {"mime_type": "audio/ogg", "data": audio_bytes}
        ])
        print(f"Transcricao: {resp.text}", flush=True)
        return resp.text
    except Exception as e:
        print(f"Erro transcrever {e}", flush=True)
        return ""

def perguntar_ai(pergunta):
    if not model:
        return "Oi! Sou a Deby, como posso ajudar?"
    try:
        resp = model.generate_content(f"Você é a Deby, assistente simpática e direta, fala como amiga, sem repetir menu, sem dizer 'Entendi, você disse'. Usuário disse: {pergunta}")
        print(f"AI status 200", flush=True)
        return resp.text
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
        valor = dados["entry"][0]["changes"][0]["value"]
        if "messages" not in valor:
            return {"ok": True}
        msg = valor["messages"][0]
        de = msg["from"]
        tipo = msg.get("type", "text")
        texto = ""
        veio_audio = False

        if tipo == "text":
            texto = msg.get("text", {}).get("body", "")
        elif tipo == "audio":
            veio_audio = True
            media_id = msg.get("audio", {}).get("id")
            print(f"Recebido audio {media_id} de {de}", flush=True)
            audio_bytes = baixar_audio_whatsapp(media_id)
            if audio_bytes:
                texto = transcrever_audio(audio_bytes)
            if not texto:
                texto = "mandou um áudio mas não consegui ouvir"

        print(f"De {de} [{tipo}] {texto}", flush=True)
        if not texto:
            return {"ok": True}

        if "tv" in texto.lower() and CASA_URL:
            try:
                if "aumenta" in texto.lower() or "mais" in texto.lower():
                    requests.post(f"{CASA_URL}/tv/volume", json={"acao": "aumentar"}, timeout=5)
                elif "abaixa" in texto.lower() or "diminui" in texto.lower():
                    requests.post(f"{CASA_URL}/tv/volume", json={"acao": "abaixar"}, timeout=5)
            except Exception as e:
                print(f"Erro casa {e}", flush=True)

        resposta = perguntar_ai(texto)
        # Se você mandou áudio, ela responde com áudio também
        if veio_audio:
            enviar_audio(de, resposta)
        else:
            enviar_texto(de, resposta)
    except Exception as e:
        print(f"Erro webhook {e}", flush=True)
    return {"ok": True}
