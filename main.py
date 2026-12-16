import os, re, json, requests
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

app = FastAPI()
TOKEN_ZAP = os.getenv("TOKEN_ZAP", "")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "")
VERIFY = os.getenv("VERIFY", "deby123")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "") or os.getenv("CHAVE_AI", "")
CASA_URL = os.getenv("CASA_URL", "")
ORIGEM = "Varginha, MG"
_vistos = set()

def enviar_whats(to, texto):
    if not TOKEN_ZAP or not PHONE_NUMBER_ID:
        return
    try:
        requests.post(
            f"https://graph.facebook.com/v19.0/{PHONE_NUMBER_ID}/messages",
            headers={"Authorization": f"Bearer {TOKEN_ZAP}", "Content-Type": "application/json"},
            json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": texto}},
            timeout=20)
    except Exception as e:
        print("erro enviar:", e)

def chamar_casa(path, dados=None):
    if not CASA_URL:
        print("CASA_URL vazia")
        return "casa offline"
    try:
        url = CASA_URL.rstrip("/") + path
        print(f"CHAMANDO CASA: {url} {dados}")
        r = requests.post(url, json=dados or {}, timeout=15)
        print(f"CASA respondeu: {r.text[:200]}")
        return r.text[:500]
    except Exception as e:
        print("erro casa:", e)
        return "casa offline"

def link_maps(destino):
    from urllib.parse import quote
    return f"https://www.google.com/maps/dir/{quote(ORIGEM)}/{quote(destino)}/"

def gemini_responder(pergunta):
    if not GEMINI_KEY:
        return "Fala! Tô on 😎 O que você quer? Pode pedir 【entity-Spotify¦canonical_name=Spotify】, YouTube, rota, TV..."
    try:
        # MODELO CERTO: 3.5 lite
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_KEY}"
        r = requests.post(url, json={"contents": [{"parts": [{"text": f"Voce e a Deby, assistente jovem, casual, brasileira. Responda curto: {pergunta}"}]}]}, timeout=20)
        j = r.json()
        print("GEMINI:", str(j)[:300])
        return j["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        print("erro gemini:", e)
        return "Fala! Tô on 😎 O que você quer? Pode pedir 【entity-Spotify¦canonical_name=Spotify】, YouTube, rota, TV..."

def processar(texto, numero):
    t = texto.lower().strip()
    print(f"PROCESSAR: {t}")

    # MODO VOZ / TEXTO
    if "responder por voz" in t or "modo voz" in t:
        return "Fechou! Agora vou responder por voz 🎙️"
    if "responder por texto" in t or "modo texto" in t:
        return "Fechou! Agora vou responder só por texto ✍️"

    # SPOTIFY / YOUTUBE / STREAMING - com LINK pra tocar e abrir na hora
    if " spotify" in t:
        chamar_casa("/abrir", {"app": "com. spotify.music"})
        return "Abrindo o Spotify pra você 🎵\nToque aqui pra abrir na hora:\nhttps://open.spotify.com"
    if "youtube" in t
