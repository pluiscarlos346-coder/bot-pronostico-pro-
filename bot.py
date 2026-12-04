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

HOST_API = "https://" + chr(115)+chr(105)+chr(116)+chr(101)+"."+chr(97)+chr(112)+chr(105)+"."+chr(101)+chr(115)+chr(112)+chr(110)+"."+chr(99)+chr(111)+chr(109)

def poisson(k, lamb):
    return (lamb ** k) * math.exp(-lamb) / math.factorial(k)

def obtener_tabla_liga(deporte, slug):
    url = f"{HOST_API}/apis/v2/sports/{deporte}/{slug}/standings"
    tabla = {}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for grupo in data.get("children", []):
            for entrada in grupo.get("standings", {}).get("entries", []):
                tid = str(entrada.get("team", {}).get("id", ""))
                stats_map = {}
                for st in entrada.get("stats", []):
                    stats_map[st.get("name", "")] = float(st.get("value", 0))
                pj = stats_map.get("gamesPlayed", 0)
                gf = stats_map.get("pointsFor", 0)
                ga = stats_map.get("pointsAgainst", 0)
                pts = stats_map.get("points", 0)
                if tid and pj > 0:
                    tabla[tid] = {"pj": pj, "gf": gf, "ga": ga, "pts": pts}
    except Exception:
        pass
    return tabla

def obtener_bajas(deporte, slug, event_id, local_id, visit_id):
    url = f"{HOST_API}/apis/site/v2/sports/{deporte}/{slug}/summary?event={event_id}"
    bajas_l, bajas_v = [], []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for grupo in data.get("injuries", []):
            tid = str(grupo.get("team", {}).get("id", ""))
            lista = [f"{i.get('athlete', {}).get('displayName', '')} ({i.get('status', '')})" for i in grupo.get("injuries", []) if i.get("athlete", {}).get("displayName")]
            if tid == str(local_id): bajas_l = lista[:5]
            elif tid == str(visit_id): bajas_v = lista[:5]
    except Exception:
        pass
    return bajas_l, bajas_v

def calcular_fuerzas_reales(l_obj, v_obj, tabla, deporte, bajas_l, bajas_v):
    lid = str(l_obj.get("team", {}).get("id", ""))
    vid = str(v_obj.get("team", {}).get("id", ""))
    rec_l = (l_obj.get("records") or [{}])[0].get("summary", "Sin récord")
    rec_v = (v_obj.get("records") or [{}])[0].get("summary", "Sin récord")
    pen_l = max(0.86, 1.0 - (len(bajas_l) * 0.03))
    pen_v = max(0.86, 1.0 - (len(bajas_v) * 0.03))

    if lid in tabla and vid in tabla and tabla[lid]["pj"] >= 3 and tabla[vid]["pj"] >= 3:
        tl, tv = tabla[lid], tabla[vid]
        avg_gf = sum(x["gf"] / x["pj"] for x in tabla.values()) / max(1, len(tabla))
        avg_gf = max(1.0, avg_gf)
        atk_l = (tl["gf"] / tl["pj"]) / avg_gf
        def_l = (tl["ga"] / tl["pj"]) / avg_gf
        atk_v = (tv["gf"] / tv["pj"]) / avg_gf
        def_v = (tv["ga"] / tv["pj"]) / avg_gf

        if deporte == "soccer":
            xg_l = round(max(0.35, min(3.8, atk_l * def_v * avg_gf * 1.12 * pen_l)), 2)
            xg_v = round(max(0.25, min(3.4, atk_v * def_l * avg_gf * 0.92 * pen_v)), 2)
            return xg_l, xg_v, f"{rec_l} | GF:{int(tl['gf'])} GA:{int(tl['ga'])}", f"{rec_v} | GF:{int(tv['gf'])} GA:{int(tv['ga'])}"
        elif deporte == "hockey":
            xg_l = round(max(1.5, min(4.8, atk_l * def_v * avg_gf * 1.06 * pen_l)), 2)
            xg_v = round(max(1.3, min(4.5, atk_v * def_l * avg_gf * 0.95 * pen_v)), 2)
            return xg_l, xg_v, rec_l, rec_v
        else:
            xg_l = round(atk_l * def_v * avg_gf * 1.02 * pen_l, 1)
            xg_v = round(atk_v * def_l * avg_gf * 0.98 * pen_v, 1)
            return xg_l, xg_v, rec_l, rec_v

    # Respaldo calibrado por récord cuando la copa no tiene tabla única
    def wr_from_rec(r):
        pts = [int(x) for x in r.split("-") if x.isdigit()]
        return (pts[0] + (0.5 * pts[1] if len(pts) == 3 else 0)) / sum(pts) if len(pts) >= 2 and sum(pts) > 0 else 0.5

    wrl, wrv = wr_from_rec(rec_l), wr_from_rec(rec_v)
    if deporte == "soccer":
        xg_l = round(max(0.45, (0.75 + wrl * 1.65) * (1.35 - wrv * 0.65) * 1.12 * pen_l), 2)
        xg_v = round(max(0.35, (0.70 + wrv * 1.60) * (1.35 - wrl * 0.65) * 0.92 * pen_v), 2)
    elif deporte == "hockey":
        xg_l = round((2.2 + wrl * 1.8) * pen_l, 2)
        xg_v = round((2.0 + wrv * 1.8) * pen_v, 2)
    else:
        xg_l = round((106.0 + wrl * 18.0) * pen_l, 1)
        xg_v = round((103.5 + wrv * 18.0) * pen_v, 1)
    return xg_l, xg_v, rec_l, rec_v

