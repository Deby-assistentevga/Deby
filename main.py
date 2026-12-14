import os, logging, httpx, re
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from datetime import datetime

logging.basicConfig(level=logging.INFO)
app = FastAPI()

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "deby123")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "1451514254719509")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
PESO_USUARIO = float(os.getenv("PESO_USUARIO", "100"))

# Controles da Deby
financas = []
agenda = []
memoria = {}
HORA_BLOQUEIO_INICIO = 22
HORA_BLOQUEIO_FIM = 7

@app.get("/")
def home():
    return {"status": "Deby online", "tem_ia": bool(GEMINI_API_KEY)}

@app.get("/webhook/【entity-whatsapp¦canonical_name=WhatsApp】")
async def verify(request: Request):
    p = request.query_params
    if p.get("hub.mode") == "subscribe" and p.get("hub.verify_token") == VERIFY_TOKEN:
        return PlainTextResponse(p.get("hub.challenge", ""))
    return PlainTextResponse("erro verify", status_code=403)

async def pensar_com_ia(de, texto):
    if not GEMINI_API_KEY:
        return None
    historico = memoria.get(de, [])[-8:]
    prompt = f"""Você é a Deby, assistente do Alexandre, 100kg, 1.91m.
Ajude com finanças, agenda, reuniões, lembretes, treino.
Caloria caminhada: km * 100 * 0.75. Caloria corrida: km * 100 * 1.03.
Responda curto, como 【entity-WhatsApp¦canonical_name=WhatsApp】, com emoji.
Histórico: {historico}
Mensagem: {texto}
"""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            r = await client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        logging.error(f"ERRO IA: {e}")
        return None

@app.post("/webhook/【entity-whatsapp¦canonical_name=WhatsApp】")
async def receive(request: Request):
    data = await request.json()
    try:
        entry = data["entry"][0]["changes"][0]["value"]
        if "messages" not in entry:
            return {"ok": True}
        msg = entry["messages"][0]
        de = msg["from"]
        if len(de) == 12 and de.startswith("55"):
            de = de[:4] + "9" + de[4:]
        texto = msg.get("text", {}).get("body", "").strip()
        low = texto.lower()
        hora = datetime.now().hour
        logging.info(f"DE {de} TEXTO {texto}")

        # BLOQUEIO INTELIGENTE: 22h as 7h
        em_bloqueio = hora >= HORA_BLOQUEIO_INICIO or hora < HORA_BLOQUEIO_FIM
        if em_bloqueio and de != "5535984025388":
            resposta = "Oi! Sou a Deby 🐶 O Alexandre está indisponível agora, das 22h às 7h ele não recebe ligações nem chamadas. Deixa seu recado aqui que aviso ele de manhã."
        elif "caminhei" in low or "corri" in low:
            m_km = re.search(r"(\d+[.,]?\d*)\s*km", low)
            m_min = re.search(r"(\d+)\s*min", low)
            km = float(m_km.group(1).replace(",", ".")) if m_km else 0
            minutos = int(m_min.group(1)) if m_min else 0
            fator = 1.03 if "corri" in low else 0.75
            calorias = int(km * PESO_USUARIO * fator)
            tipo = "corrida" if "corri" in low else "caminhada"
            resposta = f"Boa, Alexandre! 🏃 Registrei sua {tipo} de {km}km em {minutos}min. Você gastou cerca de {calorias} calorias. Ritmo de {minutos/km:.1f} min/km. Orgulho de você 🐶"
        elif "gastei" in low or "gasto" in low:
            m_val = re.search(r"(\d+[.,]?\d*)", low)
            valor = float(m_val.group(1).replace(",", ".")) if m_val else 0
            financas.append({"item": texto, "valor": valor})
            total = sum(f["valor"] for f in financas)
            resposta = f"Anotado! 💰 Gasto de R$ {valor:.2f}. Total de gastos registrados: R$ {total:.2f}. Quer que eu mostre o resumo?"
        elif "saldo" in low or "finanças" in low or "financas" in low:
            total = sum(f["valor"] for f in financas)
            resposta = f"Seu controle de finanças 🐶💰 Total registrado: R$ {total:.2f} em {len(financas)} lançamentos. Manda 'gastei 50 no mercado' para anotar mais."
        elif "reunião" in low or "reuniao" in low or "convite" in low:
            resposta = "Vou criar seu convite! 🗓️ Me fala: qual o dia, hora e com quem? Exemplo: 'Reunião amanhã 14h com João'. Já deixo o link do Google Meet pronto para você enviar."
        elif "agenda" in low or "agendar" in low or "lembrete" in low:
            agenda.append(texto)
            resposta = f"Anotado na sua agenda! 📅 {texto}. Vou te lembrar. Para ver tudo, manda 'mostrar agenda'."
        elif "mostrar agenda" in low:
            if not agenda:
                resposta = "Sua agenda está vazia por enquanto 🐶"
            else:
                resposta = "Sua agenda 📅:\n" + "\n".join([f"- {a}" for a in agenda])
        elif "wifi" in low or "wi-fi" in low or "quem está" in low:
            resposta = "Sobre o Wi-Fi 🐶: aqui da nuvem eu não consigo enxergar sua rede. Para eu controlar quem está no Wi-Fi, a gente precisa me colocar num computador dentro da sua casa depois. Por enquanto eu controlo quem fala com você pelo número aqui no WhatsApp."
        else:
            resposta = await pensar_com_ia(de, texto)
            if not resposta:
                if "oi" in low or "ola" in low or "deby" in low:
                    resposta = "Oi! Eu sou a Deby 🐶✨ Estou online! Posso ajudar com agenda, finanças, reunião, lembretes, treino e bloqueio de chamadas das 22h às 7h."
                else:
                    resposta = f"Entendi! Você disse: {texto}. Já estou aprendendo com você 🐶"

        memoria.setdefault(de, []).append(f"Alexandre: {texto}\nDeby: {resposta}")
        url = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"
        headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
        payload = {"messaging_product": "whatsapp", "to": de, "type": "text", "text": {"body": resposta}}
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(url, headers=headers, json=payload)
            logging.info(f"RESPOSTA META: {r.status_code} {r.text}")
    except Exception as e:
        logging.exception(f"ERRO: {e}")
    return {"ok": True}
