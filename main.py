import os, re, json, base64, requests, random
from urllib.parse import quote
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
app = FastAPI()
TOKEN_ZAP = os.getenv("TOKEN_ZAP", "")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "")
VERIFY = os.getenv("VERIFY", "deby123")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "") or os.getenv("CHAVE_AI", "")
CASA_URL = os.getenv("CASA_URL", "")
_casa_atual = {"url": CASA_URL}
def casa_url():
    return _casa_atual.get("url") or CASA_URL
ORIGEM = "Varginha, MG"
_vistos = set()
_modo = {}
APPS = [
    ("spotify", "com.spotify.music", "Spotify", "https://open.spotify.com"),
    ("youtube", "com.google.android.youtube", "YouTube", "https://www.youtube.com/"),
    ("netflix", "com.netflix.mediaclient", "Netflix", "https://www.netflix.com/browse"),
    ("disney", "com.disney.disneyplus", "Disney+", "https://www.disneyplus.com/"),
    ("prime", "com.amazon.avod.thirdpartyclient", "Prime Video", "https://www.primevideo.com/"),
    ("whatsapp", "com.whatsapp", "WhatsApp", "https://wa.me/"),
    ("instagram", "com.instagram.android", "Instagram", "https://www.instagram.com/"),
]
def enviar_whats(to, texto):
    if not TOKEN_ZAP or not PHONE_NUMBER_ID:
        return
    try:
        requests.post("https://graph.facebook.com/v19.0/" + PHONE_NUMBER_ID + "/messages",
            headers={"Authorization": "Bearer " + TOKEN_ZAP, "Content-Type": "application/json"},
            json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": texto}}, timeout=20)
    except Exception as e:
        print("erro enviar:", e)
def enviar_audio_whats(to, texto):
    try:
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent?key=" + GEMINI_KEY
        payload = {"contents": [{"parts": [{"text": "Fale em portugues brasileiro, voz jovem e casual: " + texto}]}],
                   "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}}}}
        r = requests.post(url, json=payload, timeout=30)
        audio = base64.b64decode(r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        up = requests.post("https://graph.facebook.com/v19.0/" + PHONE_NUMBER_ID + "/media",
            headers={"Authorization": "Bearer " + TOKEN_ZAP},
            data={"messaging_product": "whatsapp", "type": "audio/ogg"},
            files={"file": ("deby.ogg", audio, "audio/ogg")}, timeout=30)
        media_id = up.json()["id"]
        requests.post("https://graph.facebook.com/v19.0/" + PHONE_NUMBER_ID + "/messages",
            headers={"Authorization": "Bearer " + TOKEN_ZAP, "Content-Type": "application/json"},
            json={"messaging_product": "whatsapp", "to": to, "type": "audio", "audio": {"id": media_id}}, timeout=20)
    except Exception as e:
        print("erro audio, vai texto:", e)
        enviar_whats(to, texto)
def enviar_imagem_whats(to, pedido):
    try:
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-image:generateContent?key=" + GEMINI_KEY
        payload = {"contents": [{"parts": [{"text": pedido}]}], "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}}
        r = requests.post(url, json=payload, timeout=90)
        partes = r.json()["candidates"][0]["content"]["parts"]
        img = None; mime = "image/png"
        for p in partes:
            dados = p.get("inlineData") or p.get("inline_data")
            if dados:
                img = base64.b64decode(dados["data"]); mime = dados.get("mimeType") or dados.get("mime_type") or mime
        if not img:
            print("sem imagem na resposta", r.text[:500]); return False
        up = requests.post("https://graph.facebook.com/v19.0/" + PHONE_NUMBER_ID + "/media",
            headers={"Authorization": "Bearer " + TOKEN_ZAP},
            data={"messaging_product": "whatsapp", "type": mime},
            files={"file": ("deby.png", img, mime)}, timeout=30)
        media_id = up.json()["id"]
        requests.post("https://graph.facebook.com/v19.0/" + PHONE_NUMBER_ID + "/messages",
            headers={"Authorization": "Bearer " + TOKEN_ZAP, "Content-Type": "application/json"},
            json={"messaging_product": "whatsapp", "to": to, "type": "image", "image": {"id": media_id, "caption": "Pronto, criei pra voce 🎨"}}, timeout=20)
        return True
    except Exception as e:
        print("erro gerar imagem:", e); return False
def responder(to, texto, entrada="texto"):
    # espelho: mandou audio, responde audio. Mandou texto, responde texto.
    # Modo fixo so se ele pedir "responder por voz/texto".
    modo = _modo.get(to)
    if modo == "voz" or (modo != "texto" and entrada == "audio"):
        # audio curto: tira links e checklist da fala
        fala = texto
        for linha in list(fala.splitlines()):
            if "http" in linha:
                fala = fala.replace(linha, "")
        fala = fala.replace("☐", "").replace("*", "").strip()
        enviar_audio_whats(to, fala[:500] or "Pronto!")
        if "http" in texto or "☐" in texto:
            enviar_whats(to, texto)
    else:
        enviar_whats(to, texto)
def chamar_casa(path, dados=None):
    if not casa_url():
        return ""
    try:
        r = requests.post(casa_url().rstrip("/") + path, json=dados or {}, timeout=15)
        print("casa respondeu", path, r.status_code)
        return r.text[:2000]
    except Exception as e:
        print("erro casa:", e)
        return ""
def tv_casa(path, dados=None):
    try:
        r = json.loads(chamar_casa(path, dados or {}) or "{}")
    except Exception:
        r = {}
    return r
def ler_memoria():
    try:
        return requests.get(casa_url().rstrip("/") + "/memoria", timeout=10).json()
    except Exception:
        return {"conversas": [], "fatos": []}
def salvar_memoria(texto):
    chamar_casa("/memoria", {"texto": texto})
def link_maps(destino, origem=ORIGEM, modo="driving", paradas=None):
    link = "https://www.google.com/maps/dir/?api=1&origin=" + quote(origem) + "&destination=" + quote(destino) + "&travelmode=" + modo
    if paradas:
        link += "&waypoints=" + quote("|".join(paradas))
    return link
def gemini_responder(pergunta, numero=""):
    if not GEMINI_KEY:
        return "Fala! To on. O que voce quer?"
    mem = ler_memoria()
    contexto = "\n".join(mem.get("fatos", []) + mem.get("conversas", [])[-20:])
    prompt = "Voce e a Deby, assistente jovem, casual, brasileira, do Alexandre em Varginha MG. Aprenda com o contexto, lembre gostos, rotina e pedidos anteriores. Responda curto e util. Nunca invente link, app, Home Assistant, aparelho no Wi-Fi nem bloqueio. Wi-Fi so pelo comando quem ta no wifi. Lista de compras fica no WhatsApp, comando mostra a lista. Contexto salvo:\n" + contexto + "\nAlexandre: " + pergunta
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key=" + GEMINI_KEY
    for payload in [
        {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]},
        {"contents": [{"parts": [{"text": prompt}]}]},
    ]:
        try:
            r = requests.post(url, json=payload, timeout=30)
            texto = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            salvar_memoria("Alexandre: " + pergunta)
            salvar_memoria("Deby: " + texto)
            return texto
        except Exception as e:
            print("erro gemini, tentando outro jeito:", e)
    return "Fala! To on. O que voce quer?"
def transcrever_audio(media_id):
    try:
        meta = requests.get("https://graph.facebook.com/v19.0/" + media_id, headers={"Authorization": "Bearer " + TOKEN_ZAP}, timeout=20).json()
        audio = requests.get(meta["url"], headers={"Authorization": "Bearer " + TOKEN_ZAP}, timeout=30).content
        mime = meta.get("mime_type", "audio/ogg").split(";")[0]
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key=" + GEMINI_KEY
        payload = {"contents": [{"parts": [{"text": "Transcreva exatamente o que a pessoa falou em portugues. Responda so a transcricao."}, {"inline_data": {"mime_type": mime, "data": base64.b64encode(audio).decode()}}]}]}
        r = requests.post(url, json=payload, timeout=40)
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print("erro transcricao:", e)
        return ""
def transcrever_bytes(audio, mime="audio/mp4"):
    try:
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key=" + GEMINI_KEY
        payload = {"contents": [{"parts": [{"text": "Transcreva exatamente o que a pessoa falou em portugues. Responda so a transcricao."}, {"inline_data": {"mime_type": mime, "data": base64.b64encode(audio).decode()}}]}]}
        r = requests.post(url, json=payload, timeout=40)
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print("erro transcricao voz:", e)
        return ""

def extrair_musica(t):
    app_musica = "youtube" if "youtube" in t else "spotify"
    busca = t
    for p in ["deby,", "deby", "alarme", "tocando", "toca", "tocar", "play", "ouvir", "musica", "no spotify", "no youtube", "spotify", "youtube", "com"]:
        busca = busca.replace(p, " ")
    busca = re.sub(r"\d{1,2}[:h]\d{2}", " ", busca)
    busca = re.sub(r"\d+\s*min\w*", " ", busca)
    busca = re.sub(r"\s+", " ", busca).strip(" ,.!?")
    return app_musica, busca
def processar(texto, numero):
    import unicodedata
    t = "".join(c for c in unicodedata.normalize("NFKD", texto.lower().strip()) if not unicodedata.combining(c))


    if "tv" in t and ("pareia" in t or "parear" in t or "pareamento" in t):
        nums = re.findall(r"\d+", t)
        codigo = [n for n in nums if len(n) == 6]
        porta = [n for n in nums if len(n) >= 4 and n not in codigo]
        if codigo and porta:
            r = tv_casa("/tv/parear", {"codigo": codigo[0], "porta": porta[0]})
            return "Pareada! 📺✅ Agora testa: Deby, aumenta o volume da TV 3" if r.get("ok") else "Nao pareou. O codigo expira rapidinho, gera outro na TV e manda de novo do mesmo jeito."
        return "Bora parear 📺 Na TV: Configuracoes > Sistema > Sobre > aperta OK 7x em Compilacao. Volta, Opcoes do desenvolvedor > Depuracao sem fio > Parear com codigo. Ai me manda assim: Deby, pareia a tv codigo 123456 porta 37123"
    if "tv" in t and any(p in t for p in ["procura", "configura", "acha", "encontra", "acessar a tv", "acessa a tv", "controlar a tv"]):
        r = tv_casa("/tv/procurar")
        tvs = r.get("tvs") or []
        if tvs:
            return "Achei sua TV 📺 " + str(tvs[0].get("marca")) + " no IP " + str(tvs[0].get("ip")) + ". Salvei aqui. Agora testa: Deby, aumenta o volume da TV"
        if not r:
            return "Nao consegui falar com a Casa. Confere se ela ta rodando no Termux e se o tunel ta de pe, com o endereco certo no Render em CASA_URL."
        return "Procurei na rede e nao achei TV respondendo. Ela ta ligada e no mesmo Wi-Fi do celular?"
    if "na tv" in t and any(a in t for a in ["youtube", "netflix", "spotify", "prime", "disney"]):
        app_tv = [a for a in ["youtube", "netflix", "spotify", "prime", "disney"] if a in t][0]
        r = tv_casa("/tv/app", {"app": app_tv})
        return ("Abrindo o " + app_tv.title() + " na TV 📺") if r.get("ok") else "Nao consegui abrir na TV. Primeiro manda: Deby, procura a TV"
    if "lista" in t and ("app" in t or "mostra" in t or "ver" in t or "qual" in t or "manda" in t or t.strip() in ["deby lista", "lista"]):
        try:
            listas = json.loads(chamar_casa("/lista", {"acao": "mostrar"})).get("listas", {})
        except Exception:
            listas = {}
        partes = []
        for cat, itens in listas.items():
            if itens: partes.append("*" + cat.title() + "*\n" + "\n".join("☐ " + i for i in itens))
        return "Sua lista (copia tudo e cola no app Deby > Lista > Importar do Zap):\n\n" + "\n\n".join(partes) if partes else "Sua lista ta vazia. Fala: Deby, adiciona leite na lista do mercado"
    if "lista" in t and ("adiciona" in t or "coloca" in t or "bota" in t or "anota" in t):
        cat = "farmacia" if "farmacia" in t else "mercado" if "mercado" in t else "geral"
        item = re.split(r"adiciona|coloca|bota|anota", t)[-1]
        item = re.sub(r"na lista.*$", "", item).strip(" ,.!?")
        itens = [i.strip() for i in re.split(r",| e ", item) if i.strip()]
        chamar_casa("/lista", {"acao": "adicionar", "categoria": cat, "itens": itens})
        return "Anotado na lista de " + cat + ": " + ", ".join(itens) + " ✅\nPra ver: Deby, mostra a lista"
    if "lista" in t and ("limpa" in t or "apaga" in t):
        cat = "farmacia" if "farmacia" in t else "mercado" if "mercado" in t else "geral"
        chamar_casa("/lista", {"acao": "limpar", "categoria": cat})
        return "Lista limpa ✅"
    if "tira" in t and "lista" in t:
        item = re.sub(r".*tira", "", t); item = re.sub(r"da lista.*$", "", item).strip(" ,.!?")
        chamar_casa("/lista", {"acao": "remover", "item": item})
        return "Tirei " + item + " da lista ✅"
    if t in ["deby", "oi deby", "ola deby", "ei deby"] or "deby aparece" in t or "vem ca deby" in t or "cadê voce deby" in t or "cade voce deby" in t:
        frase = random.choice(["Oi Alexandre! Cheguei nadando!", "Oiii! A Deby tartaruga chegou!", "Oi oi! Sentiu saudade de mim?", "Cheguei! Pode pedir, Alexandre!", "Oi! Tava nadando por ai e vim te ver!"])
        chamar_casa("/tartaruga", {"frase": frase})
        return frase + " 🐢"
    if "tchau deby" in t or "ate mais deby" in t or "boa noite deby" in t:
        frase = random.choice(["Tchau Alexandre! Vou nadar um pouquinho!", "Até mais! Me chama que eu volto nadando!", "Tchau tchau! Não esquece de mim, viu?", "Boa noite! Vou descansar no fundo do mar!"])
        chamar_casa("/tartaruga", {"frase": frase})
        return frase + " 🐢"
    if "wifi" in t or "wi-fi" in t:
        if "bloqueia" in t or "bloquear" in t or "expulsa" in t or "derruba" in t:
            return "Isso eu nao consigo fazer de verdade, Alexandre. Bloquear aparelho do Wi-Fi so pelo roteador, com a senha de admin dele. Eu consigo ver quem ta na rede: Deby, quem ta no wifi"
        try:
            w = json.loads(chamar_casa("/wifi", {}) or "{}")
        except Exception:
            w = {}
        if not w.get("ok"):
            return "Nao consegui consultar o Wi-Fi agora. A Casa ta rodando no Termux?"
        linhas = ["Wi-Fi de verdade 📶", "Rede: " + str(w.get("rede")), "IP do celular: " + str(w.get("ip_celular")), "Velocidade: " + str(w.get("velocidade_mbps")) + " Mbps, sinal " + str(w.get("sinal_dbm")) + " dBm"]
        aps = w.get("aparelhos_vistos") or []
        if aps:
            linhas.append("\nAparelhos que eu vejo na rede agora:")
            for a in aps:
                linhas.append("- " + str(a.get("ip")) + " (" + str(a.get("mac")) + ")")
            linhas.append("Nome de cada um eu nao invento, so IP e MAC que a rede mostra.")
        else:
            linhas.append("Nao vi outros aparelhos respondendo agora.")
        return "\n".join(linhas)
    if "bloqueia" in t and ("ligacao" in t or "ligacoes" in t or "chamada" in t):
        r = {}
        try: r = json.loads(chamar_casa("/silencio", {"ligar": True}) or "{}")
        except Exception: pass
        return "Modo silencio ligado 🔕 Ligacao nao vai tocar." if r.get("ok") else "Tentei ligar o silencio e o celular nao deixou. Ativa o Nao Perturbe na cortina do celular que eu te lembro de desligar."
    if "desbloqueia" in t and ("ligacao" in t or "ligacoes" in t or "chamada" in t or "silencio" in t):
        r = {}
        try: r = json.loads(chamar_casa("/silencio", {"ligar": False}) or "{}")
        except Exception: pass
        return "Silencio desligado 🔔" if r.get("ok") else "Nao consegui desligar pelo comando, desliga o Nao Perturbe na cortina."
    if any(p in t for p in ["desenha", "cria uma imagem", "cria imagem", "gera uma imagem", "gera imagem", "faz uma imagem", "cria uma foto"]):
        pedido = texto
        for p in ["Deby,", "deby,", "Deby", "deby"]:
            pedido = pedido.replace(p, " ")
        pedido = pedido.strip(" ,.!?")
        if "tartaruga" in t or "voce" in t or "você" in texto.lower():
            pedido += ". A Deby e uma tartaruga marinha realista, jovem e simpatica, olhos expressivos, nada infantil."
        enviar_whats(numero, "Deixa eu criar isso pra voce 🎨 um segundinho...")
        ok = enviar_imagem_whats(numero, pedido)
        salvar_memoria("Alexandre pediu imagem: " + pedido)
        return "Gostou? Se quiser outra versao fala: Deby, desenha de novo mais colorido" if ok else "Nao consegui gerar a imagem agora. Confere se a chave Gemini tem imagem liberada e tenta de novo."
    if "responder por voz" in t or "modo voz" in t:
        _modo[numero] = "voz"
        return "Beleza, agora respondo por voz. Pra voltar: Deby, responder por texto"
    if "responder por texto" in t or "modo texto" in t:
        _modo[numero] = "texto"
        return "Beleza, agora respondo por texto."

    mz = re.search(r"(?:manda|envia|mensagem)(?: uma mensagem)? (?:pro|para o|para a|pra) ([a-z ]+?)[:,-] (.+)", t)
    if mz:
        r = tv_casa("/zap_contato", {"nome": mz.group(1).strip(), "texto": mz.group(2).strip()})
        return ("Abri a conversa de " + mz.group(1).strip() + " com a mensagem pronta, e so tocar em enviar ✅") if r.get("ok") else ("Nao achei o contato " + mz.group(1).strip() + " no celular.")
    if "reuniao" in t and any(p in t for p in ["marca", "marcar", "agenda", "agendar", "cria", "criar"]):
        import datetime as _dt
        mh = re.search(r"(\d{1,2})[:h](\d{2})?", t)
        if not mh:
            return "Me fala a hora: Deby, marca reuniao amanha as 10:00 no Meet"
        agora = _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=-3)))
        dia = agora + _dt.timedelta(days=1) if "amanha" in t else agora
        alvo = dia.replace(hour=int(mh.group(1)), minute=int(mh.group(2) or 0), second=0, microsecond=0)
        if alvo <= agora: alvo = alvo + _dt.timedelta(days=1)
        app_r = "meet" if "meet" in t else ("teams" if "teams" in t else "")
        titulo = "Reuniao" + ((" no " + app_r.capitalize()) if app_r else "")
        r = tv_casa("/reuniao", {"titulo": titulo, "quando_ms": int(alvo.timestamp()*1000), "app": app_r})
        return ("Reuniao marcada para " + alvo.strftime("%d/%m as %H:%M") + ", te lembro falando 10 minutos antes ✅") if r.get("ok") else "Nao consegui marcar, a Casa nao respondeu."
    if "alarme" in t or "me acorda" in t or "me lembra" in t:
        frase = ""
        mf = re.search(r"(?:me falando|falando|dizendo|me lembra(?: de)?|lembrete)[:,]?\s+(.+)", t)
        if mf and ("falando" in t or "dizendo" in t or "lembra" in t):
            frase = mf.group(1).strip(" ,.!?")
            frase = re.sub(r"^(hora de|que e hora de)\s+", "Hora de ", frase)
        app_musica, musica = extrair_musica(t)
        if frase: musica = ""
        if musica in ["", "para", "em"]:
            musica = ""
        m = re.search(r"(\d{1,2})[:h](\d{2})", t)
        if m:
            r = tv_casa("/alarme", {"hora": int(m.group(1)), "minuto": int(m.group(2)), "musica": musica, "app": app_musica, "frase": frase})
            if not r.get("ok"): return "Nao consegui confirmar o alarme, a Casa nao respondeu. Roda o deby_ligar no Termux."
            return "Alarme confirmado para " + m.group(1) + ":" + m.group(2) + ((" falando: " + frase) if frase else ((" tocando " + musica + " no " + app_musica) if musica else ""))
        m2 = re.search(r"(\d+)\s*min", t)
        if m2:
            chamar_casa("/alarme", {"segundos": int(m2.group(1)) * 60, "musica": musica, "app": app_musica, "frase": frase})
            return "Alarme confirmado em " + m2.group(1) + " minuto" + ((" tocando " + musica + " no " + app_musica) if musica else "")
        return "Me fala a hora: Deby, alarme para 7:18 com musica Queen no Spotify"
    if any(p in t for p in ["pula a musica", "pula musica", "pular a musica", "pular musica", "proxima musica", "passa a musica", "passar a musica", "troca a musica", "trocar a musica", "outra musica"]):
        r = tv_casa("/midia", {"acao": "proxima"}); return "Pulei pra próxima ⏭️" if r.get("ok") else "Nao consegui, a Casa nao respondeu."
    if "musica anterior" in t or "volta a musica" in t:
        r = tv_casa("/midia", {"acao": "anterior"}); return "Voltei pra anterior ⏮️" if r.get("ok") else "Nao consegui, a Casa nao respondeu."
    if t.strip() in ["deby pausa", "pausa", "deby para a musica", "para a musica"]:
        r = tv_casa("/midia", {"acao": "pausar"}); return "Pausei ⏸️" if r.get("ok") else "Nao consegui, a Casa nao respondeu."
    if "continua a musica" in t or "volta a tocar" in t or t.strip() in ["deby play", "play"]:
        r = tv_casa("/midia", {"acao": "tocar"}); return "Tocando ▶️" if r.get("ok") else "Nao consegui, a Casa nao respondeu."
    if ("toca" in t or "tocar" in t or "play" in t or "ouvir" in t) and "tv" not in t:
        app_musica, busca = extrair_musica(t)
        if busca:
            chamar_casa("/musica", {"app": app_musica, "busca": busca})
            salvar_memoria("Alexandre pediu musica: " + busca + " no " + app_musica)
            if app_musica == "youtube":
                return "Procurando " + busca + " no YouTube pra voce ✅"
            return "Procurando " + busca + " no Spotify pra voce ✅"
    if ("liga para" in t or "ligar para" in t or "liga pra" in t) and "tv" not in t:
        digitos = re.sub(r"[^0-9]", "", texto)
        if len(digitos) >= 10:
            chamar_casa("/ligar", {"numero": digitos})
            return "Ligando para " + digitos
        nome = re.split(r"liga(?:r)? pra?ra?\s+", t)[-1].strip(" ,.!?")
        if nome:
            chamar_casa("/ligar", {"nome": nome})
            return "Procurando " + nome.title() + " nos seus contatos e ligando."
        return "Pra quem? Exemplo: Deby, liga para Mae"
    if "mapa" in t or "rota" in t or "como chego" in t or "como chegar" in t or "ir para" in t or "ir pra" in t:
        paradas = []
        mp = re.search(r"passando por\s+(.+)$", t)
        if mp:
            paradas = [mp.group(1).strip(" ,.!?").title()]
            t_sem_parada = t[:mp.start()].strip()
        else:
            t_sem_parada = t
        destino = ""
        origem = ORIGEM
        m = re.search(r"(?:de|saindo de)\s+(.+?)\s+(?:para|pra|ate)\s+(.+)", t_sem_parada)
        if m and ("mapa" in t or "rota" in t):
            origem = m.group(1).strip(" ,.!?").title()
            destino = m.group(2).strip(" ,.!?").title()
        else:
            for sep in [" para ", " pra ", " ate "]:
                if sep in t_sem_parada:
                    destino = t_sem_parada.split(sep)[-1].strip(" ,.!?").title()
                    break
        modo = "walking" if "a pe" in t else "transit" if "onibus" in t else "driving"
        if destino:
            r = tv_casa("/mapa", {"destino": destino, "origem": origem, "modo": modo, "paradas": paradas})
            if not r.get("ok"): return "Montei a rota pra " + destino + ", mas o Maps nao abriu. A Casa nao respondeu."
            salvar_memoria("Alexandre pediu rota de " + origem + " para " + destino)
            return "Rota planejada de " + origem + " pra " + destino + " no Maps pra voce ✅"
        return "Pra onde? Exemplo: Deby, rota de Varginha para Ubatuba passando por Tres Coracoes"
    if "tv" in t:
        teclas = {"home": 3, "inicio da tv": 3, "volta na tv": 4, "voltar na tv": 4, "ok na tv": 66, "confirma na tv": 66, "seta pra cima": 19, "seta pra baixo": 20, "seta pra esquerda": 21, "seta pra direita": 22, "pausa na tv": 127, "play na tv": 126}
        for nome_tecla, codigo in teclas.items():
            if nome_tecla in t:
                r = tv_casa("/tv/tecla", {"tecla": codigo})
                return "Feito na TV 📺" if r.get("ok") else "Nao consegui falar com a TV."
    if "tv" in t or "volume" in t or "canal" in t or "mudo" in t:
        nums = re.findall(r"\d+", t)
        qtd = int(nums[0]) if nums and ("volume" in t or "aumenta" in t or "abaixa" in t) else 1
        if "status" in t or "ta ligada" in t or "esta ligada" in t:
            r = tv_casa("/tv/status")
            return ("TV respondeu no ADB ✅" + ((" Volume dela: " + str(r["volume"])) if r.get("volume") is not None else "")) if r.get("ok") else "TV nao respondeu. Confira ela ligada, no mesmo Wi-Fi e o pareamento ADB."
        if "mudo" in t or "silencia" in t:
            r = tv_casa("/tv/mudo"); return "Mudo enviado pra TV ✅" if r.get("ok") else "Nao consegui falar com a TV. Confira Wi-Fi e pareamento."
        if "desliga" in t or ("liga" in t and "tv" in t):
            r = tv_casa("/tv/ligar"); return "Comando de ligar/desligar enviado pra TV ✅" if r.get("ok") else "Nao consegui falar com a TV. Confira ela na tomada, mesmo Wi-Fi e pareamento."
        if "aumenta" in t or "sobe" in t:
            r = tv_casa("/tv/volume_mais", {"vezes": qtd})
            return ("Volume aumentado " + str(qtd) + "x ✅" + ((" Agora a TV marca " + str(r["volume"])) if r.get("volume") is not None else "")) if r.get("ok") else "Nao consegui falar com a TV, volume nao mudou."
        if "abaixa" in t or "diminui" in t or "desce" in t:
            r = tv_casa("/tv/volume_menos", {"vezes": qtd})
            return ("Volume abaixado " + str(qtd) + "x ✅" + ((" Agora a TV marca " + str(r["volume"])) if r.get("volume") is not None else "")) if r.get("ok") else "Nao consegui falar com a TV, volume nao mudou."
        if "canal" in t and ("mais" in t or "proximo" in t or "sobe" in t):
            r = tv_casa("/tv/canal_mais"); return "Canal pra cima ✅" if r.get("ok") else "Nao consegui falar com a TV."
        if "canal" in t and ("menos" in t or "anterior" in t or "desce" in t):
            r = tv_casa("/tv/canal_menos"); return "Canal pra baixo ✅" if r.get("ok") else "Nao consegui falar com a TV."
        if "canal" in t and nums:
            r = tv_casa("/tv/canal", {"canal": int(nums[0])}); return ("Indo pro canal " + nums[0] + " ✅") if r.get("ok") else "Nao consegui falar com a TV."
        if "canal" in t:
            return "Qual canal? Exemplo: Deby, canal 5 na TV"

    if ("preco" in t or "procura" in t or "pesquisa" in t) and ("comprar" in t or "preco" in t or "produto" in t):
        busca = re.sub(r".*(preco|procura|pesquisa)( do| da| de)? ", "", t).strip(" ?.!") or texto
        chamar_casa("/abrir_nome", {"nome": "chrome"})
        chamar_casa("/abrir_url", {"url": "https://www.google.com/search?tbm=shop&q=" + quote(busca)})
        return "Procurando preco de " + busca + " no celular pra voce ✅"
    if "roteador" in t:
        chamar_casa("/abrir_url", {"url": "http://192.168.1.1"})
        return "Abrindo a pagina do roteador pra voce ✅"
    if "reserva" in t or "reservar" in t:
        chamar_casa("/abrir_nome", {"nome": "chrome"})
        chamar_casa("/abrir_url", {"url": "https://www.google.com/search?q=" + quote(texto + " reserva online")})
        return "Montando sua reserva no celular pra voce ✅"
    for chave, pacote, nome, link in APPS:
        if chave in t:
            r = tv_casa("/abrir", {"app": pacote})
            return "Abrindo o " + nome + " pra voce ✅" if r.get("ok") else "Nao consegui abrir o " + nome + ". A Casa nao respondeu, roda o deby_ligar no Termux."
    if t.startswith("abre ") or t.startswith("abrir ") or " abre o " in t or " abre a " in t:
        nome_app = re.sub(r".*abr(e|ir)( o| a)? ", "", t).strip(" ?.! ")
        if nome_app:
            r = tv_casa("/abrir_nome", {"nome": nome_app})
            return "Abrindo " + nome_app + " pra voce ✅" if r.get("ok") else "Nao achei o app " + nome_app + " no celular."
    if "abasteci" in t or "litros" in t:
        nums = re.findall(r"\d+[.,]?\d*", t)
        if len(nums) >= 2:
            litros = float(nums[0].replace(",", ".")); km = float(nums[1].replace(",", "."))
            salvar_memoria("Abastecimento: " + str(litros) + " litros, " + str(km) + " km")
            return "Anotado! " + str(litros) + " litros, " + str(km) + " km = " + str(round(km / litros, 1)) + " km/l"
    return gemini_responder(texto, numero)
