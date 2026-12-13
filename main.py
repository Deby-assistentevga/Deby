import os, httpx
from fastapi import FastAPI, Request
app = FastAPI()
TOKEN = os.getenv("WHATSAPP_TOKEN","")
PHONE_ID = os.getenv("WHATSAPP_PHONE_ID","")
VERIFY = os.getenv("VERIFY_TOKEN","deby123")

@app.get("/")
def home(): return {"deby":"online - Shih Tzu pronta"}

@app.get("/webhook/whatsapp")
def verify(hub_mode: str = "", hub_verify_token: str = "", hub_challenge: str = ""):
    if hub_verify_token == VERIFY:
        return int(hub_challenge) if hub_challenge.isdigit() else hub_challenge
    return "erro"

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
                    if "oi" in t or "ola" in t or "bom dia" in t:
                        reply = "Oi! Sou a Deby 🐶 sua Shih Tzu assistente! Estou online! Pode pedir alarme, agenda, finanças..."
                    elif "alarme" in t:
                        reply = "Anotado! Qual hora você quer o alarme? Ex: me acorda 7h"
                    elif "finan" in t or "gasto" in t:
                        reply = "Vamos organizar suas finanças! Me fala: quanto você gastou e com o que? Ex: gastei 50 no mercado"
                    else:
                        reply = f"Entendi: '{text}' 🐶 Estou aprendendo! Em breve vou fazer tudo: agenda, email, finanças, alarmes!"
                    # envia resposta
                    url = f"https://graph.facebook.com/v21.0/{PHONE_ID}/messages"
                    headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
                    payload = {"messaging_product":"whatsapp","to":phone,"type":"text","text":{"body":reply[:4000]}}
                    async with httpx.AsyncClient() as c:
                        await c.post(url, json=payload, headers=headers, timeout=15)
    except Exception as e:
        print("erro", e)
    return {"ok": True}
