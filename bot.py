import time

def obtener_partidos():
    res = []
    vistos = set()
    hoy = datetime.utcnow()
    # Consultar los próximos 3 días uno por uno (más confiable en ESPN Soccer)
    fechas = [(hoy + timedelta(days=d)).strftime("%Y%m%d") for d in range(3)]
    
    for cfg in COMPETICIONES:
        for fecha_str in fechas:
            url = f"{HOST_API}/apis/site/v2/sports/{cfg['deporte']}/{cfg['slug']}/scoreboard?dates={fecha_str}"
            try:
                req = urllib.request.Request(url, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Accept": "application/json"
                })
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                
                for ev in (data.get("events") or []):
                    eid = str(ev.get("id", ""))
                    if eid in vistos:
                        continue
                    vistos.add(eid)
                    
                    comps = ev.get("competitions", [{}])[0].get("competitors", [])
                    if len(comps) < 2:
                        continue
                    l_obj = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
                    v_obj = next((c for c in comps if c.get("homeAway") == "away"), comps[1])
                    loc = l_obj.get("team", {}).get("displayName", "Local")
                    vis = v_obj.get("team", {}).get("displayName", "Visita")
                    
                    bl, bv = obtener_bajas(
                        cfg["deporte"], cfg["slug"], eid,
                        l_obj.get("team", {}).get("id", ""),
                        v_obj.get("team", {}).get("id", "")
                    )
                    f_raw = ev.get("date", "")
                    res.append({
                        "id": eid or f"{loc}-{vis}",
                        "liga": cfg["nombre"],
                        "fecha": f_raw[:10] if len(f_raw) >= 10 else fecha_str,
                        "hora": f_raw[11:16] if len(f_raw) >= 16 else "00:00",
                        "local": loc,
                        "visitante": vis,
                        "stats": calcular(l_obj, v_obj, loc, vis, cfg["deporte"], bl, bv)
                    })
                time.sleep(0.3)  # Evita bloqueo por exceso de peticiones
            except Exception as e:
                print(f"Error {cfg['nombre']} ({fecha_str}): {e}")
                
    with open("picks.json", "w", encoding="utf-8") as f:
        json.dump({
            "actualizado": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            "total_partidos": len(res),
            "partidos": res
        }, f, ensure_ascii=False, indent=2)
    print(f"Listo: {len(res)} partidos.")
    
