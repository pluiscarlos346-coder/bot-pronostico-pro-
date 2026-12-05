import json
import math
import urllib.request
from datetime import datetime, timedelta, timezone

COMPETICIONES = [
    ("soccer", "esp.1", "LaLiga (España)"),
    ("soccer", "eng.1", "Premier League (Inglaterra)"),
    ("soccer", "ita.1", "Serie A (Italia)"),
    ("soccer", "ger.1", "Bundesliga (Alemania)"),
    ("soccer", "fra.1", "Ligue 1 (Francia)"),
    ("soccer", "uefa.champions", "UEFA Champions League"),
    ("soccer", "uefa.europa", "UEFA Europa League"),
    ("soccer", "conmebol.libertadores", "Copa Libertadores"),
    ("basketball", "nba", "NBA (Baloncesto)"),
    ("hockey", "nhl", "NHL (Hockey)")
]

HOST = "https://site.api.espn.com"
HDR = {"User-Agent": "Mozilla/5.0"}

def poisson(k, lamb):
    return (lamb ** k) * math.exp(-lamb) / math.factorial(k)

def leer_json(url, t=10):
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=t) as r:
        return json.loads(r.read().decode("utf-8"))

def obtener_tabla(dep, slug):
    tabla = {}
    url = f"{HOST}/apis/v2/sports/{dep}/{slug}/standings"
    try:
        data = leer_json(url)
        for g in data.get("children", []):
            entries = g.get("standings", {}).get("entries", [])
            for ent in entries:
                tid = str(ent.get("team", {}).get("id", ""))
                stats = ent.get("stats", [])
                sm = {s.get("name", ""): float(s.get("value", 0)) for s in stats}
                pj = sm.get("gamesPlayed", 0)
                if tid and pj > 0:
                    gf = sm.get("pointsFor", sm.get("goalsFor", 0))
                    ga = sm.get("pointsAgainst", sm.get("goalsAgainst", 0))
                    tabla[tid] = {"pj": pj, "gf": gf, "ga": ga}
    except Exception:
        pass
    return tabla

def extraer_lista_bajas(items):
    res = []
    for i in items:
        nom = i.get("athlete", {}).get("displayName", "")
        est = i.get("status", "")
        if nom:
            txt = f"{nom} ({est})" if est else nom
            res.append(txt)
    return res[:5]

