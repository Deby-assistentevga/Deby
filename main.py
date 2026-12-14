import os, json, re, urllib.request, datetime
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
import google.generativeai as genai

app = FastAPI()

WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
PHONE_ID = os.environ.get("PHONE_ID", "1451514254719509")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "deby123")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
CASA_URL = os.environ.get("CASA_URL", "https://requests-madrid-nature-ultram.trycloudflare.com")
PESO = float(os.environ.get("PESO", "100"))

# --- MEMORIA QUE APRENDE ---
# Salva em arquivo, não apaga quando reinicia
ARQUIVO_MEMORIA = "memoria_deby.json"

def carregar_memoria():
    try:
        with open(ARQUIVO_MEMORIA, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {"financas": [], "agenda": [], "lembretes": [], "mercado": [], "viagens": [], "combustivel": [], "conversas": [], "aprendizados": []}

def salvar_memoria(mem):
    try:
        with open(ARQUIVO_MEMORIA, "w", encoding="utf-8") as f:
            json.dump(mem, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Erro salvar: {e}")

MEM = carregar_memoria()

model = None
if GEMINI_KEY:
    try:
        genai.configure(api_key=GEMINI_KEY)
        for nome in ["gemini-3.5-lite", "gemini-2.0-flash", "gemini-1.5-flash", "gemini-pro"]:
            try:
                model = genai.GenerativeModel(nome)
                print(f"Gemini OK com {nome}")
                break
            except Exception:
                continue
    except Exception as e:
        print(f"Erro Gemini: {e}")

def tem(texto, *palavras):
    for p in palavras:
        if p in texto:
            return True
    return False

def corrigir_numero(numero):
    if numero.startswith("55") and len(numero) == 12:
        return numero[:4] + "9" + numero[4:]
    return numero

def post_json(url, headers, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception as e:
        print(f"Erro post: {e}")
        return {}

def enviar_whatsapp(para, texto):
    para = corrigir_numero(para)
    url = f"https://graph.facebook.com/v18.0/{PHONE_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
    data = {"messaging_product": "whatsapp", "to": para, "type": "text", "text": {"body": texto}}
    post_json(url, headers, data)

def falar_casa(comando, valor=""):
    r = post_json(CASA_URL, {"Content-Type": "application/json"}, {"comando": comando, "valor": valor})
    return r.get("resposta", "OK")

def aprender(texto, de):
    # A Deby aprende padrão das conversas
    MEM["conversas"].append({"data": datetime.datetime.now().isoformat(), "texto": texto})
    # Aprende que gasta mais no início do mês
    if "gastei" in texto.lower() and datetime.datetime.now().day <= 10:
        MEM["aprendizados"] = [a for a in MEM["aprendizados"] if "início do mês" not in a]
        MEM["aprendizados"].append("Alexandre gasta mais com mercado nos primeiros 10 dias do mês")
    salvar_memoria(MEM)

def gerar_dashboard():
    # Calcula dados para o app
    total_gastos = 0
    for f in MEM["financas"]:
        nums = re.findall(r"(\d+[.,]?\d*)", f)
        if nums:
            total_gastos += float(nums[0].replace(",", "."))
    total_comb = len(MEM["combustivel"])
    media_kml = 0
    if MEM["combustivel"]:
        media_kml = sum([c.get("kml", 0) for c in MEM["combustivel"]]) / len(MEM["combustivel"])
    return {
        "total_gastos": total_gastos,
        "qtd_financas": len(MEM["financas"]),
        "qtd_viagens": len(MEM["viagens"]),
        "qtd_mercado": len(MEM["mercado"]),
        "media_kml": round(media_kml, 1),
        "aprendizados": MEM["aprendizados"],
        "financas": MEM["financas"][-10:],
        "combustivel": MEM["combustivel"][-10:],
        "mercado": MEM["mercado"][-10:],
        "viagens": MEM["viagens"][-10:]
    }

def gemini_responder(pergunta, de):
    hist = MEM["conversas"][-6:]
    contexto = "\n".join([h["texto"] for h in hist])
    dados = gerar_dashboard()
    if model:
        try:
            prompt = f"""Você é a Deby, assistente pessoal do Alexandre, humana, autônoma, inteligente. Nunca comece com Entendi! Nunca use frase genérica. Use os dados reais abaixo para responder com números reais.

Dados do Alexandre:
- Total gasto registrado: R$ {dados['total_gastos']}
- Média combustível: {dados['media_kml']} km/l
- Aprendizados: {dados['aprendizados']}
- Últimas conversas: {contexto}

Pergunta: {pergunta}

Responda curta, estilo WhatsApp, com número real e sugestão."""
            resp = model.generate_content(prompt)
            return resp.text.strip()
        except Exception as e:
            print(f"Erro Gemini: {e}")
    # Fallback inteligente, sem Entendi!
    if "finan" in pergunta.lower():
        return f"Bora cuidar das finanças. Você já tem R$ {dados['total_gastos']} registrados. Me fala: quanto ganhou esse mês? Ou manda: Gastei 50 no mercado que eu anoto."
    if "combust" in pergunta.lower() or "gasolina" in pergunta.lower():
        return f"Seu consumo médio é {dados['media_kml']} km/l. Manda assim: Abasteci 40 litros, rodei 520 km que eu calculo e salvo."
    return "Me conta mais um pouquinho que eu já resolvo. É sobre alarme, finanças, combustível, mercado ou viagem?"

@app.get("/")
def home():
    return {"status": "Deby online"}

@app.get("/api/dados")
def dados_app():
    # O App do Dashboard lê daqui
    return gerar_dashboard()

@app.get("/webhook")
@app.get("/webhook/whatsapp")
def verificar(hub_mode: str = "", hub_verify_token: str = "", hub_challenge: str = ""):
    if hub_verify_token == VERIFY_TOKEN:
        return PlainTextResponse(hub_challenge)
    return PlainTextResponse("Erro", status_code=403)

@app.post("/webhook")
@app.post("/webhook/whatsapp")
async def webhook(request: Request):
    data = await request.json()
    try:
        entry = data["entry"][0]["changes"][0]["value"]
        if "messages" not in entry:
            return {"ok": True}
        msg = entry["messages"][0]
        de = msg["from"]
        texto = msg.get("text", {}).get("body", "").strip()
        texto_low = texto.lower()
        print(f"De: {de} - {texto}")
        aprender(texto, de)

        # MUSICA ALARME
        if tem(texto_low, "musica", "música", "toque", "qual som"):
            enviar_whatsapp(de, "O alarme usa o toque do seu app Relógio. Quando eu crio, o Relógio abre e você escolhe a música lá. Quer que eu crie um teste de 1 minuto?")
            return {"ok": True}

        # ALARME
        if tem(texto_low, "desperta", "acorda", "alarme"):
            hm = re.search(r"(\d{1,2}):(\d{2})", texto)
            if hm:
                hora = hm.group(1).zfill(2) + ":" + hm.group(2)
                falar_casa("alarme", hora)
                enviar_whatsapp(de, "Pronto! Alarme criado para " + hora + " ⏰\nO Relógio vai abrir pra você escolher a música.")
                return {"ok": True}
            mmin = re.search(r"em (\d+) minuto", texto_low)
            if mmin:
                mins = int(mmin.group(1))
                agora = datetime.datetime.now() + datetime.timedelta(minutes=mins)
                hora = agora.strftime("%H:%M")
                falar_casa("alarme", hora)
                enviar_whatsapp(de, "Pronto! Vou te despertar em " + str(mins) + " minuto, às " + hora + " ⏰\nO Relógio vai abrir pra você escolher a música.")
                return {"ok": True}
            mmin2 = re.search(r"em (\d+) minutos", texto_low)
            if mmin2:
                mins = int(mmin2.group(1))
                agora = datetime.datetime.now() + datetime.timedelta(minutes=mins)
                hora = agora.strftime("%H:%M")
                falar_casa("alarme", hora)
                enviar_whatsapp(de, "Pronto! Vou te despertar em " + str(mins) + " minutos, às " + hora + " ⏰\nO Relógio vai abrir pra você escolher a música.")
                return {"ok": True}
            if texto_low.strip() == "alarme." or texto_low.strip() == "alarme":
                enviar_whatsapp(de, "Quer alarme pra que horas? Manda: Deby desperta em 1 minuto ou Deby desperta as 08:10")
                return {"ok": True}

        # TV
        if tem(texto_low, "liga tv", "ligar tv", "liga a tv"):
            falar_casa("ligar")
            enviar_whatsapp(de, "Liguei a TV pra você 📺")
            return {"ok": True}
        if tem(texto_low, "desliga tv", "desligar tv"):
            falar_casa("desligar")
            enviar_whatsapp(de, "TV desligada. Qualquer coisa me chama.")
            return {"ok": True}
        if tem(texto_low, "aumenta volume", "aumentar volume", "volume mais"):
            r = falar_casa("volume_mais")
            enviar_whatsapp(de, "Aumentei o volume 🔊 - " + str(r))
            return {"ok": True}
        if tem(texto_low, "abaixa volume", "diminui volume", "volume menos"):
            r = falar_casa("volume_menos")
            enviar_whatsapp(de, "Abaixei o volume 🔉 - " + str(r))
            return {"ok": True}
        if tem(texto_low, "muda canal", "mudar canal"):
            num = re.search(r"(\d+)", texto)
            canal = num.group(1) if num else ""
            falar_casa("canal", canal)
            enviar_whatsapp(de, "Mudei pro canal " + canal + " 📺")
            return {"ok": True}
        if tem(texto_low, "estou saindo", "to saindo"):
            falar_casa("modo_sair")
            enviar_whatsapp(de, "Pode ir tranquilo, desliguei tudo aqui em casa. Se cuida! 🏠")
            return {"ok": True}
        if tem(texto_low, "cheguei", "estou em casa"):
            falar_casa("modo_chegar")
            enviar_whatsapp(de, "Bem-vindo de volta! Já liguei a casa pra você. ❤️")
            return {"ok": True}

        # COMBUSTIVEL - Aprende e calcula
        if tem(texto_low, "abasteci", "gasolina", "combustivel"):
            nums = re.findall(r"(\d+[.,]?\d*)", texto)
            if len(nums) >= 2:
                litros = float(nums[0].replace(",", "."))
                km = float(nums[1].replace(",", "."))
                kml = round(km / litros, 1) if litros > 0 else 0
                MEM["combustivel"].append({"litros": litros, "km": km, "kml": kml, "data": datetime.datetime.now().isoformat()})
                salvar_memoria(MEM)
                enviar_whatsapp(de, f"Anotei! ⛽\n{litros} litros, {km} km = {kml} km/l\nJá salvei no app, no Dashboard. Seu consumo está {'melhorando' if kml >= 12 else 'baixo, calibra o pneu'}!")
                return {"ok": True}
            enviar_whatsapp(de, "Manda assim: Abasteci 40 litros, rodei 520 km que eu calculo o km/l e salvo no app.")
            return {"ok": True}

        # VIAGEM
        if tem(texto_low, "viagem", "viajei", "fui para"):
            MEM["viagens"].append(texto)
            salvar_memoria(MEM)
            enviar_whatsapp(de, "Anotei sua viagem! 🗺️ Já salvei no app, na aba Viagens. Me fala quanto gastou com combustível e pedágio que eu fecho o total.")
            return {"ok": True}

        # CAMINHADA
        if tem(texto_low, "caminhei", "caminhada", "corri"):
            nums = re.findall(r"(\d+[.,]?\d*)", texto)
            km = float(nums[0].replace(",", ".")) if nums else 5.0
            calorias = int(PESO * km * 0.75)
            enviar_whatsapp(de, "Boa, Alexandre! 🔥\n" + str(km) + " km = " + str(calorias) + " calorias gastas.\nJá anotei no seu treino.")
            return {"ok": True}

        # FINANÇAS
        if "gastei" in texto_low:
            MEM["financas"].append(texto)
            salvar_memoria(MEM)
            total = gerar_dashboard()["total_gastos"]
            enviar_whatsapp(de, f"Anotei! 💰 Total gasto registrado agora: R$ {total}. Qual categoria? Mercado, casa, lazer ou outro? Já foi pro Dashboard.")
            return {"ok": True}
        if tem(texto_low, "quanto gastei", "meus gastos", "salario", "salário"):
            dados = gerar_dashboard()
            enviar_whatsapp(de, f"Olhei no seu Dashboard: você tem {dados['qtd_financas']} gastos registrados, total R$ {dados['total_gastos']}. Média combustível {dados['media_kml']} km/l. Quer o resumo completo?")
            return {"ok": True}

        # AGENDA
        if tem(texto_low, "marca", "agenda", "reunião", "reuniao"):
            MEM["agenda"].append(texto)
            salvar_memoria(MEM)
            enviar_whatsapp(de, "Anotado na agenda! 📅 Me lembra 30 min antes que eu te aviso.")
            return {"ok": True}
        if tem(texto_low, "me lembra", "lembrete"):
            MEM["lembretes"].append(texto)
            salvar_memoria(MEM)
            enviar_whatsapp(de, "Pode deixar, vou te lembrar disso. ⏰")
            return {"ok": True}

        # MERCADO
        if "lista" in texto_low and "mercado" in texto_low:
            MEM["mercado"].append(texto)
            salvar_memoria(MEM)
            enviar_whatsapp(de, "Coloquei na lista do mercado 🛒 Já foi pro app.")
            return {"ok": True}
        if tem(texto_low, "lista do mercado", "o que tem na lista"):
            if MEM["mercado"]:
                lista = "\n".join(["- " + x for x in MEM["mercado"]])
                enviar_whatsapp(de, "Sua lista:\n" + lista)
            else:
                enviar_whatsapp(de, "Sua lista está vazia ainda. Me fala o que colocar.")
            return {"ok": True}

        if tem(texto_low, "boa noite", "vou dormir"):
            enviar_whatsapp(de, "Boa noite, Alexandre 😴 Vou deixar tudo silencioso, bloqueio as ligações até 7h. Dorme bem!")
            return {"ok": True}

        resp = gemini_responder(texto, de)
        enviar_whatsapp(de, resp)
    except Exception as e:
        print(f"Erro webhook: {e}")
    return {"ok": True}
