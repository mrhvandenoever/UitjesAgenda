"""
scrape_tivolivredenburg.py — TivoliVredenburg (Utrecht), directe agenda

Gebruik:
    python scrape_tivolivredenburg.py              # scrape, sla op in DB
    python scrape_tivolivredenburg.py --dry-run    # toon events zonder op te slaan

**Herzien 2026-08-17** — was tot dan toe een Songkick-omweg (alleen live-
muziek, ~9 shows), omdat tivolivredenburg.nl zelf een "bevestigde Cloudflare
bot-challenge" zou tonen (2026-08-15, "herbevestigd"). Bij het uitzoeken van
2 kapotte links (Filth/Alcest, gemeld door Michiel) bleek dat niet meer te
kloppen: een plain `urllib`-fetch van `/agenda/` en van losse event-URL's
werkt gewoon, geen "Just a moment..."-interstitial ergens in de pagina. De
eerder gevonden term "challenge-platform" bleek Cloudflare's passieve
JS-bot-analytics-script te zijn (`/cdn-cgi/challenge-platform/scripts/
jsd/main.js`), geen daadwerkelijke blokkade. Zie decisions.md 2026-08-17
voor de volledige analyse. Dit is dus GEEN bot-detectie-omzeiling (de
principiële grens in ARCHITECTURE.md §Playwright-scrapers blijft
overeind) — de blokkade bestond kennelijk niet (meer).

Dekt nu de VOLLEDIGE agenda (theater, cabaret, klassiek, alles — niet
alleen live-muziek zoals Songkick), via `/agenda/page/N/`. Elke pagina
toont 20 events; paginering loopt door tot een 404 (dynamisch bepaald,
2026-08-17 was dat pagina 43 — hardcoderen zou dit na verloop van tijd
laten achterlopen).

De datum staat gewoon in de event-URL zelf (`.../agenda/22763649/
filth-17-08-2026` eindigt op `-DD-MM-YYYY`) — geen aparte datumtekst-
parsing nodig, 100% betrouwbaar gebleken over een steekproef van bijna
100 events verspreid over de hele paginareeks.
"""

import urllib.request
import urllib.error
import re
import time
import html as html_lib
import argparse
from datetime import date
from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context
from parallel_fetch import fetch_batches

SSL_CTX = create_context()
# Een eigen context mist twee TLS-extensies die http.client zelf zet als je GEEN context meegeeft: ALPN ('http/1.1') en
# post_handshake_auth. In de geplande taak gaf Cloudflare daardoor een challenge (403, `cf-mitigated: challenge`), terwijl de
# standaardcontext 200 kreeg; gemeten 2026-12-12: alleen post_handshake_auth was nodig (decisions.md). Dit herstelt het
# standaardgedrag van urllib; er wordt geen browser nagebootst en niets omzeild. Blijft er een challenge, dan stoppen we zoals voorheen.
SSL_CTX.set_alpn_protocols(['http/1.1'])
SSL_CTX.post_handshake_auth = True

SOURCE   = 'tivolivredenburg'
BASE_URL = 'https://www.tivolivredenburg.nl/agenda/'
VENUE    = 'TivoliVredenburg, Utrecht'

ITEM_PATTERN = re.compile(
    r'agenda-list-item__figure-link" href="([^"]+)" aria-label="([^"]*)"')
DATE_SUFFIX_PATTERN = re.compile(r'-(\d{2})-(\d{2})-(\d{4})$')


def fetch(url: str) -> str:
    """404 (voorbij de laatste pagina) geeft hier een lege string terug
    i.p.v. een exception — zo kan should_stop_fn() dat herkennen als een
    normaal eind-signaal, zie parallel_fetch.py's docstring over waarom dat
    beter is dan een generieke exception-skip."""
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (compatible; uitjesagenda-bot/1.0)',
    })
    try:
        with urllib.request.urlopen(req, timeout=20, context=SSL_CTX) as r:
            return r.read().decode('utf-8', errors='replace')
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return ''
        raise


def page_url(page: int) -> str:
    return BASE_URL if page == 1 else f'{BASE_URL}page/{page}/'


def should_stop(page: int, html_text: str) -> bool:
    return not html_text or 'js-load-more-button' not in html_text


