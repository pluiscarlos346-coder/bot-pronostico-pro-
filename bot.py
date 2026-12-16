import json
import math
import urllib.request
from datetime import datetime, timedelta, timezone

COMPETICIONES = [
    # Ligas Top Europa
    ("soccer", "esp.1", "LaLiga (España)"),
    ("soccer", "eng.1", "Premier League (Inglaterra)"),
    ("soccer", "ita.1", "Serie A (Italia)"),
    ("soccer", "ger.1", "Bundesliga (Alemania)"),
    ("soccer", "fra.1", "Ligue 1 (Francia)"),
    # Segundas y Otras Ligas Europa (con tiros y córners)
    ("soccer", "eng.2", "Championship (Inglaterra 2ª)"),
    ("soccer", "esp.2", "LaLiga 2 (España)"),
    ("soccer", "ita.2", "Serie B (Italia)"),
    ("soccer", "ger.2", "2. Bundesliga (Alemania)"),
    ("soccer", "fra.2", "Ligue 2 (Francia)"),
    ("soccer", "ned.1", "Eredivisie (Países Bajos)"),
    ("soccer", "por.1", "Primeira Liga (Portugal)"),
    ("soccer", "tur.1", "Süper Lig (Turquía)"),
    ("soccer", "bel.1", "Pro League (Bélgica)"),
    ("soccer", "sco.1", "Premiership (Escocia)"),
    # Copas Nacionales e Internacionales (activas entre semana)
    ("soccer", "esp.copa_del_rey", "Copa del Rey (España)"),
    ("soccer", "eng.league_cup", "Carabao Cup (Inglaterra)"),
    ("soccer", "eng.fa", "FA Cup (Inglaterra)"),
    ("soccer", "ita.coppa_italia", "Coppa Italia (Italia)"),
    ("soccer", "fra.coupe_de_france", "Coupe de France"),
    ("soccer", "ger.dfb_pokal", "DFB-Pokal (Alemania)"),
    ("soccer", "uefa.champions", "UEFA Champions League"),
    ("soccer", "uefa.europa", "UEFA Europa League"),
    ("soccer", "uefa.europa.conf", "UEFA Conference League"),
        ("soccer", "uefa.wchampions", "Champions League Femenina"),
    
    # América y Resto del Mundo
    ("soccer", "bra.1", "Brasileirão (Brasil)"),
    ("soccer", "arg.1", "Liga Profesional (Argentina)"),
    ("soccer", "col.1", "Liga BetPlay (Colombia)"),
    ("soccer", "mex.1", "Liga MX (México)"),
    ("soccer", "usa.1", "MLS (EE. UU.)"),
    ("soccer", "sau.1", "Saudi Pro League (Arabia)"),
    ("soccer", "conmebol.libertadores", "Copa Libertadores"),
    ("soccer", "conmebol.sudamericana", "Copa Sudamericana"),
    # Otros Deportes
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

    def recorrer(nodo):
        for ent in (nodo.get("standings") or {}).get("entries", []):
            tid = str(ent.get("team", {}).get("id", ""))
            sm = {}
            for s in ent.get("stats", []):
                val = s.get("value")
                if isinstance(val, (int, float)):
                    sm[s.get("name", "")] = float(val)
            pj = sm.get("gamesPlayed") or (sm.get("wins", 0) + sm.get("losses", 0) + sm.get("ties", 0))
            if not tid or pj <= 0:
                continue
            gf = sm.get("pointsFor", sm.get("goalsFor"))
            ga = sm.get("pointsAgainst", sm.get("goalsAgainst"))
            if gf is None and "avgPointsFor" in sm:
                gf = sm["avgPointsFor"] * pj
            if ga is None and "avgPointsAgainst" in sm:
                ga = sm["avgPointsAgainst"] * pj
            if gf is not None and ga is not None:
                tabla[tid] = {"pj": pj, "gf": gf, "ga": ga}
        for hijo in nodo.get("children", []):
            recorrer(hijo)

    try:
        recorrer(leer_json(url))
    except Exception:
        pass
    return tabla

def obtener_remates_partido(dep, slug, eid, tid):
    if dep != "soccer" or not eid or not tid:
        return None
    url = f"{HOST}/apis/site/v2/sports/soccer/all/summary?event={eid}"
    try:
        
        data = leer_json(url, 6)
        teams = data.get("boxscore", {}).get("teams", [])
        sot_yo, sot_rv = None, None
        cor_yo, cor_rv = None, None
        for tm in teams:
            t_id = str(tm.get("team", {}).get("id", ""))
            stats = tm.get("statistics", [])
            sot, cor = None, None
            for st in stats:
                nom = st.get("name", "").lower()
                val_str = str(st.get("displayValue", "0")).split()[0]
                if nom in ("shotsontarget", "shotsongoal"):
                    sot = float(val_str)
                elif nom in ("woncorners", "cornerkicks", "corners"):
                    cor = float(val_str)
            if sot is not None:
                if t_id == str(tid):
                    sot_yo = sot
                else:
                    sot_rv = sot
            if cor is not None:
                if t_id == str(tid):
                    cor_yo = cor
                else:
                    cor_rv = cor
        if sot_yo is not None and sot_rv is not None:
            return sot_yo, sot_rv, cor_yo, cor_rv
    except Exception:
        pass
    return None

def obtener_ultimos5(dep, slug, tid, cache_u5):
    if tid in cache_u5:
        return cache_u5[tid]
    res = {
        "txt": "", "mult_atq": 1.0, "mult_def": 1.0,
        "hpj": 0, "hgf": 0.0, "hga": 0.0,
        "apj": 0, "agf": 0.0, "aga": 0.0,
        "sot_f": None, "sot_c": None,
        "cor_f": None, "cor_c": None
    }
    if not tid:
        return res
    slug_hist = "all" if dep == "soccer" else slug
    url = f"{HOST}/apis/site/v2/sports/{dep}/{slug_hist}/teams/{tid}/schedule"
    try:
        
    
        data = leer_json(url, 8)
        evs = data.get("events", [])
        terminados = []
        for e in evs:
            comp = (e.get("competitions") or [{}])[0]
            st = comp.get("status", {}).get("type", {}).get("state", "")
            if st == "post":
                terminados.append((e.get("id", ""), comp))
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
            tot_sot_f, tot_sot_c, cnt_sot = 0.0, 0.0, 0
            tot_cor_f, tot_cor_c, cnt_cor = 0.0, 0.0, 0
            for eid_u, c in ult:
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

                if dep == "soccer":
                    rem = obtener_remates_partido(dep, slug, eid_u, tid)
                    if rem:
                        tot_sot_f += rem[0]
                        tot_sot_c += rem[1]
                        cnt_sot += 1
                        if rem[2] is not None and rem[3] is not None:
                            tot_cor_f += rem[2]
                            tot_cor_c += rem[3]
                            cnt_cor += 1

            if cnt_sot >= 2:
                res["sot_f"] = round(tot_sot_f / cnt_sot, 1)
                res["sot_c"] = round(tot_sot_c / cnt_sot, 1)
            if cnt_cor >= 2:
                res["cor_f"] = round(tot_cor_f / cnt_cor, 1)
                res["cor_c"] = round(tot_cor_c / cnt_cor, 1)

            if letras:
                n = len(letras)
                rend = pts / (3.0 * n)
                res["txt"] = f"Ú{n}:{'-'.join(letras)}"
                res["mult_atq"] = round(0.85 + (rend * 0.30), 3)
                res["mult_def"] = round(1.15 - (rend * 0.30), 3)
    except Exception:
        pass
    cache_u5[tid] = res
    return res

def extraer_lista_bajas(items, tid=""):
    res = []
    for i in items:
        ath = i.get("athlete") or {}
        team_id = str((ath.get("team") or {}).get("id") or (i.get("team") or {}).get("id") or "")
        if tid and team_id and team_id != str(tid):
            continue
        nom = ath.get("displayName", "")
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
            lst = extraer_lista_bajas(g.get("injuries", []), tid)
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
            lst = extraer_lista_bajas(raw, tid)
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
    pen_step = 0.012 if dep == "basketball" else 0.022
    pen_l = max(0.92, 1.0 - len(bl) * pen_step)
    pen_v = max(0.92, 1.0 - len(bv) * pen_step)
    tag_u5_l = f" • {u5_l['txt']}" if u5_l.get("txt") else ""
    tag_u5_v = f" • {u5_v['txt']}" if u5_v.get("txt") else ""
    sot_txt_l = f" • Tiros:{u5_l['sot_f']}/{u5_l['sot_c']}" if u5_l.get("sot_f") is not None else ""
    sot_txt_v = f" • Tiros:{u5_v['sot_f']}/{u5_v['sot_c']}" if u5_v.get("sot_f") is not None else ""
    cor_txt_l = f" • Córn:{u5_l['cor_f']}/{u5_l['cor_c']}" if u5_l.get("cor_f") is not None else ""
    cor_txt_v = f" • Córn:{u5_v['cor_f']}/{u5_v['cor_c']}" if u5_v.get("cor_f") is not None else ""

    if lid in tabla and vid in tabla and tabla[lid]["pj"] >= 3 and tabla[vid]["pj"] >= 3:
        tl, tv = tabla[lid], tabla[vid]
        avg = max(1.0, sum(x["gf"] / x["pj"] for x in tabla.values()) / len(tabla))

        gf_l_esp = (u5_l["hgf"] / u5_l["hpj"]) if u5_l.get("hpj", 0) >= 3 else (tl["gf"] / tl["pj"])
        ga_l_esp = (u5_l["hga"] / u5_l["hpj"]) if u5_l.get("hpj", 0) >= 3 else (tl["ga"] / tl["pj"])
        gf_v_esp = (u5_v["agf"] / u5_v["apj"]) if u5_v.get("apj", 0) >= 3 else (tv["gf"] / tv["pj"])
        ga_v_esp = (u5_v["aga"] / u5_v["apj"]) if u5_v.get("apj", 0) >= 3 else (tv["ga"] / tv["pj"])

        if dep == "soccer":
            xg_l = (gf_l_esp / avg) * (ga_v_esp / avg) * avg * 1.12 * u5_l["mult_atq"] * u5_v["mult_def"] * pen_l
            xg_v = (gf_v_esp / avg) * (ga_l_esp / avg) * avg * 0.90 * u5_v["mult_atq"] * u5_l["mult_def"] * pen_v
            xg_l = round(min(4.5, max(0.25, xg_l)), 2)
            xg_v = round(min(4.2, max(0.20, xg_v)), 2)
            det_l = f"Casa GF:{round(gf_l_esp,2)} GA:{round(ga_l_esp,2)}"
            det_v = f"Vis GF:{round(gf_v_esp,2)} GA:{round(ga_v_esp,2)}"
            return xg_l, xg_v, f"{rec_l} | {det_l}{tag_u5_l}{sot_txt_l}{cor_txt_l}", f"{rec_v} | {det_v}{tag_u5_v}{sot_txt_v}{cor_txt_v}"
        elif dep == "hockey":
            xg_l = (gf_l_esp / avg) * (ga_v_esp / avg) * avg * 1.06 * u5_l["mult_atq"] * u5_v["mult_def"] * pen_l
            xg_v = (gf_v_esp / avg) * (ga_l_esp / avg) * avg * 0.95 * u5_v["mult_atq"] * u5_l["mult_def"] * pen_v
            return round(min(6.0, max(1.2, xg_l)), 2), round(min(5.5, max(1.0, xg_v)), 2), f"{rec_l}{tag_u5_l}", f"{rec_v}{tag_u5_v}"
        else:
            xg_l = ((gf_l_esp + ga_v_esp) / 2.0) * u5_l["mult_atq"] * u5_v["mult_def"] * pen_l + 1.8
            xg_v = ((gf_v_esp + ga_l_esp) / 2.0) * u5_v["mult_atq"] * u5_l["mult_def"] * pen_v - 1.5
            return round(min(145.0, max(85.0, xg_l)), 1), round(min(142.0, max(82.0, xg_v)), 1), f"{rec_l}{tag_u5_l}", f"{rec_v}{tag_u5_v}"

    if dep == "soccer":
        if u5_l.get("sot_f") is not None and u5_v.get("sot_f") is not None:
            sot_c_v = u5_v.get("sot_c") if u5_v.get("sot_c") is not None else 4.2
            sot_c_l = u5_l.get("sot_c") if u5_l.get("sot_c") is not None else 4.2
            xg_l = ((u5_l["sot_f"] + sot_c_v) / 2.0) * 0.31 * 1.08 * u5_l["mult_atq"] * u5_v["mult_def"] * pen_l
            xg_v = ((u5_v["sot_f"] + sot_c_l) / 2.0) * 0.31 * 0.92 * u5_v["mult_atq"] * u5_l["mult_def"] * pen_v
        else:
            xg_l = 1.35 * u5_l["mult_atq"] * u5_v["mult_def"] * pen_l
            xg_v = 1.15 * u5_v["mult_atq"] * u5_l["mult_def"] * pen_v
        xg_l = round(min(4.2, max(0.25, xg_l)), 2)
        xg_v = round(min(4.0, max(0.20, xg_v)), 2)
        return xg_l, xg_v, f"{rec_l}{tag_u5_l}{sot_txt_l}{cor_txt_l}", f"{rec_v}{tag_u5_v}{sot_txt_v}{cor_txt_v}"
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
        over_lin = over_seg = under_65 = 0.0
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
                goles_tot = (i + j + 1) if (dep == "hockey" and i == j) else (i + j)
                if goles_tot > lin:
                    over_lin += pij
                if goles_tot > lin_seg:
                    over_seg += pij
                if goles_tot < 6.5:
                    under_65 += pij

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
        un_65 = round(under_65 * 100, 1)

        if dep == "hockey":
            ops = [
                (f"Gana {local} (ML)", p1),
                (f"Gana {visit} (ML)", p2),
                (f"Más de {lin_seg} Goles (incl. prórr.)", ov_s),
                (f"Menos de 6.5 Goles (incl. prórr.)", un_65),
                (f"Más de {lin} Goles (incl. prórr.)", ov_l),
                (f"Menos de {lin} Goles (incl. prórr.)", un_l)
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
        rango = [o for o in ops if 53.0 <= o[1] <= 75.0]
        pick, conf = max(rango or ops, key=lambda x: x[1])

        tiros_l = tiros_v = tiros_tot = None
        if dep == "soccer" and u5_l.get("sot_f") is not None and u5_v.get("sot_f") is not None:
            sot_c_v = u5_v.get("sot_c") if u5_v.get("sot_c") is not None else 4.2
            sot_c_l = u5_l.get("sot_c") if u5_l.get("sot_c") is not None else 4.2
            tiros_l = round((u5_l["sot_f"] + sot_c_v) / 2.0, 1)
            tiros_v = round((u5_v["sot_f"] + sot_c_l) / 2.0, 1)
            tiros_tot = round(tiros_l + tiros_v, 1)

        corn_l = corn_v = corn_tot = None
        if dep == "soccer" and u5_l.get("cor_f") is not None and u5_v.get("cor_f") is not None:
            cor_c_v = u5_v.get("cor_c") if u5_v.get("cor_c") is not None else 4.8
            cor_c_l = u5_l.get("cor_c") if u5_l.get("cor_c") is not None else 4.8
            corn_l = round((u5_l["cor_f"] + cor_c_v) / 2.0, 1)
            corn_v = round((u5_v["cor_f"] + cor_c_l) / 2.0, 1)
            corn_tot = round(corn_l + corn_v, 1)

        return {
            "tipo": dep,
            "rec_local": rec_l,
            "rec_visitante": rec_v,
            "bajas_local": bl,
            "bajas_visitante": bv,
            "xg_local": xg_l,
            "xg_visitante": xg_v,
            "tiros_local": tiros_l,
            "tiros_visitante": tiros_v,
            "tiros_total": tiros_tot,
            "corn_local": corn_l,
            "corn_visitante": corn_v,
            "corn_total": corn_tot,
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
    p1 = round(max(18.0, min(82.0, 100 / (1 + math.exp(-diff / 10.5)))), 1)
    p2 = round(100.0 - p1, 1)
    total_pts = round(xg_l + xg_v, 1)
    lin_over = math.floor(total_pts - 6.5) + 0.5
    lin_under = math.ceil(total_pts + 6.5) - 0.5
    prob_over = round(50 * (1 + math.erf((total_pts - lin_over) / (13.5 * math.sqrt(2)))), 1)
    prob_under = round(50 * (1 + math.erf((lin_under - total_pts) / (13.5 * math.sqrt(2)))), 1)
    marc = f"{int(round(xg_l))} - {int(round(xg_v))}"

    ops_nba = [
        (f"Gana {local} (ML)", p1),
        (f"Gana {visit} (ML)", p2),
        (f"Más de {lin_over} Puntos", prob_over),
        (f"Menos de {lin_under} Puntos", prob_under)
    ]
    rango_nba = [o for o in ops_nba if 54.0 <= o[1] <= 76.0]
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

    PESO_LIGAS = {
        "esp.1": 1.00, "eng.1": 1.00, "ita.1": 1.00, "ger.1": 1.00, "fra.1": 1.00,
        "por.1": 0.78, "ned.1": 0.75, "bra.1": 0.78, "mex.1": 0.72, "arg.1": 0.70,
        "usa.1": 0.68, "bel.1": 0.70, "tur.1": 0.70,
        "esp.2": 0.65, "eng.2": 0.68, "ita.2": 0.60, "ger.2": 0.62, "fra.2": 0.58,
        "esp.3": 0.40, "eng.3": 0.45, "eng.4": 0.30,
            "esp.w.1": 1.00, "eng.w.1": 1.00, "fra.w.1": 1.00, "ger.w.1": 0.95, "ita.w.1": 0.85,
        "por.w.1": 0.65, "swe.w.1": 0.72, "ned.w.1": 0.65, "aut.w.1": 0.45, "bel.w.1": 0.45, "sui.w.1": 0.45, 
        }

    
    cache_ligas = {}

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
                    visit = v_obj.get("team", {}).get("displayName", "Visitante")
                    lid = str(l_obj.get("team", {}).get("id", ""))
                    vid = str(v_obj.get("team", {}).get("id", ""))

                    u5_l = obtener_ultimos5(dep, slug, lid, cache_u5)
                    u5_v = obtener_ultimos5(dep, slug, vid, cache_u5)
                    bl, bv = obtener_bajas(dep, slug, eid, lid, vid)

                    if dep == "soccer":
                        for u5_eq in (u5_l, u5_v):
                            pj_eq = u5_eq.get("pj", 5)
                            if pj_eq < 5:
                                w = pj_eq / 5.0
                                u5_eq["mult_atq"] = (u5_eq.get("mult_atq", 1.0) * w) + (1.0 * (1.0 - w))
                                u5_eq["mult_def"] = (u5_eq.get("mult_def", 1.0) * w) + (1.0 * (1.0 - w))

                        tiene_tabla = (lid in tabla and vid in tabla and tabla[lid]["pj"] >= 3 and tabla[vid]["pj"] >= 3)
                        if not tiene_tabla:
                            pesos_eq = []
                            for eq_id in (lid, vid):
                                if eq_id in cache_ligas:
                                    pesos_eq.append(cache_ligas[eq_id])
                                    continue
                                try:
                                    info_eq = leer_json(f"{HOST}/apis/site/v2/sports/soccer/all/teams/{eq_id}", 6)
                                    slug_real = info_eq.get("team", {}).get("defaultLeague", {}).get("slug", "")
                                    peso_real = PESO_LIGAS.get(slug_real, 0.25)
                                except Exception:
                                    peso_real = 0.25
                                cache_ligas[eq_id] = peso_real
                                pesos_eq.append(peso_real)

                            peso_l, peso_v = pesos_eq[0], pesos_eq[1]
                            fac_l = max(0.30, min((peso_l / peso_v) ** 0.75, 1.85))
                            fac_v = max(0.30, min((peso_v / peso_l) ** 0.75, 1.85))

                            if abs(peso_l - peso_v) >= 0.35:
                                if peso_l > peso_v:
                                    fac_l *= 0.88
                                else:
                                    fac_v *= 0.88

                            u5_l["mult_atq"] = u5_l.get("mult_atq", 1.0) * fac_l
                            u5_v["mult_atq"] = u5_v.get("mult_atq", 1.0) * fac_v

                    datos = calcular(l_obj, v_obj, local, visit, dep, bl, bv, tabla, u5_l, u5_v)

                    partidos.append({
                        "id": eid,
                        "liga": liga_nom,
                        "fecha": ev.get("date", ""),
                        "local": local,
                        "visitante": visit,
                        **datos
                    })
            except Exception:
                continue

    partidos.sort(key=lambda x: x.get("fecha", ""))
    salida = {
        "actualizado": ahora.isoformat(),
        "total": len(partidos),
        "partidos": partidos
    }
    with open("picks.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
    