@app.post("/registrar_casa")
async def registrar_casa(request: Request):
    try:
        body = await request.json()
        if body.get("chave") != VERIFY:
            return {"ok": False}
        url = str(body.get("url", "")).strip().rstrip("/")
        if url.startswith("https://"):
            _casa_atual["url"] = url
            print("CASA REGISTRADA:", url)
            return {"ok": True, "casa": url}
    except Exception as e:
        print("registrar erro:", e)
    return {"ok": False}

@app.post("/voz")
async def voz(request: Request):
    try:
        body = await request.json()
        audio = base64.b64decode(body.get("audio", ""))
        texto = transcrever_bytes(audio, body.get("mime", "audio/mp4"))
        print("VOZ BALAO:", texto)
        if not texto:
            return {"ok": False, "texto": "", "resposta": "Nao entendi, fala de novo?"}
        resposta = processar(texto, body.get("numero", "balao"))
        if isinstance(resposta, dict):
            resposta = resposta.get("texto") or resposta.get("resposta") or "Feito!"
        return {"ok": True, "texto": texto, "resposta": str(resposta)}
    except Exception as e:
        print("voz erro:", e)
        return {"ok": False, "texto": "", "resposta": "Deu erro aqui, tenta de novo."}

@app.get("/")
def home():
    return {"status": "Deby on"}
