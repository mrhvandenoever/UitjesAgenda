"""
scrape_princessehof.py — Keramiekmuseum Princessehof (Leeuwarden): tentoonstellingen en activiteiten, zonder browser

Gebruik:
    python scrape_princessehof.py              # scrape, sla op in DB
    python scrape_princessehof.py --dry-run    # toon events zonder op te slaan

HERBOUWD 2026-11-30 uit de blinde versie van het derde experiment (31 items i.p.v. 6; was Playwright). princessehof.nl is een Nuxt 2-site die
server-side wordt gerenderd: de lijstpagina's bevatten alle items als `window.__NUXT__`-state (een JS-IIFE) in de HTML, met ISO-datums, dus het
jaar komt uit de bron. De state wordt met een eigen minimale parser gelezen, zonder JavaScript uit te voeren (de eerste ~140 regels hieronder).
Tentoonstellingen (met `date_end`) en activiteiten; rondleidingen met losse data worden uitgesplitst per datum, de tijd komt van de detailpagina
(de lijst heeft een onbetrouwbare standaardtijd). Tweede route: de sitemap (892 adressen) kwam bij de bouw exact overeen met de lijst van 72
tentoonstellingen; elke run meldt sitemap-adressen die niet in de lijsten staan. Weggelaten: vaste opstellingen met een plaatsvervangende
einddatum van meer dan 3 jaar (Gouden Vrienden, Van Oost en West, Thuis bij Escher, Maria Louise, Atelier Van der Vaart, Eetkamer Meu) en
'op aanvraag' (Prikkelarm privébezoek). Een bot-controle (403/429/503, captcha) stopt de run: niet omzeild. robots.txt bestaat niet (404).
"""
import argparse
import re, json

TOK = re.compile(r'''\s*(?:
 (?P<str>"(?:[^"\x5c]|\x5c.)*"|'(?:[^'\x5c]|\x5c.)*')|
 (?P<num>-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|
 (?P<id>[A-Za-z_$][\w$]*)|
 (?P<p>[{}\[\]().,:;=!+-])
)''', re.X)

class P:
    def __init__(self, s):
        self.t = []
        pos = 0
        s = s.rstrip()
        while pos < len(s):
            m = TOK.match(s, pos)
            if not m or m.end() == pos:
                raise ValueError('token fout bij %d: %r' % (pos, s[pos:pos+40]))
            pos = m.end()
            k = m.lastgroup
            self.t.append((k, m.group(k)))
        self.i = 0
    def peek(self): return self.t[self.i] if self.i < len(self.t) else (None, None)
    def next(self):
        x = self.t[self.i]; self.i += 1; return x
    def eat(self, v):
        k, x = self.next()
        if x != v: raise ValueError('verwacht %r kreeg %r bij %d' % (v, x, self.i))

def js_string(raw):
    if raw[0] == "'":
        raw = '"' + raw[1:-1].replace('"', '\\"') + '"'
    raw = re.sub(r'\\x([0-9a-fA-F]{2})', lambda m: chr(92) + 'u00' + m.group(1), raw)
    raw = raw.replace(chr(92) + "'", "'")
    return json.loads(raw, strict=False)

def parse_expr(p, env):
    k, v = p.next()
    if k == 'str': return js_string(v)
    if k == 'num': return float(v) if ('.' in v or 'e' in v.lower()) else int(v)
    if k == 'p' and v == '!':
        k2, v2 = p.next(); return not bool(int(v2))
    if k == 'p' and v == '-':
        k2, v2 = p.next(); return -int(v2)
    if k == 'p' and v == '{':
        o = {}
        while p.peek()[1] != '}':
            k2, key = p.next()
            if k2 == 'str': key = js_string(key)
            p.eat(':'); o[key] = parse_expr(p, env)
            if p.peek()[1] == ',': p.next()
        p.eat('}'); return o
    if k == 'p' and v == '[':
        a = []
        while p.peek()[1] != ']':
            a.append(parse_expr(p, env))
            if p.peek()[1] == ',': p.next()
        p.eat(']'); return a
    if k == 'id':
        if v == 'void':
            p.next(); return None
        if v == 'null': return None
        if v == 'true': return True
        if v == 'false': return False
        if v == 'function': raise ValueError('function in data')
        if v == 'Array':
            p.eat('('); n = int(p.next()[1]); p.eat(')'); return [None] * n
        return env[v]
    raise ValueError('onverwacht %r %r' % (k, v))

