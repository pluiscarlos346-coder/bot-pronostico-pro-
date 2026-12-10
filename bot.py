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
                sm = {s.get("name", ""): float(s.get("value", 0)) for s in stats if isinstance(s.get("value"), (int, float))}
                pj = sm.get("gamesPlayed", 0)
                if tid and pj > 0:
                    gf = sm.get("pointsFor", sm.get("goalsFor", 0))
                    ga = sm.get("pointsAgainst", sm.get("goalsAgainst", 0))
                    tabla[tid] = {"pj": pj, "gf": gf, "ga": ga}
    except Exception:
        pass
    return tabla

def obtener_ultimos5(dep, slug, tid, cache_u5):
    if tid in cache_u5:
        return cache_u5[tid]
    res = {
        "txt": "", "mult_atq": 1.0, "mult_def": 1.0,
        "hpj": 0, "hgf": 0.0, "hga": 0.0,
        "apj": 0, "agf": 0.0, "aga": 0.0
    }
    if not tid:
        return res
    url = f"{HOST}/apis/site/v2/sports/{dep}/{slug}/teams/{tid}/schedule"
    try:
        data = leer_json(url, 8)
        evs = data.get("events", [])
        terminados = []
        for e in evs:
            comp = (e.get("competitions") or [{}])[0]
            st = comp.get("status", {}).get("type", {}).get("state", "")
            if st == "post":
                terminados.append(comp)
                comps = comp.get("competitors", [])
                yo = next((x for x in comps if str(x.get("id", x.get("team", {}).get("id", ""))) == str(tid)), None)
                rv = next((x for x in comps if x is not yo), None)
                if yo and rv:
                    s_yo = float(yo.get("score", {}).get("value", 0) if isinstance(yo.get("score"), dict) else yo.get("score", 0) or 0)
                    s_rv = float(rv.get("score", {}).get("value", 0) if isinstance(rv.get("score"), dict) else rv.get("score", 0) or 0)
                    cond = yo.get("homeAway", "")
                    if cond == "home":
                        res["hpj"] += 1
                        res["hgf"] += s_yo
                        res["hga"] += s_rv
                    elif cond == "away":
                        res["apj"] += 1
                        res["agf"] += s_yo
                        res["aga"] += s_rv

        ult = terminados[-5:]
        if ult:
            letras = []
            pts = 0
            for c in ult:
                comps = c.get("competitors", [])
                yo = next((x for x in comps if str(x.get("id", x.get("team", {}).get("id", ""))) == str(tid)), None)
                rv = next((x for x in comps if x is not yo), None)
                if yo and rv:
                    s_yo = float(yo.get("score", {}).get("value", 0) if isinstance(yo.get("score"), dict) else yo.get("score", 0) or 0)
                    s_rv = float(rv.get("score", {}).get("value", 0) if isinstance(rv.get("score"), dict) else rv.get("score", 0) or 0)
                    if s_yo > s_rv:
                        letras.append("G")
                        pts += 3
                    elif s_yo == s_rv:
                        letras.append("E")
                        pts += 1
                    else:
                        letras.append("P")
            if letras:
                n = len(letras)
                rend = pts / (3.0 * n)
                res["txt"] = f"Ú{n}:{'-'.join(letras)}"
                res["mult_atq"] = round(0.90 + (rend * 0.22), 3)
                res["mult_def"] = round(1.10 - (rend * 0.20), 3)
    except Exception:
        pass
    cache_u5[tid] = res
    return res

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