def obtener_bajas(dep, slug, eid, lid, vid):
    bl, bv = [], []
    url_ev = f"{HOST}/apis/site/v2/sports/{dep}/{slug}/summary?event={eid}"
    try:
        data = leer_json(url_ev, 8)
        for g in data.get("injuries", []):
            tid = str(g.get("team", {}).get("id", ""))
            lst = extraer_lista_bajas(g.get("injuries", []))
            if tid == str(lid):
                bl = lst
            elif tid == str(vid):
                bv = lst
    except Exception:
        pass

    for tid, dest in [(lid, "L"), (vid, "V")]:
        if (dest == "L" and bl) or (dest == "V" and bv) or not tid:
            continue
        url_tm = f"{HOST}/apis/site/v2/sports/{dep}/{slug}/teams/{tid}?enable=injuries"
        try:
            tdata = leer_json(url_tm, 8)
            raw = tdata.get("team", {}).get("injuries", [])
            lst = extraer_lista_bajas(raw)
            if dest == "L":
                bl = lst
            else:
                bv = lst
        except Exception:
            pass
    return bl, bv
    def calcular_fuerzas(l_obj, v_obj, tabla, dep, bl, bv):
        
    lid = str(l_obj.get("team", {}).get("id", ""))
    vid = str(v_obj.get("team", {}).get("id", ""))
    rec_l = (l_obj.get("records") or [{}])[0].get("summary", "Sin récord")
    rec_v = (v_obj.get("records") or [{}])[0].get("summary", "Sin récord")
    pen_l = max(0.86, 1.0 - len(bl) * 0.03)
    pen_v = max(0.86, 1.0 - len(bv) * 0.03)

    if lid in tabla and vid in tabla and tabla[lid]["pj"] >= 3 and tabla[vid]["pj"] >= 3:
        tl, tv = tabla[lid], tabla[vid]
        avg = max(1.0, sum(x["gf"] / x["pj"] for x in tabla.values()) / len(tabla))
        al = (tl["gf"] / tl["pj"]) / avg
        dl = (tl["ga"] / tl["pj"]) / avg
        av = (tv["gf"] / tv["pj"]) / avg
        dv = (tv["ga"] / tv["pj"]) / avg
        if dep == "soccer":
            xgl = round(max(0.35, min(3.8, al * dv * avg * 1.12 * pen_l)), 2)
            xgv = round(max(0.25, min(3.4, av * dl * avg * 0.92 * pen_v)), 2)
            gfl = round(tl["gf"] / tl["pj"], 2)
            gal = round(tl["ga"] / tl["pj"], 2)
            gfv = round(tv["gf"] / tv["pj"], 2)
            gav = round(tv["ga"] / tv["pj"], 2)
            rl_txt = f"{rec_l} | GF:{gfl} GA:{gal}"
            rv_txt = f"{rec_v} | GF:{gfv} GA:{gav}"
            return xgl, xgv, rl_txt, rv_txt
        if dep == "hockey":
            xgl = round(max(1.5, min(4.8, al * dv * avg * 1.06 * pen_l)), 2)
            xgv = round(max(1.3, min(4.5, av * dl * avg * 0.95 * pen_v)), 2)
            return xgl, xgv, rec_l, rec_v
        ptl = round(al * dv * avg * 1.02 * pen_l, 1)
        ptv = round(av * dl * avg * 0.98 * pen_v, 1)
        return ptl, ptv, rec_l, rec_v

    def wr(r):
        p = [int(x) for x in r.split("-") if x.isdigit()]
        if len(p) >= 2 and sum(p) > 0:
            emp = 0.5 * p[1] if len(p) == 3 else 0
            return (p[0] + emp) / sum(p)
        return 0.5

    wrl, wrv = wr(rec_l), wr(rec_v)
    if dep == "soccer":
        xgl = round(max(0.45, (0.75 + wrl * 1.65) * (1.35 - wrv * 0.65) * 1.12 * pen_l), 2)
        xgv = round(max(0.35, (0.70 + wrv * 1.60) * (1.35 - wrl * 0.65) * 0.92 * pen_v), 2)
        return xgl, xgv, rec_l, rec_v
    if dep == "hockey":
        xgl = round((2.2 + wrl * 1.8) * pen_l, 2)
        xgv = round((2.0 + wrv * 1.8) * pen_v, 2)
        return xgl, xgv, rec_l, rec_v
    ptl = round((106.0 + wrl * 18.0) * pen_l, 1)
    ptv = round((103.5 + wrv * 18.0) * pen_v, 1)
    return ptl, ptv, rec_l, rec_v
