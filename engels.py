# -*- coding: utf-8 -*-
"""Engelse pagina's onder /en/.

Elke Engelse pagina wordt gemaakt uit de al gebouwde Nederlandse pagina: overal waar data-nl/data-en staat
komt de Engelse tekst vast in de HTML (geen knop of JavaScript nodig). Kop, meta, JSON-LD, links en de
extra Engelse blokken staan hieronder. Prijzen komen uit dezelfde pakkettenlijst in index.html (zie prijzen()).

Een nieuwe Engelse pagina = een regel in EN_PAGINAS. De build stopt als er nog Nederlandse tekst overblijft.
"""
import html
import json
import os
import re

SITE = "https://wegmaster-rijopleidingen.nl"


class EnFout(Exception):
    pass


THEORIE = ("Can I take the car theory exam in English?",
           "Yes. CBR offers the car theory exam in English at all its exam centres. Choose the option "
           "“Theorie-examen Engels auto” when you book. CBR charges an extra fee for it.")
PRAKTIJK = ("Can I take the practical exam in English?",
            "In practice, yes. Officially the exam is in Dutch, but most examiners speak English. We tell CBR that you speak "
            "English. If your examiner does not, we ask for another one who does. The navigation can be set to English too.")

EN_PAGINAS = [
    {"nl": "/", "en": "/en/", "bestand": "en/index.html",
     "title": "Driving Lessons in English | Amsterdam, Utrecht | WegMaster",
     "meta": "Learn to drive with an instructor who teaches in English. Amsterdam, Utrecht and Amersfoort. "
             "Automatic or manual, 15 lessons for {p15}. We pick you up.",
     "h1": "Driving lessons in English"},
    {"nl": "/rijschool-amsterdam", "en": "/en/driving-lessons-amsterdam", "bestand": "en/driving-lessons-amsterdam.html",
     "stad": "Amsterdam", "cbr": "CBR Amsterdam", "regio": "amsterdam", "buurt": "Amstelveen, Diemen",
     "title": "Driving Lessons Amsterdam in English | Automatic & Manual",
     "meta": "Driving lessons in English all over Amsterdam, from Noord to Zuidoost. We pick you up at home. "
             "Automatic or manual, 15 lessons for {p15}. Exam at CBR Amsterdam.",
     "h1": "Driving lessons in <span class='wm-pl'>Amsterdam</span>, in English",
     "h2": "Driving lessons in Amsterdam, taught in English",
     "lead": "New to driving in Amsterdam? Our instructors teach you in English, all over the city: Centrum, Noord, Oost, Zuid, "
             "West, Nieuw-West and Zuidoost. You learn to drive among trams, cyclists and busy city traffic, in an automatic or "
             "a manual car. You take your practical exam at CBR Amsterdam, in the same car you practised in. Sign up today and "
             "you drive your first lesson within 1 to 2 days."},
    {"nl": "/rijschool-utrecht", "en": "/en/driving-lessons-utrecht", "bestand": "en/driving-lessons-utrecht.html",
     "stad": "Utrecht", "cbr": "CBR Utrecht", "regio": "utrecht", "buurt": "Zeist, De Bilt, Bilthoven, Nieuwegein, Houten, IJsselstein, Maarssen",
     "title": "Driving Lessons Utrecht in English | Automatic & Manual",
     "meta": "Driving lessons in English in Utrecht, Leidsche Rijn and Overvecht. We pick you up at home. "
             "Automatic or manual, 15 lessons for {p15}. Exam at CBR Utrecht.",
     "h1": "Driving lessons in <span class='wm-pl'>Utrecht</span>, in English",
     "h2": "Driving lessons in Utrecht, taught in English",
     "lead": "Do you live, work or study in Utrecht? Our instructors teach you in English. We drive all over the city, including "
             "Overvecht and Leidsche Rijn, and in Nieuwegein, Houten, IJsselstein and Maarssen. You choose an automatic or a "
             "manual car. You take your practical exam at CBR Utrecht, in the same car you practised in. Sign up today and "
             "you drive your first lesson within 1 to 2 days."},
    {"nl": "/rijschool-amersfoort", "en": "/en/driving-lessons-amersfoort", "bestand": "en/driving-lessons-amersfoort.html",
     "stad": "Amersfoort", "cbr": "CBR Leusden", "regio": "amersfoort", "buurt": "Soest, Leusden, Hoevelaken",
     "title": "Driving Lessons Amersfoort in English | Automatic & Manual",
     "meta": "Driving lessons in English in Amersfoort, Soest and Leusden. We pick you up at home. "
             "Automatic or manual, 15 lessons for {p15}. Exam at CBR Leusden.",
     "h1": "Driving lessons in Amersfoort, in English",
     "h2": "Driving lessons in Amersfoort, taught in English",
     "lead": "Would you rather learn to drive in English? In Amersfoort our instructors explain everything in English, in an "
             "automatic or a manual car. We are based in Soest, so we know the roads around Amersfoort well. You take your "
             "practical exam at CBR Leusden, in the same car you practised in. Sign up today and you drive your first lesson "
             "within 1 to 2 days."},
]
PAREN = {p["nl"]: p["en"] for p in EN_PAGINAS}

