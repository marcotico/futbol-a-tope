#!/usr/bin/env python3
"""Robot de Fútbol a Tope.

Cada hora, desde GitHub Actions:
- Descarga resultados, calendario, clasificaciones y goleadores de football-data.org
  (necesita el secreto FOOTBALL_DATA_TOKEN) y los guarda en datos.json.
- Recoge titulares de prensa sobre los equipos favoritos (Google Noticias, en español)
  y los guarda en noticias.json.
- Escribe robot/informe.md con lo que ha ido bien y lo que no.

Solo usa la biblioteca estándar de Python: no hace falta instalar nada.
"""
import json
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MADRID = ZoneInfo("Europe/Madrid")
AHORA = datetime.now(timezone.utc)
UA = "Mozilla/5.0 (FutbolATope robot; +https://marcotico.github.io/futbol-a-tope/)"

COMPETICIONES = {  # clave de la app -> código de football-data.org
    "laliga": "PD",
    "premier": "PL",
    "seriea": "SA",
    "bundes": "BL1",
    "ligue1": "FL1",
    "ucl": "CL",
}
NOMBRE_COMP = {"laliga": "LaLiga", "premier": "Premier League", "seriea": "Serie A",
               "bundes": "Bundesliga", "ligue1": "Ligue 1", "ucl": "Champions"}

