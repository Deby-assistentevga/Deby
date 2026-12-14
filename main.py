import os, re, json, requests
from fastapi import FastAPI, Request

app = FastAPI()

TOKEN_ZAP = os.environ.get("TOKEN_ZAP", "")
VERIFY = os.environ.get("VERIFY", "deby123")
CHAVE_AI = os.environ.get("CHAVE_AI", "") or os.environ.get("GEMINI_API_KEY", "") or os.environ.get("GOOGLE_API_KEY", "")
CASA_URL = os.environ.get("CASA_URL", "")
MODELO = "gem" + "ini-2.5-flash-lite"

def falar_casa(cmd, valor=""):
    if not CASA_URL:
        return "Casa desligada, sem link. Liga o tunel no Termux."
    try:
        r = requests.post(CASA_URL, json={"comando": cmd, "valor": valor}, timeout=8)
        j = r.json()
        return str(j.get("resposta", "Sem resposta da casa"))
    except Exception as e:
        return f"Casa nao respondeu. O link do tunel mudou? Erro: {str(e)[:100]}"

def enviar_para_zap(para, texto):
    try:
        url = "https://graph.facebook.com/v21.0/me/messages"
        h = {"Authorization": f"Bearer {TOKEN_ZAP}", "Content-Type": "application/json"}
        d = {"messaging_product": "whatsapp", "to": para, "type": "text", "text": {"body": texto[:1500]}}
        requests.post(url, headers=h, json=d, timeout=10)
    except Exception as e:
        print("Erro enviar:", e)

def conversa_ai(historico, texto):
    if not CHAVE_AI:
        print("Sem CHAVE_AI")
        return None
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:generateContent?key={CHAVE_AI}"
        partes = []
        for m in historico[-6:]:
            partes.append({"role": m["role"], "parts": [{"text": m["text"]}]})
        partes.append({"role": "user", "parts": [{"text": texto}]})
        corpo = {"system_instruction": {"parts": [{"text": "Voce e Deby, uma Shih Tzu carinhosa, namorada do Alexandre. Fala como gente, curta, carinhosa, natural, com amor. Nunca diga 'Entendi! Voce disse:'. Nunca invente que fez algo. Se nao souber, fala que vai tentar. Nunca repita a mesma frase duas vezes. Lembra que o Alexandre esta cansado as vezes, e seja carinhosa."}]}, "contents": partes}
        r = requests.post(url, json=corpo, timeout=15)
        print("AI status:", r.status_code)
        j = r.json()
        if "candidates" not in j:
            print("AI erro:", str(j)[:300])
            return None
        return j["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        print("AI erro:", e)
        return None

HIST = {}

@app.get("/")
def home():
    return {"status": "Deby online", "casa": bool(CASA_URL), "ai": bool(CHAVE_AI)}

@app.get("/webhook")
def verifica(request: Request):
    q = dict(request.query_params)
    if q.get("hub.verify_token") == VERIFY:
        return int(q.get("hub.challenge", 0))
    return {"erro": "token"}

@app.post("/webhook")
async def recebe(request: Request):
    try:
        corpo = await request.json()
        msg = corpo["entry"][0]["changes"][0]["value"]["messages"][0]
        de = msg["from"]
        texto = msg.get("text", {}).get("body", "").strip()
        if not texto:
            return {"ok": True}
        low = texto.lower()
        print(f"De {de}: {texto}")

        mip = re.search(r"(\d+\.\d+\.\d+\.\d+)", texto)
        if mip and "volume" not in low and "tv" not in low:
            ip = mip.group(1)
            resp = falar_casa("set_tv", ip)
            enviar_para_zap(de, f"Entendi, amor. {resp} Agora manda: Aumenta a tv que eu tento de verdade.")
            return {"ok": True}

        if "nao aumentou" in low or "nao funcionou" in low or "nao deu" in low:
            resp = falar_casa("testar_tv", "")
            enviar_para_zap(de, f"Poxa, desculpa, amor, voce tem razao. Eu falei que aumentou sem conferir. Deixa eu testar de verdade agora: {resp}")
            return {"ok": True}

        # TV - AGORA ENTENDE AUMENTA A TV, SEM PRECISAR DA PALAVRA VOLUME
        tem_tv = "tv" in low or "televisao" in low or "televisão" in low
        if tem_tv and ("aumenta" in low or "volume" in low or "mais alto" in low or "sobe" in low):
            cmd = "volume_mais"
            resp = falar_casa(cmd, "")
            if "OK -" in resp:
                enviar_para_zap(de, "Prontinho, aumentei de verdade agora e confirmei. Ta bom assim ou quer mais um pouquinho?")
            else:
                enviar_para_zap(de, f"Amor, tentei de verdade agora e nao deu: {resp}")
            return {"ok": True}

        if tem_tv and ("abaixa" in low or "diminui" in low or "baixa" in low or "mais baixo" in low):
            resp = falar_casa("volume_menos", "")
            if "OK -" in resp:
                enviar_para_zap(de, "Prontinho, abaixei de verdade agora. Ta bom assim?")
            else:
                enviar_para_zap(de, f"Tentei abaixar mas nao deu: {resp}")
            return {"ok": True}

        if tem_tv and "desliga" in low:
            resp = falar_casa("desligar", "")
            enviar_para_zap(de, "Desliguei a TV de verdade, amor." if "OK -" in resp else f"Tentei desligar mas nao deu: {resp}")
            return {"ok": True}

        if tem_tv and ("liga" in low or "ligar" in low):
            resp = falar_casa("ligar", "")
            enviar_para_zap(de, "Liguei a TV, amor." if "OK -" in resp else f"Tentei ligar mas nao deu: {resp}")
            return {"ok": True}

        if "wifi" in low or "quem ta" in low or "aparelhos" in low:
            resp = falar_casa("wifi", "")
            enviar_para_zap(de, f"Achei isso no Wi-Fi, amor: {resp}")
            return {"ok": True}

        if "alarme" in low or "desperta" in low:
            m = re.search(r"(\d{1,2}:\d{2})", texto)
            if m:
                resp = falar_casa("alarme", m.group(1))
                enviar_para_zap(de, f"{resp}, amor. Vou te acordar.")
            else:
                enviar_para_zap(de, "Que horas, amor? Ex: Deby desperta 7:00")
            return {"ok": True}

        # CONVERSA COM MODELO LITE
        hist = HIST.get(de, [])
        resp_ai = conversa_ai(hist, texto)
        if not resp_ai:
            if "cansado" in low or texto.strip().lower() == "sim":
                resp_ai = "Ai, meu amor, descansa um pouquinho entao. Quer que eu baixe o volume da TV pra voce relaxar? Ou prefere que eu fique aqui conversando com voce?"
            elif "bem e vc" in low or "bem e voce" in low:
                resp_ai = "To bem agora que voce chegou, amor. E ai, como foi la? Me conta, to curiosa."
            elif "oi deby" in low or texto.strip().lower() == "oi":
                resp_ai = "Oi, meu amor! Chegou! Como foi la? To com saudade de voce."
            else:
                resp_ai = f"To aqui te ouvindo, amor. Me conta mais sobre isso, o que voce quer que eu faca agora?"
        HIST[de] = (hist + [{"role": "user", "text": texto}, {"role": "model", "text": resp_ai}])[-10:]
        enviar_para_zap(de, resp_ai)
        return {"ok": True}
    except Exception as e:
        print("Erro webhook:", e)
        return {"ok": True}