# Bestaande Engelse teksten die op de Engelse pagina's natuurlijker moeten (de Nederlandse pagina's blijven gelijk)
BETER = {
    "How then?!": "How does it work?",
    "Rather call?": "Prefer to call?",
    "Free retake": "Free exam retake",
    "Free re-exam": "Free exam retake",
    "Your national driving school": "Your nationwide driving school",
    "in your neighbourhood": "in your area",
    "Professional, skilled driving instructors, and simply affordable.": "Professional, skilled driving instructors at an affordable price.",
    "Your lesson times are fixed and rarely move — we keep our appointments.": "Your lesson times are fixed and rarely change. We keep our appointments.",
    "Build up steadily or usually exam-ready after about 3 months — you decide the speed.": "Take it slowly, or be ready for your exam in about 3 months. You decide.",
    "Car lesson packages in all of Amsterdam": "Car lesson packages in Amsterdam",
    "📍 We pick you up at home in all of Amsterdam": "📍 We pick you up at home, anywhere in Amsterdam",
    "Yes. We teach driving lessons in English in Amersfoort, Soest and nearby, in an automatic or a manual car. Just mention that you would like the lessons in English when you sign up.":
        "Yes. We teach in English in Amsterdam, Utrecht, Amersfoort and nearby, in an automatic or a manual car. Just mention that you would like the lessons in English when you sign up.",
}