def calcular_fuerzas(l_obj, v_obj, tabla, dep, bl, bv, u5_l, u5_v):
    lid = str(l_obj.get("team", {}).get("id", ""))
    vid = str(v_obj.get("team", {}).get("id", ""))
    rec_l = (l_obj.get("records") or [{}])[0].get("summary", "Sin récord")
    rec_v = (v_obj.get("records") or [{}])[0].get("summary", "Sin récord")
    pen_l = max(0.88, 1.0 - len(bl) * 0.025)
    pen_v = max(0.88, 1.0 - len(bv) * 0.025)
    tag_u5_l = f" • {u5_l['txt']}" if u5_l.get("txt") else ""
    tag_u5_v = f" • {u5_v['txt']}" if u5_v.get("txt") else ""

    if lid in tabla and vid in tabla and tabla[lid]["pj"] >= 3 and tabla[vid]["pj"] >= 3:
        tl, tv = tabla[lid], tabla[vid]
        avg = max(1.0, sum(x["gf"] / x["pj"] for x in tabla.values()) / len(tabla))

        gf_l_esp = (u5_l["hgf"] / u5_l["hpj"]) if u5_l.get("hpj", 0) >= 3 else (tl["gf"] / tl["pj"])
        ga_l_esp = (u5_l["hga"] / u5_l["hpj"]) if u5_l.get("hpj", 0) >= 3 else (tl["ga"] / tl["pj"])
        gf_v_esp = (u5_v["agf"] / u5_v["apj"]) if u5_v.get("apj", 0) >= 3 else (tv["gf"] / tv["pj"])
        ga_v_esp = (u5_v["aga"] / u5_v["apj"]) if u5_v.get("apj", 0) >= 3 else (tv["ga"] / tv["pj"])

        gf_l_mix = 0.40 * gf_l_esp + 0.60 * (tl["gf"] / tl["pj"])
        ga_l_mix = 0.40 * ga_l_esp + 0.60 * (tl["ga"] / tl["pj"])
        gf_v_mix = 0.40 * gf_v_esp + 0.60 * (tv["gf"] / tv["pj"])
        ga_v_mix = 0.40 * ga_v_esp + 0.60 * (tv["ga"] / tv["pj"])

        m_atq_l = 1.0 + (u5_l.get("mult_atq", 1.0) - 1.0) * 0.35
        m_def_l = 1.0 + (u5_l.get("mult_def", 1.0) - 1.0) * 0.35
        m_atq_v = 1.0 + (u5_v.get("mult_atq", 1.0) - 1.0) * 0.35
        m_def_v = 1.0 + (u5_v.get("mult_def", 1.0) - 1.0) * 0.35

        al = (gf_l_mix / avg) * m_atq_l
        dl = (ga_l_mix / avg) * m_def_l
        av = (gf_v_mix / avg) * m_atq_v
        dv = (ga_v_mix / avg) * m_def_v

        if dep == "soccer":
            raw_l = (0.65 * (al * dv * avg) + 0.35 * avg) * 1.04 * pen_l
            raw_v = (0.65 * (av * dl * avg) + 0.35 * avg) * 0.96 * pen_v
            xgl = round(max(0.45, min(2.65, raw_l)), 2)
            xgv = round(max(0.35, min(2.35, raw_v)), 2)
            gfl = round(gf_l_esp, 2)
            gal = round(ga_l_esp, 2)
            gfv = round(gf_v_esp, 2)
            gav = round(ga_v_esp, 2)
            rl_txt = f"{rec_l} | Casa GF:{gfl} GA:{gal}{tag_u5_l}"
            rv_txt = f"{rec_v} | Vis GF:{gfv} GA:{gav}{tag_u5_v}"
            return xgl, xgv, rl_txt, rv_txt
        elif dep == "hockey":
            xgl = round(max(1.2, min(5.5, al * dv * avg * 1.04 * pen_l)), 2)
            xgv = round(max(1.0, min(5.2, av * dl * avg * 0.96 * pen_v)), 2)
            return xgl, xgv, f"{rec_l}{tag_u5_l}", f"{rec_v}{tag_u5_v}"
        else:
            xgl = round(max(85.0, min(140.0, al * dv * avg * 1.02 * pen_l)), 1)
            xgv = round(max(85.0, min(140.0, av * dl * avg * 0.98 * pen_v)), 1)
            return xgl, xgv, f"{rec_l}{tag_u5_l}", f"{rec_v}{tag_u5_v}"

    if dep == "soccer":
        return 1.35, 1.15, f"{rec_l}{tag_u5_l}", f"{rec_v}{tag_u5_v}"
    elif dep == "hockey":
        return 3.10, 2.85, f"{rec_l}{tag_u5_l}", f"{rec_v}{tag_u5_v}"
    return 113.5, 111.0, f"{rec_l}{tag_u5_l}", f"{rec_v}{tag_u5_v}"


    if lid in tabla and vid in tabla and tabla[lid]["pj"] >= 3 and tabla[vid]["pj"] >= 3:
        tl, tv = tabla[lid], tabla[vid]
        avg = max(1.0, sum(x["gf"] / x["pj"] for x in tabla.values()) / len(tabla))

        gf_l_esp = (u5_l["hgf"] / u5_l["hpj"]) if u5_l.get("hpj", 0) >= 2 else (tl["gf"] / tl["pj"])
        ga_l_esp = (u5_l["hga"] / u5_l["hpj"]) if u5_l.get("hpj", 0) >= 2 else (tl["ga"] / tl["pj"])
        gf_v_esp = (u5_v["agf"] / u5_v["apj"]) if u5_v.get("apj", 0) >= 2 else (tv["gf"] / tv["pj"])
        ga_v_esp = (u5_v["aga"] / u5_v["apj"]) if u5_v.get("apj", 0) >= 2 else (tv["ga"] / tv["pj"])

        gf_l_mix = 0.70 * gf_l_esp + 0.30 * (tl["gf"] / tl["pj"])
        ga_l_mix = 0.70 * ga_l_esp + 0.30 * (tl["ga"] / tl["pj"])
        gf_v_mix = 0.70 * gf_v_esp + 0.30 * (tv["gf"] / tv["pj"])
        ga_v_mix = 0.70 * ga_v_esp + 0.30 * (tv["ga"] / tv["pj"])

        al = (gf_l_mix / avg) * u5_l.get("mult_atq", 1.0)
        dl = (ga_l_mix / avg) * u5_l.get("mult_def", 1.0)
        av = (gf_v_mix / avg) * u5_v.get("mult_atq", 1.0)
        dv = (ga_v_mix / avg) * u5_v.get("mult_def", 1.0)

        if dep == "soccer":
            xgl = round(max(0.35, min(3.8, al * dv * avg * 1.05 * pen_l)), 2)
            xgv = round(max(0.25, min(3.4, av * dl * avg * 0.98 * pen_v)), 2)
            gfl = round(gf_l_esp, 2)
            gal = round(ga_l_esp, 2)
            gfv = round(gf_v_esp, 2)
            gav = round(ga_v_esp, 2)
            rl_txt = f"{rec_l} | Casa GF:{gfl} GA:{gal}{tag_u5_l}"
            rv_txt = f"{rec_v} | Vis GF:{gfv} GA:{gav}{tag_u5_v}"
            return xgl, xgv, rl_txt, rv_txt
        elif dep == "hockey":
            xgl = round(max(1.2, min(5.5, al * dv * avg * 1.04 * pen_l)), 2)
            xgv = round(max(1.0, min(5.2, av * dl * avg * 0.96 * pen_v)), 2)
            return xgl, xgv, f"{rec_l}{tag_u5_l}", f"{rec_v}{tag_u5_v}"
        else:
            xgl = round(max(85.0, min(140.0, al * dv * avg * 1.02 * pen_l)), 1)
            xgv = round(max(85.0, min(140.0, av * dl * avg * 0.98 * pen_v)), 1)
            return xgl, xgv, f"{rec_l}{tag_u5_l}", f"{rec_v}{tag_u5_v}"

    if dep == "soccer":
        return 1.35, 1.15, f"{rec_l}{tag_u5_l}", f"{rec_v}{tag_u5_v}"
    elif dep == "hockey":
        return 3.10, 2.85, f"{rec_l}{tag_u5_l}", f"{rec_v}{tag_u5_v}"
    return 113.5, 111.0, f"{rec_l}{tag_u5_l}", f"{rec_v}{tag_u5_v}"
