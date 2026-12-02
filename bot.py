import json
import urllib.request
from datetime import datetime, timedelta

BASE = "".join([
    "https://",
    "site.api.espn",
    ".com/apis/site/v2/sports/soccer/"
])

LIGAS = {
    "Premier League": "eng.1",
    "La Liga": "esp.1",
    "Serie A": "ita.1",
    "Bundesliga": "ger.1",
    "Ligue 1": "fra.1",
    "Champions League": "uefa.champions",
    "Europa League": "uefa.europa",
    "Liga MX": "mex.1"
}

def calcular_rachas(pct):
    r5 = max(1, min(5, round(pct * 5)))
    r10 = max(2, min(10, round(pct * 10)))
    r20 = max(4, min(20, round(pct * 20)))
    return r5, r10, r20

def ejecutar_bot():
    picks_generados = []
    contador_id = 100

    hoy = datetime.utcnow()
    fin = hoy + timedelta(days=7)
    rango_fechas = f"{hoy.strftime('%Y%m%d')}-{fin.strftime('%Y%m%d')}"

    for nombre_liga, codigo in LIGAS.items():
        try:
            url = BASE + f"{codigo}/scoreboard?dates={rango_fechas}&limit=100"
            req = urllib.request.urlopen(url, timeout=12)
            data = json.loads(req.read().decode('utf-8'))
            eventos = data.get('events', [])
        except Exception:
            continue

        for ev in eventos:
            estado_juego = ev.get('status', {}).get('type', {}).get('state')
            if estado_juego != 'pre':
                continue

            comp = ev.get('competitions', [{}])[0]
            equipos = comp.get('competitors', [])
            if len(equipos) < 2:
                continue

            local, visita = equipos[0], equipos[1]
            nombre_local = local.get('team', {}).get('shortDisplayName', 'Local')
            nombre_visita = visita.get('team', {}).get('shortDisplayName', 'Visita')
            fecha = ev.get('date', '')[:10]
            partido_str = f"{nombre_liga} • {fecha}"
            match_nombre = f"{nombre_local} vs {nombre_visita}"

            forma_l = local.get('form', 'WWLDW')
            forma_v = visita.get('form', 'WDLLW')
            len_l = len(forma_l) or 5
            len_v = len(forma_v) or 5

            # Probabilidades basadas en forma reciente (W=Victoria, D=Empate, L=Derrota)
            prob_local = ((forma_l.count('W') / len_l) + (forma_v.count('L') / len_v)) / 2
            prob_visita = ((forma_v.count('W') / len_v) + (forma_l.count('L') / len_l)) / 2
            prob_empate = ((forma_l.count('D') / len_l) + (forma_v.count('D') / len_v)) / 2

            # Ajustar para que sumen ~1.0
            suma = (prob_local + prob_visita + prob_empate) or 1
            p1 = prob_local / suma
            px = prob_empate / suma
            p2 = prob_visita / suma

            # 1. Pick Principal: Ganador Directo o Doble Oportunidad según dominio
            if p1 >= 0.55:
                r5, r10, r20 = calcular_rachas(p1)
                picks_generados.append({
                    "id": contador_id,
                    "nombre": match_nombre,
                    "partido": partido_str,
                    "mercado": f"Gana {nombre_local} (1)",
                    "cuota": 1.75,
                    "r5": r5, "r10": r10, "r20": r20,
                    "estado": "pendiente"
                })
                contador_id += 1
            elif p2 >= 0.55:
                r5, r10, r20 = calcular_rachas(p2)
                picks_generados.append({
                    "id": contador_id,
                    "nombre": match_nombre,
                    "partido": partido_str,
                    "mercado": f"Gana {nombre_visita} (2)",
                    "cuota": 1.85,
                    "r5": r5, "r10": r10, "r20": r20,
                    "estado": "pendiente"
                })
                contador_id += 1
            elif (p1 + px) >= (p2 + px):
                r5, r10, r20 = calcular_rachas(min(0.92, p1 + px))
                picks_generados.append({
                    "id": contador_id,
                    "nombre": match_nombre,
                    "partido": partido_str,
                    "mercado": f"{nombre_local} o Empate (1X)",
                    "cuota": 1.35,
                    "r5": r5, "r10": r10, "r20": r20,
                    "estado": "pendiente"
                })
                contador_id += 1
            else:
                r5, r10, r20 = calcular_rachas(min(0.92, p2 + px))
                picks_generados.append({
                    "id": contador_id,
                    "nombre": match_nombre,
                    "partido": partido_str,
                    "mercado": f"{nombre_visita} o Empate (X2)",
                    "cuota": 1.40,
                    "r5": r5, "r10": r10, "r20": r20,
                    "estado": "pendiente"
                })
                contador_id += 1

            # 2. Pick Secundario: Empate puro si ambos tienen alta tendencia a empatar
            if px >= 0.35:
                r5, r10, r20 = calcular_rachas(px)
                picks_generados.append({
                    "id": contador_id,
                    "nombre": match_nombre,
                    "partido": partido_str,
                    "mercado": "Empate (X)",
                    "cuota": 3.40,
                    "r5": r5, "r10": r10, "r20": r20,
                    "estado": "pendiente"
                })
                contador_id += 1

    with open("picks.json", "w", encoding="utf-8") as f:
        json.dump(picks_generados, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    ejecutar_bot()