def parse_nuxt(html):
    i = html.index('window.__NUXT__=')
    j = html.index('</script>', i)
    code = html[i + len('window.__NUXT__='):j].strip().rstrip(';')
    m = re.match(r'\(function\(([^)]*)\)\{', code)
    params = [x for x in m.group(1).split(',') if x]
    body_start = m.end()
    r = code.rindex('}(')
    body = code[body_start:r]
    args_src = code[r + 2:]
    assert args_src.endswith(')')
    args_src = args_src[:-1]
    if args_src.endswith(')'): args_src = args_src[:-1]
    p = P('[' + args_src + ']')
    env0 = {}
    p.eat('[')
    vals = []
    while p.peek()[1] != ']':
        vals.append(parse_expr(p, env0))
        if p.peek()[1] == ',': p.next()
    env = dict(zip(params, vals))
    # body: toewijzingen op parameters, dan return
    q = P(body)
    while True:
        k, v = q.peek()
        if v == 'return':
            q.next(); return parse_expr(q, env)
        # lhs: id (.id | [expr])*
        k, name = q.next()
        target = env[name]
        path = []
        while q.peek()[1] in ('.', '['):
            if q.peek()[1] == '.':
                q.next(); path.append(q.next()[1])
            else:
                q.next(); path.append(parse_expr(q, env)); q.eat(']')
        q.eat('=')
        val = parse_expr(q, env)
        if q.peek()[1] == ';': q.next()
        if not path: env[name] = val
        else:
            for kk in path[:-1]: target = target[kk]
            target[path[-1]] = val


# ---------------------------------------------------------------------------
# Scraper Keramiekmuseum Princessehof (Leeuwarden)
#
# Bron: princessehof.nl is een Nuxt 2-site (server-gerenderd). De lijstpagina's
# bevatten de volledige itemlijst als window.__NUXT__-state in de paginabron
# (geen API-sleutel, geen headless browser). De tentoonstellingenlijst wordt in
# de browser pas door JS uit die state getekend, maar staat dus wel in de bron.
# Jaartallen komen uit de state (ISO-datums) of uit de detailpagina's.
# ---------------------------------------------------------------------------
import os
import sys
import time
import html as htmlmod
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import date, datetime
from pathlib import Path


from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
import ssl_fix  # noqa: F401  (patcht de standaard SSL-context, zie ssl_fix.py)

SOURCE = "princessehof"
UA = "uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)"
BASE = "https://www.princessehof.nl"
VENUE = "Keramiekmuseum Princessehof, Leeuwarden"
CITY = "Leeuwarden"
MAX_REQUESTS = 80
MIN_INTERVAL = 1.1  # seconden tussen verzoeken (max 1 per seconde)
TODAY = date.today()

MONTHS = {"januari": 1, "februari": 2, "maart": 3, "april": 4, "mei": 5, "juni": 6,
          "juli": 7, "augustus": 8, "september": 9, "oktober": 10, "november": 11,
          "december": 12}
MONTH_RE = "|".join(MONTHS)

# labels van activiteitenkaarten (uit de site-JS): 131 = periode, 132 = binnenkort,
# 133 = op aanvraag, 134 = doorlopend, 136 = vaste datum
LABEL_ON_REQUEST = "133"


class BotCheckError(RuntimeError):
    pass


class Client:
    """Eenvoudige HTTP-client: 1 verzoek/seconde, max 80 verzoeken, robots.txt."""

    def __init__(self):
        self.count = 0
        self.last = 0.0
        self.robots = urllib.robotparser.RobotFileParser()
        self.robots.parse([])  # leeg = alles toegestaan, tot robots.txt gelezen is
        self.log = []

    def _get(self, url):
        if self.count >= MAX_REQUESTS:
            raise RuntimeError("verzoekenlimiet bereikt")
        wait = MIN_INTERVAL - (time.time() - self.last)
        if wait > 0:
            time.sleep(wait)
        self.last = time.time()
        self.count += 1
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read()
                status = resp.status
        except urllib.error.HTTPError as e:
            if e.code in (403, 429, 503):
                raise BotCheckError("HTTP %d op %s: stoppen, geen omweg" % (e.code, url))
            self.log.append("HTTP %d %s" % (e.code, url))
            return e.code, b""
        text = body.decode("utf-8", errors="replace")
        low = text[:4000].lower()
        if "captcha" in low or "just a moment" in low or "cf-chl" in low:
            raise BotCheckError("bot-controle gedetecteerd op " + url)
        return status, body

    def load_robots(self):
        status, body = self._get(BASE + "/robots.txt")
        if status == 200:
            self.robots = urllib.robotparser.RobotFileParser()
            self.robots.parse(body.decode("utf-8", errors="replace").splitlines())
        # 404 = geen robots.txt = geen beperkingen

    def fetch(self, path):
        url = path if path.startswith("http") else BASE + urllib.parse.quote(path, safe="/%:?=&")
        if not self.robots.can_fetch(UA, url):
            self.log.append("robots.txt verbiedt " + url)
            return None
        status, body = self._get(url)
        if status != 200:
            return None
        return body.decode("utf-8", errors="replace")


