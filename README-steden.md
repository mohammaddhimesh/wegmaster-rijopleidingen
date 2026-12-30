# Stadspagina's — hoe werkt het?

**Kort:** je bewerkt alleen `index.html` (en soms `steden.json`). Netlify draait bij elke deploy `python3 build.py`, en dat maakt automatisch:

- 17 stadspagina's: `/rijschool-amersfoort`, `/rijschool-soest`, `/rijschool-nijkerk`, `/rijschool-leusden`, `/rijschool-hoevelaken`, `/rijschool-zeist`, `/rijschool-baarn`, `/rijschool-bunschoten`, `/rijschool-woudenberg`, `/rijschool-soesterberg`, `/rijschool-bilthoven`, `/rijschool-de-bilt`, `/rijschool-gooi` (Gooi regio), `/rijschool-hilversum`, `/rijschool-bussum` (Bussum + Naarden), `/rijschool-huizen` (Huizen + Blaricum), `/rijschool-utrecht` (Utrecht, Nieuwegein, Houten)
- de map `/img/` (de foto's van de stadspagina's als losse bestanden)
- 1 dienstpagina, precies dezelfde pagina als de homepage: `/automaat-rijles-amersfoort`. Instellingen: `DIENSTEN` in `build.py`. (`/spoed-rijlessen-amersfoort` is verwijderd en wordt via `_redirects` doorgestuurd naar de homepage.)
- 1 pagina voor de verkeersregelaar-opleiding: `/verkeersregelaar-opleiding` (dezelfde pagina als de homepage, maar opent direct op de verkeersregelaar-inhoud). Op de stadspagina's, de dienstpagina en de homepage wordt die inhoud weggehaald; het menu en de footer linken daar naar `/verkeersregelaar-opleiding`. Zo zien Google en Google Ads op een stadspagina alleen rijles-inhoud.
- 1 pagina voor de taxi-opleiding: `/taxi-opleiding` (opent direct op de taxi-inhoud). Menu en footer linken op alle andere pagina's daarheen. Welke onderdelen een eigen pagina hebben staat in `EIGEN_PAGINAS` in `build.py` (vrachtwagen komt erbij zodra die opleiding start).
- `sitemap.xml`

De homepage (`/`) is algemeen ("WegMaster Rijopleidingen"). Amersfoort heeft een eigen pagina: `/rijschool-amersfoort`. In Google Ads gaat elk zoekwoord naar de pagina van zijn stad; de homepage wordt in Ads niet gebruikt.

## Linkstructuur (30-12-2026)

- Home > regio (Amersfoort, Gooi, Utrecht, Amsterdam) > stad. Welke stad onder welke regio valt staat in `STRUCTUUR` in `build.py`. Baarn hoort bij Gooi (CBR Eemnes).
- De footer met alle steden wordt door `build.py` gemaakt (functie `nieuwe_footer`), niet meer door de lijst "Werkgebied" in `index.html`. Een nieuwe stad zet je dus in `steden.json` en in `STRUCTUUR`.
- Taxi, vrachtwagen en verkeersregelaar staan bewust NIET op stads-, automaat- en spoedpagina's (functie `alleen_auto`). Ze staan alleen in het menu van de homepage.
- De blokjes "Automaat rijles in ..." en "Spoedcursus rijbewijs in ..." staan per stad in `steden.json` onder `soorten`.
- `/blog` is een vaste pagina (`blog.html`). Nieuw artikel? Zet het daar ook bij.

## Snelheid

- In `img-v/` staan kleinere versies van foto's (WebP): de foto's van geslaagden (400px), de persoon in de hero (600px), de hero-uitsnede voor telefoon (720px) en de achtergrond van de pakketten (800px). De naam is de hash van het origineel. Vervang je een foto in `index.html`, dan gebruikt de site automatisch het origineel tot er een nieuwe kleine versie in `img-v/` staat (vraag Claude om die te maken).

## Wat moet ik doen als ik iets wil aanpassen?

| Wat | Waar | Resultaat |
| --- | --- | --- |
| Prijzen, foto's, teksten, design | `index.html` | Na upload naar GitHub worden binnen 1–2 min ook alle 14 stadspagina's bijgewerkt |
| Tekst van één stad (title, meta, intro, FAQ, buurplaatsen) | `steden.json` | Alleen die stad verandert |
| Nieuwe stad | `steden.json`: kopieer een blok, pas `slug`, `naam` en de teksten aan | Er komt automatisch een nieuwe pagina bij (zet hem ook in de footer "Werkgebied" in `index.html`) |

## Let op: deze teksten in index.html niet veranderen

`build.py` zoekt deze vaste teksten om de stadsnaam in te zetten. Verander je er één, dan **stopt de build**. De live site blijft dan gewoon zoals hij was; alleen de nieuwe versie komt niet online tot het is opgelost.

1. `Vandaag aanmelden, morgen al rijden` (de kop van de aanmeldkaart, 2x: mobiel + desktop) incl. `data-en="Sign up today, drive tomorrow"`
2. `<h1 class="hero-national" data-nl="Auto lespakketten" data-en="Car lesson packages">Auto lespakketten</h1>`
3. `<section class="section--tight gl-sec" id="geslaagden">` (hier komt het blok "Rijschool [stad]" boven)
4. `'Google advertentie' : 'Website (geen advertentie)'` (de bron in de admin-mail)
5. `<script src="consent.js"></script>`

En deze tracking moet blijven staan (anders stopt de build ook): `consent.js`, `GTM-P3T8JRZK` (Google Tag Manager), de events `wm_lead` (formulier), `wm_call` (bellen), `wm_whatsapp` (WhatsApp), `transaction_id`, de EmailJS-templates en `wm_gclid`. De tags zelf (Google Ads, GA4, Clarity) staan in GTM, niet meer in de code.

## De build ging mis — wat nu?

Netlify → Deploys → klik op de mislukte deploy → onderaan staat `✗ BUILD GESTOPT` met de tekst die niet gevonden werd. Zet die tekst terug in `index.html`, of vraag Claude om `build.py` aan te passen.

## Lokaal testen (optioneel)

```
python3 build.py
```
