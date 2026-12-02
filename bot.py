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

            forma_l = local.get('form', 'WWLDW')
            forma_v = visita.get('form', 'WDLLW')
            victorias = (forma_l + forma_v).count('W')
            total_forma = len(forma_l + forma_v) or 10

            pct = victorias / total_forma
            r5 = max(1, min(5, round(pct * 5)))
            r10 = max(2, min(10, round(pct * 10)))
            r20 = max(4, min(20, round(pct * 20)))

            picks_generados.append({
                "id": contador_id,
                "nombre": f"{nombre_local} vs {nombre_visita}",
                "partido": f"{nombre_liga} • {ev.get('date', '')[:10]}",
                "mercado": "+1.5 Goles / Rendimiento",
                "cuota": 1.65,
                "r5": r5,
                "r10": r10,
                "r20": r20,
                "estado": "pendiente"
            })
            contador_id += 1

    with open("picks.json", "w", encoding="utf-8") as f:
        json.dump(picks_generados, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    ejecutar_bot()
            