def calcular(l_obj, v_obj, local, visit, dep, bl, bv, tabla, u5_l, u5_v):
    xg_l, xg_v, rec_l, rec_v = calcular_fuerzas(l_obj, v_obj, tabla, dep, bl, bv, u5_l, u5_v)

    if dep in ["soccer", "hockey"]:
        max_g = 9 if dep == "soccer" else 12
        p1 = px = p2 = 0.0
        bt = am1 = am2 = 0.0
        lin = 2.5 if dep == "soccer" else 5.5
        lin_seg = 1.5 if dep == "soccer" else 4.5
        over_lin = over_seg = 0.0
        mejor_p = -1.0
        marc = "1 - 1"

        for i in range(max_g + 1):
            pi = poisson(i, xg_l)
            for j in range(max_g + 1):
                pij = pi * poisson(j, xg_v)
                if pij > mejor_p:
                    mejor_p = pij
                    marc = f"{i} - {j}"
                if i > j:
                    p1 += pij
                elif i == j:
                    px += pij
                else:
                    p2 += pij
                if i > 0 and j > 0:
                    bt += pij
                    if (i + j) >= 3:
                        am1 += pij
                    if (i + j) >= 4:
                        am2 += pij
                if (i + j) > lin:
                    over_lin += pij
                if (i + j) > lin_seg:
                    over_seg += pij

        tot = max(0.0001, p1 + px + p2)
        p1 = round((p1 / tot) * 100, 1)
        px = round((px / tot) * 100, 1)
        p2 = round(max(0.1, 100.0 - p1 - px), 1)

        if dep == "hockey":
            p1 = round(p1 + (px / 2.0), 1)
            p2 = round(max(0.1, 100.0 - p1), 1)
            px = 0.0

        bt = round(bt * 100, 1)
        bt_no = round(100.0 - bt, 1)
        am1 = round(am1 * 100, 1)
        am2 = round(am2 * 100, 1)
        ov_l = round(over_lin * 100, 1)
        un_l = round(100.0 - ov_l, 1)
        ov_s = round(over_seg * 100, 1)

        if dep == "hockey":
            ops = [
                (f"Gana {local} (ML)", p1),
                (f"Gana {visit} (ML)", p2),
                (f"Más de {lin_seg} Goles (Over)", ov_s),
                (f"Más de {lin} Goles (Over)", ov_l),
                (f"Menos de {lin} Goles (Under)", un_l)
            ]
        else:
            ops = [
                (f"Gana {local}", p1),
                (f"Gana {visit}", p2),
                (f"Más de {lin_seg} Goles (Over)", ov_s),
                (f"Más de {lin} Goles (Over)", ov_l),
                (f"Menos de {lin} Goles (Under)", un_l),
                ("Ambos Marcan: Sí", bt)
            ]
        rango = [o for o in ops if 50.0 <= o[1] <= 74.0]
        pick, conf = max(rango or ops, key=lambda x: x[1])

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
            "over_seg": ov_s,
            "over_lin": ov_l,
            "under_lin": un_l,
            "btts_si": bt,
            "btts_no": bt_no,
            "am1": am1,
            "am2": am2,
            "linea_seg": lin_seg,
            "linea_goles": lin,
            "pick_recomendado": pick,
            "confianza": conf
        }

    diff = xg_l - xg_v
    p1 = round(max(12.0, min(88.0, 100 / (1 + math.exp(-diff / 7.5)))), 1)
    p2 = round(100.0 - p1, 1)
    total_pts = round(xg_l + xg_v, 1)
    lin_over = math.floor(total_pts - 8.5) + 0.5
    lin_under = math.ceil(total_pts + 8.5) - 0.5
    prob_over = round(50 * (1 + math.erf((total_pts - lin_over) / (13.0 * math.sqrt(2)))), 1)
    prob_under = round(50 * (1 + math.erf((lin_under - total_pts) / (13.0 * math.sqrt(2)))), 1)
    lin_central = round(total_pts * 2) / 2
    lin_central = lin_central if lin_central % 1 == 0.5 else lin_central + 0.5
    marc = f"{int(round(xg_l))} - {int(round(xg_v))}"

    ops_nba = [
        (f"Gana {local}", p1),
        (f"Gana {visit}", p2),
        (f"Más de {lin_central} Puntos (Over)", 52.5),
        (f"Más de {lin_over} Puntos", prob_over),
        (f"Menos de {lin_under} Puntos", prob_under)
    ]
    rango_nba = [o for o in ops_nba if 50.0 <= o[1] <= 68.5]
    pick, conf = max(rango_nba or ops_nba, key=lambda x: x[1])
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
        "prob_x": 0.0,
        "prob_2": p2,
        "total_pts": total_pts,
        "lin_over": lin_over,
        "prob_over": prob_over,
        "lin_under": lin_under,
        "prob_under": prob_under,
        "pick_recomendado": pick,
        "confianza": conf
    }

