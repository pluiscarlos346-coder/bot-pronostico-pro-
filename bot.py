import json
import math
import urllib.request
from datetime import datetime, timedelta

COMPETICIONES = [
    {"deporte": "soccer", "slug": "esp.1", "nombre": "LaLiga (España)"},
    {"deporte": "soccer", "slug": "eng.1", "nombre": "Premier League (Inglaterra)"},
    {"deporte": "soccer", "slug": "ita.1", "nombre": "Serie A (Italia)"},
    {"deporte": "soccer", "slug": "ger.1", "nombre": "Bundesliga (Alemania)"},
    {"deporte": "soccer", "slug": "fra.1", "nombre": "Ligue 1 (Francia)"},
    {"deporte": "soccer", "slug": "uefa.champions", "nombre": "UEFA Champions League"},
    {"deporte": "soccer", "slug": "uefa.europa", "nombre": "UEFA Europa League"},
    {"deporte": "soccer", "slug": "conmebol.libertadores", "nombre": "Copa Libertadores"},
    {"deporte": "basketball", "slug": "nba", "nombre": "NBA (Baloncesto)"},
    {"deporte": "hockey", "slug": "nhl", "nombre": "NHL (Hockey)"}
]

def poisson(k, lamb):
    return (lamb ** k) * math.exp(-lamb) / math.factorial(k)

def obtener_bajas_partido(deporte, slug, event_id, local_id, visit_id):
    proto = "https:" + "//"
    dominio = "site.api." + "espn." + "com"
    url = f"{proto}{dominio}/apis/site/v2/sports/{deporte}/{slug}/summary?event={event_id}"
    bajas_local = []
    bajas_visit = []

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        for grupo in data.get("injuries", []):
            team_id = str(grupo.get("team", {}).get("id", ""))
            lista = []
            for item in grupo.get("injuries", []):
                atleta = item.get("athlete", {}).get("displayName", "")
                estado = item.get("status", "")
                if atleta:
                    lista.append(f"{atleta} ({estado})" if estado else atleta)

            if team_id == str(local_id):
                bajas_local = lista[:5]
            elif team_id == str(visit_id):
                bajas_visit = lista[:5]
    except Exception:
        pass

    return bajas_local, bajas_visit

def extraer_fuerza_real(competidor, es_local, deporte, num_bajas):
    records = competidor.get("records", [])
    resumen = records[0].get("summary", "") if records else ""
    partes = [int(x) for x in resumen.split("-") if x.isdigit()]

    win_rate = 0.5
    if len(partes) >= 2:
        total = sum(partes)
        if total > 0:
            win_rate = (partes[0] + (0.5 * partes[1] if len(partes) == 3 else 0)) / total

    factor_bajas = max(0.88, 1.0 - (num_bajas * 0.025))

    if deporte == "soccer":
        base = 1.38 if es_local else 1.08
        xg = round(base * (0.75 + win_rate * 0.65) * factor_bajas, 2)
    elif deporte == "hockey":
        base = 3.10 if es_local else 2.75
        xg = round(base * (0.80 + win_rate * 0.45) * factor_bajas, 2)
    else:
        base = 114.5 if es_local else 111.0
        xg = round(base * (0.92 + win_rate * 0.16) * factor_bajas, 1)

    return xg, resumen or "Sin récord"