# Nombres de football-data.org -> nombres que usa la app (para escudos y favoritos)
NOMBRES = {
    # España
    "barca": "Barcelona", "fc barcelona": "Barcelona", "barcelona": "Barcelona",
    "real madrid": "Real Madrid", "real madrid cf": "Real Madrid",
    "atleti": "Atlético", "club atletico de madrid": "Atlético", "atletico madrid": "Atlético", "atletico": "Atlético",
    "osasuna": "Osasuna", "ca osasuna": "Osasuna",
    "athletic": "Athletic", "athletic club": "Athletic", "athletic bilbao": "Athletic",
    "espanyol": "Espanyol", "rcd espanyol de barcelona": "Espanyol",
    "alaves": "Alavés", "deportivo alaves": "Alavés",
    "deportivo": "Deportivo", "rc deportivo": "Deportivo", "rc deportivo la coruna": "Deportivo", "deportivo la coruna": "Deportivo",
    "rayo vallecano": "Rayo", "rayo": "Rayo",
    "valencia": "Valencia", "valencia cf": "Valencia",
    "sevilla": "Sevilla", "sevilla fc": "Sevilla",
    "real betis": "Betis", "betis": "Betis", "real betis balompie": "Betis",
    "celta": "Celta", "rc celta": "Celta", "rc celta de vigo": "Celta", "celta vigo": "Celta",
    "villarreal": "Villarreal", "villarreal cf": "Villarreal",
    "racing": "Racing", "racing santander": "Racing", "real racing club de santander": "Racing",
    "real sociedad": "Real Sociedad", "real sociedad de futbol": "Real Sociedad",
    "malaga": "Málaga", "malaga cf": "Málaga",
    "getafe": "Getafe", "getafe cf": "Getafe",
    "levante": "Levante", "levante ud": "Levante",
    "elche": "Elche", "elche cf": "Elche",
    # Inglaterra
    "liverpool": "Liverpool", "liverpool fc": "Liverpool",
    "chelsea": "Chelsea", "chelsea fc": "Chelsea",
    "man city": "Man City", "manchester city": "Man City", "manchester city fc": "Man City",
    "arsenal": "Arsenal", "arsenal fc": "Arsenal",
    "man united": "Man United", "manchester united": "Man United", "manchester united fc": "Man United",
    "brighton hove": "Brighton", "brighton": "Brighton", "brighton & hove albion fc": "Brighton",
    "bournemouth": "Bournemouth", "afc bournemouth": "Bournemouth",
    "leeds united": "Leeds", "leeds": "Leeds", "leeds united fc": "Leeds",
    "everton": "Everton", "everton fc": "Everton",
    "tottenham": "Tottenham", "tottenham hotspur": "Tottenham", "tottenham hotspur fc": "Tottenham",
    "brentford": "Brentford", "brentford fc": "Brentford",
    "hull city": "Hull", "hull": "Hull", "hull city afc": "Hull",
    "aston villa": "Aston Villa", "aston villa fc": "Aston Villa",
    "newcastle": "Newcastle", "newcastle united": "Newcastle", "newcastle united fc": "Newcastle",
    "coventry city": "Coventry", "coventry": "Coventry", "coventry city fc": "Coventry",
    "fulham": "Fulham", "fulham fc": "Fulham",
    "ipswich town": "Ipswich", "ipswich": "Ipswich", "ipswich town fc": "Ipswich",
    "nottingham": "Nottingham", "nottingham forest": "Nottingham", "nottingham forest fc": "Nottingham",
    "sunderland": "Sunderland", "sunderland afc": "Sunderland",
    "crystal palace": "Crystal Palace", "crystal palace fc": "Crystal Palace",
    # Italia
    "inter": "Inter", "fc internazionale milano": "Inter", "internazionale": "Inter",
    "juventus": "Juventus", "juventus fc": "Juventus",
    "milan": "Milan", "ac milan": "Milan",
    "como": "Como", "como 1907": "Como",
    "lazio": "Lazio", "ss lazio": "Lazio",
    "roma": "Roma", "as roma": "Roma",
    "frosinone": "Frosinone", "frosinone calcio": "Frosinone",
    "napoli": "Nápoles", "ssc napoli": "Nápoles",
    "bologna": "Bolonia", "bologna fc 1909": "Bolonia",
    "genoa": "Génova", "genoa cfc": "Génova",
    "cagliari": "Cagliari", "cagliari calcio": "Cagliari",
    "atalanta": "Atalanta", "atalanta bc": "Atalanta",
    "torino": "Torino", "torino fc": "Torino",
    "lecce": "Lecce", "us lecce": "Lecce",
    "fiorentina": "Fiorentina", "acf fiorentina": "Fiorentina",
    "parma": "Parma", "parma calcio 1913": "Parma",
    "sassuolo": "Sassuolo", "us sassuolo calcio": "Sassuolo",
    "monza": "Monza", "ac monza": "Monza",
    "udinese": "Udinese", "udinese calcio": "Udinese",
    "venezia": "Venezia", "venezia fc": "Venezia",
    # Alemania
    "bayern": "Bayern", "fc bayern munchen": "Bayern", "bayern munchen": "Bayern",
    "dortmund": "Dortmund", "borussia dortmund": "Dortmund",
    "leverkusen": "Leverkusen", "bayer 04 leverkusen": "Leverkusen", "bayer leverkusen": "Leverkusen",
    "rb leipzig": "Leipzig", "leipzig": "Leipzig",
    "freiburg": "Friburgo", "sc freiburg": "Friburgo",
    "bremen": "Werder", "werder": "Werder", "sv werder bremen": "Werder", "werder bremen": "Werder",
    "frankfurt": "Frankfurt", "eintracht frankfurt": "Frankfurt",
    "stuttgart": "Stuttgart", "vfb stuttgart": "Stuttgart",
    "elversberg": "Elversberg", "sv elversberg": "Elversberg", "sv 07 elversberg": "Elversberg",
    "augsburg": "Augsburgo", "fc augsburg": "Augsburgo",
    "hoffenheim": "Hoffenheim", "tsg 1899 hoffenheim": "Hoffenheim", "tsg hoffenheim": "Hoffenheim",
    "hsv": "Hamburgo", "hamburger sv": "Hamburgo", "hamburg": "Hamburgo",
    "mainz": "Maguncia", "1. fsv mainz 05": "Maguncia", "mainz 05": "Maguncia",
    "koln": "Colonia", "1. fc koln": "Colonia", "fc koln": "Colonia",
    "paderborn": "Paderborn", "sc paderborn 07": "Paderborn",
    "schalke": "Schalke", "fc schalke 04": "Schalke", "schalke 04": "Schalke",
    "union berlin": "Union Berlin", "1. fc union berlin": "Union Berlin",
    "m'gladbach": "Gladbach", "borussia monchengladbach": "Gladbach", "gladbach": "Gladbach",
    "wolfsburg": "Wolfsburgo", "vfl wolfsburg": "Wolfsburgo",
    # Francia
    "psg": "PSG", "paris saint-germain fc": "PSG", "paris saint-germain": "PSG",
    "paris fc": "Paris FC",
    "lille": "Lille", "lille osc": "Lille",
    "monaco": "Mónaco", "as monaco fc": "Mónaco", "as monaco": "Mónaco",
    "marseille": "Marsella", "olympique de marseille": "Marsella",
    "lyon": "Lyon", "olympique lyonnais": "Lyon",
    "brest": "Brest", "stade brestois 29": "Brest",
    "nice": "Niza", "ogc nice": "Niza",
    "rennes": "Rennes", "stade rennais fc 1901": "Rennes", "stade rennais": "Rennes",
    "lorient": "Lorient", "fc lorient": "Lorient",
    "lens": "Lens", "racing club de lens": "Lens", "rc lens": "Lens",
    "toulouse": "Toulouse", "toulouse fc": "Toulouse",
    "le mans": "Le Mans", "le mans fc": "Le Mans",
    "troyes": "Troyes", "estac troyes": "Troyes",
    "auxerre": "Auxerre", "aj auxerre": "Auxerre",
    "strasbourg": "Estrasburgo", "rc strasbourg alsace": "Estrasburgo",
    "angers": "Angers", "angers sco": "Angers",
    "le havre": "Le Havre", "le havre ac": "Le Havre",
    # Champions
    "club brugge": "Brujas", "club brugge kv": "Brujas", "brugge": "Brujas",
    "sporting cp": "Sporting", "sporting clube de portugal": "Sporting", "sporting": "Sporting",
    "lask": "LASK", "lask linz": "LASK",
    "galatasaray": "Galatasaray", "galatasaray sk": "Galatasaray",
    "fenerbahce": "Fenerbahçe", "fenerbahce sk": "Fenerbahçe",
    "shakhtar": "Shakhtar", "shakhtar donetsk": "Shakhtar", "fc shakhtar donetsk": "Shakhtar",
    "viking": "Viking", "viking fk": "Viking",
    "psv": "PSV", "psv eindhoven": "PSV",
    "bodo/glimt": "Bodø/Glimt", "fk bodo/glimt": "Bodø/Glimt",
    "porto": "Porto", "fc porto": "Porto",
    "aek": "AEK", "aek athens": "AEK", "aek athens fc": "AEK",
    "sabah": "Sabah", "sabah fk": "Sabah",
    "feyenoord": "Feyenoord", "feyenoord rotterdam": "Feyenoord",
    "slavia praha": "Slavia Praga", "sk slavia praha": "Slavia Praga",
    "slovan bratislava": "Slovan", "sk slovan bratislava": "Slovan",
}

