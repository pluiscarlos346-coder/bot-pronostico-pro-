import json
import urllib.request

BASE = "".join([
    "https://",
    "www.thesports",
    "://db.com"
])

LIGAS = {
    "Premier League": "4328",
    "La Liga": "4335",
    "Serie A": "4332",
    "Bundesliga": "4331"
}

def ejecutar_bot():
    picks_generados = []
    contador_id = 100

    for nombre_liga, id_liga in LIGAS.items():
        try:
            url_past = BASE + f"eventspastleague.php?id={id_liga}"
            req_p = urllib.request.urlopen(url_past, timeout=10)
            pasados = json.loads(req_p.read().decode('utf-8')).get('events') or []

            url_next = BASE + f"eventsnextleague.php?id={id_liga}"
            req_n = urllib.request.urlopen(url_next, timeout=10)
            proximos = json.loads(req_n.read().decode('utf-8')).get('events') or []
        except Exception:
            continue

        historial = {}
        for m in pasados:
            eq1, eq2 = m.get('strHomeTeam'), m.get('strAwayTeam')
            g1, g2 = m.get('intHomeScore'), m.get('intAwayScore')
            if g1 is not None and g2 is not None:
                over25 = 1 if (int(g1) + int(g2)) >= 3 else 0
                historial.setdefault(eq1, []).append(over25)
                historial.setdefault(eq2, []).append(over25)

        for p in proximos[:5]:
            eq1, eq2 = p.get('strHomeTeam'), p.get('strAwayTeam')
            combinado = historial.get(eq1, [])[-5:] + historial.get(eq2, [])[-5:]
            total = len(combinado)

            if total >= 2:
                aciertos = sum(combinado)
                pct = aciertos / total
                r5 = round(pct * 5)
                r10 = round(pct * 10)
                r20 = round(pct * 20)

                picks_generados.append({
                    "id": contador_id,
                    "nombre": f"{eq1} vs {eq2}",
                    "partido": f"{nombre_liga} • {p.get('dateEvent', '')}",
                    "mercado": "+2.5 Goles (Bot)",
                    "cuota": 1.85,
                    "r5": min(r5, 5),
                    "r10": min(r10, 10),
                    "r20": min(r20, 20),
                    "estado": "pendiente"
                })
                contador_id += 1

    with open("picks.json", "w", encoding="utf-8") as f:
        json.dump(picks_generados, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    ejecutar_bot()
    
