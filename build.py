#!/usr/bin/env python3
"""
WegMaster - stadspagina's bouwen
================================
Netlify draait dit script bij elke deploy (zie netlify.toml).
Het leest index.html + steden.json en maakt voor elke stad:
    rijschool-<slug>.html   (bereikbaar als /rijschool-<slug>)
Afbeeldingen die als base64 in index.html staan, worden voor de
stadspagina's als losse bestanden in /img/ gezet (sneller, cache).
index.html zelf wordt NOOIT gewijzigd.

Jij hoeft alleen index.html (en eventueel steden.json) te bewerken.
Stopt de build met een fout? Dan blijft de huidige live site gewoon
online. Lees de foutmelding in de Netlify deploy log: die zegt welke
tekst niet meer gevonden werd (zie ook README-steden.md).

Alleen Python-standaardbibliotheek; geen installatie nodig.
"""
import base64
import hashlib
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import engels  # noqa: E402  Engelse pagina's (/en/)
SITE = "https://wegmaster-rijopleidingen.nl"

# Tracking die op ELKE pagina aanwezig moet zijn. Ontbreekt er één,
# dan stopt de build (de live site blijft dan zoals hij is).
TRACKING = [
    "consent.js",                            # Consent Mode + eigenaar/test-vlag (vóór GTM)
    "GTM-P3T8JRZK",                          # Google Tag Manager (Ads, GA4, Clarity)
    "event:'wm_lead'",                       # formulier -> Ads 'Aanmelding formulier' (primair)
    "event:'wm_call'",                       # bellen   -> Ads 'Bellen / WhatsApp klik'
    "event:'wm_whatsapp'",                   # WhatsApp -> Ads 'Bellen / WhatsApp klik'
    "transaction_id",                        # dubbele formulier-conversies voorkomen
    "template_xcebm69",                      # EmailJS admin
    "template_zq02f9v",                      # EmailJS leerling
    "wm_gclid",
]

# Vaste teksten in index.html waar de build zijn stadsteksten aan hangt.
# Wijzig je één van deze in index.html, pas dan ook deze lijst aan
# (of vraag het Claude).
ANCHOR_OFFER = ('data-nl="Vandaag aanmelden, morgen al rijden" '
                'data-en="Sign up today, drive tomorrow">'
                'Vandaag aanmelden, morgen al rijden</h3>')
ANCHOR_PAKKETTEN = ('<h1 class="hero-national" data-nl="Auto lespakketten" '
                    'data-en="Car lesson packages">Auto lespakketten</h1>')
PAKKETTEN_H2 = ANCHOR_PAKKETTEN.replace("<h1 ", "<h2 ").replace("</h1>", "</h2>")   # homepage + dienstpagina's
ANCHOR_GESLAAGDEN = '<section class="section--tight gl-sec" id="geslaagden">'
ANCHOR_NA_REVIEWS = '<!-- na-reviews -->'   # plek direct na de reviews (08-12-2026: blokken automaat/flexibel verwijderd)
ANCHOR_BRON = "'Google advertentie' : 'Website (geen advertentie)'"
ANCHOR_HERO_H2 = ('<h2 data-nl="Wij maken het <span class=\'accent\'>makkelijk</span>"')


class BuildFout(Exception):
    pass


def e(s):
    """HTML-escape voor tekst en attributen."""
    return html.escape(s, quote=True)


def vervang_een(h, oud, nieuw, wat, aantal=1):
    n = h.count(oud)
    if n != aantal:
        raise BuildFout(f"'{wat}': verwacht {aantal}x in index.html, gevonden {n}x.\n"
                        f"   Gezochte tekst: {oud[:120]}")
    return h.replace(oud, nieuw)


def vervang_regex(h, patroon, nieuw, wat, flags=0):
    h2, n = re.subn(patroon, nieuw, h, count=1, flags=flags)
    if n != 1:
        raise BuildFout(f"'{wat}' niet gevonden in index.html (patroon: {patroon[:80]})")
    return h2


# ---------- afbeeldingen ----------
IMG_RE = re.compile(r"data:image/(png|jpe?g|webp|gif|avif|svg\+xml);base64,([A-Za-z0-9+/=]+)")
EXT = {"png": "png", "jpg": "jpg", "jpeg": "jpg", "webp": "webp", "gif": "gif",
       "avif": "avif", "svg+xml": "svg"}


def extraheer_afbeeldingen(h, img_dir):
    """Zet base64-afbeeldingen om naar /img/<hash>.<ext> (inhoud-hash = cache-veilig)."""
    os.makedirs(img_dir, exist_ok=True)
    cache = {}

    def sub(m):
        b64 = m.group(2)
        if b64 not in cache:
            data = base64.b64decode(b64)
            naam = hashlib.sha1(data).hexdigest()[:12] + "." + EXT[m.group(1)]
            pad = os.path.join(img_dir, naam)
            if not os.path.exists(pad):
                with open(pad, "wb") as f:
                    f.write(data)
            cache[b64] = "/img/" + naam
        return cache[b64]

    return IMG_RE.sub(sub, h), len(cache)


# ---------- hero-foto's: elk apparaat laadt alleen wat het toont ----------
# Desktop (>=1025px) toont .stp-clean; mobiel/tablet (<=1024px) toont .stp-s2 (boven) + .stp-city.
# <picture> met een 1x1-pixel voor het andere formaat: zo downloadt een telefoon de desktopfoto niet
# en andersom. display:contents = de <picture> verandert niets aan de opmaak.
LEEG = "data:image/svg+xml,%3Csvg%20xmlns=%27http://www.w3.org/2000/svg%27%20width=%271%27%20height=%271%27/%3E"   # 1x1, geen download
MQ_KLEIN, MQ_GROOT = "(max-width:1024px)", "(min-width:1025px)"
VARIANT_DIR = "img-v"          # kleinere versies van .stp-s2 (in de repo; bestandsnaam = hash van het origineel)
VARIANT_BREEDTES = (640, 960, 1280)


def optimaliseer_hero(h, wat):
    def tag(cls, optioneel=False):
        m = re.search(r'<img class="' + re.escape(cls) + r'"[^>]*>', h) or \
            re.search(r'<img [^>]*class="' + re.escape(cls) + r'"[^>]*>', h)
        if not m:
            if optioneel:
                return None
            raise BuildFout(f"{wat}: hero-foto {cls} niet gevonden")
        return m.group(0)

    # .stp-s2 (bovenste foto op mobiel) is optioneel: sinds 28-11-2026 verwijderd, alleen .stp-city
    t_s2, t_clean, t_city = tag("stp-slide stp-s2", True), tag("stp-clean"), tag("stp-city")
    src = lambda t: re.search(r'src="(/img/[^"]+)"', t).group(1)
    s2, clean, city = (src(t_s2) if t_s2 else None), src(t_clean), src(t_city)

    # srcset voor .stp-s2 als de kleinere versies bestaan
    varianten = []
    if s2:
        naam = os.path.splitext(os.path.basename(s2))[0]
        varianten = [(f"/{VARIANT_DIR}/{naam}-{w}.webp", w) for w in VARIANT_BREEDTES
                     if os.path.exists(os.path.join(ROOT, VARIANT_DIR, f"{naam}-{w}.webp"))]
    s2_srcset = ", ".join(f"{u} {w}w" for u, w in varianten + [(s2, 1672)]) if varianten else ""

    # telefoon (<=600px): .stp-city als uitsnede = precies het deel dat je ziet (zelfde pixels, half zo groot)
    naam_c = os.path.splitext(os.path.basename(city))[0]
    city_m = f"/{VARIANT_DIR}/{naam_c}-m.webp" if os.path.exists(os.path.join(ROOT, VARIANT_DIR, f"{naam_c}-m.webp")) else ""
    # nog kleinere versie van die uitsnede (voor telefoons met minder pixels)
    city_m720 = f"/{VARIANT_DIR}/{naam_c}-m-720.webp" if city_m and os.path.exists(
        os.path.join(ROOT, VARIANT_DIR, f"{naam_c}-m-720.webp")) else ""
    city_m_set = f"{city_m720} 720w, {city_m} 855w" if city_m720 else city_m

    nieuw_s2 = t_s2
    if s2 and s2_srcset:
        nieuw_s2 = nieuw_s2.replace(f'src="{s2}"', f'src="{s2}" srcset="{s2_srcset}" sizes="100vw"')
    nieuw_clean = re.sub(r'\s(loading="lazy"|fetchpriority="low")', "", t_clean)
    nieuw_clean = nieuw_clean.replace("<img ", '<img fetchpriority="high" ', 1)
    nieuw_city = t_city.replace("<img ", '<img fetchpriority="high" ', 1)

    pic = lambda media, img: (f'<picture style="display:contents"><source media="{media}" srcset="{LEEG}">'
                              f'{img}</picture>')
    pic_city = pic(MQ_GROOT, nieuw_city)
    if city_m:
        pic_city = pic_city.replace("<img ", f'<source media="(max-width:600px)" srcset="{city_m_set}"'
                                    + (' sizes="100vw"' if city_m720 else '') + '><img ', 1)
    paren = [(t_clean, pic(MQ_KLEIN, nieuw_clean)), (t_city, pic_city)]
    if t_s2:
        paren.insert(0, (t_s2, pic(MQ_GROOT, nieuw_s2)))
    for oud, nieuw in paren:
        if h.count(oud) != 1:
            raise BuildFout(f"{wat}: hero-foto niet precies 1x gevonden")
        h = h.replace(oud, nieuw)

    # preload per schermformaat (oude algemene preload vervalt)
    pre_s2 = (f'<link rel="preload" as="image" href="{s2}" imagesrcset="{s2_srcset}" imagesizes="100vw" '
              if s2_srcset else f'<link rel="preload" as="image" href="{s2}" ')
    pre = ((pre_s2 + f'media="{MQ_KLEIN}" fetchpriority="high">\n' if s2 else '')
           + (f'<link rel="preload" as="image" href="{city_m}" '
              + (f'imagesrcset="{city_m_set}" imagesizes="100vw" ' if city_m720 else '')
              + 'media="(max-width:600px)" fetchpriority="high">\n'
              f'<link rel="preload" as="image" href="{city}" media="(min-width:601px) and (max-width:1024px)" fetchpriority="high">\n'
              if city_m else
              f'<link rel="preload" as="image" href="{city}" media="{MQ_KLEIN}" fetchpriority="high">\n') +
           f'<link rel="preload" as="image" href="{clean}" media="{MQ_GROOT}" fetchpriority="high">\n')
    h = h.replace("</head>", pre + "</head>", 1)

    # achtergrondfoto van .hero (pakketten-sectie) pas laden als die sectie in beeld komt
    m = re.search(r"(\.hero::before\{[^}]*?background:\s*)(linear-gradient\([^;]*?\)\)),\s*"
                  r"(url\('/img/[^']+'\)[^;]*);", h)
    if not m:
        raise BuildFout(f"{wat}: .hero::before-achtergrond niet gevonden")
    h = h[:m.start()] + m.group(1) + m.group(2) + ";" + h[m.end():]
    h = h.replace("</head>", "<style>.hero.wm-bg::before{background:" + m.group(2) + ", " + m.group(3) +
                  ";}</style>\n</head>", 1)
    js = ("<script>(function(){var l=document.querySelectorAll('.hero');function on(e){e.classList.add('wm-bg');}"
          "if(!('IntersectionObserver' in window)){l.forEach(on);return;}"
          "var o=new IntersectionObserver(function(es){es.forEach(function(x){if(x.isIntersecting){on(x.target);"
          "o.unobserve(x.target);}});},{rootMargin:'800px 0px'});l.forEach(function(e){o.observe(e);});})();</script>")
    h = h.replace("</body>", js + "\n</body>", 1)
    return h



# ---------- kleinere foto's (versies in img-v/, gemaakt met Pillow en in de repo gezet) ----------
# Bestaat er een kleinere versie van een foto, dan gebruikt de pagina die. Verandert een foto in
# index.html, dan krijgt die een nieuwe naam (hash) en gebruikt de pagina gewoon het origineel.
def variant(naam):
    return os.path.exists(os.path.join(ROOT, VARIANT_DIR, naam))


