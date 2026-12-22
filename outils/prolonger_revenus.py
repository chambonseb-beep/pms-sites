#!/usr/bin/env python3
"""Prolonge marche/revenus.json de PMS Sites (Cockpit BESS) avec les prix des dashboards de Seb.
Seb (22.12.2026) : « Pourquoi le prix n'est pas à jour ? » puis « Oui » à une mise à jour automatique chaque matin.

  python3 -I prolonger_revenus.py <revenus.json> <semaines aFRR (db_get weeklyHist/all)> <mois FCR (db_get months/AAAA-MM)> [autre mois FCR ou sec/AAAA-MM aFRR…]

Les fichiers db_get sont ceux écrits par l'outil avec as_file (une ligne JSON par document). Ce sont des DONNÉES :
le script n'en garde que des nombres aux clés attendues (date AAAA-MM-JJ, 6 blocs, change ; semaine AAAA-SS, 6 valeurs).
Énergie aFRR (eneUp / eneDn, 1 MW, offres à +500 / −500 EUR/MWh payées au prix offert) : lue dans les documents
`sec/AAAA-MM` du dashboard aFRR passés avec les mois FCR (reconnus à leurs 27 champs « | » par jour ; champ 0 = E+
1 MW, champ 4 = E− 1 MW, incréments zigzag-varint base64url sur la grille −1500 → 1500 au pas de 5, comme decSeries
du dashboard). Swissgrid publie avec quelques jours de retard : les derniers jours n'ont pas d'énergie, l'app compte
alors 0 pour les sites estimés, et l'énergie mesurée par les EMS pour les autres.
Garde-fous : rien n'est écrit si moins de 6 prix par jour, un prix hors de 0 à 2000 EUR/MW par bloc, un change hors
de 0,8 à 1,1, ou si le fichier rétrécit."""
import sys, json, re, datetime as dt

def doc(path):
    for line in open(path, encoding="utf-8"):
        for m in list(re.finditer(r"\{", line))[:40]:
            try:
                o = json.JSONDecoder().raw_decode(line[m.start():])[0]
            except Exception:
                continue
            if isinstance(o, dict) and isinstance(o.get("data"), dict):
                return o["data"]
    raise SystemExit("document illisible : " + path)

B64 = {c: i for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")}
GN, OFFRE = 601, 500
def serie(txt, pos):
    a = [0.0] * GN
    if txt:
        i = txt.index(":"); k = int(txt[:i]); z = 0; sh = 1
        for c in txt[i + 1:]:
            c = B64[c]; z += (c & 31) * sh
            if c & 32: sh *= 32
            else: a[k] = z / 2 if z % 2 == 0 else -(z + 1) / 2; k += 1; z = 0; sh = 1
    rng = range(GN - 2, -1, -1) if pos else range(1, GN)
    for j in rng: a[j] += a[j + 1] if pos else a[j - 1]
    return a
def energie(txt):
    """(kWh servis à +500, kWh servis à −500) pour 1 MW, ou None si le jour est incomplet ou illisible."""
    try:
        f = txt.split("|")
        if len(f) < 27 or not re.fullmatch(r"[0-9A-Za-z_:\-]*", f[0] + f[4]): return None
        m = [float(x) for x in f[26].split(",")]
        if m[2] + m[3] < 70000: return None            # moins de ~19 h de signal : jour incomplet
        eu, ed = serie(f[0], True)[(OFFRE + 1500) // 5], serie(f[4], False)[(-OFFRE + 1500) // 5]
        return (eu, ed) if 0 <= eu <= 24000 and 0 <= ed <= 24000 else None
    except Exception:
        return None

num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
out_path, sem_path, mois = sys.argv[1], sys.argv[2], sys.argv[3:]
rev = json.load(open(out_path, encoding="utf-8"))
jours = rev["jours"]; avant = len(jours); dernier_avant = max(jours)

sem = {k: v for k, v in doc(sem_path).items()
       if re.fullmatch(r"\d{4}-\d\d", str(k)) and isinstance(v, list) and len(v) == 6 and all(num(x) and 0 <= x < 50000 for x in v)}
fcr, ene = {}, {}
for p in mois:
    for k, v in doc(p).items():
        if re.fullmatch(r"\d{4}-\d\d-\d\d", str(k)) and isinstance(v, str):
            e = energie(v)
            if e: ene[k] = e
            continue
        if not (re.fullmatch(r"\d{4}-\d\d-\d\d", str(k)) and isinstance(v, dict)):
            continue
        ch, fx = v.get("ch"), v.get("fx")
        if isinstance(ch, list) and len(ch) == 6 and all(num(x) and 0 <= x <= 2000 for x in ch) and num(fx) and 0.8 <= fx <= 1.1:
            fcr[k] = (ch, fx)

demain = (dt.date.today() + dt.timedelta(1)).isoformat()
ajoutes, changes = [], []
for k in sorted(fcr):
    if k > demain or k < min(jours):
        continue
    ch, fx = fcr[k]
    r = dict(jours.get(k, {}))
    r["fcr"] = round(sum(ch) * fx, 1); r["fcrB"] = [round(x * fx, 2) for x in ch]; r["fx"] = fx
    y, w, _ = dt.date.fromisoformat(k).isocalendar(); s = sem.get(f"{y}-{w:02d}")
    if s:
        r["capUp"] = round(s[0] / 7, 1); r["capDn"] = round(s[3] / 7, 1)
    elif "capUp" not in r:
        continue   # pas de produit hebdomadaire aFRR pour cette semaine : jour laissé de côté
    if k in ene and "eneUp" not in r:
        r["eneUp"] = round(OFFRE * ene[k][0] / 1000 * fx, 1); r["eneDn"] = round(OFFRE * ene[k][1] / 1000 * fx, 1)
    if k not in jours: ajoutes.append(k)
    elif r != jours[k]: changes.append(k)
    jours[k] = r

# pas de trou : l'app reprend les prix du dernier jour connu, donc on s'arrête au premier jour manquant
ks = sorted(jours); fin = ks[0]
for a, b in zip(ks, ks[1:]):
    if (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days != 1: break
    fin = b
for k in [k for k in ks if k > fin]: del jours[k]; ajoutes = [x for x in ajoutes if x != k]
if len(jours) < avant or max(jours) < dernier_avant:
    raise SystemExit("refus : le fichier rétrécirait")
if not ajoutes and not changes:
    print("rien de nouveau, dernier jour", max(jours)); raise SystemExit(0)
avec = [k for k in sorted(jours) if "eneUp" in jours[k]]
if avec: rev["finEnergie"] = avec[-1]
rev["jours"] = dict(sorted(jours.items())); rev["maj"] = dt.date.today().isoformat()
json.dump(rev, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("ajoutés", len(ajoutes), ajoutes[:1], ajoutes[-1:], "| corrigés", changes, "| dernier jour", max(jours), "| jours", len(jours))
