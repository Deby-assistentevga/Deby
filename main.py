# --- VOZ: escolhe como ela responde ---
if "responde por voz" in t or "responder por voz" in t or "fala comigo" in t:
    _memoria["modo_voz"] = True
    return "Fechou! Agora vou responder por voz 🎙️"
if "responde por texto" in t or "responder por texto" in t or "só texto" in t:
    _memoria["modo_voz"] = False
    return "Fechou! Agora vou responder só por texto ✍️"

# --- TUDO QUE TIVER DIREITO ---
if "youtube" in t:
    chamar_casa("/youtube", {})
    return "Prontinho, abrindo o YouTube! ▶️"
if "netflix" in t:
    chamar_casa("/netflix", {})
    return "Prontinho, abrindo a Netflix! 🍿"
if "disney" in t:
    chamar_casa("/disney", {})
    return "Prontinho, abrindo o Disney+! ✨"
if "【entity-prime video¦canonical_name=Prime Video】" in t or "prime" in t:
    chamar_casa("/prime", {})
    return "Prontinho, abrindo o 【entity-Prime Video¦canonical_name=Prime Video】! 🎬"

# --- MAPS JÁ NO DESTINO ---
if "abre o maps" in t or "abrir o maps" in t or "abre o mapa" in t:
    destino = "Ubatuba"
    if " pra " in t:
        destino = t.split(" pra ")[-1].strip()
    elif " para " in t:
        destino = t.split(" para ")[-1].strip()
    elif " daqui a " in t:
        destino = t.split("daqui a")[-1].strip()
    for lixo in ["de carro", "?", "por favor"]:
        destino = destino.replace(lixo, "").strip()
    chamar_casa("/maps", {"destino": destino, "origem": "Varginha"})
    return f"Bora! Já abri o Maps de Varginha pra {destino} pra você! 🗺️"