def calcular(l_obj, v_obj, local, visit, dep, bl, bv, tabla):
    xg_l, xg_v, rec_l, rec_v = calcular_fuerzas(l_obj, v_obj, tabla, dep, bl, bv)
    if dep in ("soccer", "hockey"):
        mx, lin = (9, 2.5) if dep == "soccer" else (12, 5.5)
        p_l = p_x = p_v = o15 = o25 = o35 = btts = p1_am = p2_am = 0.0
        marc, max_p = "1 - 0", -1.0
        for i in range(mx):
            for j in range(mx):
                p = poisson(i, xg_l) * poisson(j, xg_v)
                if p > max_p:
                    max_p, marc = p, f"{i} - {j}"
                if i > j:
                    p_l += p
                    if j > 0:
                        p1_am += p
                elif i == j:
                    p_x += p
                else:
                    p_v += p
                    if i > 0:
                        p2_am += p
                if (i + j) > 1.5:
                    o15 += p
                if (i + j) > lin:
                    o25 += p
                if (i + j) > 3.5:
                    o35 += p
                if i > 0 and j > 0:
                    btts += p
            tot = p_l + p_x + p_v
        p1 = round((p_l / tot) * 100, 1)
        px = round((p_x / tot) * 100, 1)
        p2 = round((p_v / tot) * 100, 1)
        ov15 = round(o15 * 100, 1)
        ov25 = round(o25 * 100, 1)
        ov35 = round(o35 * 100, 1)
        u25 = round(100 - ov25, 1)
        bt = round(btts * 100, 1)
        bt_no = round(100 - bt, 1)
        am1 = round(p1_am * 100, 1)
        am2 = round(p2_am * 100, 1)
        ops = [
            (f"Gana {local} + Más 1.5 Goles", round(min(93.0, (p1 * ov15) / 100 + 6), 1)),
            (f"Gana {visit} + Más 1.5 Goles", round(min(93.0, (p2 * ov15) / 100 + 6), 1)),
            (f"Gana {local}", p1),
            (f"Gana {visit}", p2),
            ("Más de 1.5 Goles", ov15),
            (f"Más de {lin} Goles", ov25),
            (f"Menos de {lin} Goles", u25),
            ("Ambos Marcan (Sí)", bt),
            ("Ambos Marcan (No)", bt_no),
            (f"Gana {local} y Ambos Marcan", am1),
            (f"Gana {visit} y Ambos Marcan", am2)
        ]
        filtradas = [o for o in ops if o[1] >= 62.0] or ops
        pick, conf = max(filtradas, key=lambda x: x[1])
        return {
            "tipo": dep,
            "rec_local": rec_l,
            "rec_visitante": rec_v,
            "bajas_local": bl,
            "bajas_visitante": bv,
            "xg_local": xg_l,
            "xg_visitante": xg_v,
            "marcador_exacto": marc,
            "prob_1": p1,
            "prob_x": px,
            "prob_2": p2,
            "over_15": ov15,
            "over_35": ov35,
            "under_25": u25,
            "linea_nombre": f"Over / Under {lin}",
            "over_val": ov25,
            "extra_nombre": "Ambos Marcan (Sí/No)",
            "extra_val": f"{bt}% / {bt_no}%",
            "gana_btts_txt": f"1+AM: {am1}% | 2+AM: {am2}%",
            "pick_recomendado": pick,
            "confianza": conf
             }
            diff = xg_l - xg_v
    p1 = round(100 / (1 + math.exp(-diff / 6.5)), 1)
    p2 = round(100 - p1, 1)
    tot_p = round(xg_l + xg_v, 1)
    ov = max(25.0, min(78.0, round(50 + (tot_p - 225.5) * 1.8, 1)))
    un = round(100 - ov, 1)
    lin_pts = round(tot_p - 3.5, 1)
    ops_bk = [
        (f"Gana {local}", p1),
        (f"Gana {visit}", p2),
        (f"Over {lin_pts} Pts", ov)
    ]
    pick, conf = max(ops_bk, key=lambda x: x[1])
    return {
        "tipo": dep,
        "rec_local": rec_l,
        "rec_visitante": rec_v,
        "bajas_local": bl,
        "bajas_visitante": bv,
        "xg_local": xg_l,
        "xg_visitante": xg_v,
        "marcador_exacto": f"{int(round(xg_l))} - {int(round(xg_v))}",
        "prob_1": p1,
        "prob_x": 0.0,
        "prob_2": p2,
        "over_15": ov,
        "over_35": ov,
        "under_25": un,
        "linea_nombre": f"Total Puntos ({lin_pts})",
        "over_val": ov,
        "extra_nombre": "Hándicap Est.",
        "extra_val": f"{local} {-round(diff, 1):+g}",
        "gana_btts_txt": f"Proyección: {tot_p} pts",
        "pick_recomendado": pick,
        "confianza": conf
         }
    
def main():
    ahora = datetime.now(timezone.utc)
    f_ini = ahora.strftime("%Y%m%d")
    f_fin = (ahora + timedelta(days=4)).strftime("%Y%m%d")
    partidos = []

    for dep, slug, liga_nom in COMPETICIONES:
        tabla = obtener_tabla(dep, slug)
        url = f"{HOST}/apis/site/v2/sports/{dep}/{slug}/scoreboard?dates={f_ini}-{f_fin}&limit=100"
        try:
            data = leer_json(url)
            for ev in data.get("events", []):
                est = ev.get("status", {}).get("type", {}).get("name", "")
                if est == "STATUS_FINAL":
                    continue
                comp = (ev.get("competitions") or [{}])[0]
                comps = comp.get("competitors", [])
                if len(comps) < 2:
                    continue
                l_obj = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
                v_obj = next((c for c in comps if c.get("homeAway") == "away"), comps[1])
                local = l_obj.get("team", {}).get("displayName", "Local")
                visit = v_obj.get("team", {}).get("displayName", "Visitante")
                eid = str(ev.get("id", ""))
                lid = str(l_obj.get("team", {}).get("id", ""))
                vid = str(v_obj.get("team", {}).get("id", ""))

                bl, bv = obtener_bajas(dep, slug, eid, lid, vid)
                calc = calcular(l_obj, v_obj, local, visit, dep, bl, bv, tabla)

                item = {
                    "id": eid,
                    "liga": liga_nom,
                    "fecha": ev.get("date", ""),
                    "local": local,
                    "visitante": visit
                }
                item.update(calc)
                partidos.append(item)
        except Exception as e:
            print("ERROR:", liga_nom, e)
            continue

    salida = {
        "actualizado": ahora.strftime("%Y-%m-%d %H:%M UTC"),
        "total": len(partidos),
        "partidos": partidos
    }

    with open("picks.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)
    print("OK - Partidos guardados:", len(partidos))

if __name__ == "__main__":
    main()