# Losse Nederlandse teksten zonder data-en (aria-labels, alt-teksten, WhatsApp-teksten)
VAST = [
    ('aria-label="Hoofdmenu"', 'aria-label="Main menu"'), ('aria-label="Menu sluiten"', 'aria-label="Close menu"'),
    ('aria-label="Kruimelpad"', 'aria-label="Breadcrumb"'), ('aria-label="Vorige"', 'aria-label="Previous"'),
    ('aria-label="Volgende"', 'aria-label="Next"'), ('aria-label="Sluiten"', 'aria-label="Close"'),
    ('aria-label="Vorige pakketten"', 'aria-label="Previous packages"'),
    ('aria-label="Volgende pakketten"', 'aria-label="Next packages"'),
    ('alt="Geslaagd: leerling met duim omhoog naast de witte lesauto van WegMaster"', 'alt="Passed: student with thumbs up next to the white WegMaster lesson car"'),
    ('alt="Geslaagd: leerling springt van blijdschap naast de lesauto"', 'alt="Passed: student jumping for joy next to the lesson car"'),
    ('alt="Geslaagd: leerling in zwarte jas leunt lachend tegen de lesauto"', 'alt="Passed: student in a black jacket leaning against the lesson car, smiling"'),
    ('alt="Geslaagd: leerling juicht met twee armen in de lucht bij de lesauto"', 'alt="Passed: student cheering with both arms in the air by the lesson car"'),
    ('alt="Geslaagd: leerling met pet naast de grijze automaat van WegMaster"', 'alt="Passed: student with a cap next to the grey WegMaster automatic"'),
    ('alt="Geslaagd: leerling in wit overhemd geeft twee duimen omhoog"', 'alt="Passed: student in a white shirt giving two thumbs up"'),
    ('alt="Geslaagd: leerling staat trots voor de witte lesauto op het oefenterrein"', 'alt="Passed: student standing proudly in front of the white lesson car on the training ground"'),
    ('alt="Geslaagd: leerling in gestreept shirt achter de witte lesauto"', 'alt="Passed: student in a striped shirt behind the white lesson car"'),
    ('alt="Geslaagd: leerling met smiley voor het gezicht bij de grijze automaat"', 'alt="Passed: student with a smiley over the face by the grey automatic"'),
    ('alt="Geslaagd: leerling met zwarte pet leunt op de lesauto met WegMaster-dakbord"', 'alt="Passed: student with a black cap leaning on the lesson car with the WegMaster roof sign"'),
    ('alt="Geslaagd: leerling in licht poloshirt en spijkerbroek bij de lesauto"', 'alt="Passed: student in a light polo shirt and jeans by the lesson car"'),
    ('alt="Geslaagd: leerling met duim omhoog aan de voorkant van de lesauto"', 'alt="Passed: student with thumbs up at the front of the lesson car"'),
    ('alt="Geslaagd: leerling met zonnebril geeft twee duimen omhoog voor de lesauto"', 'alt="Passed: student with sunglasses giving two thumbs up in front of the lesson car"'),
    ('alt="Geslaagd: leerling in wit T-shirt juicht voor de witte lesauto"', 'alt="Passed: student in a white T-shirt cheering in front of the white lesson car"'),
    ('alt="Geslaagd: leerling maakt een vredesteken naast de lesauto"', 'alt="Passed: student making a peace sign next to the lesson car"'),
    ('alt="Geslaagd: leerling stapt uit de lesauto met duim omhoog"', 'alt="Passed: student getting out of the lesson car with thumbs up"'),
    ("<h4>Les ", "<h4>Lesson "), ("<h3>Les ", "<h3>Lesson "), ("Toeslag spoedcursus (€)", "Intensive course surcharge (€)"),
    ('placeholder="Bijv. Jan Jansen"', 'placeholder="E.g. John Smith"'), ('placeholder="Bijv. Amersfoort"', 'placeholder="E.g. Amsterdam"'),
    ("Meer dan 3.000 geslaagde leerlingen", "More than 3,000 students passed"), ("</svg>Geslaagd</span>", "</svg>Passed</span>"),
    ("Sloterdijk en Bos en Lommer:", "Sloterdijk and Bos en Lommer:"), ("Zwanenburg en Badhoevedorp:", "Zwanenburg and Badhoevedorp:"),
    ("Maarssen en Groenekan:", "Maarssen and Groenekan:"), ("Zuilen en Lage Weide:", "Zuilen and Lage Weide:"),
    ("Hoi%20WegMaster%21%20Ik%20wil%20graag%20een%20proefles%20inplannen%20", "Hi%20WegMaster%21%20I%20would%20like%20to%20book%20a%20trial%20lesson%20"),
    ("Hoi%20WegMaster%21%20Ik%20heb%20een%20vraag.", "Hi%20WegMaster%21%20I%20have%20a%20question."),
]


def prijzen(bron):
    """Alle pakketprijzen uit index.html: {lessen: '€1,060'}."""
    m = re.search(r'\{"auto":\[\{"lessons":.*?\}\]', bron)
    if not m:
        raise EnFout("pakketten niet gevonden in index.html")
    return {p["lessons"]: p["price"] for p in json.loads(m.group(0) + "}")["auto"]}


def controleer_prijzen(root, prijs, bestanden):
    """Stopt de build als een pagina een andere prijs noemt dan de pakkettenlijst (NL en EN)."""
    for f in bestanden:
        h = html.unescape(open(os.path.join(root, f), encoding="utf-8").read())
        for n, p in re.findall(r"(\d+) (?:lessen|lessons)(?: kost| costs| voor| for|\s*</span><b>|</span><b>)?:?\s*€\s?([\d.,]*\d)", h):
            if int(n) in prijs and int(re.sub(r"\D", "", p)) != prijs[int(n)]:
                raise EnFout(f"{f}: {n} lessen €{p}, maar de pakkettenlijst zegt €{prijs[int(n)]}")


SCRIPT = re.compile(r"<script\b.*?</script>|<style\b.*?</style>|<!--.*?-->", re.S)
OPEN = re.compile(r"<([a-z0-9]+)\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", re.S)


def attr(a, naam):
    m = re.search(rf'\b{naam}="([^"]*)"', a)
    return html.unescape(m.group(1)) if m else None