# Equipos favoritos para las noticias: nombre en la app -> búsqueda en Google Noticias
NOTICIAS = {
    "Barcelona": '"FC Barcelona" OR "Barça"',
    "Osasuna": "Osasuna",
    "Atlético": '"Atlético de Madrid"',
    "Real Madrid": '"Real Madrid" fútbol',
    "Liverpool": "Liverpool fútbol",
    "Chelsea": "Chelsea fútbol",
    "Man City": '"Manchester City"',
    "Arsenal": "Arsenal fútbol",
    "Man United": '"Manchester United"',
    "Inter": '"Inter de Milán"',
    "Juventus": "Juventus",
    "Milan": '"AC Milan" OR "Milan" fútbol',
    "Como": '"Como 1907" OR "Como de Fàbregas"',
    "Bayern": '"Bayern de Múnich" OR "Bayern Múnich"',
    "Dortmund": '"Borussia Dortmund"',
    "Leverkusen": '"Bayer Leverkusen"',
    "Leipzig": '"RB Leipzig"',
    "PSG": '"PSG" OR "Paris Saint-Germain"',
    "Lille": "Lille fútbol",
    "Mónaco": '"AS Mónaco" OR "Mónaco" fútbol',
    "Marsella": '"Olympique de Marsella" OR "Marsella" fútbol',
}

