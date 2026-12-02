# 002 – JSON API za kupca

| | |
|---|---|
| **Uporabniška zgodba** | US-17 |
| **Povezana funkcionalnost** | F-13 JSON API (razširitev US-15), F-04 Oddaja ponudbe (US-05), F-06 Zgodovina ponudb (US-07) |
| **Vloga** | Kupec (podrobnosti oglasa so javne) |
| **Status** | osnutek |

## Uporabniška zgodba

### US-17 — JSON API za kupca

Kot prijavljen kupec želim JSON API, da lahko zunanji odjemalec (npr. MCP strežnik) bere
podrobnosti oglasa, moje ponudbe in odda ponudbo.

## Opis

Zdaj obstaja samo javni `GET /api/listings` (US-15). Kupec lahko ponudbe oddaja in pregleduje
le prek HTML obrazcev, ki ob napaki vrnejo flash sporočilo in preusmeritev (303). Zunanji
odjemalec tega ne more zanesljivo brati. Dodamo tri JSON končne točke:

| Metoda in pot | Dostop | Namen |
|---|---|---|
| `GET /api/listings/{id}` | javno | podrobnosti enega oglasa |
| `GET /api/offers` | samo kupec | seznam mojih ponudb |
| `POST /api/listings/{id}/offers` | samo kupec | oddaja ponudbe |

Po ADR 0002 gre `GET /api/listings/{id}` v router `public`, končni točki za ponudbe pa v
router `buyer` z `Depends(require_role("buyer"))`.

### Avtentikacija

Uporabi se obstoječa seja. Odjemalec se prijavi z `POST /auth/login` (obrazec `email`,
`password`), shrani piškotek seje in ga pošilja pri naslednjih zahtevkih. Novih žetonov,
API ključev ali ločene prijave ne uvajamo.

### Napake

Pod potmi `/api/` so vse napake JSON, nikoli HTML stran ali preusmeritev. Poslovne napake
imajo obliko `{"detail": "<sporočilo v slovenščini>"}`. Napake pri preverjanju JSON telesa
(manjkajoče polje, napačen tip, neveljaven JSON) ostanejo v standardni obliki FastAPI za 422.

| Koda | Kdaj |
|---|---|
| 401 | ni seje ali je uporabnik blokiran |
| 403 | prijavljen uporabnik ni kupec; ponudba na lasten oglas |
| 404 | oglas ne obstaja ali je `blokiran` |
| 409 | oglas ni `aktivni`; kupec ima na oglasu že ponudbo v čakanju |
| 422 | neveljavno telo ali znesek, neveljaven `status` |

Za poti zunaj `/api/` se obnašanje ne spremeni: 401 še naprej preusmeri na `/auth/login`,
ostale napake izrišejo `error.html`.

### Oblika podatkov

**Oglas** (`GET /api/listings/{id}`) vsebuje vsa polja iz US-15 (`id`, `make`, `model`,
`year`, `mileage_km`, `fuel`, `transmission`, `price_eur`, `status`, `seller`, `created_at`)
ter še `seller_id`, `description` (lahko `null`) in `updated_at`. E-pošta in telefon
prodajalca nista vključena.

**Ponudba** (`GET /api/offers` in odgovor na `POST`):

```json
{
  "id": 12,
  "listing_id": 3,
  "listing": {"id": 3, "make": "Škoda", "model": "Octavia", "year": 2018,
              "price_eur": 12990.0, "status": "aktivni"},
  "amount_eur": 12000.0,
  "message": "Možen ogled v soboto?",
  "status": "pending",
  "created_at": "2026-12-02T10:15:00+00:00",
  "decided_at": null
}
```

Seznam ponudb ima obliko `{"count": N, "offers": [...]}`, enako kot US-15 za oglase.
Zneski so JSON števila, časi v obliki ISO 8601.

**Telo za oddajo ponudbe:**

```json
{"amount_eur": 12000, "message": "Možen ogled v soboto?"}
```

`amount_eur` je obvezen, `message` ni. Znesek se preveri z isto pomožno funkcijo kot pri
HTML obrazcu (`parse_money` v `settings.py`), zato pravila za obe poti ostanejo enaka.

## Sprejemni kriteriji

### `GET /api/listings/{id}`

1. Za obstoječ oglas vrne 200 in JSON z vsemi polji iz razdelka "Oblika podatkov".
2. Dostopen je brez prijave in vrne enak odgovor ne glede na vlogo.
3. Vrne oglase v statusih `aktivni`, `rezerviran` in `prodan` (enako kot HTML stran
   `/listings/{id}`).
4. Za neobstoječ oglas ali oglas v statusu `blokiran` vrne 404 in
   `{"detail": "Oglas ne obstaja."}`.
5. Obstoječi `GET /api/listings` (US-15) se ne spremeni.

### `GET /api/offers`

6. Prijavljen kupec dobi 200 in `{"count": N, "offers": [...]}` s svojimi ponudbami v vseh
   statusih, od najnovejše do najstarejše.
7. Kupec vidi samo svoje ponudbe, nikoli ponudb drugih kupcev.
8. Neobvezni parameter `status` omeji seznam na en status iz `OFFER_STATUSES`.
9. Neveljavna vrednost `status` vrne 422.
10. Kupec brez ponudb dobi 200 in `{"count": 0, "offers": []}`.

### `POST /api/listings/{id}/offers`

