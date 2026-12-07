# GeoQB-Demo: Standortmodelle für Erfurt

Erzeugt am 07.12.2026 12:44 UTC mit `demo/analysis/run_demo.py`. Alle Zahlen stammen aus diesem Lauf.

Gebiet: 6 km um das Zentrum von Erfurt, H3-Auflösung 9. Stapel-ID: `b652adf7-29b6-46c6-80ff-abed77ab8a65`.

## Schichten

| Schicht | Status | Objekte | Reichweite | zählt bis |
|---|---|---:|---:|---:|
| Libraries | completed | 16 | 1500 m | 2 |
| Community centers and social spaces | completed | 42 | 1000 m | 3 |
| Cafés | completed | 89 | 500 m | 3 |
| Public transport stops and stations | completed | 1376 | 600 m | 2 |
| Kindergartens and childcare | completed | 103 | 1000 m | 2 |
| Playgrounds and sports facilities | completed | 702 | 800 m | 3 |
| Bars, pubs and nightclubs | completed | 63 | 600 m | 3 |
| Pharmacies | completed | 45 | 1000 m | 1 |
| Supermarkets | completed | 81 | 1000 m | 2 |
| Residential buildings (proxy for where people live) | completed | 14378 | 500 m | 3 |

## 1. Potential nach Profil: Wo ist es für wen gut?

Jede Schicht wirkt mit Vorzeichen und Gewicht des Profils. Die Wirkung einer Einrichtung klingt mit der Entfernung ab (Gauß) und endet an der Reichweite der Schicht. Der Wert liegt zwischen −1 und 1.

### Profil „familie“ (Familie mit kleinen Kindern)