@app.get("/webhook")
async def verificar(request: Request):
    q = dict(request.query_params)
    if q.get("hub.verify_token") == VERIFY:
        return PlainTextResponse(q.get("hub.challenge", ""))
    return PlainTextResponse("erro", status_code=403)
@app.post("/webhook")
async def receber(request: Request):
    try:
        body = await request.json()
    except Exception:
        return {"ok": True}
    try:
        value = body.get("entry", [{}])[0].get("changes", [{}])[0].get("value", {})
        msgs = value.get("messages", [])
        if not msgs:
            return {"ok": True}
        m = msgs[0]
        mid = m.get("id", "")
        if mid in _vistos:
            return {"ok": True}
        _vistos.add(mid)
        numero = m.get("from", "")
        texto = ""
        entrada = "audio" if m.get("type") in ("audio", "voice") else "texto"
        if m.get("type") == "text":
            texto = m.get("text", {}).get("body", "")
        elif m.get("type") in ("audio", "voice"):
            texto = transcrever_audio(m.get("audio", {}).get("id", ""))
            print("AUDIO TRANSCRITO:", texto)
        if not texto:
            return {"ok": True}
        responder(numero, processar(texto, numero), entrada)
        return {"ok": True}
    except Exception as e:
        print("webhook erro:", e)
        return {"ok": True}
