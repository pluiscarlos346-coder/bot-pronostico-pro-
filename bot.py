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

def extraer_fuerza_real(competidor, es_local, deporte):
    # Extraer récord real de ESPN (ej. "10-2-3" -> ganados, empates, perdidos)
    records = competidor.get("records", [])
    resumen = records[0].get("summary", "") if records else ""
    partes = [int(x) for x in resumen.split("-") if x.isdigit()]

    win_rate = 0.5
    if len(partes) >= 2:
        total = sum(partes)
        if total > 0:
            win_rate = (partes[0] + (0.5 * partes[1] if len(partes) == 3 else 0)) / total

    # Ajuste base por deporte y localía usando el rendimiento real
    if deporte == "soccer":
        base = 1.35 if es_local else 1.05
        xg = round(base * (0.75 + win_rate * 0.65), 2)
    elif deporte == "hockey":
        base = 3.10 if es_local else 2.75
        xg = round(base * (0.80 + win_rate * 0.45), 2)
    else:  # basketball (NBA)
        base = 114.5 if es_local else 111.0
        xg = round(base * (0.92 + win_rate * 0.16), 1)

    return xg, resumen or "Sin récord"

def calcular_pronostico(local_obj, visit_obj, local, visitante, deporte):
    xg_local, rec_l = extraer_fuerza_real(local_obj, True, deporte)
    xg_visit, rec_v = extraer_fuerza_real(visit_obj, False, deporte)

    if deporte in ("soccer", "hockey"):
        max_goles = 8 if deporte == "soccer" else 11
        linea_over = 2.5 if deporte == "soccer" else 5.5

        prob_local = 0.0
        prob_empate = 0.0
        prob_visit = 0.0
        prob_over = 0.0
        prob_btts = 0.0

        for i in range(max_goles):
            for j in range(max_goles):
                p = poisson(i, xg_local) * poisson(j, xg_visit)
                if i > j:
                    prob_local += p
                elif i == j:
                    prob_empate += p
                else:
                    prob_visit += p

                if (i + j) > linea_over:
                    prob_over += p
                if i > 0 and j > 0:
                    prob_btts += p

        total_1x2 = prob_local + prob_empate + prob_visit
        p1 = round((prob_local / total_1x2) * 100, 1)
        px = round((prob_empate / total_1x2) * 100, 1)
        p2 = round((prob_visit / total_1x2) * 100, 1)
        over = round(prob_over * 100, 1)
        btts = round(prob_btts * 100, 1)

        opciones = [
            (f"Gana {local}", p1),
            (f"Gana {visitante}", p2),
            (f"Más de {linea_over} Goles", over)
        ]
        if deporte == "soccer":
            opciones.append(("Ambos Marcan (Sí)", btts))

        mejor_pick, confianza = max(opciones, key=lambda x: x[1])

        return {
            "tipo": deporte,
            "rec_local": rec_l,
            "rec_visitante": rec_v,
            "xg_local": xg_local,
            "xg_visitante": xg_visit,
            "prob_1": p1,
            "prob_x": px,
            "prob_2": p2,
            "linea_nombre": f"Más de {linea_over} Goles",
            "over_val": over,
            "extra_nombre": "Ambos Marcan" if deporte == "soccer" else "Doble Oportunidad 1X",
            "extra_val": btts if deporte == "soccer" else round(p1 + px, 1),
            "pick_recomendado": mejor_pick,
            "confianza": confianza
        }
    else:
        # Modelo normal para baloncesto (NBA)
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
            "xg_local": xg_local,
            "xg_visitante": xg_visit,
            "prob_1": p1,
            "prob_x": 0.0,
            "prob_2": p2,
            "linea_nombre": f"Total Proyectado: {total_esperado} pts",
            "over_val": over,
            "extra_nombre": "Hándicap Est.",
            "extra_val": f"{'+' if diff < 0 else '-'}{abs(round(diff, 1))}",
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

                fecha_raw = ev.get("date", "")
                fecha = fecha_raw[:10] if len(fecha_raw) >= 10 else inicio
                hora = fecha_raw[11:16] if len(fecha_raw) >= 16 else "00:00"

                stats = calcular_pronostico(local_obj, visit_obj, local, visitante, deporte)

                resultados.append({
                    "id": str(ev.get("id", f"{local}-{visitante}")),
                    "liga": nombre_liga,
                    "fecha": fecha,
                    "hora": hora,
                    "local": local,
                    "visitante": visitante,
                    "stats": stats
                })
        except Exception as e:
            print(f"Error consultando {nombre_liga}: {e}")

    salida = {
        "actualizado": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
        "total_partidos": len(resultados),
        "partidos": resultados
    }

    with open("picks.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)

    print(f"Proceso completado. {len(resultados)} partidos guardados en picks.json.")

if __name__ == "__main__":
    obtener_partidos()
        