DIARIOS = {"marca.com": "Marca", "as.com": "AS", "sport.es": "Sport", "mundodeportivo.com": "Mundo Deportivo"}
FILTRO_DIARIOS = " (" + " OR ".join("site:" + d for d in DIARIOS) + ")"

# Palabras que tiene que llevar el titular para contar como noticia del equipo
CLAVES = {
    "Barcelona": ["barca", "barcelona", "culer", "azulgrana", "blaugrana", "flick"],
    "Osasuna": ["osasuna", "rojillo", "el sadar"],
    "Atlético": ["atletico", "atleti", "simeone", "colchoner", "rojiblanc"],
    "Real Madrid": ["real madrid", "madridista", "mourinho", "bernabeu", "merengue", "blanco"],
    "Liverpool": ["liverpool", "reds", "anfield", "iraola"],
    "Chelsea": ["chelsea", "stamford"],
    "Man City": ["manchester city", "man city", "city de", "citizen", "maresca"],
    "Arsenal": ["arsenal", "gunners", "arteta"],
    "Man United": ["manchester united", "man united", "united", "pochettino", "old trafford"],
    "Inter": ["inter "],
    "Juventus": ["juventus", "juve"],
    "Milan": ["milan"],
    "Como": ["como 1907", "fabregas", "del como", "el como", "al como"],
    "Bayern": ["bayern"],
    "Dortmund": ["dortmund", "borussia"],
    "Leverkusen": ["leverkusen"],
    "Leipzig": ["leipzig"],
    "PSG": ["psg", "paris saint", "luis enrique"],
    "Lille": ["lille"],
    "Mónaco": ["monaco"],
    "Marsella": ["marsella", "marseille", "olympique"],
}

informe = []


def nota(texto):
    print(texto)
    informe.append(texto)


def normal(texto):
    t = unicodedata.normalize("NFD", texto or "").encode("ascii", "ignore").decode().lower().strip()
    return re.sub(r"\s+", " ", t)


def nombre_app(equipo):
    for clave in ("shortName", "name", "tla"):
        valor = equipo.get(clave)
        if valor and normal(valor) in NOMBRES:
            return NOMBRES[normal(valor)]
    nombre = equipo.get("name") or ""
    limpio = re.sub(r"\b(fc|cf|ac|as|sc|rc|cd|ud|sd|afc|ssc|osc|sk|fk|bc|kv|calcio|club|de|1907|1909|1913|04|05|07|29)\b", " ", normal(nombre))
    limpio = re.sub(r"\s+", " ", limpio).strip()
    if limpio in NOMBRES:
        return NOMBRES[limpio]
    return equipo.get("shortName") or nombre or "?"


def descargar(url, cabeceras=None, intentos=2):
    ultimo = None
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, **(cabeceras or {})})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            ultimo = e
            time.sleep(3 * (i + 1))
    raise ultimo


# ---------------------------------------------------------------- football-data.org
def api(ruta, token):
    datos = descargar("https://api.football-data.org/v4/" + ruta, {"X-Auth-Token": token})
    time.sleep(6.5)  # plan gratuito: 10 consultas por minuto
    return json.loads(datos)


def fecha_hora(utc):
    dt = datetime.fromisoformat(utc.replace("Z", "+00:00")).astimezone(MADRID)
    return dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M")


ETAPAS = {
    "PLAYOFFS": "Eliminatoria", "PLAYOFF_ROUND": "Eliminatoria", "LAST_16": "Octavos",
    "ROUND_OF_16": "Octavos", "QUARTER_FINALS": "Cuartos", "SEMI_FINALS": "Semifinales", "FINAL": "Final",
}


