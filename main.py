# main.py COMPLETO CORRIGIDO - FastAPI - Deby
# Com: anti-duplicado + memoria + 【entity-Spotify¦canonical_name=Spotify】 + Rota qualquer lugar + Lembrete + TV

import os
import io
import time
import re
import requests
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse, JSONResponse
import google.generativeai as genai
from gtts import gTTS

app = FastAPI()

# --- Limpa tudo que vem do Render ---
TOKEN_ZAP = (os.getenv("TOKEN_ZAP") or os.getenv("WHATSAPP_TOKEN") or "").strip()
_bruto = os.getenv("PHONE_NUMBER_ID") or os.getenv("PHONE_ID") or "1451514254719509"
PHONE_ID = "".join(c for c in str(_bruto) if c.isdigit())
VERIFY = (os.getenv("VERIFY") or os.getenv("VERIFY_TOKEN") or "deby123").strip()
CHAVE_AI = (os.getenv("CHAVE_AI") or os.getenv("GEMINI_API_KEY") or "").strip()
CASA_URL = (os.getenv("CASA_URL") or "https://williams-end-wellington-drink.trycloudflare.com").strip().rstrip("/")

if CHAVE_AI:
    genai.configure(api_key=CHAVE_AI)
    model = genai.GenerativeModel("gemini-3.5-flash-lite")
else:
    model = None

# --- Anti-duplicado + Memoria ---
_ultimas = {}
_memoria = {"ultimos_assuntos": [], "ultima_msg": ""}

def ja_respondeu(msg_id):
    agora = time.time()
    if msg_id in _ultimas and agora - _ultimas[msg_id] < 5:
        return True
    _ultimas[msg_id] = agora
    for k in list(_ultimas.keys()):
        if agora - _ultimas[k] > 60:
            del _ultimas[k]
    return False

def salvar_assunto(texto):
    t = texto.lower()
    for p in ["ubatuba", "telescopio", "skylife", "spotify", "gasolina", "mercado", "tv", "alarme", "rota"]:
        if p in t and p not in _memoria["ultimos_assuntos"]:
            _memoria["ultimos_assuntos"].append(p)
    _memoria["ultimos_assuntos"] = _memoria["ultimos_assuntos"][-5:]
    _memoria["ultima_msg"] = t

def chamar_casa(endpoint, dados={}):
    try:
        r = requests.post(CASA_URL + endpoint, json=dados, timeout=3)
        print(f"Casa {endpoint} {r.status_code}", flush=True)
        return r.json() if r.text else {}
    except Exception as e:
        print(f"Casa erro {endpoint}: {e}", flush=True)
        return {}

def mandar_whatsapp(to, texto):
    url = f"https://graph.facebook.com/v18.0/{PHONE_ID}/messages"
    headers = {"Authorization": f"Bearer {TOKEN_ZAP}", "Content-Type": "application/json"}
    payload = {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": texto}}
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=10)
        print(f"Zap status {r.status_code}", flush=True)
        return r.status_code
    except Exception as e:
        print(f"Zap erro: {e}", flush=True)
        return 0

