import os, json, re, urllib.request, urllib.parse
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse, JSONResponse
app = FastAPI()
TOKEN_ZAP = os.environ.get("TOKEN_ZAP","")
PHONE_ID = os.environ.get("PHONE_NUMBER_ID","")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY","")
CASA_URL = "https://thin-nails-metabolism-ranks.trycloudflare.com"
vistos = set()
def enviar_whats(numero, texto):
 url = "https://graph.facebook.com/v21.0/" + PHONE_ID + "/messages"
 dados = {"messaging_product":"whatsapp","to":numero,"type":"text","text":{"body":texto}}
 req = urllib.request.Request(url, data=json.dumps(dados).encode(), headers={"Authorization":"Bearer "+TOKEN_ZAP,"Content-Type":"application/json"})
 try: urllib.request.urlopen(req, timeout=15)
 except Exception as e: print("erro whats", e)
def enviar_casa(caminho, dados):
 try:
  req = urllib.request.Request(CASA_URL + caminho, data=json.dumps(dados).encode(), headers={"Content-Type":"application/json"})
  urllib.request.urlopen(req, timeout=10)
  print("mandou pra casa", caminho, dados)
  return True
 except Exception as e:
  print("casa fora", e)
  return False
def gemini(texto):
 try:
  url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key=" + GEMINI_KEY
  dados = {"contents":[{"parts":[{"text":texto}]}]}
  req = urllib.request.Request(url, data=json.dumps(dados).encode(), headers={"Content-Type":"application/json"})
  r = urllib.request.urlopen(req, timeout=20)
  j = json.loads(r.read().decode())
  return j["candidates"][0]["content"]["parts"][0]["text"]
 except Exception as e:
  print("gemini erro", e)
  return "Entendi, voce disse: " + texto
@app.get("/")
def home():
 return {"status":"Deby on"}
@app.get("/webhook")
async def verify(request: Request):
 if request.query_params.get("hub.verify_token")=="deby123":
  return PlainTextResponse(request.query_params.get("hub.challenge",""))
 return PlainTextResponse("erro", status_code=403)
@app.post("/webhook")
async def webhook(request: Request):
 try:
  body = await request.json()
  msg = body["entry"][0]["changes"][0]["value"]["messages"][0]
  mid = msg.get("id","")
  if mid in vistos:
   return JSONResponse({"ok":True})
  vistos.add(mid)
  numero = msg.get("from","")
  texto = msg.get("text",{}).get("body","") or ""
  t = texto.lower()
  print("MSG", texto)
  if "alarme" in t:
   m = re.search(r"(\d{1,2})[:h](\d{2})", t)
   if m:
    enviar_casa("/alarme", {"hora":int(m.group(1)),"minuto":int(m.group(2))})
    enviar_whats(numero, "Alarme confirmado para " + m.group(1) + ":" + m.group(2))
    return JSONResponse({"ok":True})
   m2 = re.search(r"(\d+)\s*min", t)
   if m2:
    enviar_casa("/alarme", {"segundos":int(m2.group(1))*60})
    enviar_whats(numero, "Alarme confirmado em " + m2.group(1) + " minuto")
    return JSONResponse({"ok":True})
   enviar_whats(numero, "Me fala a hora, exemplo: Deby, alarme para 7:18")
   return JSONResponse({"ok":True})
  if "liga para" in t or "ligar para" in t:
   digitos = re.sub(r"[^0-9]", "", texto)
   if len(digitos) >= 10:
    enviar_casa("/ligar", {"numero":digitos})
    enviar_whats(numero, "Ligando para " + digitos)
   else:
    enviar_whats(numero, "Me passa o numero com DDD, exemplo: Deby, liga para 35 99999-9999")
   return JSONResponse({"ok":True})
  if "mapa" in t or "rota" in t or "como chegar" in t or "como ir" in t or "ir para" in t:
   destino = t
   for p in ["deby,","deby","mapa de","mapa para","mapa","rota de","rota para","rota","como chegar em","como chegar","como ir para","como ir","ir para"]:
    destino = destino.replace(p,"")
   destino = destino.replace("varginha para","").replace("de varginha","").strip()
   if "para" in destino:
    destino = destino.split("para")[-1].strip()
   if not destino:
    destino = "Ubatuba"
   enviar_casa("/mapa", {"destino": destino})
   link = "https://www.google.com/maps/dir/Varginha,MG/" + urllib.parse.quote(destino) + "/"
   enviar_whats(numero, "Abrindo Maps, rota de Varginha para " + destino + " " + link)
   return JSONResponse({"ok":True})
  if "【entity-spotify¦canonical_name=Spotify】" in t:
   enviar_casa("/abrir", {"app":"com.【entity-spotify¦canonical_name=Spotify】.music"})
   enviar_whats(numero, "Abrindo 【entity-Spotify¦canonical_name=Spotify】 https://open.spotify.com")
   return JSONResponse({"ok":True})
  if "youtube" in t:
   enviar_casa("/abrir", {"app":"com.google.android.youtube"})
   enviar_whats(numero, "Abrindo YouTube https://www.youtube.com/")
   return JSONResponse({"ok":True})
  if "netflix" in t:
   enviar_casa("/abrir", {"app":"com.netflix.mediaclient"})
   enviar_whats(numero, "Abrindo Netflix https://www.netflix.com/browse")
   return JSONResponse({"ok":True})
  if "disney" in t:
   enviar_casa("/abrir", {"app":"com.disney.disneyplus"})
   enviar_whats(numero, "Abrindo Disney+ https://www.disneyplus.com/")
   return JSONResponse({"ok":True})
  if "prime" in t or "amazon" in t:
   enviar_casa("/abrir", {"app":"com.amazon.avod.thirdpartyclient"})
   enviar_whats(numero, "Abrindo Prime Video https://www.primevideo.com/")
   return JSONResponse({"ok":True})
  if "ligar" in t and "tv" in t:
   enviar_casa("/tv/ligar", {})
   enviar_whats(numero, "Ligando TV")
   return JSONResponse({"ok":True})
  if "desligar" in t and "tv" in t:
   enviar_casa("/tv/desligar", {})
   enviar_whats(numero, "Desligando TV")
   return JSONResponse({"ok":True})
  if ("aumenta" in t or "aumentar" in t) and "tv" in t:
   enviar_casa("/tv/volume_mais", {})
   enviar_whats(numero, "Aumentei o volume da TV")
   return JSONResponse({"ok":True})
  if ("abaixa" in t or "abaixar" in t) and "tv" in t:
   enviar_casa("/tv/volume_menos", {})
   enviar_whats(numero, "Abaixei o volume da TV")
   return JSONResponse({"ok":True})
  enviar_whats(numero, gemini(texto))
  return JSONResponse({"ok":True})
 except Exception as e:
  print("webhook erro", e)
  return JSONResponse({"ok":True})