def jornadas(partidos):
    grupos = {}
    for p in partidos:
        etapa = p.get("stage") or "REGULAR_SEASON"
        jornada = p.get("matchday")
        clave = (etapa, jornada)
        grupos.setdefault(clave, []).append(p)
    lista = []
    for (etapa, jornada), ps in grupos.items():
        ps.sort(key=lambda x: x.get("utcDate") or "")
        if etapa in ("REGULAR_SEASON", "LEAGUE_STAGE") or etapa not in ETAPAS:
            etiqueta = f"Jornada {jornada}" if jornada else "Jornada"
        else:
            etiqueta = ETAPAS[etapa] + (f" ({'ida' if jornada == 1 else 'vuelta'})" if jornada in (1, 2) and etapa != "FINAL" else "")
        partidos_app, jugados = [], 0
        for p in ps:
            h = nombre_app(p.get("homeTeam") or {})
            a = nombre_app(p.get("awayTeam") or {})
            if not p.get("utcDate") or h == "?" or a == "?":
                continue
            d, t = fecha_hora(p["utcDate"])
            estado = p.get("status")
            marcador = (p.get("score") or {}).get("fullTime") or {}
            if estado in ("FINISHED", "AWARDED", "IN_PLAY", "PAUSED") and marcador.get("home") is not None:
                partidos_app.append({"h": h, "a": a, "hs": marcador["home"], "as": marcador["away"], "d": d})
                jugados += 1
            elif estado in ("POSTPONED", "SUSPENDED", "CANCELLED"):
                partidos_app.append({"h": h, "a": a, "d": d})
            else:
                partidos_app.append({"h": h, "a": a, "d": d, "t": t})
        if not partidos_app:
            continue
        ronda = {"label": etiqueta, "date": partidos_app[0]["d"], "matches": partidos_app, "_inicio": ps[0]["utcDate"], "_jugados": jugados}
        if jugados == 0:
            ronda["up"] = 1
        lista.append(ronda)
    lista.sort(key=lambda r: r["_inicio"])
    # Jornada anterior, última jugada, y las dos siguientes
    ultima = max((i for i, r in enumerate(lista) if r["_jugados"]), default=-1)
    desde = max(0, ultima - 1)
    elegidas = lista[desde: ultima + 3] if ultima >= 0 else lista[:2]
    for r in elegidas:
        r.pop("_inicio", None)
        r.pop("_jugados", None)
    return elegidas


def tabla(standings, es_ucl):
    total = next((s for s in standings.get("standings", []) if s.get("type") == "TOTAL"), None)
    if not total:
        return []
    filas = []
    for f in total.get("table", []):
        n = nombre_app(f.get("team") or {})
        if es_ucl:
            dg = f.get("goalDifference", 0)
            filas.append([n, f.get("playedGames", 0), ("+%d" % dg) if dg > 0 else ("−%d" % -dg if dg < 0 else "0"), f.get("points", 0)])
        else:
            filas.append([n, f.get("playedGames", 0), f.get("won", 0), f.get("draw", 0), f.get("lost", 0),
                          f.get("goalsFor", 0), f.get("goalsAgainst", 0), f.get("points", 0)])
    return filas


def goleadores(datos):
    lista = []
    for s in datos.get("scorers", []):
        jugador = (s.get("player") or {}).get("name")
        goles = s.get("goals")
        if jugador and goles is not None:
            lista.append([jugador, nombre_app(s.get("team") or {}), goles])
    return lista