def einde(h, tag, i):
    """Begin van de sluit-tag die hoort bij een open tag die op i eindigt."""
    d = 1
    for m in re.finditer(rf"<(/?){tag}\b[^>]*>", h[i:]):
        d += -1 if m.group(1) else 1
        if d == 0:
            return i + m.start()
    raise EnFout(f"sluit-tag </{tag}> niet gevonden")


def vertaal_body(h):
    """Engelse tekst vast in de HTML, data-nl/data-en eruit. Geeft ook het woordenboek nl -> en terug (voor JSON-LD)."""
    uit, i, woorden = [], 0, {}
    while True:
        m = OPEN.search(h, i)
        if not m:
            uit.append(h[i:])
            return "".join(uit), woorden
        uit.append(h[i:m.start()])
        tag, a = m.group(1), m.group(2)
        nl, en = attr(a, "data-nl"), attr(a, "data-en")
        ph = attr(a, "data-ph-en")
        if ph:
            a = re.sub(r'(?<![\w-])placeholder="[^"]*"', f'placeholder="{html.escape(ph)}"', a)
            a = re.sub(r'data-ph-nl="[^"]*"', f'data-ph-nl="{html.escape(ph)}"', a)
        if nl is None:
            uit.append(f"<{tag}{a}>")
            i = m.end()
            continue
        if en is None:
            raise EnFout(f"data-nl zonder data-en: {nl[:60]}")
        en = BETER.get(en, en)
        woorden[nl] = en
        cta = "cta" in (attr(a, "class") or "")
        a = re.sub(r'\s*data-(?:nl|en|nl-aria)="[^"]*"', "", a)
        if cta:   # de vaste balk onderaan leest zijn tekst in JavaScript uit data-nl/data-en
            a += f' data-nl="{html.escape(en)}" data-en="{html.escape(en)}"'
        j = einde(h, tag, m.end())
        tekst = en if "<span" in en or "&" in en and ";" in en else html.escape(en, quote=False)
        uit.append(f"<{tag}{a}>{tekst}")
        i = j


def een(h, oud, nieuw, wat, n=1):
    if h.count(oud) != n:
        raise EnFout(f"{wat}: {h.count(oud)}x gevonden i.p.v. {n}x")
    return h.replace(oud, nieuw)


def een_re(h, pat, nieuw, wat, n=1):
    h, k = re.subn(pat, lambda m: nieuw(m) if callable(nieuw) else nieuw, h, flags=re.S)
    if k != n:
        raise EnFout(f"{wat}: {k}x gevonden i.p.v. {n}x")
    return h


def taalknop(h, nl, en, actief):
    """NL/EN als echte links. Geen automatische doorverwijzing."""
    def a(url, code, tekst):
        aan = ' class="active" aria-current="page"' if code == actief else ""
        return f'<a id="lang{code.title()}Btn" href="{url}" hreflang="{code}" lang="{code}"{aan}>{tekst}</a>'
    h = een(h, '<button id="langNlBtn" class="active">NL</button>', a(nl, "nl", "NL"), "taalknop NL")
    h = een(h, '<button id="langEnBtn">EN</button>', a(en, "en", "EN"), "taalknop EN")
    for t in ("Nl", "En"):
        h = een(h, f"document.getElementById('lang{t}Btn').addEventListener('click', ()=> setLang('{t.lower()}'));", "", "taalknop JS")
    h, n = re.subn(r"\.lang-toggle button", ".lang-toggle :is(button,a)", h)
    if n < 3:
        raise EnFout("CSS taalknop niet gevonden")
    return h.replace("</head>", "<style>.lang-toggle a{text-decoration:none;line-height:normal;display:inline-block}</style>\n</head>", 1)


def hreflang(nl, en):
    return "".join(f'<link rel="alternate" hreflang="{c}" href="{SITE}{u}">\n'
                   for c, u in (("nl-NL", nl), ("en-NL", en), ("x-default", en)))


def koppel_nl(h, nl):
    """Nederlandse pagina met Engelse versie: alleen hreflang en de taalknop veranderen."""
    en = PAREN[nl]
    canon = f'<link rel="canonical" href="{SITE}{nl}">'
    h = een(h, canon, canon + "\n" + hreflang(nl, en).rstrip(), "canonical")
    return taalknop(h, nl, en, "nl")


def faq_html(q, a):
    return f"<details><summary>{html.escape(q, False)}</summary><p>{html.escape(a, False)}</p></details>"