def pensar(texto):
    t = texto.lower()

    # --- TV ---
    if "ligar tv" in t or "liga a tv" in t:
        chamar_casa("/tv/power", {})
        return "TV ligada, pode curtir 📺"
    if "desligar tv" in t or "desliga a tv" in t:
        chamar_casa("/tv/power", {})
        return "TV desligada, fechou!"
    if "aumenta" in t and "tv" in t:
        chamar_casa("/tv/volume", {"acao": "aumentar"})
        return "Aumentei a TV pra você 🔊"
    if "abaixa" in t and "tv" in t:
        chamar_casa("/tv/volume", {"acao": "abaixar"})
        return "Abaixei a TV 🤫"

    # --- SPOTIFY ---
    if "spotify" in t:
        chamar_casa("/spotify", {})
        return "Prontinho, abrindo o Spotify! 🎶"

    # --- ROTA - QUALQUER LUGAR ---
    if "rota" in t or "como chego" in t or "caminho" in t:
        destino = ""
        if "daqui a" in t:
            destino = t.split("daqui a")[-1].strip()
        elif " para " in t:
            destino = t.split(" para ")[-1].strip()
        elif " pra " in t:
            destino = t.split(" pra ")[-1].strip()
        elif " em " in t:
            destino = t.split(" em ")[-1].strip()
        for lixo in ["de carro", "a pe", "a pé", "?", "por favor", "pfv", "pode me passar a rota", "me passar a rota", "pode", "me passa"]:
            destino = destino.replace(lixo, "").strip()
        if not destino:
            destino = "Ubatuba"
        origem = "Varginha"
        # Se ele ja falou outra origem antes, usa ela
        chamar_casa("/rota", {"destino": destino, "origem": origem})
        link = f"https://www.google.com/maps/dir/{origem.replace(' ', '+')}/{destino.replace(' ', '+')}/"
        return f"Bora! Rota de {origem} pra {destino}: {link}"

    # --- ABRIR APP ---
    if "abre o app" in t or "abrir o app" in t or "mostra meus gastos" in t:
        chamar_casa("/abrir_app", {})
        return "Fechou! Tá aqui o app, bora ver?"

    # --- GASOLINA ---
    if "abasteci" in t or "gasolina" in t:
        litros = re.findall(r"(\d+[.,]?\d*)\s*litros?", t)
        km = re.findall(r"(\d+[.,]?\d*)\s*km", t)
        if litros and km:
            try:
                l = float(litros[0].replace(",", "."))
                k = float(km[0].replace(",", "."))
                kml = round(k / l, 2) if l else 0
                chamar_casa("/salvar", {"tipo": "combustivel", "litros": l, "km": k, "km_l": kml})
                return f"Fechou! Salvei {l} litros, {k} km, fez {kml} km/l ⛽"
            except:
                pass
        return "Anotado! Quando o tanque acabar me fala quantos km rodou que eu calculo o km/l."

    # --- MERCADO ---
    if "mercado" in t and ("gastei" in t or "gasto" in t):
        vals = re.findall(r"(\d+[.,]?\d*)", t)
        if vals:
            try:
                v = float(vals[0].replace(",", "."))
                chamar_casa("/salvar", {"tipo": "mercado", "valor": v})
                return f"Anotado! R$ {v} no mercado 🛒"
            except:
                pass

    # --- LEMBRETE ---
    if "me lembra" in t or "lembrete" in t or "me acorda" in t or "desperta" in t:
        hora_match = re.findall(r"(\d{1,2}):(\d{2})", t)
        min_match = re.findall(r"em (\d+) minutos?", t)
        if hora_match:
            h, m = hora_match[0]
            chamar_casa("/lembrete", {"texto": texto, "hora": int(h), "minuto": int(m)})
            return f"Fechou! Vou te lembrar às {h}:{m} ⏰"
        elif min_match:
            chamar_casa("/lembrete", {"texto": texto, "em_minutos": int(min_match[0])})
            return f"Fechou! Te lembro em {min_match[0]} minutos ⏰"
        else:
            chamar_casa("/lembrete", {"texto": texto, "em_minutos": 10})
            return "Fechou! Te lembro em 10 minutos ⏰"

    if "wifi" in t or "wi-fi" in t:
        chamar_casa("/wifi", {})
        return "Vou ver quem tá no Wi-Fi agora... A TV tá no 192.168.1.5 📶"

    # --- Gemini com memoria ---
    salvar_assunto(texto)
    contexto = f"Você é a Deby, Shih Tzu do Alexandre, carinhosa e despojada, fala como amiga jovem. Ultimos assuntos: {', '.join(_memoria['ultimos_assuntos'])}. Se ele falar 'comprar um?' ou 'manda o link', é sobre o ultimo assunto, nao pergunta de novo. Responda curto, sem menu de robô."
    if model:
        try:
            resp = model.generate_content(contexto + f"\nAlexandre: {texto}\nDeby:")
            print("AI status 200", flush=True)
            return resp.text
        except Exception as e:
            print(f"AI erro: {e}", flush=True)
            return "Eita, deu uma travadinha aqui, manda de novo?"
    return "Oi! Tudo bem por aí? O que manda hoje?"

@app.get("/")
def home():
    return {"status": "Deby online", "phone_id": PHONE_ID, "modelo": "gemini-3.5-flash-lite"}

@app.get("/webhook")
def verify(hub_verify_token: str = "", hub_challenge: str = ""):
    if hub_verify_token == VERIFY:
        return PlainTextResponse(hub_challenge)
    return PlainTextResponse("erro", status_code=403)

@app.post("/webhook")
async def webhook(request: Request):
    data = await request.json()
    print(f"Webhook: {data}", flush=True)
    try:
        entry = data["entry"][0]
        change = entry["changes"][0]
        value = change["value"]
        if "messages" not in value:
            return JSONResponse({"ok": True})
        msg = value["messages"][0]
        de = msg["from"]
        msg_id = msg.get("id", "")
        if ja_respondeu(msg_id):
            print("Duplicado ignorado", flush=True)
            return JSONResponse({"ok": True})
        if msg.get("type") == "text":
            texto = msg["text"]["body"]
            print(f"De {de} [text] {texto}", flush=True)
            resposta = pensar(texto)
            mandar_whatsapp(de, resposta)
        elif msg.get("type") == "audio":
            mandar_whatsapp(de, "Ouvi seu áudio! Manda em texto que eu já faço? 🎧")
        return JSONResponse({"ok": True})
    except Exception as e:
        print(f"Webhook erro: {e}", flush=True)
        return JSONResponse({"ok": True})