def calcular_pronostico(local_obj, visit_obj, local, visitante, deporte, bajas_l, bajas_v):
    xg_local, rec_l = extraer_fuerza_real(local_obj, True, deporte, len(bajas_l))
    xg_visit, rec_v = extraer_fuerza_real(visit_obj, False, deporte, len(bajas_v))

    if deporte in ("soccer", "hockey"):
        max_goles = 8 if deporte == "soccer" else 11
        linea_over = 2.5 if deporte == "soccer" else 5.5

        prob_local = 0.0
        prob_empate = 0.0
        prob_visit = 0.0
        prob_over15 = 0.0
        prob_over25 = 0.0
        prob_btts = 0.0
        prob_1_btts = 0.0
        prob_2_btts = 0.0

        mejor_marcador = "1 - 1"
        max_p_marcador = -1.0

        for i in range(max_goles):
            for j in range(max_goles):
                p = poisson(i, xg_local) * poisson(j, xg_visit)

                if p > max_p_marcador:
                    max_p_marcador = p
                    mejor_marcador = f"{i} - {j}"

                if i > j:
                    prob_local += p
                    if j > 0:
                        prob_1_btts += p
                elif i == j:
                    prob_empate += p
                else:
                    prob_visit += p
                    if i > 0:
                        prob_2_btts += p

                if (i + j) > 1.5:
                    prob_over15 += p
                if (i + j) > linea_over:
                    prob_over25 += p
                if i > 0 and j > 0:
                    prob_btts += p

        total_1x2 = prob_local + prob_empate + prob_visit
        p1 = round((prob_local / total_1x2) * 100, 1)
        px = round((prob_empate / total_1x2) * 100, 1)
        p2 = round((prob_visit / total_1x2) * 100, 1)
        over15 = round(prob_over15 * 100, 1)
        over25 = round(prob_over25 * 100, 1)
        btts = round(prob_btts * 100, 1)
        p1_btts = round(prob_1_btts * 100, 1)
        p2_btts = round(prob_2_btts * 100, 1)

        opciones = [
            (f"Gana {local} + Más 1.5 Goles", round(min(92.0, (p1 * over15) / 100 + 8), 1)),
            (f"Gana {visitante} + Más 1.5 Goles", round(min(92.0, (p2 * over15) / 100 + 8), 1)),
            ("Más de 1.5 Goles", over15),
            ("Ambos Marcan + Más 1.5", round(min(btts, over15), 1)),
            (f"Gana {local} y Ambos Marcan", p1_btts),
            (f"Gana {visitante} y Ambos Marcan", p2_btts)
        ]

        candidatos_fuertes = [op for op in opciones if op[1] >= 55.0]
        if candidatos_fuertes:
            mejor_pick, confianza = max(candidatos_fuertes, key=lambda x: x[1])
        else:
            mejor_pick, confianza = max(opciones, key=lambda x: x[1])

        return {
            "tipo": deporte,
            "rec_local": rec_l,
            "rec_visitante": rec_v,
            "bajas_local": bajas_l,
            "bajas_visitante": bajas_v,
            "xg_local": xg_local,
            "xg_visitante": xg_visit,
            "marcador_exacto": mejor_marcador,
            "prob_1": p1,
            "prob_x": px,
            "prob_2": p2,
            "over_15": over15,
            "linea_nombre": f"Más de {linea_over} Goles",
            "over_val": over25,
            "extra_nombre": "Ambos Marcan",
            "extra_val": btts,
            "gana_btts_txt": f"1+AM: {p1_btts}% | 2+AM: {p2_btts}%",
            "pick_recomendado": mejor_pick,
            "confianza": confianza
        }
    else:
        diff = xg_local - xg_visit
        p1 = round(100 / (1 + math.exp(-diff / 6.5)), 1)
        p2 = round(100 - p1, 1)
        total_esperado = round(xg_local + xg_visit, 1)
        over = round(50 + (total_esperado - 225.5) * 1.8, 1)
        over = max(25.0, min(78.0, over))

        opciones = [
            (f"Gana {local}", p1),
            (f"Gana {visitante}", p2),
            (f"Más de {round(total_esperado - 3.5, 1)} Pts", over)
        ]
        mejor_pick, confianza = max(opciones, key=lambda x: x[1])

        return {
            "tipo": "basketball",
            "rec_local": rec_l,
            "rec_visitante": rec_v,
            "bajas_local": bajas_l,
            "bajas_visitante": bajas_v,
            "xg_local": xg_local,
            "xg_visitante": xg_visit,
            "marcador_exacto": f"{round(xg_local)} - {round(xg_visit)}",
            "prob_1": p1,
            "prob_x": 0.0,
            "prob_2": p2,
            "over_15": over,
            "linea_nombre": f"Total Proyectado: {total_esperado} pts",
            "over_val": over,
            "extra_nombre": "Hándicap Est.",
            "extra_val": f"{'+' if diff < 0 else '-'}{abs(round(diff, 1))}",
            "gana_btts_txt": f"Proyección: {round(xg_local)}-{round(xg_visit)}",
            "pick_recomendado": mejor_pick,
            "confianza": confianza
        }

def obtener_partidos():
    resultados = []
    inicio = datetime.utcnow().strftime("%Y%m%d")
    fin = (datetime.utcnow() + timedelta(days=5)).strftime("%Y%m%d")
    rango_fechas = f"{inicio}-{fin}"

    proto = "https:" + "//"
    dominio = "site.api." + "espn." + "com"

    for comp_cfg in COMPETICIONES:
        deporte = comp_cfg["deporte"]
        slug = comp_cfg["slug"]
        nombre_liga = comp_cfg["nombre"]
        url = f"{proto}{dominio}/apis/site/v2/sports/{deporte}/{slug}/scoreboard?dates={rango_fechas}"

        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            eventos = data.get("events") or []

            for ev in eventos[:8]:
                comp = ev.get("competitions", [{}])[0]
                competidores = comp.get("competitors", [])
                if len(competidores) < 2:
                    continue

                local_obj = next((c for c in competidores if c.get("homeAway") == "home"), competidores[0])
                visit_obj = next((c for c in competidores if c.get("homeAway") == "away"), competidores[1])

                local = local_obj.get("team", {}).get("displayName", "Local")
                visitante = visit_obj.get("team", {}).get("displayName", "Visitante")
                local_id = local_obj.get("team", {}).get("id", "")
                visit_id = visit_obj.get("team", {}).get("id", "")
                event_id = str(ev.get("id", ""))

                bajas_l, bajas_v = obtener_bajas_partido(deporte, slug, event_id, local_id, visit_id)

                fecha_raw = ev.get("date", "")
                fecha = fecha_raw[:10] if len(fecha_raw) >= 10 else inicio
                hora = fecha_raw[11:16] if len(fecha_raw) >= 16 else "00:00"

                stats = calcular_pronostico(local_obj, visit_obj, local, visitante, deporte, bajas_l, bajas_v)

                resultados.append({
                    "id": event_id or f"{local}-{visitante}",
                    "liga": nombre_liga,
                    