def kaarten_en(eur):
    """Homepage: wat leren in het Engels inhoudt + waar."""
    def k(kop, tekst, slot=""):
        return f'<div class="sk"><h3>{kop}</h3><p>{tekst}</p>{slot}</div>'
    leren = ('<section class="rg-sec" id="english"><div class="container"><h2>How learning to drive in English works</h2><div class="sk-grid">'
             + k("Your lessons", "Your instructor explains everything in English. Mention it when you sign up, and choose an automatic or a manual car.")
             + k("Your theory exam", html.escape(THEORIE[1][5:], False))
             + k("Your practical exam", html.escape(PRAKTIJK[1].replace("In practice, yes.", "You can usually take it in English."), False))
             + k("Your price", f"20 lessons cost {eur(20)}, 30 lessons {eur(30)} and 40 lessons {eur(40)}. A lesson takes 45 minutes. "
                 "You can pay in instalments, without interest. The CBR practical exam (€350) is paid separately.",
                 '<a class="btn btn--primary" style="color:#fff" href="#register" data-register>Book a trial lesson</a>')
             + "</div></div></section>\n")
    def r(naam, url, plaatsen, cbr):
        kop = f'<a href="{url}">{naam}</a>' if url else naam
        return (f'<div class="rg-kaart"><h3>{kop}</h3><ul>' + "".join(f"<li>{x}</li>" for x in plaatsen) + f"</ul><p>Exam at {cbr}</p></div>")
    waar = ('<section class="rg-sec rg-en" id="regios"><div class="container"><h2>Where we teach in English</h2><div class="rg-grid">'
            + r("Driving lessons in Amsterdam", "/en/driving-lessons-amsterdam", ["Amsterdam", "Amstelveen", "Diemen"], "CBR Amsterdam")
            + r("Driving lessons in Utrecht", "/en/driving-lessons-utrecht", ["Utrecht", "Zeist and De Bilt", "Nieuwegein and Houten"], "CBR Utrecht")
            + r("Driving lessons in Amersfoort", "/en/driving-lessons-amersfoort", ["Amersfoort", "Soest", "Leusden"], "CBR Leusden")
            + "</div></div></section>\n")
    return leren + waar


EN_CSS = """<style>.rg-en li{padding:5px 0;font-size:16px;color:#17354d}.rg-en{padding-top:0}.rg-en h3{color:#17354d}.rg-en h3 a{color:#b74c09;text-decoration:underline;text-underline-offset:3px}
@media(min-width:1000px){.rg-en .rg-grid{grid-template-columns:repeat(3,1fr)}}</style>"""


def footer_en(h):
    links = "".join(f'<li><a href="{p["en"]}">{"Driving lessons in " + p["stad"] if p.get("stad") else "Driving lessons in English"}</a></li>' for p in EN_PAGINAS)
    blok = ('<div class="container fr-rij"><details class="fr"><summary>Lessons in English</summary><ul>' + links + "</ul></details></div>")
    i = h.index('<div class="container fr-rij">')
    h = h[:i] + blok + h[einde(h, "div", i + len('<div class="container fr-rij">')) + 6:]
    return een_re(h, r'\s*<li><a href="/blog">Blog</a></li>', "", "footer blog")


def jsonld(h, p, woorden, faq):
    url, kop = SITE + p["en"], re.sub("<[^>]+>", "", p["h1"])

    def blok(m):
        d = json.loads(m.group(1))
        t = d["@type"]
        if t == "LocalBusiness":   # zelfde bedrijf (#bedrijf), alleen de namen van de diensten in het Engels
            namen = {"Rijlessen auto (categorie B)": "Car driving lessons (category B)"}
            for o in d.get("makesOffer", []):
                s = o["itemOffered"]
                n = s["name"]
                s["name"] = namen.get(n) or ("Taxi driver training" if "axi" in n else "Traffic controller course" if "erkeersregelaar" in n else None)
                if not s["name"]:
                    raise EnFout(f"JSON-LD dienst zonder vertaling: {n}")
        elif t == "FAQPage":
            for q in d["mainEntity"]:
                q["name"] = woorden[q["name"]]
                q["acceptedAnswer"]["text"] = woorden[q["acceptedAnswer"]["text"]]
            d["mainEntity"] = [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq] + d["mainEntity"]
        elif t == "Service":
            d.update({"@id": url + "#dienst", "name": kop, "serviceType": "Driving lessons in English (category B)", "url": url})
        elif t == "BreadcrumbList":
            d["itemListElement"] = [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/en/"},
                                    {"@type": "ListItem", "position": 2, "name": "Driving lessons in " + p["stad"], "item": url}]
        else:
            raise EnFout(f"onbekend JSON-LD-type {t}")
        return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False) + "</script>"
    return re.sub(r'<script type="application/ld\+json">(.*?)</script>', blok, h, flags=re.S)


