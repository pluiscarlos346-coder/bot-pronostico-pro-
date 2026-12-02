import json
import urllib.request

BASE = "".join([
    "https://",
    "raw.github",
    "usercontent",
    ".com/",
    "openfootball/football.json/",
    "master/2026-27/"
])

LIGAS = {
    "Premier League": BASE + "en.1.json",
    "La Liga": BASE + "es.1.json",
    "Serie A": BASE + "it.1.json"
}

def ejecutar_bot():
    picks_generados = []
    contador_id = 100

    for nombre_liga, url in LIGAS.items():
        try:
            req = urllib.request.urlopen(url)
            data = json.loads(req.read().decode('utf-8'))
            partidos = data.get('matches', [])
        except Exception:
            continue

        historial = {}
        proximos = []

        for m in partidos:
            eq1 = m['team1']
            eq2 = m['team2']
            score = m.get('score', {}).get('ft')

            if score:
                total_goles = score[0] + score[1]
                over25 = 1 if total_goles >= 3 else 0
                historial.setdefault(eq1, []).append(over25)
                historial.setdefault(eq2, []).append(over25)
            else:
                if len(proximos) < 6:
                    proximos.append(m)

        for p in proximos:
            eq1, eq2 = p['team1'], p['team2']
            combinado = historial.get(eq1, [])[-10:] + historial.get(eq2, [])[-10:]

            if len(combinado) >= 5:
                r5 = sum(combinado[-5:])
                r10 = sum(combinado[-10:])
                r20 = sum(combinado[-20:]) if len(combinado) >= 20 else r10 * 2

                picks_generados.append({
                    "id": contador_id,
                    "nombre": f"{eq1} vs {eq2}",
                    "partido": f"{nombre_liga} • {p.get('date', 'Próximo')}",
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
