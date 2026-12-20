#!/usr/bin/env python3
"""Zet echte aanmeldingen (voornaam + woonplaats + datum) uit het Leads-sheet
in index.html, tussen <!-- aanmeldingen:start --> en <!-- aanmeldingen:end -->.
Gebruik: python3 tools/aanmeldingen.py leads.json   (Sheets values-JSON van 'Leads'!A1:Z)
Alleen voornaam + plaats komen op de site; telefoon/e-mail/achternaam nooit."""
import json, re, sys, datetime, os
PC = {  # postcode (4 cijfers) -> plaats
 '1211':'Hilversum','1212':'Hilversum','1213':'Hilversum','1214':'Hilversum','1215':'Hilversum','1216':'Hilversum',
 '1217':'Hilversum','1218':'Hilversum','1221':'Hilversum','1222':'Hilversum','1223':'Hilversum',
 '1251':'Laren','1261':'Blaricum','1271':'Huizen','1272':'Huizen','1273':'Huizen','1274':'Huizen','1275':'Huizen','1276':'Huizen','1277':'Huizen',
 '1401':'Bussum','1402':'Bussum','1403':'Bussum','1404':'Bussum','1405':'Bussum','1406':'Bussum','1411':'Naarden','1412':'Naarden',
 '3701':'Zeist','3702':'Zeist','3703':'Zeist','3704':'Zeist','3705':'Zeist','3706':'Zeist','3707':'Zeist','3708':'Zeist','3709':'Zeist',
 '3711':'Austerlitz','3712':'Huis ter Heide','3720':'Bilthoven','3721':'Bilthoven','3722':'Bilthoven','3723':'Bilthoven','3731':'De Bilt','3732':'De Bilt',
 '3741':'Baarn','3742':'Baarn','3743':'Baarn','3744':'Baarn','3750':'Bunschoten','3751':'Bunschoten','3752':'Bunschoten','3754':'Eemnes','3755':'Eemnes',
 '3761':'Soest','3762':'Soest','3763':'Soest','3764':'Soest','3765':'Soest','3766':'Soest','3768':'Soest','3769':'Soesterberg',
 '3771':'Barneveld','3781':'Voorthuizen','3800':'Amersfoort','3811':'Amersfoort','3812':'Amersfoort','3813':'Amersfoort','3814':'Amersfoort',
 '3815':'Amersfoort','3816':'Amersfoort','3817':'Amersfoort','3818':'Amersfoort','3819':'Amersfoort','3821':'Amersfoort','3822':'Amersfoort',
 '3823':'Amersfoort','3824':'Amersfoort','3825':'Amersfoort','3826':'Amersfoort','3828':'Hoogland','3829':'Hooglanderveen',
 '3831':'Leusden','3832':'Leusden','3833':'Leusden','3871':'Hoevelaken','3861':'Nijkerk','3862':'Nijkerk','3863':'Nijkerk',
 '3925':'Scherpenzeel','3931':'Woudenberg','3941':'Doorn','3951':'Maarn','3971':'Driebergen','3972':'Driebergen',
 '3991':'Houten','3992':'Houten','3993':'Houten','3994':'Houten','3995':'Houten','3431':'Nieuwegein','3432':'Nieuwegein','3433':'Nieuwegein',
 '3434':'Nieuwegein','3435':'Nieuwegein','3436':'Nieuwegein','3437':'Nieuwegein','3438':'Nieuwegein','3439':'Nieuwegein',
 '3401':'IJsselstein','3402':'IJsselstein','3403':'IJsselstein','3601':'Maarssen','3602':'Maarssen','3603':'Maarssen','3604':'Maarssen',
 '1311':'Almere','1312':'Almere','1313':'Almere','1314':'Almere','1315':'Almere','1316':'Almere','1317':'Almere','1318':'Almere',
 '1319':'Almere','1321':'Almere','1322':'Almere','1323':'Almere','1324':'Almere','1325':'Almere','1326':'Almere','1327':'Almere',
 '1328':'Almere','1331':'Almere','1332':'Almere','1333':'Almere','1334':'Almere','1335':'Almere','1336':'Almere','1338':'Almere',
}
FIX = {'ziest':'Zeist','de beilt':'De Bilt','naarden vesting':'Naarden','het gooi':''}
def plaats(w):
    w = (w or '').strip()
    m = re.match(r'^\s*(\d{4})\s*[a-zA-Z]{0,2}\s*$', w)
    if m: return PC.get(m.group(1)) or ('Utrecht' if m.group(1).startswith('35') else '')
    k = w.lower()
    if k in FIX: return FIX[k]
    return w[:1].upper() + w[1:] if w and not any(c.isdigit() for c in w) else ''
def datum(s):
    s = s.strip()
    for f in ('%m/%d/%Y %H:%M:%S', '%d-%m-%Y %H:%M', '%m/%d/%Y %H:%M', '%Y-%m-%d %H:%M:%S'):
        try: return datetime.datetime.strptime(s, f).date().isoformat()
        except ValueError: pass
    return ''
def voornaam(n):
    n = (n or '').strip()
    if not n or ',' in n: return ''
    v = n.split()[0]
    return v[:1].upper() + v[1:].lower() if v.isalpha() and len(v) > 1 else ''
SKIP = {'mosawi'}  # achternaam i.p.v. voornaam
rows = json.load(open(sys.argv[1]))['values']
h = rows[0]; iN, iW, iD = h.index('Naam'), h.index('Woonplaats'), h.index('Datum')
uit, gezien = [], set()
for r in rows[1:]:
    r += [''] * (len(h) - len(r))
    n, p, d = voornaam(r[iN]), plaats(r[iW]), datum(r[iD])
    if not n or not p or not d or n.lower() in SKIP or (n, p) in gezien: continue
    gezien.add((n, p)); uit.append({'n': n, 'p': p, 'd': d})
uit.sort(key=lambda x: x['d'], reverse=True)
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
f = os.path.join(root, 'index.html'); s = open(f, encoding='utf-8').read()
blok = ('<!-- aanmeldingen:start -->\n<script type="application/json" id="aanmeldingen-data">'
        + json.dumps(uit, ensure_ascii=False) + '</script>\n<!-- aanmeldingen:end -->')
s2, k = re.subn(r'<!-- aanmeldingen:start -->.*?<!-- aanmeldingen:end -->', lambda m: blok, s, flags=re.S)
if k != 1: sys.exit('markers niet gevonden in index.html')
open(f, 'w', encoding='utf-8').write(s2)
print(len(uit), 'aanmeldingen'); [print(' ', x['d'], x['n'], '-', x['p']) for x in uit]
