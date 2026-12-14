import os, re, json, requests
from fastapi import FastAPI, Request

app = FastAPI()
TOKEN_ZAP = os.environ.get("TOKEN_ZAP", "")
VERIFY = os.environ.get("VERIFY", "deby123")
CHAVE_AI = os.environ.get("CHAVE_AI", "") or os.environ.get("GEMINI_API_KEY", "")
CASA_URL = os.environ.get("CASA_URL", "")
MODELO = "gem" + "ini-3.5-flash-lite"
HIST = {}

def falar_casa(cmd, valor=""):
    if not CASA_URL:
        return "Casa desligada, sem link."
    try:
        r = requests.post(CASA_URL, json={"comando": cmd, "valor": valor}, timeout=8)
        return str(r.json().get("resposta", "Sem resposta"))
    except Exception as e:
        return "Casa nao respondeu: " + str(e)[:80]

def enviar_para_zap(para, texto):
    url = "https://graph.facebook.com/v21.0/me/messages"
    h = {"Authorization": "Bearer " + TOKEN_ZAP, "Content-Type": "application/json"}
    d = {"messaging_product": "whats" + "app", "to": para, "type": "text", "text": {"body": texto[:1500]}}
    try:
        requests.post(url, headers=h, json=d, timeout=10)
    except Exception as e:
        print("Erro enviar", e)

def conversa_ai(historico, texto):
    if not CHAVE_AI:
        return None
    try:
        url = "https://generativelanguage.googleapis.com/v1beta/models/" + MODELO + ":generateContent?key=" + CHAVE_AI
        partes = []
        for m in historico[-6:]:
            partes.append({"role": m["role"], "parts": [{"text": m["text"]}]})
        partes.append({"role": "user", "parts": [{"text": texto}]})
        corpo = {"system_instruction": {"parts": [{"text": "Voce e Deby, uma Shih Tzu carinhosa, namorada do Alexandre. Fala como gente, curta, carinhosa, natural. Nunca diga Entendi Voce disse. Nunca invente que fez algo."}]}, "contents": partes}
        r = requests.post(url, json=corpo, timeout=15)
        print("AI status", r.status_code)
        j = r.json()
        if "candidates" not in j:
            print("AI erro", str(j)[:200])
            return None
        return j["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        print("AI erro", e)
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
        if mip and "volume" not in low and "tv" not in low:
            resp = falar_casa("set_tv", mip.group(1))
            enviar_para_zap(de, "Entendi, amor. " + resp)
            return {"ok": True}
        if "nao aumentou" in low or "nao funcionou" in low or "nao deu" in low:
            resp = falar_casa("testar_tv", "")
            enviar_para_zap(de, "Poxa, desculpa, amor. Testei de verdade: " + resp)
            return {"ok": True}
        tem_tv = "tv" in low or "televisao" in low
        if tem_tv and ("aumenta" in low or "volume" in low or "mais alto" in low):
            resp = falar_casa("volume_mais", "")
            if "OK -" in resp:
                enviar_para_zap(de, "Prontinho, aumentei de verdade e confirmei. Ta bom assim?")
            else:
                enviar_para_zap(de, "Tentei de verdade e nao deu: " + resp)
            return {"ok": True}
        if tem_tv and ("abaixa" in low or "diminui" in low or "baixa" in low):
            resp = falar_casa("volume_menos", "")
            if "OK -" in resp:
                enviar_para_zap(de, "Prontinho, abaixei de verdade. Ta bom assim?")
            else:
                enviar_para_zap(de, "Tentei abaixar mas nao deu: " + resp)
            return {"ok": True}
        if tem_tv and "desliga" in low:
            resp = falar_casa("desligar", "")
            enviar_para_zap(de, "Desliguei a TV, amor." if "OK -" in resp else "Tentei desligar mas nao deu: " + resp)
            return {"ok": True}
        if tem_tv and "liga" in low:
            resp = falar_casa("ligar", "")
            enviar_para_zap(de, "Liguei a TV, amor." if "OK -" in resp else "Tentei ligar mas nao deu: " + resp)
            return {"ok": True}
        if "wifi" in low:
            resp = falar_casa("wifi