def main():
    ahora = datetime.now(timezone.utc)
    fechas = [(ahora + timedelta(days=d)).strftime("%Y%m%d") for d in range(3)]
    partidos = []
    vistos = set()

    for dep, slug, liga_nom in COMPETICIONES:
        tabla = obtener_tabla(dep, slug)
        cache_u5 = {}
        for f_str in fechas:
            url = f"{HOST}/apis/site/v2/sports/{dep}/{slug}/scoreboard?dates={f_str}"
            try:
                data = leer_json(url, 12)
                for ev in data.get("events", []):
                    eid = str(ev.get("id", ""))
                    if not eid or eid in vistos:
                        continue
                    estado = ev.get("status", {}).get("type", {}).get("state", "")
                    if estado == "post":
                        continue
                    comps = (ev.get("competitions") or [{}])[0].get("competitors", [])
                    if len(comps) < 2:
                        continue
                    vistos.add(eid)
                    l_obj = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
                    v_obj = next((c for c in comps if c.get("homeAway") == "away"), comps[1])
                    local = l_obj.get("team", {}).get("displayName", "Local")
                    visit = v_obj.get("team", {}).get("displayName", "Visita")
                    lid = str(l_obj.get("team", {}).get("id", ""))
                    vid = str(v_obj.get("team", {}).get("id", ""))
                    dt_raw = ev.get("date", "")
                    fecha = dt_raw[:10] if len(dt_raw) >= 10 else ""
                    hora = dt_raw[11:16] if len(dt_raw) >= 16 else ""

                    u5_l = obtener_ultimos5(dep, slug, lid, cache_u5)
                    u5_v = obtener_ultimos5(dep, slug, vid, cache_u5)
                    bl, bv = obtener_bajas(dep, slug, eid, lid, vid)
                    stats = calcular(l_obj, v_obj, local, visit, dep, bl, bv, tabla, u5_l, u5_v)
                    partidos.append({
                        "id": f"{slug}_{eid}",
                        "liga": liga_nom,
                        "fecha": fecha,
                        "hora": hora,
                        "local": local,
                        "visitante": visit,
                        "stats": stats
                    })
            except Exception as e:
                print(f"ERROR: {liga_nom} ({f_str}) {e}")

    salida = {
        "actualizado": ahora.strftime("%Y-%m-%d %H:%M UTC"),
        "total_partidos": len(partidos),
        "partidos": partidos
    }

    with open("picks.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)
    print(f"OK - Partidos guardados: {len(partidos)}")

if __name__ == "__main__":
    main()
    
