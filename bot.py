import json
import math
import urllib.request
from datetime import datetime, timedelta

BASE = "".join([
    "https://",
    "site.api.espn",
    ".com/apis/"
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

def poisson(k, lamb):
    if lamb <= 0:
        return 1.0 if k == 0 else 0.0
    return (math.exp(-lamb) * (lamb ** k)) / math.factorial(k)

def obtener_promedios_goles(codigo):
    stats_equipos = {}
    url = BASE + f"v2/sports/soccer/{codigo}/standings"
    try:
        req = urllib.request.urlopen(url, timeout=12)
        data = json.loads(req.read().decode('utf-8'))
        grupos = data.get('children', [])
        for g in grupos:
            entradas = g.get('standings', {}).get('entries', [])
            for ent in entradas:
                nombre = ent.get('team', {}).get('shortDisplayName', '')
                pj, gf, ga = 0, 0, 0
                for st in ent.get('stats', []):
                    n = st.get('name')
                    val = float(st.get('value', 0))
                    if n == 'gamesPlayed': pj = val
                    elif n == 'pointsFor': gf = val
                    elif n == 'pointsAgainst': ga = val
                if pj > 0 and nombre:
                    stats_equipos[nombre] = {
                        "gf": round(gf / pj, 2),
                        "ga": round(ga / pj, 2)
                    }
    except Exception:
        pass
    return stats_equipos

def ejecutar_bot():
    partidos_calculados = []
    contador_id = 1

    hoy = datetime.utcnow()
    fin = hoy + timedelta(days=7)
    rango_fechas = f"{hoy.strftime('%Y%m%d')}-{fin.strftime('%Y%m%d')}"

    for nombre_liga, codigo in LIGAS.items():
        promedios = obtener_promedios_goles(codigo)
        try:
            url_cal = BASE + f"site/v2/sports/soccer/{codigo}/scoreboard?dates={rango_fechas}&limit=100"
            req = urllib.request.urlopen(url_cal, timeout=12)
            data = json.loads(req.read().decode('utf-8'))
            eventos = data.get('events', [])
        except Exception:
            continue

        for ev in eventos:
            estado = ev.get('status', {}).get('type', {}).get('state')
            if estado != 'pre':
                continue

            comp = ev.get('competitions', [{}])[0]
            equipos = comp.get('competitors', [])
            if len(equipos) < 2:
                continue

            local, visita = equipos[0], equipos[1]
            nom_l = local.get('team', {}).get('shortDisplayName', 'Local')
            nom_v = visita.get('team', {}).get('shortDisplayName', 'Visita')

            # GF y GA reales de la tabla (o media estándar 1.35 / 1.25 si es inicio de copa)
            st_l = promedios.get(nom_l, {"gf": 1.40, "ga": 1.20})
            st_v = promedios.get(nom_v, {"gf": 1.30, "ga": 1.30})

            # Cálculo de goles esperados (Poisson)
            xg_l = round(((st_l["gf"] + st_v["ga"]) / 2) * 1.08, 2)  # +8% factor localía
            xg_v = round((st_v["gf"] + st_l["ga"]) / 2, 2)
            xg_total = round(xg_l + xg_v, 2)

            p1, px, p2, btts, over25 = 0.0, 0.0, 0.0, 0.0, 0.0
            mejor_prob = -1.0
            marcador_prob = "1 - 1"

            for gl in range(7):
                for gv in range(7):
                    prob_marc = poisson(gl, xg_l) * poisson(gv, xg_v)
                    if prob_marc > mejor_prob:
                        mejor_prob = prob_marc
                        marcador_prob = f"{gl} - {gv}"
                    if gl > gv: p1 += prob_marc
                    elif gl == gv: px += prob_marc
                    else: p2 += prob_marc
                    if gl > 0 and gv > 0: btts += prob_marc
                    if (gl + gv) >= 3: over25 += prob_marc

            p1_pct = round(p1 * 100)
            px_pct = round(px * 100)
            p2_pct = round(p2 * 100)
            btts_pct = round(btts * 100)
            o25_pct = round(over25 * 100)
            do_1x = p1_pct + px_pct
            do_x2 = p2_pct + px_pct

            # Pick principal recomendado
            if p1_pct >= 55:
                pick = f"Victoria {nom_l} (1)"
                prob_pick = p1_pct
            elif p2_pct >= 55:
                pick = f"Victoria {nom_v} (2)"
                prob_pick = p2_pct
            elif do_1x >= do_x2:
                pick = f"{nom_l} o Empate (1X)"
                prob_pick = do_1x
            else:
                pick = f"{nom_v} o Empate (X2)"
                prob_pick = do_x2

            partidos_calculados.append({
                "id": contador_id,
                "liga": nombre_liga,
                "fecha": ev.get('date', '')[:10],
                "local": nom_l,
                "visita": nom_v,
                "gf_l": st_l["gf"], "ga_l": st_l["ga"],
                "gf_v": st_v["gf"], "ga_v": st_v["ga"],
                "xg_l": xg_l, "xg_v": xg_v, "xg_total": xg_total,
                "marcador": marcador_prob,
                "p1": p1_pct, "px": px_pct, "p2": p2_pct,
                "do_1x": do_1x, "do_x2": do_x2,
                "btts": btts_pct, "over25": o25_pct,
                "pick": pick,
                "prob_pick": prob_pick,
                "cuota_casa": 1.65,
                "estado": "pendiente"
            })
            contador_id += 1

    with open("picks.json", "w", encoding="utf-8") as f:
        json.dump(partidos_calculados, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    ejecutar_bot()
                