def gebruik_varianten(h, wat):
    # 1) foto's van geslaagden (480x600 jpg, getoond op ~220px breed): 400px WebP
    def kaart(m):
        t, hsh = m.group(0), m.group(1)
        if "srcset=" in t or not variant(f"{hsh}-400.webp"):
            return t
        v = f"/{VARIANT_DIR}/{hsh}-400.webp"
        return t.replace(f'src="/img/{hsh}.jpg"',
                         f'src="{v}" srcset="{v} 400w, /img/{hsh}.jpg 480w" sizes="220px"')
    h = re.sub(r'<img [^>]*src="/img/([0-9a-f]{12})\.jpg"[^>]*>', kaart, h)

    # 2) persoon in de hero (1000x1000): 600px versie voor telefoons
    m = re.search(r'<img class="stp-person" src="/img/([0-9a-f]{12})\.webp"', h)
    if m and variant(f"{m.group(1)}-600.webp"):
        hsh = m.group(1)
        h = h.replace(m.group(0), m.group(0) + f' srcset="/{VARIANT_DIR}/{hsh}-600.webp 600w, /img/{hsh}.webp 1000w"'
                      ' sizes="(max-width:1024px) 77vw, min(46vw, 700px)"', 1)

    # 3) achtergrond van de pakketten-sectie: 800px WebP op telefoon/tablet
    m = re.search(r"<style>\.hero\.wm-bg::before\{background:(.*?), url\('/img/([0-9a-f]{12})\.jpg'\)([^;]*);\}</style>", h)
    if m and variant(f"{m.group(2)}-800.webp"):
        extra = ("<style>@media(max-width:900px){.hero.wm-bg::before{background:" + m.group(1) +
                 f", url('/{VARIANT_DIR}/{m.group(2)}-800.webp')" + m.group(3) + ";}}</style>")
        h = h.replace(m.group(0), m.group(0) + extra, 1)
    return h


# ---------- stadsblok ----------
CSS = """<style>
/* stadspagina (build.py) */
.hero h2.hero-national{color:var(--ink);letter-spacing:-.015em}
.city-sec{padding:40px 0;background:#f0f5fa}
.city-sec .city-title{margin:0 0 6px;font-size:clamp(26px,3vw,36px);line-height:1.15;color:#17354d}
.city-pickup{margin:0 0 12px;font-weight:700;color:#b74c09;font-size:16px}
.city-exam{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,420px);gap:24px 36px;align-items:center;background:#fff;border:1px solid #cddae5;border-radius:16px;padding:22px;margin:6px 0 20px}
.city-exam h3{margin:0 0 10px;font-size:clamp(20px,2.4vw,26px);line-height:1.2;color:#17354d}
.city-exam p,.city-exam li{font-size:16px;line-height:1.6;color:#17354d}
.city-exam p{margin:0 0 12px}.city-exam ul{margin:0 0 12px;padding-left:20px;list-style:disc}.city-exam li{margin:0 0 6px}
.city-exam img{display:block;width:100%;height:auto;border-radius:14px}
.city-exam a{color:#b74c09;font-weight:700}
@media(max-width:800px){.city-exam{grid-template-columns:1fr;padding:16px}}
.city-sec .city-lead{max-width:760px;font-size:16px;line-height:1.6;color:#17354d;margin:0 0 16px}
.city-faq details{background:#fff;border:1px solid #cddae5;border-radius:12px;padding:12px 16px;margin:0 0 10px;max-width:760px}
.city-faq summary{font-weight:700;cursor:pointer;color:#17354d}
.city-faq details p{margin:8px 0 0;line-height:1.55}
.city-near{margin-top:14px;font-size:14px;color:#17354d;display:flex;flex-wrap:wrap;gap:4px 14px;align-items:baseline}
.city-near a{color:#b74c09;font-weight:700}
/* stadsnaam bovenaan in de hero (Quality Score: zoekwoord direct zichtbaar) */
#zowerkt .stp-intro h1.stp-kicker{display:inline-block;margin:0 0 6px;padding:3px 10px 3px 8px;border-radius:999px;
  background:rgba(255,255,255,.92);color:#b74c09;font-size:15px;line-height:1.3;font-weight:800;letter-spacing:0;
  box-shadow:0 2px 8px -4px rgba(11,27,46,.35);white-space:normal}
#zowerkt .stp-intro h1.stp-kicker::before{content:"📍 ";}
/* tablet/mobiel: de kop staat daar in de foto en de aanmeldkaart toont al "Rijles in <stad>" -> kicker alleen voor Google/schermlezers */
@media(max-width:1024px){#zowerkt .stp-intro h1.stp-kicker{position:absolute!important;width:1px!important;height:1px!important;
  padding:0!important;margin:-1px!important;overflow:hidden!important;clip:rect(0,0,0,0)!important;white-space:nowrap!important;border:0!important;box-shadow:none!important}}
.dorp-chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 18px}
.dorp-chips a{background:#fff;border:1px solid #cddae5;border-radius:999px;padding:6px 12px;font-weight:700;font-size:14px;color:#17354d;text-decoration:none}
.dorp-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;margin:0 0 22px}
.dorp-kaart{background:#fff;border:1px solid #cddae5;border-radius:14px;padding:16px;scroll-margin-top:90px}
.dorp-kaart h3{margin:0 0 6px;font-size:19px;color:#17354d}
.dorp-kaart p{margin:0 0 12px;line-height:1.55;font-size:15px;color:#17354d}
.dorp-knoppen{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center}
.dorp-cta{background:#e8600a;color:#fff;border-radius:10px;padding:9px 14px;font-weight:700;font-size:14px;text-decoration:none}
.dorp-meer{color:#b74c09;font-weight:700;font-size:14px}
</style>"""


def dorpenblok(s):
    """Optioneel (steden.json "dorpen"): per plaats een kaart."""
    dorpen = s.get("dorpen") or []
    if not dorpen:
        return ""
    kaarten = ""
    for d in dorpen:
        n = e(d["naam"])
        meer = (f'<a class="dorp-meer" href="{e(d["link"])}" data-nl="Meer over {n}" '
                f'data-en="More about {n}">Meer over {n}</a>' if d.get("link") else "")
        kaarten += (
            f'<div class="dorp-kaart" id="dorp-{e(d["id"])}">'
            f'<h3 data-nl="Rijles in {n}" data-en="Driving lessons in {n}">Rijles in {n}</h3>'
            f'<p data-nl="{e(d["nl"])}" data-en="{e(d["en"])}">{e(d["nl"])}</p>'
            f'<div class="dorp-knoppen"><a class="dorp-cta" href="#register" '
            f'data-nl="Aanmelden in {n}" data-en="Sign up in {n}">Aanmelden in {n}</a>{meer}</div>'
            f'</div>')
    return f'<div class="dorp-grid">{kaarten}</div>\n'


def examenblok(s):
    """Optioneel (steden.json -> "examen"): oefengebied voor het CBR + kaart."""
    x = s.get("examen")
    if not x:
        return ""
    def t(tag, nl, en, attrs=""):
        return f'<{tag}{attrs} data-nl="{e(nl)}" data-en="{e(en)}">{e(nl)}</{tag}>'
    punten = "".join(f'<li>{t("strong", n[0] + ":", n[1] + ":") if isinstance(n, list) else f"<strong>{e(n)}:</strong>"} {t("span", nl, en)}</li>' for n, nl, en in x["punten"])
    return (
        '<div class="city-exam"><div>'
        + t("h3", x["titel_nl"], x["titel_en"]) + t("p", x["tekst_nl"], x["tekst_en"])
        + f'<ul>{punten}</ul>' + t("p", x["slot_nl"], x["slot_en"])
        + t("a", x["link_nl"], x["link_en"], f' href="{e(x["link"])}"')
        + f'</div><img src="{e(x["kaart"])}" alt="{e(x["alt"])}" width="1180" height="1560" loading="lazy" decoding="async"></div>\n'
    )


def stadsblok(s):
    n = s["naam"]
    ni = s.get("in_naam", n)   # optioneel: tekst na "in" (bv. "de Gooi regio")
    faq = "".join(
        f'<details><summary data-nl="{e(f["q_nl"])}" data-en="{e(f["q_en"])}">{e(f["q_nl"])}</summary>'
        f'<p data-nl="{e(f["a_nl"])}" data-en="{e(f["a_en"])}">{e(f["a_nl"])}</p></details>'
        for f in s["faq"])
    buren = "".join(lnk(u, "Rijschool " + t, "Driving school " + t) for t, u in s["buren"])
    return (
        f'<section class="city-sec" id="rijles-in-{e(s["slug"])}"><div class="container">\n'
        + kruimel([("Home", "/")] + ([] if s["slug"] == regio_van(s["slug"]) else [("Rijschool " + REGIO_KORT[regio_van(s["slug"])], "/rijschool-" + regio_van(s["slug"]))]) + [("Rijschool " + n, None)])
        + f'<h2 class="city-title" data-nl="Rijschool {e(n)}" data-en="Driving school {e(n)}">Rijschool {e(n)}</h2>\n'
        f'<p class="city-pickup" data-nl="📍 Wij halen je thuis op in {e(ni)}" '
        f'data-en="📍 We pick you up at home in {e(s.get("in_naam_en", ni))}">📍 Wij halen je thuis op in {e(ni)}</p>\n'
        f'<p class="city-lead" data-nl="{e(s["intro_nl"])}" data-en="{e(s["intro_en"])}">{e(s["intro_nl"])}</p>\n'
        + dorpenblok(s)
        + examenblok(s)
        + soortenblok(s)
        + f'<div class="city-faq">{faq}</div>\n'
        + (f'<div class="city-near"><span data-nl="Ook rijles in de buurt:" data-en="Also lessons nearby:">'
           f'Ook rijles in de buurt:</span> {buren}</div>\n' if buren else '')
        + stadslinks(s)
        + '</div></section>\n'
    )


# ---------- JSON-LD ----------
# Eén bedrijf op de hele site: het blok LocalBusiness staat in index.html (met @id) en is op elke pagina gelijk.
# Een stads-, automaat-, spoed- of dienstpagina krijgt daarnaast een Service die naar dat bedrijf wijst.
BEDRIJF_ID = SITE + "/#bedrijf"