def controls(item):
    """Controls van een kaart als {alias: value}."""
    return {c["alias"]: c.get("value") for c in item["template"]["controls"]}


def parse_iso(value):
    return datetime.strptime(value[:19], "%Y-%m-%dT%H:%M:%S")


def list_items(page_html, alias):
    """Alle kaarten met gegeven alias uit de NUXT-state van een lijstpagina."""
    state = parse_nuxt(page_html)
    sections = state["data"][0]["category"]["sections"]
    items = [i for s in sections for i in s["items"] if i.get("alias") == alias]
    return items


def page_text(page_html):
    """Zichtbare tekst van de detailpagina (zonder script/style en footer)."""
    b = re.sub(r"<script.*?</script>", " ", page_html, flags=re.S)
    b = re.sub(r"<style.*?</style>", " ", b, flags=re.S)
    t = htmlmod.unescape(re.sub(r"<[^>]+>", "\n", b))
    t = re.sub(r"\s+", " ", t)
    cut = t.find("Postadres")
    return t[:cut] if cut > 0 else t


def parse_time(text):
    """Eerste starttijd na 'Tijd:' als HH:MM, anders None."""
    m = re.search(r"Tijd:\s*(?:Rondleiding\s*)?(\d{1,2})[.:](\d{2})", text)
    if not m:
        return None
    return "%02d:%02d" % (int(m.group(1)), int(m.group(2)))


def parse_date_list(text, start, end):
    """Expliciete datumlijst na 'Data:' (bv. '18 oktober, 1,15 & 29 november, ...').
    Het jaar volgt uit de periode in de lijst: loopt op zodra de maand terugspringt."""
    m = re.search(r"Data:\s*(.*?)\s*Tijd:", text)
    if not m:
        return None
    out = []
    year, prev_month = start.year, start.month
    for g in re.finditer(r"((?:\d{1,2}[\s,&]*)+)\s*(%s)" % MONTH_RE, m.group(1), re.I):
        month = MONTHS[g.group(2).lower()]
        if month < prev_month:
            year += 1
        prev_month = month
        for d in re.findall(r"\d{1,2}", g.group(1)):
            out.append(date(year, month, int(d)))
    if not out or not all(start <= d <= end for d in out):
        return None
    return out


def parse_single_date(text):
    """'Datum: zaterdag 15 mei 2027' -> date, anders None."""
    m = re.search(r"Datum:\s*(?:[a-z]+\s+)?(\d{1,2})\s+(%s)\s+(\d{4})" % MONTH_RE, text, re.I)
    if not m:
        return None
    return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))


def build_event(title, start, end, time_, link, status=None):
    ev = {
        "title": title,
        "date": start.isoformat(),
        "date_end": end.isoformat() if end and end != start else None,
        "time": time_,
        "venue": VENUE,
        "city": CITY,
        "url": BASE + urllib.parse.quote(link, safe="/%"),
    }
    if status:
        ev["status"] = status
    return ev


def status_from(*texts):
    blob = " ".join(t for t in texts if t).lower()
    if re.search(r"geannuleerd|afgelast", blob):
        return "geannuleerd"
    if "uitverkocht" in blob:
        return "uitverkocht"
    return None


def scrape_exhibitions(client, warnings):
    page = client.fetch("/te-zien-en-te-doen/tentoonstellingen")
    if page is None:
        raise RuntimeError("tentoonstellingenpagina niet opgehaald")
    events, seen_links = [], set()
    for item in list_items(page, "ExhibitionCard"):
        c = controls(item)
        link = c.get("button_internal_link")
        if not c.get("startdate_time") or not c.get("enddate_time") or not link:
            warnings.append("tentoonstelling zonder datum/link: %s" % item.get("name"))
            continue
        start = parse_iso(c["startdate_time"]).date()
        end = parse_iso(c["enddate_time"]).date()
        link = link.replace("​", "")
        seen_links.add(link.lower())
        if end < TODAY:
            continue
        if (end - start).days > 3 * 365:
            # vaste opstelling met plaatsvervangende einddatum (bv. 2035), geen tentoonstelling
            warnings.append("overgeslagen (vaste opstelling %s t/m %s): %s" % (start, end, c.get("title")))
            continue
        events.append(build_event(c.get("title") or item["name"], start, end, None, link,
                                  status_from(c.get("title"))))
    return events, seen_links