11. Ob veljavnem zahtevku se ustvari ponudba s statusom `pending`. Odgovor je 201 z JSON
    ustvarjene ponudbe.
12. Znesek mora biti pozitivno število; `0`, negativen znesek ali vrednost, ki je
    `parse_money` ne razbere, vrne 422 in `{"detail": "Znesek mora biti pozitivno število."}`.
13. Manjkajoč `amount_eur`, telo, ki ni JSON, ali napačen tip polja vrne 422.
14. Prazno ali manjkajoče sporočilo se shrani kot `null`; sporočilo se obreže presledkov.
15. Za neobstoječ ali `blokiran` oglas vrne 404 in `{"detail": "Oglas ne obstaja."}`.
16. Za oglas v statusu `rezerviran` ali `prodan` vrne 409 in
    `{"detail": "Oglas ni več aktiven."}`.
17. Ponudba na lasten oglas vrne 403 in
    `{"detail": "Ne morete oddati ponudbe na lasten oglas."}`.
18. Če ima kupec na tem oglasu že ponudbo v statusu `pending`, vrne 409 in
    `{"detail": "Že imate ponudbo v čakanju na tem oglasu."}`. Nova ponudba se ne ustvari.
19. Ob katerikoli napaki se v bazi ne ustvari nobena ponudba in v sejo se ne zapiše flash
    sporočilo.
20. Ponudba, oddana prek API, je vidna tudi na HTML strani `/buyer/offers` in pri
    prodajalcu na `/seller/offers`.

### Avtentikacija in vloge (velja za `GET /api/offers` in `POST /api/listings/{id}/offers`)

21. Brez seje vrne 401 in `{"detail": "Prijava je obvezna."}`, ne preusmeritve na
    `/auth/login`.
22. Blokiran uporabnik z obstoječo sejo dobi 401.
23. Prijavljen prodajalec ali admin dobi 403 in `{"detail": "Dostop zavrnjen."}`.
24. Odjemalec, ki se prijavi prek `POST /auth/login` in pošlje piškotek seje, lahko
    uporablja obe končni točki.

### Splošno

25. Vsi odgovori pod `/api/` imajo `Content-Type: application/json`, tudi ob napakah.
26. HTML strani in obrazci (`/listings/{id}`, `/buyer/offers`, oddaja ponudbe z obrazcem)
    delujejo enako kot prej, vključno s preusmeritvijo na prijavo ob 401.
27. Pravila za oddajo ponudbe so za HTML obrazec in API zapisana na enem mestu, ne
    podvojena v dveh routerjih.
28. Vsa sporočila v `detail` so v slovenščini.

## Testi (vodilo za implementacijo)

V `tests/` z ustreznimi pomožnimi funkcijami iz `tests/conftest.py`, en test za en kriterij,
na primer:

- `test_api_oglas_vrne_podrobnosti`
- `test_api_oglas_dostopen_brez_prijave`
- `test_api_oglas_blokiran_vrne_404`
- `test_api_oglas_neobstojec_vrne_404`
- `test_api_ponudbe_samo_moje`
- `test_api_ponudbe_filter_po_statusu`
- `test_api_ponudbe_neveljaven_status_vrne_422`
- `test_api_ponudbe_brez_prijave_vrne_401_json`
- `test_api_ponudbe_prodajalec_vrne_403`
- `test_api_oddaja_ponudbe_uspesna_vrne_201`
- `test_api_oddaja_ponudbe_neveljaven_znesek_vrne_422`
- `test_api_oddaja_ponudbe_manjka_znesek_vrne_422`
- `test_api_oddaja_ponudbe_neaktiven_oglas_vrne_409`
- `test_api_oddaja_ponudbe_lasten_oglas_vrne_403`
- `test_api_oddaja_ponudbe_podvojena_vrne_409`
- `test_api_oddaja_ponudbe_blokiran_uporabnik_vrne_401`
- `test_html_brez_prijave_se_preusmeri_na_login` (regresija za kriterij 26)

## Ni v obsegu

- Sam MCP strežnik ali kateri koli drug zunanji odjemalec. Ta specifikacija opisuje samo
  API v AvtoTrg.
- Nova avtentikacija: API ključi, JWT, OAuth, `POST /api/login` ali odjava prek API.
  Uporabi se samo obstoječa seja.
- Umik ponudbe prek API (`POST /api/offers/{id}/withdraw`) in podrobnosti ene ponudbe
  (`GET /api/offers/{id}`).
- Končne točke za prodajalca in admina (sprejem, zavrnitev, upravljanje oglasov, blokade).
- Paginacija ali razvrščanje seznama `GET /api/offers`.
- Spremembe `GET /api/listings` (US-15), npr. filtri, razvrščanje ali dodatna polja.
- CORS, CSRF žetoni, omejevanje števila zahtevkov (rate limiting) in verzioniranje API
  (`/api/v1/`).
- Ročno vzdrževana OpenAPI dokumentacija; zadošča samodejna stran `/docs` iz FastAPI.
- Spremembe sheme baze ali migracije (`schema.sql`), tudi edinstven indeks, ki bi na ravni
  baze preprečil dve hkrati oddani `pending` ponudbi istega kupca na istem oglasu. Pravilo
  se preverja samo v aplikaciji, enako kot danes pri HTML obrazcu.
- Sprememba pravil oddaje ponudbe iz US-05; API mora uporabljati ista pravila.