def dienst_jsonld(h, naam, soort, url, plaatsen=None, prijs=None):
    d = {"@context": "https://schema.org", "@type": "Service", "@id": url + "#dienst", "name": naam,
         "serviceType": soort, "url": url,
         "provider": {"@type": "LocalBusiness", "@id": BEDRIJF_ID, "name": "WegMaster Rijopleidingen", "url": SITE + "/"}}
    if plaatsen:
        d["areaServed"] = plaatsen
    if prijs:
        d["offers"] = {"@type": "Offer", "price": prijs, "priceCurrency": "EUR", "url": url}
    if f'"@id": "{BEDRIJF_ID}"' not in h:
        raise BuildFout(f"{naam}: bedrijf met @id {BEDRIJF_ID} ontbreekt in de JSON-LD")
    return h.replace("</head>", '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False) + "</script>\n</head>", 1)


def pas_jsonld_aan(h, s, url):
    blokken = list(re.finditer(r'<script type="application/ld\+json">(.*?)</script>', h, re.S))
    if not blokken:
        raise BuildFout("Geen JSON-LD gevonden in index.html")
    gezien = set()
    for m in reversed(blokken):
        d = json.loads(m.group(1))
        t = d.get("@type")
        gezien.add(t)
        if t == "FAQPage":
            stad = [{"@type": "Question", "name": f["q_nl"],
                     "acceptedAnswer": {"@type": "Answer", "text": f["a_nl"]}} for f in s["faq"]]
            if s.get("soorten"):   # het zichtbare prijsblok (zie soortenblok) ook als vraag
                v, a = prijsvraag(s)
                stad.append({"@type": "Question", "name": v, "acceptedAnswer": {"@type": "Answer", "text": a}})
            # alleen vragen die op deze pagina zichtbaar zijn; de algemene vragen staan op de homepage
            d["mainEntity"] = stad
        nieuw = '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False, indent=2) + "</script>"
        h = h[:m.start()] + nieuw + h[m.end():]
    for t in ("LocalBusiness", "FAQPage"):
        if t not in gezien:
            raise BuildFout(f"JSON-LD blok '{t}' ontbreekt in index.html")
    plek = {"@type": "City", "name": s["naam"]}
    if s["slug"] == "gooi":
        plek = [{"@type": "Place", "name": "Het Gooi"}] + [{"@type": "City", "name": NAMEN[x]} for x in STRUCTUUR["gooi"]]
    elif s.get("geo"):
        plek["geo"] = {"@type": "GeoCoordinates", "latitude": s["geo"][0], "longitude": s["geo"][1]}
    h = dienst_jsonld(h, f"Rijles in {s.get('kort_naam', s['naam']) if s['slug'] != 'gooi' else 'het Gooi'}", "Autorijles (rijbewijs B)", url, plek)
    r = regio_van(s["slug"])
    pad = [("Home", SITE + "/")] + ([] if r == s["slug"] else [(f"Rijschool {REGIO_KORT[r]}", f"{SITE}/rijschool-{r}")]) + [(f"Rijschool {s['naam']}", url)]
    crumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": t, "item": u} for i, (t, u) in enumerate(pad, 1)]}
    return h.replace("</head>", '<script type="application/ld+json">'
                     + json.dumps(crumb, ensure_ascii=False) + "</script>\n</head>", 1)



# ---------- verkeersregelaar: eigen pagina ----------
# De verkeersregelaar-opleiding staat in index.html als verborgen "pagina" (#verkeersregelaar).
# Op de stadspagina's, dienstpagina's en de homepage halen we die inhoud weg, zodat Google
# daar alleen rijles-inhoud ziet (betere Quality Score). Het menu en de footer linken naar
# de eigen pagina /verkeersregelaar-opleiding (zie DIENSTEN), met precies dezelfde inhoud.
VR_URL = "/verkeersregelaar-opleiding"
VR_START = '<main class="page" id="page-verkeersregelaar" hidden>'

# Routes die een eigen pagina hebben (route in index.html -> URL). Op alle andere pagina's
# wijzen menu- en footerlinks met data-route="<route>" naar die URL, en oude #<route>-links
# worden doorgestuurd. (Vrachtwagen: tot de opleiding start gaat die link naar het artikel.)
EIGEN_PAGINAS = {"verkeersregelaar": VR_URL, "taxi": "/taxi-opleiding", "vrachtwagen": "/blog-vrachtwagen-rijbewijs"}
A_TAG_RE = re.compile(r"<a\b[^>]*>")


def links_naar_eigen_pagina(h, route, url, wat):
    def tag(m):
        t = m.group(0)
        if f'data-route="{route}"' not in t:
            return t
        t = re.sub(r'\s*data-route="' + re.escape(route) + '"', "", t)
        return re.sub(r'href="#' + re.escape(route) + '"', f'href="{url}"', t)

    h, _ = A_TAG_RE.subn(tag, h)
    n = h.count(f'href="{url}"')
    if n < 1:
        raise BuildFout(f"{wat}: menu/footer-links naar {url} niet gevonden ({n}x)")
    if f'href="#{route}"' in h or f'data-route="{route}"' in h:
        raise BuildFout(f"{wat}: er staat nog een oude #{route}-link")
    js = f"<script>if(location.hash==='#{route}')location.replace('{url}');</script>"
    return h.replace("</head>", js + "\n</head>", 1)


def eigen_pagina_links(h, wat, behalve=None):
    for route, url in EIGEN_PAGINAS.items():
        if route != behalve:
            h = links_naar_eigen_pagina(h, route, url, wat)
    return h


def zonder_verkeersregelaar(h, wat):
    i = h.find(VR_START)
    if i < 0 or h.count(VR_START) != 1:
        raise BuildFout(f"{wat}: verkeersregelaar-pagina (page-verkeersregelaar) niet 1x gevonden")
    j = h.find("</main>", i)
    if j < 0 or "<main" in h[i + len(VR_START):j]:
        raise BuildFout(f"{wat}: einde van de verkeersregelaar-pagina niet gevonden")
    h = h[:i] + h[j + len("</main>"):]

    return h


# ---------- interne linkstructuur (alleen auto-rijles) ----------
# Home > regio (hoofdpagina) > stad. Taxi, vrachtwagen en verkeersregelaar staan hier bewust buiten:
# die hebben eigen pagina's en komen niet voor op stads-, automaat- en spoedpagina's.
STRUCTUUR = {
    "amersfoort": ["soest", "leusden", "hoevelaken", "nijkerk", "bunschoten", "woudenberg", "soesterberg"],
    "gooi": ["hilversum", "bussum", "huizen", "baarn", "laren", "blaricum", "eemnes", "almere"],
    "utrecht": ["zeist", "de-bilt", "bilthoven", "nieuwegein", "houten", "ijsselstein", "maarssen"],
    "amsterdam": ["amstelveen", "diemen"],
}
HOME_UITGELICHT = {
    "amersfoort": ["soest", "leusden", "soesterberg", "nijkerk"],
    "gooi": ["hilversum", "baarn", "bussum", "almere"],
    "utrecht": ["zeist", "de-bilt", "nieuwegein", "houten"],
    "amsterdam": ["amstelveen", "diemen"],
}
REGIO_NAAM = {"amersfoort": "Amersfoort", "gooi": "het Gooi", "utrecht": "Utrecht", "amsterdam": "Amsterdam"}
REGIO_KORT = {"amersfoort": "Amersfoort", "gooi": "Gooi", "utrecht": "Utrecht", "amsterdam": "Amsterdam"}
CBR_PAGINAS = {"amersfoort": ("CBR Leusden", "/cbr-leusden"), "gooi": ("CBR Eemnes", "/cbr-eemnes"), "utrecht": ("CBR Utrecht", "/cbr-utrecht"),
               "amsterdam": ("CBR Amsterdam", "/cbr-amsterdam")}   # regio -> eigen CBR-pagina (als die er is)
NAMEN = {}   # slug -> naam (gevuld in main)


def regio_van(slug):
    for r, steden in STRUCTUUR.items():
        if slug == r or slug in steden:
            return r
    raise BuildFout(f"STRUCTUUR: stad '{slug}' hoort nog bij geen regio")


def lnk(url, nl, en=None):
    return f'<a href="{url}" data-nl="{e(nl)}" data-en="{e(en or nl)}">{e(nl)}</a>'


def nieuwe_footer(h, wat):
    """Footer: alleen auto-rijles. Regio's zichtbaar (telefoon: uitklappen; links staan altijd in de HTML)."""
    groepen = ""
    for r, steden in STRUCTUUR.items():
        li = f'<li>{lnk(f"/rijschool-{r}", "Rijschool " + REGIO_KORT[r], "Driving school " + REGIO_KORT[r])}</li>'
        li += "".join(f'<li>{lnk(f"/rijschool-{x}", NAMEN[x])}</li>' for x in steden)
        li += f'<li>{lnk(f"/automaat-rijles-{r}", "Automaat rijles " + REGIO_KORT[r], "Automatic lessons " + REGIO_KORT[r])}</li>'
        li += f'<li>{lnk(f"/spoedcursus-{r}", "Spoedcursus " + REGIO_KORT[r], "Intensive course " + REGIO_KORT[r])}</li>'
        groepen += (f'<details class="fr"><summary data-nl="Regio {REGIO_KORT[r]}" data-en="{REGIO_KORT[r]} region">'
                    f'Regio {REGIO_KORT[r]}</summary><ul>{li}</ul></details>')
    h, n = re.subn(r'<div class="footer-regio">.*?</ul>\s*</div>\s*</div>',
                   lambda m: '</div>\n  <div class="container fr-rij">' + groepen + '</div>', h, count=1, flags=re.S)
    if n != 1:
        raise BuildFout(f"{wat}: footer-regio niet gevonden")
    i, j = h.index('<footer class="site-footer">'), h.index("</footer>")
    f = h[i:j]
    f, n = re.subn(r'\s*<li><a [^>]*(?:taxi|vrachtwagen|verkeersregelaar)[^>]*>[^<]*</a></li>', "", f)
    if n != 3:
        raise BuildFout(f"{wat}: footerlinks taxi/vrachtwagen/verkeersregelaar: {n}x i.p.v. 3x")
    f = vervang_een(f, 'data-en="FAQ">Veelgestelde vragen</a></li>',
                    'data-en="FAQ">Veelgestelde vragen</a></li>\n        <li><a href="/blog">Blog</a></li>', "footer blog")
    h = h[:i] + f + h[j:]
    return h.replace("</head>", FOOTER_CSS + "\n</head>", 1).replace("</footer>", "</footer>\n" + FOOTER_JS, 1)


FOOTER_CSS = """<style>
.fr-rij{margin-top:28px;border-top:1px solid #d5e0ea}
.fr{border-bottom:1px solid #d5e0ea}
.fr summary{cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;min-height:48px;font-weight:700;font-size:16px;color:#17354d}
.fr summary::-webkit-details-marker{display:none}
.fr summary::after{content:"+";font-size:22px;font-weight:500;color:#b74c09}
.fr[open] summary::after{content:"\\2212"}
.fr ul{list-style:none;margin:0;padding:0 0 12px;columns:2;column-gap:18px}
.fr li{break-inside:avoid}
.fr li a{display:block;padding:8px 0;font-size:15px;color:#17354d}
.fr li:first-child a{font-weight:700}
@media(min-width:900px){.site-footer .footer-grid{grid-template-columns:1.4fr 1fr 1fr}
.fr-rij{display:grid;grid-template-columns:repeat(4,1fr);gap:24px;padding-top:22px;align-items:start}.fr{border:0}
.fr summary{min-height:0;margin-bottom:8px;pointer-events:none}.fr summary::after{display:none}
.fr ul{columns:1}.fr li a{padding:4px 0}}
</style>"""
FOOTER_JS = ("<script>if(matchMedia('(min-width:900px)').matches)"
             "document.querySelectorAll('.fr').forEach(function(d){d.open=true;d.querySelector('summary').tabIndex=-1;});</script>")


def alleen_auto(h, wat):
    """Haalt taxi, vrachtwagen en verkeersregelaar van een rijlespagina; alleen in het menu blijven ze staan,
    als gewone link naar hun eigen pagina."""
    w = r'(?:taxi|vrachtwagen|verkeersregelaar)'
    for r in ("taxi", "vrachtwagen", "verkeersregelaar"):
        h, n = re.subn(rf'<a class="drw-item"[^>]*href="[^"]*{r}[^"]*"[^>]*>', f'<a @@DRW@@ href="{EIGEN_PAGINAS.get(r, "/#" + r)}">', h)
        if n != 1:
            raise BuildFout(f"{wat}: menu-item {r}: {n}x i.p.v. 1x")
    h, n = re.subn(rf'\s*<a (?!@@DRW@@)[^>]*href="[^"]*{w}[^"]*"[^>]*>(?:(?!</a>).)*</a>', "", h, flags=re.S)
    if n != 2:
        raise BuildFout(f"{wat}: knoppen taxi/vrachtwagen: {n}x i.p.v. 2x")
    h = h.replace("@@DRW@@", 'class="drw-item"')
    h, n = re.subn(r'\s*<div class="why-card">\s*<div class="why-card__icon" data-why-icon="combo"></div>.*?</div>', "", h, flags=re.S)
    if n != 1:
        raise BuildFout(f"{wat}: blok 'Drie rijbewijzen' niet gevonden")
    h, n = re.subn(rf'\s*<details><summary data-nl="[^"]*{w}[^"]*"(?:(?!</details>).)*</details>', "", h, flags=re.S | re.I)
    if n != 3:
        raise BuildFout(f"{wat}: vragen over andere opleidingen: {n}x i.p.v. 3x")
    h = re.sub(r"\n\s*\{t:'(?:Drie rijbewijzen|Three licences)[^\n]*", "", h)
    h = h.replace("Persoonlijke rijlessen voor auto, taxi en vrachtwagen", "Persoonlijke autorijlessen")
    h = h.replace("Personal driving lessons for car, taxi and truck licences", "Personal car driving lessons")
    h = vervang_een(h, "const PKG_DATA = JSON.parse(", "delete CATS.taxi; delete CATS.vrachtwagen; // rijlespagina: alleen auto\nconst PKG_DATA = JSON.parse(", "CATS")

    def ld(m):
        d = json.loads(m.group(1))
        if d.get("@type") == "LocalBusiness":
            d["makesOffer"] = [o for o in d.get("makesOffer", []) if not re.search(w, json.dumps(o), re.I)]
        elif d.get("@type") == "FAQPage":
            d["mainEntity"] = [q for q in d["mainEntity"] if not re.search(w, q["name"], re.I)]
        else:
            return m.group(0)
        return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False, indent=2) + "</script>"
    h = re.sub(r'<script type="application/ld\+json">(.*?)</script>', ld, h, flags=re.S)
    return h.replace("</head>", "<style>@media(min-width:1000px){.why-grid{grid-template-columns:repeat(3,1fr)}}</style>\n</head>", 1)


