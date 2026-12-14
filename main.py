import os
import re
import json
import requests
from fastapi import FastAPI
from fastapi import Request
app = FastAPI()
TOKEN_ZAP = os.environ.get("TOKEN_ZAP", "")
VERIFY = os.environ.get("VERIFY", "deby123")
CHAVE_AI = os.environ.get("CHAVE_AI", "")
if not CHAVE_AI:
    CHAVE_AI = os.environ.get("GEMINI_API_KEY", "")
CASA_URL = os.environ.get("CASA_URL", "")
MODELO = "gem" + "ini-3.5-flash-lite"
HIST = {}
def falar_casa(cmd, valor=""):
    if not CASA_URL:
        return "Casa desligada"
    try:
        r = requests.post(CASA_URL, json={"comando": cmd, "valor": valor}, timeout=8)
        return str(r.json().get("resposta", "Sem resposta"))
    except Exception as e:
        return "Casa nao respondeu"
def enviar_para_zap(para, texto):
    url = "https://graph.facebook.com/v21.0/me/messages"
    h = {"Authorization": "Bearer " + TOKEN_ZAP, "Content-Type": "application/json"}
    prod = "whats" + "app"
    corpo = {"messaging_product": prod, "to": para, "type": "text", "text": {"body": texto[:1500]}}
    try:
        requests.post(url, headers=h, json=corpo, timeout=10)
    except Exception as e:
        print("Erro enviar")
def conversa_ai(historico, texto):
    if not CHAVE_AI:
        return None
    try:
        url = "https://generativelanguage.googleapis.com/v1beta/models/" + MODELO + ":generateContent?key=" + CHAVE_AI
        partes = []
        for m in historico[-6:]:
            item = {"role": m["role"], "parts": [{"text": m["text"]}]}
            partes.append(item)
        item2 = {"role": "user", "parts": [{"text": texto}]}
        partes.append(item2)
        instrucao = "Voce e Deby, Shih Tzu carinhosa. Fala como gente, curta. Nunca invente que fez algo."
        corpo = {"system_instruction": {"parts": [{"text": instrucao}]}, "contents": partes}
        r = requests.post(url, json=corpo, timeout=15)
        print("AI status", r.status_code)
        j = r.json()
        if "candidates" not in j:
            print("AI erro")
            return None
        p = j["candidates"][0]["content"]["parts"][0]["text"]
        return p
    except Exception as e:
        print("AI erro")
        return None
@app.get("/")
def home():
    return {"status": "Deby online"}
@app.get("/webhook")
def verifica(request: Request):
    q = dict(request.query_params)
    if q.get("hub.verify_token") == VERIFY:
        return int(q.get("hub.challenge", 0))
    return {"erro": "token"}
@app.post("/webhook")
async def recebe(request: Request):
    corpo = await request.json()
    try:
        msg = corpo["entry"][0]["changes"][0]["value"]["messages"][0]
        de = msg["from"]
        texto = msg.get("text", {}).get("body", "").strip()
        if not texto:
            return {"ok": True}
        low = texto.lower()
        print("De", de, texto)
        mip = re.search(r"(\d+\.\d+\.\d+\.\d+)", texto)
        if mip and "tv" not in low and "volume" not in low:
            resp = falar_casa("set_tv", mip.group(1))
            enviar_para_zap(de, "Entendi, amor. " + resp)
            return {"ok": True}
        if "nao aumentou" in low or "nao funcionou" in low or "nao deu" in low:
            resp = falar_casa("testar_tv", "")
            enviar_para_zap(de, "Desculpa, amor. " + resp)
            return {"ok": True}
        tem_tv = "tv" in low
        if tem_tv and "aumenta" in low:
            resp = falar_casa("volume_mais", "")
            if "OK -" in resp:
                enviar_para_zap(de, "Prontinho, aumentei e confirmei.")
            else:
                enviar_para_zap(de, "Tentei e nao deu: " + resp)
            return {"ok": True}
        if tem_tv and "volume" in low:
            resp = falar_casa("volume_mais", "")
            if "OK -" in resp:
                enviar_para_zap(de, "Prontinho, aumentei e confirmei.")
            else:
                enviar_para_zap(de, "Tentei e nao deu: " + resp)
            return {"ok": True}
        if tem_tv and "abaixa" in low:
            resp = falar_casa("volume_menos", "")
            if "OK -" in resp:
                enviar_para_zap(de, "Prontinho, abaixei.")
            else:
                enviar_para_zap(de, "Tentei e nao deu: " + resp)
            return {"ok": True}
        if tem_tv and "desliga" in low:
            resp = falar_casa("desligar", "")
            if "OK -" in resp:
                enviar_para_zap(de, "Desliguei a TV, amor.")
            else:
                enviar_para_zap(de, "Tentei e nao deu: " + resp)
            return {"ok": True}
        if tem_tv and "liga" in low:
            resp = falar_casa("ligar", "")
            if "OK -" in resp:
                enviar_para_zap(de, "Liguei a TV, amor.")
            else:
                enviar_para_zap(de, "Tentei e nao deu: " + resp)
            return {"ok": True}
        if "wifi" in low:
            resp = falar_casa("wifi", "")
            enviar_para_zap(de, "Achei no Wi-Fi: " + resp)
            return {"ok": True}
        if "alarme" in low:
            m = re.search(r"(\d{1,2}:\d{2})", texto)
            if m:
                resp = falar_casa("alarme", m.group(1))
                enviar_para_zap(de, resp + ", amor.")
            else:
                enviar_para_zap(de, "Que horas, amor?")
            return {"ok": True}
        hist = HIST.get(de, [])
        resp_ai = conversa_ai(hist, texto)
        if not resp_ai:
            if "cansado" in low:
                resp_ai = "Descansa um pouco, amor. Quer que eu baixe a TV?"
            elif texto.strip().lower() == "oi":
                resp_ai = "Oi, meu amor! Chegou! Como foi la?"
            elif "oi deby" in low:
                resp_ai = "Oi, meu amor! Chegou! Como foi la?"
            else:
                resp_ai = "To aqui te ouvindo, amor. Me conta mais."
        novo = hist + [{"role": "user", "text": texto}]
        novo = novo + [{"role": "model", "text": resp_ai}]
        HIST[de] = novo[-10:]
        enviar_para_zap(de, resp_ai)
        return {"ok": True}
    except Exception as e:
        print("Erro webhook")
        return {"ok": True}