def actualizar_datos():
    token = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()
    ruta = os.path.join(RAIZ, "datos.json")
    if not token:
        nota("- ⚠️ **Resultados**: falta el secreto FOOTBALL_DATA_TOKEN en GitHub, así que no se han actualizado. Las noticias sí funcionan.")
        return
    try:
        anterior = json.load(open(ruta, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        anterior = {}
    salida = {"actualizado": AHORA.isoformat(), "comps": {}, "tables": {}, "scorers": {}}
    for clave, codigo in COMPETICIONES.items():
        nombre = NOMBRE_COMP[clave]
        try:
            partidos = api(f"competitions/{codigo}/matches", token).get("matches", [])
            salida["comps"][clave] = {"rounds": jornadas(partidos)}
            salida["tables"][clave] = tabla(api(f"competitions/{codigo}/standings", token), clave == "ucl")
            if clave != "ucl":
                salida["scorers"][clave] = goleadores(api(f"competitions/{codigo}/scorers?limit=10", token))
            nota(f"- ✅ **{nombre}**: {len(partidos)} partidos de la temporada leídos, {len(salida['tables'][clave])} equipos en la tabla.")
        except Exception as e:  # noqa: BLE001
            nota(f"- ❌ **{nombre}**: no se ha podido leer ({e}). Se mantienen los datos anteriores.")
            for parte in ("comps", "tables", "scorers"):
                if clave in anterior.get(parte, {}):
                    salida[parte][clave] = anterior[parte][clave]
    if not salida["comps"] and not salida["tables"]:
        return
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, separators=(",", ":"))


# ---------------------------------------------------------------- noticias
def actualizar_noticias():
    ruta = os.path.join(RAIZ, "noticias.json")
    vistos, items = {}, []
    limite = AHORA - timedelta(days=4)
    for equipo, busqueda in NOTICIAS.items():
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": "(" + busqueda + ")" + FILTRO_DIARIOS + " when:3d", "hl": "es", "gl": "ES", "ceid": "ES:es"})
        try:
            raiz = ET.fromstring(descargar(url))
        except Exception as e:  # noqa: BLE001
            nota(f"- ❌ **Noticias de {equipo}**: no se han podido leer ({e}).")
            continue
        n = 0
        for it in raiz.iter("item"):
            titulo = (it.findtext("title") or "").strip()
            enlace = (it.findtext("link") or "").strip()
            fuente_el = it.find("source")
            fuente = (it.findtext("source") or "").strip()
            web = urllib.parse.urlparse((fuente_el.get("url") if fuente_el is not None else "") or "").netloc.lower()
            diario = next((n for d, n in DIARIOS.items() if web == d or web.endswith("." + d)), None)
            if not diario:
                continue
            claro = " " + normal(titulo) + " "
            if not any(c in claro for c in CLAVES.get(equipo, [normal(equipo)])):
                continue
            try:
                cuando = parsedate_to_datetime(it.findtext("pubDate") or "")
            except Exception:  # noqa: BLE001
                continue
            if not titulo or not enlace.startswith("https://") or cuando < limite:
                continue
            if fuente and titulo.endswith(" - " + fuente):
                titulo = titulo[: -len(fuente) - 3].strip()
            clave = normal(titulo)
            if clave in vistos:
                if equipo not in vistos[clave]["eq"]:
                    vistos[clave]["eq"].append(equipo)
                continue
            item = {"t": titulo, "f": diario, "u": enlace, "d": cuando.astimezone(timezone.utc).isoformat(), "eq": [equipo]}
            vistos[clave] = item
            items.append(item)
            n += 1
            if n >= 6:
                break
        nota(f"- ✅ **Noticias de {equipo}**: {n} titulares.")
        time.sleep(1)
    if not items:
        nota("- ⚠️ **Noticias**: no ha llegado ninguna; se mantienen las anteriores.")
        return
    items.sort(key=lambda x: x["d"], reverse=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({"actualizado": AHORA.isoformat(), "items": items[:120]}, f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    nota(f"# Informe del robot\n\nÚltima vuelta: {AHORA.astimezone(MADRID):%d/%m/%Y %H:%M} (hora de Madrid)\n\n## Resultados y clasificaciones\n")
    actualizar_datos()
    nota("\n## Noticias\n")
    actualizar_noticias()
    with open(os.path.join(RAIZ, "robot", "informe.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(informe) + "\n")