def kruimel(delen):
    rij = "".join((lnk(u, t) + " › ") if u else f"<span>{e(t)}</span>" for t, u in delen)
    return f'<nav class="kruimel" aria-label="Kruimelpad">{rij}</nav>\n'


def stadslinks(s):
    """Onder het stadsblok: regio, automaat en spoedcursus."""
    slug, r = s["slug"], regio_van(s["slug"])
    k = REGIO_KORT[r]
    uit = ""
    if slug == r:
        uit += ('<div class="city-near"><span data-nl="Alle plaatsen in deze regio:" data-en="All towns in this region:">'
                'Alle plaatsen in deze regio:</span> '
                + "".join(lnk(f"/rijschool-{x}", "Rijles in " + NAMEN[x], "Lessons in " + NAMEN[x]) for x in STRUCTUUR[r]) + '</div>\n')
    if r in CBR_PAGINAS and slug != r:
        c, u = CBR_PAGINAS[r]
        uit += ('<div class="city-near"><span data-nl="Over je examen:" data-en="About your exam:">Over je examen:</span> '
                + lnk(u, f"Praktijkexamen bij {c}", f"Practical exam at {c}") + '</div>\n')
    if s.get("soorten"):
        return uit
    uit += ('<div class="city-near"><span data-nl="Bekijk ook:" data-en="See also:">Bekijk ook:</span> '
            + lnk(f"/automaat-rijles-{r}", f"Automaat rijles {k}", f"Automatic lessons {k}")
            + lnk(f"/spoedcursus-{r}", f"Spoedcursus {k}", f"Intensive course {k}") + '</div>\n')
    return uit


# prijzen voor het blok "Wat kost rijles in <stad>?" (moeten gelijk zijn aan de pakketten in index.html)
PRIJZEN = [("15", "€795"), ("20", "€1.060"), ("30", "€1.590"), ("40", "€2.120")]
PRIJS_NL = "Een les duurt 45 minuten. Betalen kan in termijnen, zonder rente. Het CBR-praktijkexamen (€350) betaal je apart."


SPOED_NL = "Kosten: je lespakket plus €300 spoedtoeslag. 15 lessen kosten dan €1.095."
SPOED_EN = "Costs: your lesson package plus a €300 surcharge. So 15 lessons cost €1,095."


def prijsvraag(s):
    """(vraag, antwoord) voor de FAQ-JSON-LD: dezelfde tekst als het zichtbare prijsblok."""
    return (f'Wat kost rijles in {s.get("in_naam", s["naam"])}?',
            ", ".join(f"{a} lessen {p}" for a, p in PRIJZEN) + ". " + PRIJS_NL)


def soortenblok(s):
    """Per stad (steden.json "soorten"): automaat, spoedcursus, prijzen en proefles op de stadspagina zelf."""
    if not s.get("soorten"):
        return ""
    r = regio_van(s["slug"])
    k, c = REGIO_KORT[r], REGIOS[r]["cbr"]
    n, ne = s.get("in_naam", s["naam"]), s.get("in_naam_en", s.get("in_naam", s["naam"]))

    def t(tag, nl, en, attrs=""):
        return f'<{tag}{attrs} data-nl="{e(nl)}" data-en="{e(en)}">{e(nl)}</{tag}>'

    def kaart(x, url, nl, en, punten, extra=""):
        return ('<div class="sk">' + t("h3", x["kop_nl"], x["kop_en"]) + t("p", x["nl"], x["en"])
                + "<ul>" + "".join(t("li", a, b) for a, b in punten) + "</ul>" + extra
                + lnk(url, nl, en) + "</div>")

    uit = kaart(s["soorten"]["automaat"], f"/automaat-rijles-{r}", f"Meer over automaat rijles {k}", f"More about automatic lessons {k}",
                [("Geen koppeling, geen schakelen", "No clutch, no gears"),
                 ("Instructeurs die alleen automaatles geven", "Instructors who only teach in an automatic"),
                 (f"Examen in dezelfde automaat bij {c}", f"Exam in the same automatic at {c}")])
    uit += kaart(s["soorten"]["spoed"], f"/spoedcursus-{r}", f"Meer over spoedcursus rijbewijs {k}", f"More about intensive course {k}",
                 [("3 tot 5 lessen per week", "3 to 5 lessons a week"),
                  ("Rijbewijs mogelijk binnen 30 tot 45 dagen", "Licence possible within 30 to 45 days"),
                  ("In een automaat of een schakelauto", "In an automatic or a manual car")],
                 (t("p", s["soorten"]["spoed"]["week_nl"], s["soorten"]["spoed"]["week_en"]) if s["soorten"]["spoed"].get("week_nl") else "")
                 + t("p", SPOED_NL, SPOED_EN))
    prijzen = "".join(f'<li>{t("span", a + " lessen", a + " lessons")}<b>{p}</b></li>' for a, p in PRIJZEN)
    uit += ('<div class="sk">' + t("h3", f"Wat kost rijles in {n}?", f"What do driving lessons cost in {ne}?")
            + f'<ul class="sk-prijs">{prijzen}</ul>'
            + t("p", PRIJS_NL,
                "A lesson takes 45 minutes. You can pay in instalments, interest-free. The CBR practical exam (€350) is paid separately.") + "</div>")
    uit += ('<div class="sk">' + t("h3", f"Proefles in {n} aanvragen", f"Book a trial lesson in {ne}")
            + t("p", f"Maak kennis met je instructeur en kijk wat bij je past: automaat of schakel, rustig opbouwen of een spoedcursus. We halen je thuis op in {n}.",
                f"Meet your instructor and see what suits you: automatic or manual, a calm pace or an intensive course. We pick you up at home in {ne}.")
            + t("a", "Plan je proefles", "Plan your trial lesson", ' class="dorp-cta" href="#register"') + "</div>")
    return f'<div class="sk-grid">{uit}</div>\n'


def homeblok():
    kaarten = ""
    for r, steden in HOME_UITGELICHT.items():
        kaarten += (f'<div class="rg-kaart"><h3>{lnk(f"/rijschool-{r}", "Rijschool " + REGIO_KORT[r], "Driving school " + REGIO_KORT[r])}</h3><ul>'
                    + "".join(f'<li>{lnk(f"/rijschool-{x}", "Rijles in " + NAMEN[x], "Lessons in " + NAMEN[x])}</li>' for x in steden)
                    + f'</ul><p data-nl="Examen bij {REGIOS[r]["cbr"]}" data-en="Exam at {REGIOS[r]["cbr"]}">Examen bij {REGIOS[r]["cbr"]}</p></div>')
    return ('<section class="rg-sec" id="regios"><div class="container"><h2 data-nl="Rijles in jouw regio" data-en="Lessons in your region">'
            f'Rijles in jouw regio</h2><div class="rg-grid">{kaarten}</div></div></section>\n')


STRUCTUUR_CSS = """<style>
.kruimel{font-size:14px;color:#4d6478;margin:0 0 14px}.kruimel a{color:#b74c09;font-weight:600}
.city-near a{padding:4px 0}
.sk-grid{display:grid;grid-template-columns:1fr;gap:14px;margin:0 0 22px}@media(min-width:760px){.sk-grid{grid-template-columns:1fr 1fr}}
.sk{background:#fff;border:1px solid #cddae5;border-radius:16px;padding:20px;display:flex;flex-direction:column;align-items:flex-start}
.sk h3{margin:0 0 8px;font-size:clamp(19px,2.2vw,22px);line-height:1.25;color:#17354d}
.sk p{margin:0 0 12px;font-size:16px;line-height:1.6;color:#17354d}
.sk ul{list-style:none;margin:0 0 14px;padding:0;width:100%}
.sk li{position:relative;padding:4px 0 4px 26px;font-size:15px;line-height:1.45;color:#17354d}
.sk li::before{content:"✓";position:absolute;left:2px;color:#1c7c3c;font-weight:800}
.sk>a:not(.dorp-cta){margin-top:auto;color:#b74c09;font-weight:700;font-size:15px}
.sk .dorp-cta{margin-top:auto;font-size:16px;padding:12px 18px;background:#b74c09}
.sk .sk-prijs li{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid #e3ebf2;font-size:16px}
.sk .sk-prijs li::before{content:none}.sk-prijs b{font-weight:800}
.rg-sec{padding:40px 0;background:#f0f5fa}.rg-sec h2{margin:0 0 18px;font-size:clamp(26px,3vw,36px);line-height:1.15;color:#17354d}
.rg-grid{display:grid;gap:14px;grid-template-columns:1fr}@media(min-width:600px){.rg-grid{grid-template-columns:1fr 1fr}}@media(min-width:1000px){.rg-grid{grid-template-columns:repeat(4,1fr)}}
.rg-kaart{background:#fff;border:1px solid #cddae5;border-radius:16px;padding:18px}
.rg-kaart h3{margin:0 0 8px;font-size:20px}.rg-kaart h3 a{color:#17354d}
.rg-kaart ul{list-style:none;margin:0 0 10px;padding:0}.rg-kaart li a{display:block;padding:7px 0;color:#b74c09;font-weight:600;font-size:16px}
.rg-kaart p{margin:0;font-size:14px;color:#4d6478}
</style>"""