| Rang | Wert | Ort | stärkste Beiträge |
|---:|---:|---|---|
| 1 | 0.71 | [Karte](https://www.openstreetmap.org/?mlat=50.973177&mlon=11.02305#map=16/50.973177/11.02305) | Kindergartens and childcare (+8.8), Playgrounds and sports facilities (+7.6), Public transport stops and stations (+4.8) |
| 2 | 0.67 | [Karte](https://www.openstreetmap.org/?mlat=51.00919&mlon=11.001955#map=16/51.00919/11.001955) | Kindergartens and childcare (+8.9), Playgrounds and sports facilities (+8.0), Public transport stops and stations (+4.4) |
| 3 | 0.66 | [Karte](https://www.openstreetmap.org/?mlat=50.985153&mlon=11.046406#map=16/50.985153/11.046406) | Playgrounds and sports facilities (+7.5), Kindergartens and childcare (+6.7), Public transport stops and stations (+4.5) |

Im Umkreis von 400 m um Rang 1: Libraries: Diözesan-Medienstelle; Community centers and social spaces: Gemeindehaus St.Severi; Cafés: CKB CafeKunstBar, Oma Lilo, Café Elisa; Public transport stops and stations: Brühler Garten/Lutherstraße, Schienenersatzverkehr, Brühler Garten; Kindergartens and childcare: St. Vinzenz, Evangelischer Kindergarten Louise Mücke, Domkindergarten St. Marien.

### Profil „studierende“ (Studierende)

| Rang | Wert | Ort | stärkste Beiträge |
|---:|---:|---|---|
| 1 | 0.87 | [Karte](https://www.openstreetmap.org/?mlat=50.973577&mlon=11.027933#map=16/50.973577/11.027933) | Public transport stops and stations (+7.7), Libraries (+6.3), Bars, pubs and nightclubs (+5.9) |
| 2 | 0.86 | [Karte](https://www.openstreetmap.org/?mlat=50.975872&mlon=11.025225#map=16/50.975872/11.025225) | Libraries (+7.7), Public transport stops and stations (+7.3), Bars, pubs and nightclubs (+5.9) |
| 3 | 0.86 | [Karte](https://www.openstreetmap.org/?mlat=50.978567&mlon=11.027401#map=16/50.978567/11.027401) | Libraries (+7.5), Bars, pubs and nightclubs (+6.8), Public transport stops and stations (+5.9) |

Im Umkreis von 400 m um Rang 1: Libraries: Diözesan-Medienstelle, Bibliothek des Naturkundemuseums; Community centers and social spaces: Kultur- und Bildungszentrum der Jüdischen Landesgemeinde Thüringen, Predigerkeller; Cafés: Planet Comics, Cafe MUSTI, Café Bauer Am Hirschgarten; Public transport stops and stations: Lange Brücke, Lange Brücke, Ersatzhaltestelle Lange Brücke; Kindergartens and childcare: Evangelischer Kindergarten Louise Mücke, Evangelischer Predigerkindergarten, St. Franziskus.

### Profil „lernreise“ (Team, das Kontakte für Lernreisen sucht)

| Rang | Wert | Ort | stärkste Beiträge |
|---:|---:|---|---|
| 1 | 0.89 | [Karte](https://www.openstreetmap.org/?mlat=50.978567&mlon=11.027401#map=16/50.978567/11.027401) | Community centers and social spaces (+8.6), Libraries (+7.5), Public transport stops and stations (+4.4) |
| 2 | 0.87 | [Karte](https://www.openstreetmap.org/?mlat=50.975872&mlon=11.025225#map=16/50.975872/11.025225) | Libraries (+7.7), Community centers and social spaces (+6.8), Public transport stops and stations (+5.5) |
| 3 | 0.85 | [Karte](https://www.openstreetmap.org/?mlat=50.976272&mlon=11.030109#map=16/50.976272/11.030109) | Community centers and social spaces (+8.1), Libraries (+6.8), Public transport stops and stations (+4.4) |

Im Umkreis von 400 m um Rang 1: Libraries: Kinder- und Jugendbibliothek Erfurt, Stadt- und Regionalbibliothek Erfurt, Bibliothek des Naturkundemuseums; Community centers and social spaces: Offene Arbeit, erfurt kultur, Frauenzentrum Erfurt; Cafés: Café DuckDich, Epitome Coffee Co., Helbing; Public transport stops and stations: Fischmarkt/Rathaus, Fischmarkt, Fischmarkt; Kindergartens and childcare: Evangelischer Pergamenterkindergarten, Evangelischer Predigerkindergarten.

### Vergleich „familie“ gegen „studierende“

Bewertet wurden 918 Zellen. Korrelation der beiden Karten: 0.835. Mittlere Abweichung: 0.082, größte: 0.397.

| Besser für | Ort | Wert familie | Wert studierende |
|---|---|---:|---:|
| familie | [Karte](https://www.openstreetmap.org/?mlat=50.960901&mlon=11.026823#map=16/50.960901/11.026823) | 0.52 | 0.16 |
| familie | [Karte](https://www.openstreetmap.org/?mlat=50.956206&mlon=11.000239#map=16/50.956206/11.000239) | 0.57 | 0.27 |
| familie | [Karte](https://www.openstreetmap.org/?mlat=50.97725&mlon=11.103907#map=16/50.97725/11.103907) | 0.44 | 0.14 |
| studierende | [Karte](https://www.openstreetmap.org/?mlat=50.978966&mlon=11.032285#map=16/50.978966/11.032285) | 0.45 | 0.85 |
| studierende | [Karte](https://www.openstreetmap.org/?mlat=50.978567&mlon=11.027401#map=16/50.978567/11.027401) | 0.49 | 0.86 |
| studierende | [Karte](https://www.openstreetmap.org/?mlat=50.973976&mlon=11.032817#map=16/50.973976/11.032817) | 0.42 | 0.76 |

## 2. Angebot und Nachfrage (2SFCA): Wo fehlen Apotheken?

Angebot: Apotheken, jede mit Kapazität 1. Nachfrage: Wohngeschosse als Näherung für Bevölkerung. Einzugsbereich 1.000 m, Gauß-Abklingen.

- 45 Apotheken für 27873 Wohngeschosse in 458 Zellen
- Im Mittel 1.58 Apotheken je 1.000 Wohngeschosse
- 14.1 % der Nachfrage haben keine Apotheke im Einzugsbereich

**Am schlechtesten versorgte Zellen**

| Ort | Wohngeschosse | Apotheken je 1.000 |
|---|---:|---:|
| [Karte](https://www.openstreetmap.org/?mlat=50.98944&mlon=11.068123#map=16/50.98944/11.068123) | 212 | 0.00 |
| [Karte](https://www.openstreetmap.org/?mlat=50.962276&mlon=11.105488#map=16/50.962276/11.105488) | 156 | 0.00 |
| [Karte](https://www.openstreetmap.org/?mlat=50.989838&mlon=11.073009#map=16/50.989838/11.073009) | 154 | 0.00 |
| [Karte](https://www.openstreetmap.org/?mlat=50.976567&mlon=11.002985#map=16/50.976567/11.002985) | 143 | 0.00 |
| [Karte](https://www.openstreetmap.org/?mlat=50.952291&mlon=11.106542#map=16/50.952291/11.106542) | 134 | 0.00 |

**Apotheken mit der größten Nachfrage im Einzugsbereich**

| Apotheke | Wohngeschosse im Einzugsbereich |
|---|---:|
| Altstadt Apotheke | 1770 |
| Germania-Apotheke | 1659 |
| Apotheke am Dom | 1650 |
| Lilien-Apotheke | 1615 |
| Löwen-Apotheke | 1602 |

## 3. Wettbewerb (Huff): Was würde ein neuer Supermarkt gewinnen?

Alle Supermärkte gelten als gleich attraktiv (Attraktivität 1), weil OpenStreetMap keine Verkaufsflächen liefert. Entfernungsexponent 2, betrachtet werden Märkte bis 3.000 m. Die Exponenten sind Annahmen.

81 Supermärkte, 27873 Wohngeschosse. Ohne Markt in Reichweite: 0.

**Größte erwartete Marktanteile heute**

| Markt | Anteil | erwartete Nachfrage |
|---|---:|---:|
| EDEKA Dom Erfurt | 2.7 % | 755 |
| Edeka | 2.6 % | 721 |
| organics | 2.3 % | 653 |
| Edeka | 2.2 % | 620 |
| Netto Marken-Discount | 2.2 % | 607 |

**Neuer Standort** ([Karte](https://www.openstreetmap.org/?mlat=50.962276&mlon=11.105488#map=16/50.962276/11.105488)), gewählt als die nachfragestärkste unter den am schlechtesten versorgten Zellen:

- erwarteter Marktanteil 1.5 %, Rang 32 von 82
- erwartete Nachfrage 406 Wohngeschosse, davon 0 bisher ohne Markt in Reichweite

| Verliert am meisten | Nachfrage vorher | Verlust |
|---|---:|---:|
| Globus | 217 | 101 (47 %) |
| Netto Marken-Discount | 449 | 85 (19 %) |
| Aldi | 469 | 48 (10 %) |
| Rewe | 448 | 47 (10 %) |
| Kaufland | 405 | 40 (10 %) |

## Einordnung

- Datenquelle: OpenStreetMap über die Overpass API, Open Database License (ODbL), © OpenStreetMap-Mitwirkende. Die Daten sind stellenweise lückenhaft.
- Nachfrage ist eine Näherung: Wohngebäude, gewichtet mit ihrer Geschosszahl, wo OpenStreetMap sie kennt, sonst mit 1. Das sind keine Einwohnerzahlen.
- Entfernungen sind Luftlinien, keine Wege.
- Die Profilgewichte und die Huff-Exponenten sind Annahmen und nicht an beobachtetem Verhalten kalibriert.

