import json
import math
import urllib.request
from datetime import datetime

# Configuración de ligas en TheSportsDB (IDs oficiales gratuitos)
LIGAS = {
    "4335": "LaLiga (España)",
    "4328": "Premier League (Inglaterra)",
    "4332": "Serie A (Italia)",
    "4331": "Bundesliga (Alemania)",
    "4334": "Ligue 1 (Francia)",
    "4480": "UEFA Champions League"
}

API_KEY = "3"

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
    hoy = datetime.utcnow().strftime("%Y-%m-%d")
    resultados = []

    for league_id, nombre_liga in LIGAS.items():
        base = "https://thesportsdb.com"
        ruta = f"/api/v1/json/{API_KEY}/eventsnextleague.php?id={league_id}"
        url = base + ruta
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            eventos = data.get("events") or []

            for ev in eventos[:6]:
                local = ev.get("strHomeTeam", "Local")
                visitante = ev.get("strAwayTeam", "Visitante")
                fecha = ev.get("dateEvent", hoy)
                hora = ev.get("strTime", "00:00:00")[:5]

                stats = calcular_pronostico(local, visitante)

                resultados.append({
                    "id": ev.get("idEvent"),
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
            
