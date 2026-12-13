import os, httpx
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
app = FastAPI()
TOKEN = os.getenv("WHATSAPP_TOKEN","")
PHONE_ID = os.getenv("WHATSAPP_PHONE_ID","")
VERIFY = os.getenv("VERIFY_TOKEN","deby123")

@app.get("/")
def home(): return {"deby":"online"}

@app.get("/webhook/whatsapp")
async def verify(request: Request):
    q = request.query_params
    mode = q.get("hub.mode")
    token = q.get("hub.verify_token")
    challenge = q.get("hub.challenge")
    print(f"VERIFY mode={mode} token={token} challenge={challenge} expected={VERIFY}")
    if mode == "subscribe" and token == VERIFY and challenge:
        return PlainTextResponse(content=challenge, status_code=200)
    return PlainTextResponse(content="erro", status_code=403)

@app.post("/webhook/whatsapp")
async def webhook(req: Request):
    data = await req.json()
    print(data)
    try:
        for entry in data.get("entry",[]):
            for change in entry.get("changes",[]):
                val = change.get("value",{})
                for msg in val.get("messages",[]):
                    phone = msg.get("from")
                    text = msg.get("text",{}).get("body","")
                    if not text: continue
                    t = text.lower()
                    if "oi" in t or "ola" in t or "bom dia" in t or "boa tarde" in t:
                        reply = "Oi! Sou a Deby 🐶 sua Shih Tzu assistente! Estou online! Pode pedir alarme, agenda, financas..."
                    elif "alarme" in t:
                        reply = "Anotado! Qual hora voce quer o alarme? Ex: me acorda 7h"
                    elif "finan" in t or "gasto" in t:
                        reply = "Vamos organizar suas financas! Me fala: quanto voce gastou e com o que? Ex: gastei 50 no mercado"
                    else:
                        reply = f"Entendi: '{text}' 🐶 Estou aprendendo! Em breve vou fazer tudo: agenda, email, financas, alarmes!"
                    url = f"https://graph.facebook.com/v21.0/{PHONE_ID}/messages"
                    headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
                    payload = {"messaging_product":"whatsapp","to":phone,"type":"text","text":{"body":reply[:4000]}}
                    async with httpx.AsyncClient() as c:
                        await c.post(url, json=payload, headers=headers, timeout=15)
    except Exception as e:
        print("erro", e)
    return {"ok": True}