def parse_page(html_text: str) -> list[dict]:
    events = []
    for url, title in ITEM_PATTERN.findall(html_text):
        title = html_lib.unescape(title).strip()
        m = DATE_SUFFIX_PATTERN.search(url)
        if not title or not m:
            continue
        day, month, year = m.groups()
        try:
            iso_date = date(int(year), int(month), int(day)).isoformat()
        except ValueError:
            continue
        events.append({
            'title':  title,
            'date':   iso_date,
            'venue':  VENUE,
            'url':    url,
            'source': SOURCE,
        })
    return events


def scrape(dry_run: bool = False, max_pages: int = 0) -> tuple[int, int]:
    init_db()

    # Onbekend aantal pagina's vooraf (2026-08-17: 43, kan groeien) —
    # batches van 5, stop bij de eerste pagina zonder "load more"-knop.
    # Ruime veiligheidsgrens: 15 batches * 5 = 75 pagina's headroom.
    batch_cap = max_pages if max_pages else 75

    def fetch_all_pages():
        return fetch_batches(
            1, lambda p: fetch(page_url(p)), should_stop, batch_size=5,
            max_batches=(batch_cap // 5) + 1, stop_after_consecutive=1)

    # 2026-11-29 en 2026-11-30 02:00: ELKE pagina gaf 403 (overdag werkt dezelfde aanvraag wel). Dan geen 80 verzoeken tegen een
    # blokkade aan: één proefverzoek, één herpoging na 30 s, en dan stoppen. Niet omzeilen (decisions.md 2026-11-29, Beleid).
    for attempt in range(2):
        try:
            fetch(page_url(1))
            break
        except urllib.error.HTTPError as e:
            if e.code != 403:
                break                                   # andere fouten volgen de gewone weg hieronder
            if attempt == 0:
                time.sleep(30)
                continue
            print("  GEBLOKKEERD (HTTP 403) op pagina 1, ook na een herpoging: niet doorgezet en niet omzeild")
            # Alleen lezen wat de server meldt, zodat we ZIEN wat blokkeert (CDN, bot-controle, tijdslot); niets omzeilen
            hdrs = {k: e.headers.get(k) for k in ('server', 'cf-ray', 'cf-mitigated', 'x-datadome', 'retry-after') if e.headers.get(k)}
            body = ' '.join(e.read(300).decode('utf-8', errors='replace').split())
            print(f"  diagnose: tijd={time.strftime('%H:%M')} headers={hdrs} body={body[:160]!r}")
            # Succesmarker voor run_weekly_refresh.py: een bot-controle is geen crash, dus geen quarantaine; 0 resultaten wordt gemeld
            print("✓ Klaar: 0 gevonden, 0 nieuw in DB (geblokkeerd, bestaande rijen blijven staan)")
            return 0, 0
        except Exception:
            break

    fetched = fetch_all_pages()
    # 2026-11-29 02:00: pagina 1 gaf eenmalig leeg/404 terug en dat telt hier als
    # 'einde van de lijst' -> stil 0 events. Eén herpoging na een korte pauze.
    if not any(h and 'agenda-list-item' in h for _, h, _ in fetched):
        time.sleep(30)
        fetched = fetch_all_pages()

    all_events = []
    seen = set()
    for page, html_text, exc in fetched:
        if max_pages and page > max_pages:
            break
        if exc is not None:
            print(f"  Pagina {page}: FOUT: {exc}")
            continue
        if not html_text:
            continue
        for ev in parse_page(html_text):
            key = (ev['title'], ev['date'])
            if key in seen:
                continue
            seen.add(key)
            all_events.append(ev)
        if 'js-load-more-button' not in html_text:
            break

    found = len(all_events)

    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']}] {ev['title']}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    if unchanged(SOURCE, all_events):
        log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
        print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
        return found, 0

    added = 0
    for ev in all_events:
        if insert_event(ev):
            added += 1
    log_scrape(SOURCE, found, added)
    print(f"✓ Klaar: {found} gevonden, {added} nieuw in DB")
    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--max', type=int, default=0, metavar='N', help='max N pagina\'s (test)')
    args = parser.parse_args()

    print(f"Scraping TivoliVredenburg (directe agenda) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run, max_pages=args.max)