def maak(h, p, prijs):
    """Nederlandse gebouwde pagina h -> Engelse pagina."""
    url, eur = SITE + p["en"], lambda n: "€" + format(prijs[n], ",")
    meta = html.escape(p["meta"].format(p15=eur(15)))
    title = html.escape(p["title"])
    h = een(h, '<html lang="nl">', '<html lang="en">', "html lang")
    h = een_re(h, r"<title>.*?</title>", f"<title>{title}</title>", "title")
    h = een_re(h, r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{meta}">', "meta")
    h = een_re(h, r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">\n' + hreflang(p["nl"], p["en"]).rstrip(), "canonical")
    h = een_re(h, r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', "og:url")
    h = een_re(h, r'<meta property="og:locale" content="[^"]*">', '<meta property="og:locale" content="en_GB">', "og:locale")
    for t in ('property="og:title"', 'name="twitter:title"'):
        h = een_re(h, rf'<meta {t} content="[^"]*">', f'<meta {t} content="{title}">', t)
    for t in ('property="og:description"', 'name="twitter:description"'):
        h = een_re(h, rf'<meta {t} content="[^"]*">', f'<meta {t} content="{meta}">', t)
    h = taalknop(h, p["nl"], p["en"], "en")

    # scripts en stijlen apart houden, de rest vertalen
    kop, body = h.split("<body>", 1)
    bewaard = []
    body = SCRIPT.sub(lambda m: (bewaard.append(m.group(0)), f"\0{len(bewaard) - 1}\0")[1], body)
    body, woorden = vertaal_body(body)
    faq = [THEORIE, PRAKTIJK]

    body = een_re(body, r'(<h1 class="stp-kicker">).*?</h1>', lambda m: m.group(1) + p["h1"] + "</h1>", "h1")
    if p.get("stad"):
        s = p["stad"]
        faq = [(f"Are your driving lessons in {s} in English?",
                f"Yes. In {s} you can take your lessons in English, in an automatic or a manual car. Just mention it when you sign up.")] + faq
        if f"Can I take driving lessons in English in {s}?" in woorden.values():   # die vraag staat al op de pagina
            faq = faq[1:]
        body = een_re(body, r'<nav class="kruimel"[^>]*>.*?</nav>',
                      f'<nav class="kruimel" aria-label="Breadcrumb"><a href="/en/">Home</a> › <span>Driving lessons in {s}</span></nav>', "kruimelpad")
        body = een_re(body, r'(<h2 class="city-title">).*?</h2>', lambda m: m.group(1) + p["h2"] + "</h2>", "h2")
        body = een_re(body, r'(<p class="city-lead">).*?</p>', lambda m: m.group(1) + p["lead"] + "</p>", "lead")
        body = een(body, '<div class="city-faq">', '<div class="city-faq">' + "".join(faq_html(*x) for x in faq), "faq")
        body = re.sub(r'<a class="dorp-meer"[^>]*>.*?</a>', "", body)
        # links onder het blok: alleen naar Engelse pagina's
        body, n = re.subn(r'\s*<div class="city-near">.*?</div>', "", body, flags=re.S)
        if not n:
            raise EnFout("links onder het stadsblok niet gevonden")
        r, c = p["regio"], p["cbr"].split()[-1].lower()
        ander = "".join(f'<a href="{x["en"]}">{"Driving lessons in " + x["stad"] if x.get("stad") else "Driving lessons in English"}</a>' for x in EN_PAGINAS if x is not p)
        i = body.index('<div class="city-faq">')
        j = einde(body, "div", i + len('<div class="city-faq">')) + 6
        body = (body[:j] + f'\n<div class="city-near"><span>We also teach in: {p["buurt"]}</span></div>'
                + f'\n<div class="city-near"><span>See also:</span> {ander}'
                + f'<a href="/automaat-rijles-{r}?lang=en" rel="nofollow">Automatic lessons</a><a href="/spoedcursus-{r}?lang=en" rel="nofollow">Intensive course</a></div>' + body[j:])
        body = een(body, f'<a href="/cbr-{c}">All about your exam at {p["cbr"]}</a>',
                   f'<a href="/cbr-{c}" hreflang="nl">More about {p["cbr"]} (in Dutch)</a>', "link CBR")
        body = een_re(body, r'alt="Kaart van het oefengebied voor CBR[^"]*"', f'alt="Map of the area where we practise for the exam at {p["cbr"]}"', "alt kaart")
        body = een(body, f"/kaarten/oefengebied-cbr-{c}.webp", f"/kaarten/practice-area-cbr-{c}.webp", "Engelse kaart")
    else:
        i = body.index('<section class="rg-sec" id="regios">')
        body = body[:i] + kaarten_en(eur) + body[einde(body, "section", i + 5) + len("</section>"):]
        # de Engelse vragen ook op de FAQ-pagina
        i = body.index("<details>", body.index('id="page-faq"'))
        body = body[:i] + "".join(faq_html(*x) for x in faq) + body[i:]
    body = footer_en(body)

    # links: Engelse versie als die er is; andere rijlespagina's met Engelse knoptekst
    body = re.sub(r'href="(/[^"#?]*)(#[^"]*)?"', lambda m: f'href="{PAREN[m.group(1)]}{m.group(2) or ""}"' if m.group(1) in PAREN else m.group(0), body)
    body = re.sub(r'href="(/(?:taxi-opleiding|verkeersregelaar-opleiding))"', r'href="\1?lang=en" rel="nofollow"', body)
    # de NL-knop moet naar de Nederlandse pagina blijven wijzen
    body = een_re(body, r'(<a id="langNlBtn" href=")[^"]*"', lambda m: m.group(1) + p["nl"] + '"', "NL-knop")
    for a, b in VAST:
        body = body.replace(a, b)
        bewaard = [x.replace(a, b) for x in bewaard]
    body = re.sub("\0(\\d+)\0", lambda m: bewaard[int(m.group(1))], body)
    h = kop + "<body>" + body

    # JavaScript: standaard Engels, prijzen met Engelse notatie, bron in de mail
    h = een(h, "let lang = 'nl';", "let lang = 'en';", "lang")
    h = een(h, "if(q === 'en' || q === 'nl') lang = q;", "", "?lang=")
    h = een(h, "function fmtPrice(n){ return '€' + n.toLocaleString('nl-NL'); }", "function fmtPrice(n){ return '€' + n.toLocaleString('en-IE'); }", "fmtPrice")
    h = h.replace("eur=v=>'€'+v.toLocaleString('nl-NL'", "eur=v=>'€'+v.toLocaleString('en-IE'")
    h = een_re(h, r"'Google advertentie([^']*)' : 'Website([^']*)'", lambda m: f"'Google advertentie{m.group(1)} (Engels)' : 'Website{m.group(2)} (Engels)'", "bron")
    h = h.replace("""T="Rijschool";""", """T="Driving Lessons";""").replace("src=\"consent.js\"", "src=\"/consent.js\"").replace("'geslaagden/", "'/geslaagden/")
    h = h.replace("Hoi WegMaster! Ik wil graag meer informatie", "Hi WegMaster! I would like more information")
    h = jsonld(h, p, woorden, faq)
    return h.replace("</head>", EN_CSS + "\n</head>", 1)


def bouw(root, bron, home_html):
    """Aanroepen nadat alle Nederlandse pagina's gebouwd zijn. home_html = gebouwde Nederlandse homepage."""
    prijs = prijzen(bron)
    os.makedirs(os.path.join(root, "en"), exist_ok=True)
    klaar = []
    for p in EN_PAGINAS:
        if p["nl"] == "/":
            nl = home_html
        else:
            pad = os.path.join(root, p["nl"][1:] + ".html")
            nl = open(pad, encoding="utf-8").read()
        en = maak(nl, p, prijs)
        with open(os.path.join(root, p["bestand"]), "w", encoding="utf-8") as f:
            f.write(en)
        if p["nl"] == "/":
            home_html = koppel_nl(nl, "/")
        else:
            with open(pad, "w", encoding="utf-8") as f:
                f.write(koppel_nl(nl, p["nl"]))
        klaar.append((p["bestand"], len(en.encode())))
    return klaar, home_html
