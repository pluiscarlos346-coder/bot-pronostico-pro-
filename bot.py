        if dep == "soccer":
            xgl = round(max(0.35, min(3.8, al * dv * avg * 1.12 * pen_l)), 2)
            xgv = round(max(0.25, min(3.4, av * dl * avg * 0.92 * pen_v)), 2)
            
            # Promedios por partido (igual que en ESPN)
            gf_prom_l = round(tl["gf"] / tl["pj"], 2)
            ga_prom_l = round(tl["ga"] / tl["pj"], 2)
            gf_prom_v = round(tv["gf"] / tv["pj"], 2)
            ga_prom_v = round(tv["ga"] / tv["pj"], 2)
            
            rl_txt = f"{rec_l} | GF:{gf_prom_l} GA:{ga_prom_l}"
            rv_txt = f"{rec_v} | GF:{gf_prom_v} GA:{ga_prom_v}"
            return xgl, xgv, rl_txt, rv_txt
            