def calcular(l_obj, v_obj, local, visit, deporte, bajas_l, bajas_v, tabla):
    xg_l, xg_v, rec_l, rec_v = calcular_fuerzas_reales(l_obj, v_obj, tabla, deporte, bajas_l, bajas_v)
    if deporte in ("soccer", "hockey"):
        mx = 9 if deporte == "soccer" else 12
        lin = 2.5 if deporte == "soccer" else 5.5
        p_l = p_x = p_v = o15 = o25 = btts = p1_am = p2_am = 0.0
        marc, max_p = "1 - 0", -1.0
        for i in range(mx):
            for j in range(mx):
                p = poisson(i, xg_l) * poisson(j, xg_v)
                if p > max_p:
                    max_p, marc = p, f"{i} - {j}"
                if i > j:
                    p_l += p
                    if j > 0: p1_am += p
                elif i == j:
                    p_x += p
                else:
                    p_v += p
                    if i > 0: p2_am += p
                if (i + j) > 1.5: o15 += p
                if (i + j) > lin: o25 += p
                if i > 0 and j > 0: btts += p
        tot = p_l + p_x + p_v
        p1, px, p2 = round((p_l / tot) * 100, 1), round((p_x / tot) * 100, 1), round((p_v / tot) * 100, 1)
        ov15, ov25, bt = round(o15 * 100, 1), round(o25 * 100, 1), round(btts * 100, 1)
        am1, am2 = round(p1_am * 100, 1), round(p2_am * 100, 1)
        ops = [
            (f"Gana {local} + Más 1.5 Goles", round(min(93.0, (p1 * ov15) / 100 + 6), 1)),
            (f"Gana {visit} + Más 1.5 Goles", round(min(93.0, (p2 * ov15) / 100 + 6), 1)),
            (f"Gana {local}", p1),
            (f"Gana {visit}", p2),
            ("Más de 1.5 Goles", ov15),
            ("Ambos Marcan + Más 1.5", round(min(bt, ov15), 1)),
            (f"Gana {local} y Ambos Marcan", am1),
            (f"Gana {visit} y Ambos Marcan", am2)
        ]
        fuertes = [op for op in ops if op[1] >= 60.0]
        pick, conf = max(fuertes or ops, key=lambda x: x[1])
        return {"tipo": deporte, "rec_local": rec_l, "rec_visitante": rec_v, "bajas_local": bajas_l, "bajas_visitante": bajas_v, "xg_local": xg_l, "xg_visitante": xg_v, "marcador_exacto": marc, "prob_1": p1, "prob_x": px, "prob_2": p2, "over_15": ov15, "linea_nombre": f"Más de {lin} Goles", "over_val": ov25, "extra_nombre": "Ambos Marcan", "extra_val": bt, "gana_btts_txt": f"1+AM: {am1}% | 2+AM: {am2}%", "pick_recomendado": pick, "confianza": conf}
    diff = xg_l - xg_v
    p1 = round(100 / (1 + math.exp(-diff / 6.5)), 1)
    p2 = round(100 - p1, 1)
    tot_p = round(xg_l + xg_v, 1)
    ov = max(25.0, min(78.0, round(50 + (tot_p - 225.5) * 1.8, 1)))
    pick, conf = max([(f"Gana {local}", p1), (f"Gana {visit}", p2), (f"Más de {round(tot_p - 3.5, 1)} Pts", ov)], key=lambda x: x[1])
    return {"tipo": "basketball", "rec_local": rec_l, "rec_visitante": rec_v, "bajas_local": bajas_l, "bajas_visitante": bajas_v, "xg_local": xg_l, "xg_visitante": xg_v, "marcador_exacto": f"{round(xg_l)} - {round(xg_v)}", "prob_1": p1, "prob_x": 0.0, "prob_2": p2, "over_15": ov, "linea_nombre": f"Total Proyectado: {tot_p} pts", "over_val": ov, "extra_nombre": "Hándicap Est.", "extra_val": f"{'+' if diff < 0 else '-'}{abs(round(diff, 1))}", "gana_btts_txt": f"Proyección: {round(xg_l)}-{round(xg_v)}", "pick_recomendado": pick, "confianza": conf}

def obtener_partidos():
    res, vistos = [], set()
    dias = [(datetime.utcnow() + timedelta(days=d)).strftime("%Y%m%d") for d in range(4)]
    for cfg in COMPETICIONES:
        tabla = obtener_tabla_liga(cfg["deporte"], cfg["slug"])
        agregados = 0
        for dia in dias:
            if agregados >= 10: break
            url = f"{HOST_API}/apis/site/v2/sports/{cfg['deporte']}/{cfg['slug']}/scoreboard?dates={dia}"
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=12) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                for ev in (data.get("events") or []):
                    if agregados >= 10: break
                    eid = str(ev.get("id", ""))
                    if eid in vistos: continue
                    comps = ev.get("competitions", [{}])[0].get("competitors", [])
                    if len(comps) < 2: continue
                    vistos.add(eid)
                    l_obj = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
                    