def scrape_activities(client, warnings):
    page = client.fetch("/te-zien-en-te-doen/activiteiten")
    if page is None:
        raise RuntimeError("activiteitenpagina niet opgehaald")
    events, seen_links = [], set()
    for item in list_items(page, "ActivityCard"):
        c = controls(item)
        link = c.get("button_internal_link") or ""
        if not link.startswith("/"):
            continue  # externe link (ander museum): niet van ons
        seen_links.add(link.lower())
        start_dt, end_dt = parse_iso(c["startdate_time"]), parse_iso(c["enddate_time"])
        start, end = start_dt.date(), end_dt.date()
        if end < TODAY:
            continue
        if str(c.get("label")) == LABEL_ON_REQUEST:
            warnings.append("overgeslagen (op aanvraag, geen vaste datum): %s" % c["title"])
            continue
        title = c.get("title") or item["name"]
        status = status_from(title, c.get("button_text"))

        # Detailpagina: tijd en exacte data staan daar; de lijst heeft alleen een
        # (onbetrouwbare) standaardtijd. Zonder detailpagina dus tijd = None.
        detail = client.fetch(link)
        text = page_text(detail) if detail else ""
        if not detail:
            warnings.append("detailpagina niet bereikbaar, tijd onbekend: %s" % link)
        time_ = parse_time(text)

        dates = parse_date_list(text, start, end) if text else None
        if dates:  # losse rondleidingsdata: één event per datum
            for d in dates:
                if d >= TODAY:
                    events.append(build_event(title, d, None, time_, link, status))
            continue

        if start == end:
            detail_date = parse_single_date(text) if text else None
            if detail_date and detail_date != start:
                warnings.append("datum lijst %s != detailpagina %s: %s (detail gebruikt)"
                                % (start, detail_date, link))
                start = end = detail_date
        events.append(build_event(title, start, end, time_, link, status))
    return events, seen_links


def check_sitemap(client, listed_links, warnings):
    """Tweede route: sitemap met alle URL's; meld niet-gearchiveerde item-URL's die
    niet in de lijsten staan (ter controle op ontbrekende items)."""
    xml = client.fetch(BASE + "/sitemap.xml?steID=9")
    if xml is None:
        warnings.append("sitemap niet opgehaald")
        return
    urls = [urllib.parse.unquote(u).replace(BASE, "").replace("​", "").lower()
            for u in re.findall(r"<loc>(.*?)</loc>", xml)]
    listed = {urllib.parse.unquote(x).lower() for x in listed_links}
    extra = [u for u in urls
             if re.match(r"/te-zien-en-te-doen/(tentoonstellingen|activiteiten)/[^/]+$", u)
             and "/geweest" not in u and "/archief" not in u and u not in listed]
    for u in extra:
        warnings.append("in sitemap maar niet in lijst (handmatig te beoordelen): " + u)


def collect_events() -> list[dict]:
    client = Client()
    warnings = []
    client.load_robots()
    ex_events, ex_links = scrape_exhibitions(client, warnings)
    act_events, act_links = scrape_activities(client, warnings)
    check_sitemap(client, ex_links | act_links, warnings)
    for w in client.log + warnings:
        print("  let op:", w)
    return [e for e in ex_events + act_events if (e["date_end"] or e["date"]) >= TODAY.isoformat()]


def build_events(raw: list[dict]) -> list[dict]:
    out = []
    for e in raw:
        if e.get("status") == "geannuleerd":
            continue
        ev = {"title": e["title"] + (" (UITVERKOCHT)" if e.get("status") == "uitverkocht" else ""), "date": e["date"],
              "time": e.get("time"), "venue": VENUE, "city": CITY, "province": "Friesland", "url": e["url"], "source": SOURCE}
        if e.get("date_end"):
            ev["date_end"] = e["date_end"]
            ev["cats"] = ["expositie"]
        out.append(ev)
    return sorted(out, key=lambda e: (e["date"], e["time"] or "", e["title"]))


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        all_events = build_events(collect_events())
        if not all_events:
            raise RuntimeError("geen items gevonden (site-structuur gewijzigd?)")
    except BotCheckError as e:
        print(f"  GESTOPT: {e}")
        return 0, 0
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            end_txt = f" t/m {ev['date_end']}" if ev.get("date_end") else ""
            print(f"    [{ev['date']}{end_txt} {ev['time'] or '?'}] {ev['title']}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    delete_stale(SOURCE, all_events)
    if unchanged(SOURCE, all_events):
        log_scrape(SOURCE, found, 0, notes="ongewijzigd sinds vorige run, geskipt")
        print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
        return found, 0

    added = sum(1 for ev in all_events if insert_event(ev))
    log_scrape(SOURCE, found, added)
    print(f"✓ Klaar: {found} gevonden, {added} nieuw in DB")
    return found, added


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(f"Scraping Princessehof (plain urllib) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