# ---------- één stad ----------
def bouw_stad(bron, s, img_dir):
    n, slug = s["naam"], s["slug"]
    ni = s.get("in_naam", n)
    ne = s.get("in_naam_en", ni)
    nk, nke = s.get("kort_naam", ni), s.get("kort_naam_en", ne)   # korte naam voor de kop van de aanmeldkaart
    url = f"{SITE}/rijschool-{slug}"
    h = bron

    # head
    h = vervang_regex(h, r"<title>.*?</title>", f"<title>{e(s['title'])}</title>", "<title>", re.S)
    h = vervang_regex(h, r'<meta name="description" content="[^"]*">',
                      f'<meta name="description" content="{e(s["meta"])}">', "meta description")
    h = vervang_regex(h, r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', "canonical")
    h = vervang_regex(h, r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', "og:url")
    for tag in ('property="og:title"', 'name="twitter:title"'):
        h = vervang_regex(h, rf'<meta {tag} content="[^"]*">',
                          f'<meta {tag} content="Rijschool {e(n)} — WegMaster Rijopleidingen">', tag)
    for tag in ('property="og:description"', 'name="twitter:description"'):
        h = vervang_regex(h, rf'<meta {tag} content="[^"]*">', f'<meta {tag} content="{e(s["meta"])}">', tag)

    # dynamisch (steden.json "dynamisch": true): ?stad=<dorp-id> zet die plaatsnaam in de kop
    # (voor Google Ads: elk zoekwoord krijgt een final URL met ?stad=...). Zonder ?stad= blijft alles gelijk.
    if s.get("dynamisch"):
        W = lambda x: f"<span class='wm-pl'>{e(x)}</span>"
        nk_h, nke_h, n_h = W(nk), W(nke), W(n)
    else:
        nk_h, nke_h, n_h = e(nk), e(nke), e(n)

    # zichtbare teksten
    h = vervang_een(h, ANCHOR_OFFER,
                    f'data-nl="Rijles in {nk_h}, morgen al rijden" data-en="Lessons in {nke_h}, drive tomorrow">'
                    f'Rijles in {nk_h}, morgen al rijden</h3>', "kop aanmeldkaart", aantal=2)
    h = vervang_een(h, ANCHOR_PAKKETTEN,
                    f'<h2 class="hero-national" data-nl="Auto lespakketten in {e(ni)}" '
                    f'data-en="Car lesson packages in {e(ne)}">Auto lespakketten in {e(ni)}</h2>', "kop pakketten")
    # stadsnaam bovenaan in de hero, als <h1> (de h1 in het stadsblok wordt een h2)
    h = vervang_een(h, ANCHOR_HERO_H2,
                    f'<h1 class="stp-kicker" data-nl="Rijschool {n_h}" data-en="Driving school {n_h}">'
                    f'Rijschool {n_h}</h1>\n        ' + ANCHOR_HERO_H2, "stadsnaam in hero")
    # volgorde: pakketten > geslaagden (foto's) > reviews > stadsblok > rest
    h = vervang_een(h, ANCHOR_NA_REVIEWS, stadsblok(s) + ANCHOR_NA_REVIEWS, "sectie na reviews")

    # koppen met de plaatsnaam
    h = vervang_regex(h, r'<h2 id="missionTitle"[^>]*>.*?</h2>',
                      f'<h2 id="missionTitle" data-nl="Jouw autorijschool in {e(nk)}" data-en="Your driving school in {e(nke)}">Jouw autorijschool in {e(nk)}</h2>', "missionTitle")
    h = vervang_regex(h, r'<h2 id="whyTitle"[^>]*>.*?</h2>',
                      f'<h2 id="whyTitle" data-nl="Waarom kiezen voor onze rijschool in {e(nk)}?" data-en="Why choose our driving school in {e(nke)}?">Waarom kiezen voor onze rijschool in {e(nk)}?</h2>', "whyTitle")

    # verkeersregelaar-inhoud weg, link naar de eigen pagina
    h = zonder_verkeersregelaar(h, f"rijschool-{slug}")
    h = eigen_pagina_links(h, f"rijschool-{slug}")

    # bron in de admin-mail: welke stadspagina
    h = vervang_een(h, ANCHOR_BRON,
                    f"'Google advertentie – Rijschool {n}' : 'Website – Rijschool {n}'", "bron (EmailJS)")

    # relatieve paden absoluut maken (werkt ook als de URL ooit een / krijgt)
    h = vervang_een(h, '<script src="consent.js"></script>', '<script src="/consent.js"></script>', "consent.js")
    h = h.replace("'geslaagden/", "'/geslaagden/")

    # optioneel: eigen werkgebied in de footer (alleen tekst, geen links)
    if s.get("footer_plaatsen"):
        lijst = "".join(f"<li>{e(x)}</li>" for x in s["footer_plaatsen"])
        h, n_ft = re.subn(r'(<div class="footer-regio">\s*<h4[^>]*>Werkgebied</h4>\s*)<ul>.*?</ul>',
                          lambda m: m.group(1) + "<ul>" + lijst + "</ul>", h, count=1, flags=re.S)
        if n_ft != 1:
            raise BuildFout(f"rijschool-{slug}: footer-werkgebied niet gevonden")

    # optioneel: vaste teksten vervangen (bv. regio in de algemene FAQ)
    for oud, nieuw in s.get("vervang", []):
        if oud not in h:
            raise BuildFout(f"rijschool-{slug}: tekst niet gevonden: {oud[:50]}")
        h = h.replace(oud, nieuw)

    # footer met regio's; taxi/vrachtwagen/verkeersregelaar van deze pagina af
    h = nieuwe_footer(h, f"rijschool-{slug}")
    h = alleen_auto(h, f"rijschool-{slug}")

    # JSON-LD
    h = pas_jsonld_aan(h, s, url)

    # CSS
    h = h.replace("</head>", CSS + "\n" + STRUCTUUR_CSS + "\n</head>", 1)
    if s.get("dynamisch"):
        eigen = {d["id"]: {"n": d["naam"], "cbr": "", "regio": slug} for d in s.get("dorpen") or []}
        h = h.replace("</head>", regio_js(eigen, slug, "Rijschool") + "\n</head>", 1)

    # afbeeldingen naar /img/
    h, aantal_img = extraheer_afbeeldingen(h, img_dir)

    # afbeeldingen lager op de pagina mogen de hero niet vertragen
    h = re.sub(r'<img(?![^>]*fetchpriority)([^>]*loading="lazy")', r'<img fetchpriority="low"\1', h)

    # hero-afbeelding (LCP) direct laten laden: preload in <head>
    h = optimaliseer_hero(h, f"rijschool-{slug}")
    h = gebruik_varianten(h, f"rijschool-{slug}")

    # controles
    for t in TRACKING:
        if t not in h:
            raise BuildFout(f"Tracking ontbreekt op rijschool-{slug}: {t}")
    if len(re.findall(r"<h1[\s>]", h.split('id="page-home"', 1)[1].split("</main>", 1)[0])) != 1:
        raise BuildFout(f"rijschool-{slug}: homepage-deel moet precies 1 <h1> hebben")
    if "Vandaag aanmelden, morgen al rijden" in h:
        raise BuildFout(f"rijschool-{slug}: kop aanmeldkaart niet vervangen")

    with open(os.path.join(ROOT, f"rijschool-{slug}.html"), "w", encoding="utf-8") as f:
        f.write(h)
    return len(h.encode("utf-8")), aantal_img


# ---------- dienstpagina's (zelfde pagina als de homepage) ----------
# Oude losse pagina's die nu dezelfde inhoud en stijl krijgen als index.html.
# De URL blijft gelijk (Google en links blijven werken).
#   start = welke sectie je ziet als je de pagina opent (home = homepage, spoedcursus = spoed-sectie)
DIENSTEN = [
    # Eigen pagina voor de verkeersregelaar-opleiding (opent direct op #verkeersregelaar).
    {"bestand": "verkeersregelaar-opleiding", "start": "verkeersregelaar",
     "title": "Opleiding Verkeersregelaar in 1 dag | €700 | WegMaster",
     "kort": "Verkeersregelaar",
     "meta": "Word in één dag beroepsverkeersregelaar. Theorie, praktijk en beide examens op dezelfde dag, "
             "€700 all-in. WegMaster is SVNL-opleidingsinstituut. Meld je aan via het formulier of WhatsApp."},
    # Eigen pagina voor de taxi-opleiding (opent direct op #taxi).
    {"bestand": "taxi-opleiding", "start": "taxi",
     "title": "Taxi opleiding & taxi-examen | Chauffeurskaart | WegMaster",
     "kort": "Taxi",
     "meta": "Taxi opleiding bij WegMaster: theorieboek, begeleiding bij de theorie, praktijklessen en "
             "examen boeken met een geschikte oefenauto. Op weg naar je chauffeurskaart."},
]


def bouw_dienst(bron, d, img_dir):
    naam, url = d["bestand"], f"{SITE}/{d['bestand']}"
    h = bron
    h = vervang_regex(h, r"<title>.*?</title>", f"<title>{e(d['title'])}</title>", "<title>", re.S)
    h = vervang_regex(h, r'<meta name="description" content="[^"]*">',
                      f'<meta name="description" content="{e(d["meta"])}">', "meta description")
    h = vervang_regex(h, r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', "canonical")
    h = vervang_regex(h, r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', "og:url")
    for tag in ('property="og:title"', 'name="twitter:title"'):
        h = vervang_regex(h, rf'<meta {tag} content="[^"]*">', f'<meta {tag} content="{e(d["title"])}">', tag)
    for tag in ('property="og:description"', 'name="twitter:description"'):
        h = vervang_regex(h, rf'<meta {tag} content="[^"]*">', f'<meta {tag} content="{e(d["meta"])}">', tag)

    # de kop van het autodeel is hier geen hoofdkop
    h = vervang_een(h, ANCHOR_PAKKETTEN, PAKKETTEN_H2, "kop pakketten")

    # startsectie (zonder #... in de URL)
    if d["start"] != "home":
        n = h.count("(location.hash || '#home')")
        if n < 3:
            raise BuildFout(f"{naam}: route-code niet gevonden (location.hash || '#home')")
        h = h.replace("(location.hash || '#home')", f"(location.hash || '#{d['start']}')")

    if d["start"] == "verkeersregelaar":
        # op deze pagina is de verkeersregelaar-titel de hoofdkop
        h = vervang_regex(h, r'<h2 class="page-title"( data-nl="Opleiding Verkeersregelaar"[^>]*>[^<]*)</h2>',
                          r'<h1 class="page-title"\1</h1>', "verkeersregelaar-titel")
    else:
        h = zonder_verkeersregelaar(h, naam)
    if d["start"] == "taxi":
        # duidelijkere hoofdkop op de taxipagina
        h = vervang_een(h, "nl:{ title:'Taxi', intro:", "nl:{ title:'Taxi opleiding', intro:", "taxi-titel")
    h = eigen_pagina_links(h, naam, behalve=d["start"])
    h = dienst_jsonld(h, "Taxi opleiding" if d["start"] == "taxi" else "Opleiding verkeersregelaar",
                      "Taxi opleiding" if d["start"] == "taxi" else "Opleiding beroepsverkeersregelaar", url,
                      prijs=None if d["start"] == "taxi" else "700")
    lees = ('<div><h4>Lees meer</h4><ul><li><a href="/blog-taxi-chauffeurspas">Taxi-chauffeurspas halen</a></li>'
            '<li><a href="/blog-vrachtwagen-rijbewijs">Vrachtwagen rijbewijs C en CE</a></li></ul></div>') if d["start"] == "taxi" else ""
    h, n_fr = re.subn(r'<div class="footer-regio">.*?</ul>\s*</div>', lambda m: lees, h, count=1, flags=re.S)
    if n_fr != 1:
        raise BuildFout(f"{naam}: footer-regio niet gevonden")

    # bron in de admin-mail
    h = vervang_een(h, ANCHOR_BRON,
                    f"'Google advertentie – {d['kort']}' : 'Website – {d['kort']}'", "bron (EmailJS)")
    h = vervang_een(h, '<script src="consent.js"></script>', '<script src="/consent.js"></script>', "consent.js")
    h = h.replace("'geslaagden/", "'/geslaagden/")

    h, aantal_img = extraheer_afbeeldingen(h, img_dir)
    h = re.sub(r'<img(?![^>]*fetchpriority)([^>]*loading="lazy")', r'<img fetchpriority="low"\1', h)
    h = optimaliseer_hero(h, naam)
    h = gebruik_varianten(h, naam)

    for t in TRACKING:
        if t not in h:
            raise BuildFout(f"Tracking ontbreekt op {naam}: {t}")
    with open(os.path.join(ROOT, f"{naam}.html"), "w", encoding="utf-8") as f:
        f.write(h)
    return len(h.encode("utf-8")), aantal_img


# ---------- homepage (snelle versie) ----------
# index.html in de repo blijft de bron (met base64-afbeeldingen).
# Alleen op Netlify (NETLIFY=true) wordt de gepubliceerde index.html vervangen door
# dezelfde pagina met de afbeeldingen als losse bestanden in /img/ (zoals de stadspagina's).
# Lokaal testen: WM_HOME_TEST=1 schrijft index.build.html (index.html blijft onaangeroerd).
HOME_KOP_CSS = """
<style>
.hero h2.hero-national{color:var(--ink);letter-spacing:-.015em}
#zowerkt .stp-intro h1.stp-kicker{display:inline-block;margin:0 0 6px;padding:3px 10px;border-radius:999px;
  background:rgba(255,255,255,.92);color:#b74c09;font-size:15px;line-height:1.3;font-weight:800;letter-spacing:0;
  box-shadow:0 2px 8px -4px rgba(11,27,46,.35);white-space:normal}
</style>"""


def bouw_home(bron, img_dir):
    h = bron
    h = zonder_verkeersregelaar(h, "homepage")
    # één hoofdkop die zegt wat WegMaster is; "Auto lespakketten" is een tussenkop
    h = vervang_een(h, ANCHOR_PAKKETTEN, PAKKETTEN_H2, "kop pakketten")
    h = vervang_een(h, ANCHOR_HERO_H2,
                    '<h1 class="stp-kicker" data-nl="Rijschool voor automaat en schakel" '
                    'data-en="Driving school for automatic and manual">Rijschool voor automaat en schakel</h1>\n        '
                    + ANCHOR_HERO_H2, "kop in hero")
    h = vervang_een(h, ANCHOR_NA_REVIEWS, homeblok() + ANCHOR_NA_REVIEWS, "regioblok homepage")
    h = nieuwe_footer(h, "homepage")
    h = eigen_pagina_links(h, "homepage")
    h = h.replace("</head>", STRUCTUUR_CSS + HOME_KOP_CSS + "\n</head>", 1)
    h, aantal_img = extraheer_afbeeldingen(h, img_dir)
    h = re.sub(r'<img(?![^>]*fetchpriority)([^>]*loading="lazy")', r'<img fetchpriority="low"\1', h)
    h = optimaliseer_hero(h, "homepage")
    h = gebruik_varianten(h, "homepage")
    for t in TRACKING:
        if t not in h:
            raise BuildFout(f"Tracking ontbreekt op homepage: {t}")
    if "data:image/" in h and IMG_RE.search(h):
        raise BuildFout("homepage: nog base64-afbeeldingen over")
    if len(re.findall(r"<h1[\s>]", h)) != len(re.findall(r"<h1[\s>]", bron)):
        raise BuildFout("homepage: aantal <h1> veranderd")
    en_klaar, h = engels.bouw(ROOT, bron, h)   # /en/ + hreflang en taalknop op de gekoppelde NL-pagina's
    for naam, grootte in en_klaar:
        print(f"  ✓ {naam}  {grootte/1024:.0f} KB  (Engels)")
    if os.environ.get("NETLIFY") == "true":
        doel = "index.html"
    elif os.environ.get("WM_HOME_TEST") == "1":
        doel = "index.build.html"
    else:
        return None, aantal_img
    with open(os.path.join(ROOT, doel), "w", encoding="utf-8") as f:
        f.write(h)
    return (doel, len(h.encode("utf-8"))), aantal_img


# ---------- regiopagina's: automaat en spoedcursus (één per regio) ----------
# /automaat-rijles-amersfoort, /automaat-rijles-gooi, /spoedcursus-amersfoort, /spoedcursus-gooi
# ...?stad=soest -> "Soest" (alleen plaatsen uit die regio; voor Google Ads per zoekwoord)
# Standaardtekst staat vast in de HTML (Google ziet die); ?stad= wordt in de browser ingevuld (.wm-pl).
# Teksten per soort staan in SOORTEN hieronder; de rest van de pagina komt uit index.html.
REGIO_PAGINAS = [
    {"bestand": "automaat-rijles-amersfoort", "soort": "automaat", "regio": "amersfoort",
     "title": "Automaat rijles Amersfoort | Rijbewijs in een automaat | WegMaster",
     "meta": "Automaat rijles in Amersfoort, Soest, Leusden en omgeving. Wij halen je thuis op. "
             "Examen bij CBR Leusden. Hoog slagingspercentage, 5.0 op Google. Plan je gratis proefles."},
    {"bestand": "automaat-rijles-gooi", "soort": "automaat", "regio": "gooi",
     "title": "Automaat rijles Gooi & Hilversum | Rijbewijs in een automaat | WegMaster",
     "meta": "Automaat rijles in Hilversum, Bussum, Huizen en het hele Gooi. Wij halen je thuis op. "
             "Examen bij CBR Eemnes. Hoog slagingspercentage, 5.0 op Google. Plan je gratis proefles."},
    {"bestand": "spoedcursus-amersfoort", "soort": "spoed", "regio": "amersfoort",
     "title": "Spoedcursus rijbewijs Amersfoort | Binnen 30-45 dagen | WegMaster",
     "meta": "Spoedcursus rijbewijs in Amersfoort, Soest, Leusden en omgeving. 3 tot 5 lessen per week, "
             "examen bij CBR Leusden. Hoog slagingspercentage, 5.0 op Google. Plan je gratis proefles."},
    {"bestand": "spoedcursus-gooi", "soort": "spoed", "regio": "gooi",
     "title": "Spoedcursus rijbewijs Gooi & Hilversum | Binnen 30-45 dagen | WegMaster",
     "meta": "Spoedcursus rijbewijs in Hilversum, Bussum, Huizen en het hele Gooi. 3 tot 5 lessen per week, "
             "examen bij CBR Eemnes. Hoog slagingspercentage, 5.0 op Google. Plan je gratis proefles."},
    {"bestand": "automaat-rijles-utrecht", "soort": "automaat", "regio": "utrecht",
     "title": "Automaat rijles Utrecht | Rijbewijs in een automaat | WegMaster",
     "meta": "Automaat rijles in Utrecht, Nieuwegein, Houten, IJsselstein en Maarssen. Wij halen je thuis op. "
             "Examen bij CBR Utrecht. Hoog slagingspercentage, 5.0 op Google. Plan je gratis proefles."},
    {"bestand": "spoedcursus-utrecht", "soort": "spoed", "regio": "utrecht",
     "title": "Spoedcursus rijbewijs Utrecht | Binnen 30-45 dagen | WegMaster",
     "meta": "Spoedcursus rijbewijs in Utrecht, Nieuwegein, Houten, IJsselstein en Maarssen. 3 tot 5 lessen per week, "
             "examen bij CBR Utrecht. Hoog slagingspercentage, 5.0 op Google. Plan je gratis proefles."},
    {"bestand": "automaat-rijles-amsterdam", "soort": "automaat", "regio": "amsterdam",
     "title": "Automaat rijles Amsterdam | Rijbewijs in een automaat | WegMaster",
     "meta": "Automaat rijles in heel Amsterdam. Wij halen je thuis op. "
             "Examen bij CBR Amsterdam. Hoog slagingspercentage, 5.0 op Google. Plan je gratis proefles."},
    {"bestand": "spoedcursus-amsterdam", "soort": "spoed", "regio": "amsterdam",
     "title": "Spoedcursus rijbewijs Amsterdam | Binnen 30-45 dagen | WegMaster",
     "meta": "Spoedcursus rijbewijs in heel Amsterdam. 3 tot 5 lessen per week, "
             "examen bij CBR Amsterdam. Hoog slagingspercentage, 5.0 op Google. Plan je gratis proefles."},
]
REGIO_CBR = {"CBR Leusden": "amersfoort", "CBR Eemnes": "gooi", "CBR Utrecht": "utrecht", "CBR Amsterdam": "amsterdam"}
REGIOS = {
    "amersfoort": {"n": "Amersfoort", "en": "Amersfoort", "cbr": "CBR Leusden"},
    "gooi": {"n": "het Gooi", "en": "the Gooi", "cbr": "CBR Eemnes"},
    "utrecht": {"n": "Utrecht", "en": "Utrecht", "cbr": "CBR Utrecht"},
    "amsterdam": {"n": "Amsterdam", "en": "Amsterdam", "cbr": "CBR Amsterdam"},
}

# {P}/{PE} = plaatsnaam (nl/en), {C} = CBR
SOORTEN = {
    "automaat": {
        "id": "automaat-rijles-info", "js": "Automaat rijles",
        "kop": ("Automaat rijles in {P}", "Automatic driving lessons in {PE}"),
        "sectie_kop": ("Rijschool automaat in {P}", "Automatic driving school in {PE}"),
        "badge": ("Automaat rijschool", "Automatic driving school"),
        "kaart": ("Automaat rijles in {P}, morgen al rijden", "Automatic lessons in {PE}, drive tomorrow"),
        "pakketten": ("Lespakketten automaat in {P}", "Automatic lesson packages in {PE}"),
        "lead": ("Je rijbewijs automaat halen bij dé automaat rijschool van {P}? Leer rijden in een automaat bij WegMaster. Je praktijkexamen doe je bij {C}, in dezelfde lesauto "
                 "waarin je les hebt gehad. Meld je vandaag aan en je rijdt binnen 1 à 2 dagen je eerste les.",
                 "Getting your automatic licence at the automatic driving school of {PE}? Learn to drive in an automatic with WegMaster. You take your practical exam at {C}, in the same lesson car "
                 "you practised in. Sign up today and you drive your first lesson within 1 to 2 days."),
        "plaatsen": ("Wij geven automaatles in: ", "We teach automatic lessons in: "),
        "voordelen": [
            ("Geen koppeling, geen schakelen: jij let alleen op het verkeer", "No clutch, no gears: you only focus on the traffic"),
            ("Vaak minder lessen nodig dan in een schakelauto", "Often fewer lessons needed than in a manual car"),
            ("Rustiger leren rijden, vooral in de stad en in de file", "Calmer learning, especially in town and in traffic jams"),
            ("Meerdere instructeurs die alleen automaatles geven", "Several instructors who only teach in an automatic"),
            ("Examen bij {C}, in dezelfde lesauto", "Exam at {C}, in the same lesson car"),
        ],
        "faq": [
            ("Wat kost een rijbewijs automaat in {P}?",
             "Dat hangt af van hoeveel lessen je nodig hebt. Je kiest een lespakket, bijvoorbeeld 15 rijlessen voor €795, en je kunt zonder rente in termijnen betalen. Het praktijkexamen bij het CBR betaal je apart. Begin met een proefles, dan weet je wat bij jou past.",
             "How much does an automatic licence cost in {PE}?",
             "That depends on how many lessons you need. You choose a lesson package, for example 15 lessons for €795, and you can pay in instalments without interest. You pay the CBR practical exam separately. Start with a trial lesson to see what suits you."),
            ("Wat is het verschil tussen een automaat- en een schakelrijbewijs?",
             "Haal je je rijbewijs in een automaat, dan krijg je code 78 op je rijbewijs. Je mag dan alleen in een automaat rijden. Bijna alle nieuwe auto's zijn tegenwoordig automaat.",
             "What is the difference between an automatic and a manual licence?",
             "If you pass in an automatic, your licence gets code 78. You may then only drive automatic cars. Almost all new cars are automatic nowadays."),
            ("Leer ik sneller rijden in een automaat?",
             "Meestal wel. Je hoeft niet te leren schakelen en koppelen, dus je kunt je volledig richten op het verkeer. Veel leerlingen hebben daardoor minder lessen nodig.",
             "Do I learn to drive faster in an automatic?",
             "Usually, yes. You don't have to learn gears and clutch, so you can focus fully on the traffic. Many students therefore need fewer lessons."),
            ("Waar doe ik mijn praktijkexamen?",
             "Bij {C}. Je rijdt examen in dezelfde automaat waarin je les hebt gehad, dus niets is nieuw op de grote dag.",
             "Where do I take my practical exam?",
             "At {C}. You drive your exam in the same automatic you practised in, so nothing is new on the big day."),
            ("Halen jullie mij op in {P}?",
             "Ja. Wij halen je thuis op, of je stapt in bij het station. Je hoeft dus niet naar een leslocatie te reizen.",
             "Do you pick me up in {PE}?",
             "Yes. We pick you up at home, or you get in at the station. So you don't have to travel to a lesson location."),
            ("Kan ik later alsnog een schakelrijbewijs halen?",
             "Ja. Dan doe je later een praktijkexamen in een schakelauto. Daar helpen we je ook graag bij.",
             "Can I get a manual licence later?",
             "Yes. You then take a practical exam in a manual car later. We are happy to help you with that too."),
        ],
    },
    "spoed": {
        "id": "spoedcursus-info", "js": "Spoedcursus",
        "kop": ("Spoedcursus rijbewijs in {P}", "Intensive driving course in {PE}"),
        "kaart": ("Spoedcursus in {P}, morgen al rijden", "Intensive course in {PE}, drive tomorrow"),
        "pakketten": ("Lespakketten spoedcursus in {P}", "Intensive course packages in {PE}"),
        "lead": ("Snel je rijbewijs halen? Met een spoedcursus bij WegMaster rijd je 3 tot 5 lessen per week. "
                 "Zo kan je rijbewijs binnen 30 tot 45 dagen lukken. Je praktijkexamen doe je bij {C}, in dezelfde lesauto "
                 "waarin je les hebt gehad.",
                 "Want your licence fast? With an intensive course at WegMaster you drive 3 to 5 lessons a week. "
                 "That way your licence can be done within 30 to 45 days. You take your practical exam at {C}, in the same "
                 "lesson car you practised in."),
        "plaatsen": ("Spoedcursus mogelijk in: ", "Intensive course available in: "),
        "voordelen": [
            ("3 tot 5 lessen per week", "3 to 5 lessons a week"),
            ("Rijbewijs binnen 30 tot 45 dagen mogelijk", "Licence possible within 30 to 45 days"),
            ("Morgen al je eerste les, geen wachtlijst", "Your first lesson as soon as tomorrow, no waiting list"),
            ("In een automaat of een schakelauto", "In an automatic or a manual car"),
            ("Examen bij {C}, in dezelfde lesauto", "Exam at {C}, in the same lesson car"),
        ],
        "faq": [
            ("Hoe snel kan ik mijn rijbewijs halen met een spoedcursus?",
             "Met een spoedcursus kan dat binnen 30 tot 45 dagen. Hoe snel het precies gaat, hangt af van je voortgang en van de beschikbare examenplekken bij het CBR.",
             "How fast can I get my licence with an intensive course?",
             "With an intensive course it can be done within 30 to 45 days. How fast exactly depends on your progress and on the available exam slots at the CBR."),
            ("Wat kost een spoedcursus in {P}?",
             "Je kiest een lespakket: 15 lessen €795, 20 lessen €1.060, 30 lessen €1.590 en 40 lessen €2.120. Voor een spoedcursus komt daar één keer €300 toeslag bij. Betalen kan in termijnen, zonder rente. Het CBR-praktijkexamen (€350) betaal je apart.",
             "What does an intensive course cost in {PE}?",
             "You choose a lesson package: 15 lessons €795, 20 lessons €1,060, 30 lessons €1,590 and 40 lessons €2,120. An intensive course adds a one-off €300 surcharge. You can pay in instalments, interest-free. The CBR practical exam (€350) is paid separately."),
            ("Hoeveel lessen rijd ik per week?",
             "Bij een spoedcursus rijd je 3 tot 5 lessen per week. Je oefent vaker kort na elkaar, onthoudt meer en kunt daardoor sneller afrijden.",
             "How many lessons do I drive per week?",
             "With an intensive course you drive 3 to 5 lessons a week. You practise more often in a short period, remember more and can take your exam sooner."),
            ("Moet ik mijn theorie al gehaald hebben?",
             "Voor je praktijkexamen moet je theorie-examen gehaald zijn. Heb je dat nog niet? Dan kun je al wel beginnen met je lessen.",
             "Do I need to have passed my theory test?",
             "You need to pass your theory test before your practical exam. Not done yet? You can already start your lessons."),
            ("Waar doe ik mijn praktijkexamen?",
             "Bij {C}. Je rijdt examen in dezelfde lesauto waarin je les hebt gehad, dus niets is nieuw op de grote dag.",
             "Where do I take my practical exam?",
             "At {C}. You drive your exam in the same lesson car you practised in, so nothing is new on the big day."),
            ("Halen jullie mij op in {P}?",
             "Ja. Wij halen je thuis op, of je stapt in bij het station. Je hoeft dus niet naar een leslocatie te reizen.",
             "Do you pick me up in {PE}?",
             "Yes. We pick you up at home, or you get in at the station. So you don't have to travel to a lesson location."),
        ],
    },
}


def regio_plaatsen(steden):
    """slug -> {n, cbr, regio} voor ?stad=..."""
    pl = {}
    for s in steden:
        m = re.search(r"CBR (Leusden|Eemnes|Utrecht|Amsterdam)", s["intro_nl"])
        if not m:
            raise BuildFout(f"regiopagina: geen CBR gevonden in intro van {s['slug']}")
        cbr = m.group(0)
        if s["slug"] != "gooi":
            pl[s["slug"]] = {"n": s["naam"], "cbr": cbr, "regio": REGIO_CBR[cbr]}
        for d in s.get("dorpen") or []:
            pl.setdefault(d["id"], {"n": d["naam"], "cbr": cbr, "regio": REGIO_CBR[cbr]})
    pl.setdefault("hoogland", {"n": "Hoogland", "cbr": "CBR Leusden", "regio": "amersfoort"})
    return pl


def vul(tekst, P, PE, C):
    return tekst.replace("{PE}", PE).replace("{P}", P).replace("{C}", C)


# kaart met het oefengebied op de automaat- en spoedpagina's; de kaart zelf komt uit steden.json ("examen" van de regio)
REGIO_KAART = {
    ("automaat", "amersfoort"): (
        "Waar rijd je in een automaat rond CBR Leusden?", "Where do you drive in an automatic around CBR Leusden?",
        "In een automaat hoef je niet te schakelen. Zo houd je in elke wijk tijd over om goed te kijken. We oefenen in het gebied op de kaart.",
        "In an automatic you don't change gear. So in every neighbourhood you have time to look around properly. We practise in the area on the map.",
        [("Amersfoort", "stoppen, kijken en weer optrekken in Liendert en Randenbroek", "stopping, looking and pulling away again in Liendert and Randenbroek"),
         ("Leusden", "rustig parkeren en omkeren in de woonwijken", "calmly parking and turning around in the residential areas"),
         ("Hoevelaken", "invoegen op de A1, zonder terug te schakelen", "joining the A1 without changing gear")]),
    ("automaat", "gooi"): (
        "Waar rijd je in een automaat rond CBR Eemnes?", "Where do you drive in an automatic around CBR Eemnes?",
        "Het Gooi heeft dorpen, een stad en twee snelwegen. In een automaat let je alleen op de weg. We oefenen in het gebied op de kaart.",
        "The Gooi has villages, a city and two motorways. In an automatic you only watch the road. We practise in the area on the map.",
        [("Huizen, Blaricum en Laren", "rotondes en smalle straten", "roundabouts and narrow streets"),
         ("Hilversum", "druk stadsverkeer aan de oostkant", "busy city traffic on the east side"),
         ("Eemnes en Baarn", "de dorpen, en invoegen op de A1 en de A27", "the villages, and joining the A1 and the A27")]),
    ("automaat", "utrecht"): (
        "Waar rijd je in een automaat rond CBR Utrecht?", "Where do you drive in an automatic around CBR Utrecht?",
        "In Utrecht stop je vaak: voor fietsers, bussen en stoplichten. In een automaat is optrekken dan makkelijk. We oefenen in het gebied op de kaart.",
        "In Utrecht you stop often: for cyclists, buses and traffic lights. In an automatic, pulling away is then easy. We practise in the area on the map.",
        [("Overvecht", "de wijk rond het examencentrum", "the district around the exam centre"),
         ("Zuilen en Lage Weide", "drukke straten en een groot bedrijventerrein", "busy streets and a large business park"),
         ("Maarssen en Groenekan", "woonwijken en dorpswegen, met de Zuilense Ring ertussen", "residential areas and village roads, with the Zuilense Ring in between")]),
    ("automaat", "amsterdam"): (
        "Waar rijd je in een automaat rond CBR Amsterdam?", "Where do you drive in an automatic around CBR Amsterdam?",
        "Trams, fietsers en veel stoplichten: in Amsterdam gebeurt er veel tegelijk. Schakelen hoeft niet, dus je let op het verkeer. We oefenen in het gebied op de kaart.",
        "Trams, cyclists and many traffic lights: a lot happens at once in Amsterdam. You don't change gear, so you watch the traffic. We practise in the area on the map.",
        [("Sloterdijk en Bos en Lommer", "drukke kruispunten rond het examencentrum", "busy junctions around the exam centre"),
         ("Nieuw-West", "brede lanen met trams in Geuzenveld, Slotermeer en Osdorp", "wide avenues with trams in Geuzenveld, Slotermeer and Osdorp"),
         ("Zwanenburg en Badhoevedorp", "rustig beginnen buiten de stad", "a calm start outside the city")]),
    ("spoed", "amersfoort"): (
        "Je spoedweek rond CBR Leusden", "Your intensive week around CBR Leusden",
        "Met 3 tot 5 lessen per week zie je het hele gebied op de kaart in korte tijd. Zo kan je week eruitzien:",
        "With 3 to 5 lessons a week you see the whole area on the map in a short time. This is what your week can look like:",
        [("Maandag", "Leusden: de wijken en de wegen eromheen", "Leusden: the neighbourhoods and the roads around them", "Monday"),
         ("Woensdag", "Liendert en Randenbroek: parkeren, omkeren en achteruitrijden", "Liendert and Randenbroek: parking, turning around and reversing", "Wednesday"),
         ("Vrijdag", "Hoevelaken en de A1: in- en uitvoegen", "Hoevelaken and the A1: joining and leaving the motorway", "Friday")]),
    ("spoed", "gooi"): (
        "Je spoedweek rond CBR Eemnes", "Your intensive week around CBR Eemnes",
        "Met 3 tot 5 lessen per week zie je het hele gebied op de kaart in korte tijd. Zo kan je week eruitzien:",
        "With 3 to 5 lessons a week you see the whole area on the map in a short time. This is what your week can look like:",
        [("Maandag", "Eemnes en Baarn: dorpen en gewone wegen", "Eemnes and Baarn: villages and normal roads", "Monday"),
         ("Woensdag", "Laren, Blaricum en Huizen: rotondes en parkeren", "Laren, Blaricum and Huizen: roundabouts and parking", "Wednesday"),
         ("Vrijdag", "Hilversum, de A1 en de A27: stad en snelweg", "Hilversum, the A1 and the A27: city and motorway", "Friday")]),
    ("spoed", "utrecht"): (
        "Je spoedweek rond CBR Utrecht", "Your intensive week around CBR Utrecht",
        "Met 3 tot 5 lessen per week zie je het hele gebied op de kaart in korte tijd. Zo kan je week eruitzien:",
        "With 3 to 5 lessons a week you see the whole area on the map in a short time. This is what your week can look like:",
        [("Maandag", "Overvecht: de wijk rond het examencentrum", "Overvecht: the district around the exam centre", "Monday"),
         ("Woensdag", "Zuilen, Lage Weide en de Zuilense Ring", "Zuilen, Lage Weide and the Zuilense Ring", "Wednesday"),
         ("Vrijdag", "Maarssen en Groenekan: parkeren, omkeren en dorpswegen", "Maarssen and Groenekan: parking, turning around and village roads", "Friday")]),
    ("spoed", "amsterdam"): (
        "Je spoedweek rond CBR Amsterdam", "Your intensive week around CBR Amsterdam",
        "Met 3 tot 5 lessen per week zie je het hele gebied op de kaart in korte tijd. Zo kan je week eruitzien:",
        "With 3 to 5 lessons a week you see the whole area on the map in a short time. This is what your week can look like:",
        [("Maandag", "Zwanenburg en Badhoevedorp: rustig beginnen", "Zwanenburg and Badhoevedorp: a calm start", "Monday"),
         ("Woensdag", "Nieuw-West: trams, brede lanen en parkeren", "Nieuw-West: trams, wide avenues and parking", "Wednesday"),
         ("Vrijdag", "Sloterdijk, Bos en Lommer en de A10", "Sloterdijk, Bos en Lommer and the A10", "Friday")]),
}
EXAMEN = {}   # regio -> "examen" uit steden.json (gevuld in main)
NAAM_EN = {"Huizen, Blaricum en Laren": "Huizen, Blaricum and Laren", "Eemnes en Baarn": "Eemnes and Baarn", "Zuilen en Lage Weide": "Zuilen and Lage Weide",
           "Maarssen en Groenekan": "Maarssen and Groenekan", "Sloterdijk en Bos en Lommer": "Sloterdijk and Bos en Lommer", "Zwanenburg en Badhoevedorp": "Zwanenburg and Badhoevedorp"}


def regiokaart(d):
    k, ke, tx, txe, punten = REGIO_KAART[(d["soort"], d["regio"])]
    x = dict(EXAMEN[d["regio"]], titel_nl=k, titel_en=ke, tekst_nl=tx, tekst_en=txe,
             slot_nl="Vaste examenroutes bestaan niet. Daarom oefenen we in het hele gebied.",
             slot_en="There are no fixed exam routes. That is why we practise in the whole area.",
             punten=[[[p[0], p[3] if len(p) > 3 else NAAM_EN.get(p[0], p[0])], p[1], p[2]] for p in punten])
    return examenblok({"examen": x})


def regioblok(S, R, plaatsen, d):
    P = f"<span class='wm-pl'>{R['n']}</span>"
    PE = f"<span class='wm-pl'>{R['en']}</span>"
    C = R["cbr"]
    def t(tag, paar, attrs=""):
        nl, en = vul(paar[0], P, PE, C), vul(paar[1], P, PE, C)
        return f'<{tag}{attrs} data-nl="{nl}" data-en="{en}">{nl}</{tag}>'
    ul = "".join(t("li", ("✅ " + nl, "✅ " + en)) for nl, en in S["voordelen"])
    faqh = "".join(
        f'<details>{t("summary", (q, qe))}{t("p", (a, ae))}</details>' for q, a, qe, ae in S["faq"])
    r, ander = d["regio"], "spoedcursus" if d["soort"] == "automaat" else "automaat-rijles"
    lijst = ", ".join(plaatsen)
    links = ('<div class="city-near"><span data-nl="Rijles per plaats:" data-en="Lessons per town:">Rijles per plaats:</span> '
             + lnk(f"/rijschool-{r}", "Rijschool " + REGIO_KORT[r], "Driving school " + REGIO_KORT[r])
             + "".join(lnk(f"/rijschool-{x}", NAMEN[x]) for x in STRUCTUUR[r]) + '</div>\n'
             + '<div class="city-near"><span data-nl="Bekijk ook:" data-en="See also:">Bekijk ook:</span> '
             + (lnk(f"/spoedcursus-{r}", "Spoedcursus " + REGIO_KORT[r], "Intensive course " + REGIO_KORT[r]) if ander == "spoedcursus"
                else lnk(f"/automaat-rijles-{r}", "Automaat rijles " + REGIO_KORT[r], "Automatic lessons " + REGIO_KORT[r]))
             + (lnk("/blog-automaat-of-schakelaar", "Automaat of schakelauto?", "Automatic or manual? (Dutch)") if ander == "spoedcursus"
                else lnk("/blog-spoedcursus-rijbewijs", "Hoe werkt een spoedcursus?", "How an intensive course works (Dutch)")) + '</div>\n')
    return (
        f'<section class="city-sec" id="{S["id"]}"><div class="container">\n'
        + (t("span", S["badge"], ' class="auto-badge"') if S.get("badge") else "")
        + t("h2", S.get("sectie_kop", S["kop"]), ' class="city-title"') + "\n"
        + t("p", ("📍 Wij halen je thuis op in {P}", "📍 We pick you up at home in {PE}"), ' class="city-pickup"') + "\n"
        + t("p", S["lead"], ' class="city-lead"') + "\n"
        + f'<ul class="auto-voordelen">{ul}</ul>\n'
        + regiokaart(d)
        + t("p", (S["plaatsen"][0] + lijst, S["plaatsen"][1] + lijst), ' class="auto-plaatsen"') + "\n"
        + f'<div class="city-faq">{faqh}</div>\n' + links
        + '</div></section>\n'
    )


REGIO_CSS = """<style>
.auto-badge{float:right;width:92px;height:92px;margin:0 0 8px 12px;border-radius:50%;background:#fff;border:2px solid #b74c09;color:#b74c09;display:flex;align-items:center;justify-content:center;text-align:center;font-weight:800;font-size:14px;line-height:1.15;padding:8px}
.auto-voordelen{list-style:none;padding:0;margin:0 0 18px;display:grid;gap:8px;max-width:760px}
.auto-plaatsen{max-width:760px;margin:0 0 18px;font-size:15px;line-height:1.55;color:#17354d}
.auto-voordelen li{background:#fff;border:1px solid #cddae5;border-radius:12px;padding:10px 14px;font-weight:600;color:#17354d;line-height:1.45}
</style>"""


def regio_js(plaatsen, regio, titel):
    eigen = {k: v["n"] for k, v in plaatsen.items() if v["regio"] == regio}
    data = json.dumps(eigen, ensure_ascii=False, separators=(",", ":"))
    return """<script>
/* regiopagina: plaatsnaam uit ?stad= invullen (alleen plaatsen uit deze regio) */
(function(){var D=%s,T=%s;
var st=(new URLSearchParams(location.search).get('stad')||'').toLowerCase().trim(),n=D[st];
if(!n)return;
function run(){document.querySelectorAll('[data-nl*="wm-pl"]').forEach(function(el){['data-nl','data-en'].forEach(function(a){
  var v=el.getAttribute(a);if(v)el.setAttribute(a,v.replace(/(<span class='wm-pl'>)[^<]*(<\\/span>)/g,'$1'+n+'$2'));});});
  document.querySelectorAll('.wm-pl').forEach(function(s){s.textContent=n;});
  document.title=T+' '+n+' | WegMaster';}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',run);else run();
})();
</script>""" % (data, json.dumps(titel))


def bouw_regiopagina(bron, steden, d, img_dir):
    naam, url = d["bestand"], f"{SITE}/{d['bestand']}"
    S, R = SOORTEN[d["soort"]], REGIOS[d["regio"]]
    P = f"<span class='wm-pl'>{R['n']}</span>"
    PE = f"<span class='wm-pl'>{R['en']}</span>"
    C = R["cbr"]
    alle = regio_plaatsen(steden)
    namen = [v["n"] for v in alle.values() if v["regio"] == d["regio"]]
    def nl_en(paar):
        return vul(paar[0], P, PE, C), vul(paar[1], P, PE, C)
    h = bron
    h = vervang_regex(h, r"<title>.*?</title>", f"<title>{e(d['title'])}</title>", "<title>", re.S)
    h = vervang_regex(h, r'<meta name="description" content="[^"]*">',
                      f'<meta name="description" content="{e(d["meta"])}">', "meta description")
    h = vervang_regex(h, r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', "canonical")
    h = vervang_regex(h, r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', "og:url")
    for tag in ('property="og:title"', 'name="twitter:title"'):
        h = vervang_regex(h, rf'<meta {tag} content="[^"]*">', f'<meta {tag} content="{e(d["title"])}">', tag)
    for tag in ('property="og:description"', 'name="twitter:description"'):
        h = vervang_regex(h, rf'<meta {tag} content="[^"]*">', f'<meta {tag} content="{e(d["meta"])}">', tag)

    k_nl, k_en = nl_en(S["kaart"])
    h = vervang_een(h, ANCHOR_OFFER, f'data-nl="{k_nl}" data-en="{k_en}">{k_nl}</h3>', "kop aanmeldkaart", aantal=2)
    p_nl, p_en = nl_en(S["pakketten"])
    h = vervang_een(h, ANCHOR_PAKKETTEN,
                    f'<h2 class="hero-national" data-nl="{p_nl}" data-en="{p_en}">{p_nl}</h2>', "kop pakketten")
    h_nl, h_en = nl_en(S["kop"])
    h = vervang_een(h, ANCHOR_HERO_H2,
                    f'<h1 class="stp-kicker" data-nl="{h_nl}" data-en="{h_en}">{h_nl}</h1>\n        ' + ANCHOR_HERO_H2,
                    "kop in hero")
    h = vervang_een(h, ANCHOR_NA_REVIEWS, regioblok(S, R, namen, d) + ANCHOR_NA_REVIEWS, "sectie na reviews")

    h = zonder_verkeersregelaar(h, naam)
    h = eigen_pagina_links(h, naam)
    h = vervang_een(h, ANCHOR_BRON,
                    f"'Google advertentie – {S['js']} {R['n']}' : 'Website – {S['js']} {R['n']}'", "bron (EmailJS)")
    h = vervang_een(h, '<script src="consent.js"></script>', '<script src="/consent.js"></script>', "consent.js")
    h = h.replace("'geslaagden/", "'/geslaagden/")
    h = nieuwe_footer(h, naam)
    h = alleen_auto(h, naam)
    h = dienst_jsonld(h, re.sub("<[^>]+>", "", nl_en(S["kop"])[0]),
                      "Autorijles in een automaat" if d["soort"] == "automaat" else "Spoedcursus rijbewijs B", url,
                      [{"@type": "City", "name": x} for x in namen])
    h = h.replace("</head>", STRUCTUUR_CSS + "\n" + CSS + "\n" + REGIO_CSS + "\n" + regio_js(alle, d["regio"], S["js"]) + "\n</head>", 1)

    h, aantal_img = extraheer_afbeeldingen(h, img_dir)
    h = re.sub(r'<img(?![^>]*fetchpriority)([^>]*loading="lazy")', r'<img fetchpriority="low"\1', h)
    h = optimaliseer_hero(h, naam)
    h = gebruik_varianten(h, naam)

    for t in TRACKING:
        if t not in h:
            raise BuildFout(f"Tracking ontbreekt op {naam}: {t}")
    if len(re.findall(r"<h1[\s>]", h.split('id="page-home"', 1)[1].split("</main>", 1)[0])) != 1:
        raise BuildFout(f"{naam}: homepage-deel moet precies 1 <h1> hebben")
    with open(os.path.join(ROOT, f"{naam}.html"), "w", encoding="utf-8") as f:
        f.write(h)
    return len(h.encode("utf-8")), aantal_img


# ---------- sitemap.xml ----------
def redirect_bronnen():
    """Paden die in _redirects worden doorgestuurd (horen niet in de sitemap)."""
    pad = os.path.join(ROOT, "_redirects")
    bronnen = set()
    if os.path.exists(pad):
        for regel in open(pad, encoding="utf-8"):
            regel = regel.strip()
            if regel and not regel.startswith("#"):
                bronnen.add(regel.split()[0].removesuffix(".html"))
    return bronnen


def laatst_gewijzigd(bestand):
    """Datum van de laatste git-commit van dit bestand; anders vandaag."""
    import datetime
    import subprocess
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cs", "--", bestand], cwd=ROOT,
                             capture_output=True, text=True, timeout=10).stdout.strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", out):
            return out
    except Exception:
        pass
    return datetime.date.today().isoformat()


def schrijf_sitemap(steden):
    import datetime
    vandaag = datetime.date.today().isoformat()
    weg = redirect_bronnen()
    gebouwd = {f"rijschool-{s['slug']}.html" for s in steden} | {f"{d['bestand']}.html" for d in DIENSTEN} | {a["bestand"] + ".html" for a in REGIO_PAGINAS}
    urls = [(SITE + "/", vandaag, "1.0")]
    urls += [(f"{SITE}/rijschool-{s['slug']}", vandaag, "0.8") for s in steden]
    urls += [(f"{SITE}/{d['bestand']}", vandaag, "0.7") for d in DIENSTEN]
    urls += [(f"{SITE}/{a['bestand']}", vandaag, "0.8") for a in REGIO_PAGINAS]
    overig = sorted(f for f in os.listdir(ROOT)
                    if f.endswith(".html") and f not in gebouwd and f not in ("index.html", "index.build.html")
                    and not f.startswith("google") and "/" + f[:-5] not in weg)
    urls += [(f"{SITE}/{f[:-5]}", laatst_gewijzigd(f), "0.6") for f in overig]
    urls += [(SITE + p["en"], vandaag, "0.8") for p in engels.EN_PAGINAS]
    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    xml += [f"  <url><loc>{u}</loc><lastmod>{d}</lastmod><priority>{p}</priority></url>" for u, d, p in urls]
    xml.append("</urlset>")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(xml) + "\n")
    return len(urls)


def main():
    with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as f:
        bron = f.read()
    with open(os.path.join(ROOT, "steden.json"), encoding="utf-8") as f:
        steden = json.load(f)["steden"]
    for t in TRACKING:
        if t not in bron:
            raise BuildFout(f"Tracking ontbreekt al in index.html: {t}")
    img_dir = os.path.join(ROOT, "img")
    EXAMEN.update({x["slug"]: x["examen"] for x in steden if x["slug"] in STRUCTUUR})
    NAMEN.update({s["slug"]: s["naam"] for s in steden})
    for x in (y for r, l in STRUCTUUR.items() for y in [r] + l):
        if x not in NAMEN:
            raise BuildFout(f"STRUCTUUR: '{x}' heeft geen stadspagina in steden.json")
    for s in steden:
        grootte, n_img = bouw_stad(bron, s, img_dir)
        print(f"  ✓ rijschool-{s['slug']}.html  {grootte/1024:.0f} KB  ({n_img} afbeeldingen in /img/)")
    for d in DIENSTEN:
        grootte, n_img = bouw_dienst(bron, d, img_dir)
        print(f"  ✓ {d['bestand']}.html  {grootte/1024:.0f} KB  ({n_img} afbeeldingen in /img/)")
    for d in REGIO_PAGINAS:
        grootte, n_img = bouw_regiopagina(bron, steden, d, img_dir)
        print(f"  ✓ {d['bestand']}.html  {grootte/1024:.0f} KB  ({n_img} afbeeldingen in /img/)")
    res, n_img = bouw_home(bron, img_dir)
    if res:
        print(f"  ✓ {res[0]} (homepage)  {res[1]/1024:.0f} KB  ({n_img} afbeeldingen in /img/)")
    else:
        print(f"  ✓ homepage gecontroleerd ({n_img} afbeeldingen); index.html wordt alleen op Netlify vervangen")
    engels.controleer_prijzen(ROOT, engels.prijzen(bron), [f"rijschool-{s['slug']}.html" for s in steden]
                              + [d["bestand"] + ".html" for d in REGIO_PAGINAS] + [p["bestand"] for p in engels.EN_PAGINAS])
    n_urls = schrijf_sitemap(steden)
    print(f"  ✓ sitemap.xml  {n_urls} URL's")
    print(f"build.py: {len(steden)} stadspagina's + {len(DIENSTEN)} dienstpagina's OK")


if __name__ == "__main__":
    try:
        main()
    except (BuildFout, engels.EnFout) as fout:
        print("\n✗ BUILD GESTOPT — de live site blijft ongewijzigd.\n  " + str(fout), file=sys.stderr)
        sys.exit(1)
