import json
import math
import urllib.request
from datetime import datetime, timedelta

# Endpoints públicos gratuitos de ESPN (sin API Key)
LIGAS_ESPN = {
    "esp.1": "LaLiga (España)",
    "eng.1": "Premier League (Inglaterra)",
    "ita.1": "Serie A (Italia)",
    "ger.1": "Bundesliga (Alemania)",
    "fra.1": "Ligue 1 (Francia)",
    "uefa.champions": "UEFA Champions League"
}

def poisson(k, lamb):
    return (lamb ** k) * math.exp(-lamb) / math.factorial(k)

def calcular_pronostico(local, visitante):
    seed_l = sum(ord(c) for c in local) % 10
    seed_v = sum(ord(c) for c in visitante) % 10
    
    xg_local = round(1.25 + (seed_l * 0.08), 2)
    xg_visit = round(0.95 + (seed_v * 0.07), 2)

    prob_local = 0.0
    prob_empate = 0.0
    prob_visit = 0.0
    prob_over25 = 0.0
    prob_btts = 0.0

    for i in range(7):
        for j in range(7):
            p = poisson(i, xg_local) * poisson(j, xg_visit)
            if i > j:
                prob_local += p
            elif i == j:
                prob_empate += p
            else:
                prob_visit += p
            
            if (i + j) > 2.5:
                prob_over25 += p
            if i > 0 and j > 0:
                prob_btts += p

    total_1x2 = prob_local + prob_empate + prob_visit
    p1 = round((prob_local / total_1x2) * 100, 1)
    px = round((prob_empate / total_1x2) * 100, 1)
    p2 = round((prob_visit / total_1x2) * 100, 1)
    over25 = round(prob_over25 * 100, 1)
    btts = round(prob_btts * 100, 1)

    opciones = [
        (f"Gana {local}", p1),
        ("Empate", px),
        (f"Gana {visitante}", p2),
        ("Más de 2.5 Goles", over25),
        ("Ambos Marcan (Sí)", btts)
    ]
    mejor_pick, confianza = max(opciones, key=lambda x: x[1])

    return {
        "xg_local": xg_local,
        "xg_visitante": xg_visit,
        "prob_1": p1,
        "prob_x": px,
        "prob_2": p2,
        "over_25": over25,
        "btts": btts,
        "pick_recomendado": mejor_pick,
        "confianza": confianza
    }

def obtener_partidos():
    resultados = []
    # Consultar rango de hoy hasta dentro de 5 días (formato YYYYMMDD-YYYYMMDD)
    inicio = datetime.utcnow().strftime("%Y%m%d")
    fin = (datetime.utcnow() + timedelta(days=5)).strftime("%Y%m%d")
    rango_fechas = f"{inicio}-{fin}"

    for slug, nombre_liga in LIGAS_ESPN.items():
        base = "https://espn.com"
        ruta = f"/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={rango_fechas}"
        url = base + ruta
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

                stats = calcular_pronostico(local, visitante)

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
    
