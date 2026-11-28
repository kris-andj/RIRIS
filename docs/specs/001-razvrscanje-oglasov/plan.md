# 001 – Razvrščanje oglasov: tehnični načrt

Specifikacija: [spec.md](spec.md) (US-16). Načrt sledi skillu `nova-koncna-tocka`:
stran je javna, zato gre sprememba v `backend/routers/public.py`. Dovoljene vrednosti so
konstanta v `settings.py`, neznane vrednosti se prezrejo, paginacija pa uporablja
`request.url.include_query_params(page=...)`.

## Povzetek

Nove poti ne dodajamo. Obstoječi `GET /listings` dobi query parameter `sort`. Router
vrednost preveri s pomožno funkcijo iz `settings.py` in jo pretvori v `ORDER BY`. Predloga
dobi spustni seznam v obstoječem iskalnem obrazcu. Shema baze, modeli in JSON API ostanejo
nespremenjeni.

## Datoteke, ki se spremenijo

| Datoteka | Sprememba |
|---|---|
| `backend/settings.py` | konstanti `MOZNOSTI_RAZVRSCANJA`, `PRIVZETO_RAZVRSCANJE`, funkcija `preveri_razvrscanje` |
| `backend/routers/public.py` | parameter `sort` v `list_listings`, pomožna funkcija `_vrstni_red`, nove spremenljivke v kontekstu predloge |
| `frontend/templates/listings.html` | spustni seznam "Razvrsti po", pogoj za povezavo "Počisti" |
| `tests/conftest.py` | `ustvari_oglas` dobi neobvezna parametra `letnik` in `km` |
| `tests/test_razvrscanje.py` | nova datoteka s testi za `/listings?sort=...` |
| `tests/test_pomozne.py` | testi za `preveri_razvrscanje` |
| `docs/05-uporabniske-zgodbe.md` | vrstica US-16 v pregledni tabeli in razdelek z zgodbo |

Ne spreminjamo: `schema.sql`, `backend/models.py`, `api_listings`, `frontend/static/style.css`
(obstoječi stil `.search label` zadošča), CI, Docker.

## 1. `backend/settings.py`

Za `OFFER_STATUSES` dodamo:

```python
PRIVZETO_RAZVRSCANJE = "najnovejsi"
MOZNOSTI_RAZVRSCANJA = {
    "najnovejsi": ("Najnovejši", "created_at", "desc"),
    "cena_narascajoce": ("Cena: najnižja najprej", "price_eur", "asc"),
    "cena_padajoce": ("Cena: najvišja najprej", "price_eur", "desc"),
    "letnik_padajoce": ("Letnik: najnovejši najprej", "year", "desc"),
    "letnik_narascajoce": ("Letnik: najstarejši najprej", "year", "asc"),
    "km_narascajoce": ("Kilometri: najmanj najprej", "mileage_km", "asc"),
    "km_padajoce": ("Kilometri: največ najprej", "mileage_km", "desc"),
}
```

Vrednost je trojka `(oznaka, ime stolpca, smer)`. Stolpec je zapisan kot niz, ker
`settings.py` ne sme uvoziti `models.py`: `models.py` že uvaža `Base` iz `settings.py`,
zato bi nastal krožni uvoz. Vrstni red ključev v slovarju je hkrati vrstni red možnosti v
spustnem seznamu.

Med pomožne funkcije dodamo:

```python
def preveri_razvrscanje(raw) -> str:
    vrednost = str(raw).strip() if raw is not None else ""
    return vrednost if vrednost in MOZNOSTI_RAZVRSCANJA else PRIVZETO_RAZVRSCANJE
```

Funkcija vedno vrne veljaven ključ in nikoli ne sproži izjeme (kriterij 10).

Opomba: v `spec.md` je kot primer imena navedeno `SORT_OPTIONS`. V kodi uporabimo
slovenska imena po konvenciji iz `AGENTS.md`. Ime query parametra ostane `sort`, kot določa
specifikacija.

## 2. `backend/routers/public.py`

### Uvoz

```python
from ..settings import (
    FUELS, MOZNOSTI_RAZVRSCANJA, PER_PAGE, PRIVZETO_RAZVRSCANJE,
    get_db, parse_money, preveri_razvrscanje, templates,
)
```

### Pomožna funkcija

```python
def _vrstni_red(sort: str):
    _, ime_stolpca, smer = MOZNOSTI_RAZVRSCANJA[sort]
    stolpec = getattr(Listing, ime_stolpca)
    return (stolpec.asc() if smer == "asc" else stolpec.desc(), Listing.id.desc())
```

Funkcija sprejme samo že preverjeno vrednost. `Listing.id.desc()` je vedno zadnji in
zagotavlja stabilen vrstni red pri paginaciji (kriterija 6 in 8). Pri `najnovejsi` funkcija
vrne `created_at DESC, id DESC`, kar je točno današnji vrstni red (kriterij 2).

### `list_listings`

1. Nov parameter `sort: str = Query("")` brez `max_length` in brez `pattern`. Omejitev v
   `Query` bi pri neveljavni vrednosti vrnila 422, specifikacija pa zahteva, da se namesto
   tega uporabi privzeto razvrščanje. Vrednost se uporabi samo kot ključ slovarja, zato
   dolžina ni varnostno tveganje.
2. Takoj na začetku: `sort = preveri_razvrscanje(sort)`.
3. Filtri, štetje (`total`) in izračun `last_page` ostanejo nespremenjeni, zato razvrščanje
   ne vpliva na število zadetkov (kriterij 7).
4. `stmt.order_by(Listing.created_at.desc(), Listing.id.desc())` zamenjamo s
   `stmt.order_by(*_vrstni_red(sort))`.
5. `prev_url` in `next_url` ostaneta nespremenjena. `include_query_params(page=...)` ohrani
   vse obstoječe parametre, tudi `sort` (kriterij 8). Če je v URL neveljavna vrednost, se v
   povezavah ohrani, vendar se na vsaki strani znova pretvori v privzeto, zato je vrstni red
   še vedno dosleden.
6. V kontekst predloge dodamo:
   - `"sort": sort` (že preverjena vrednost, za oznako `selected`, kriterija 9 in 10),
   - `"moznosti_razvrscanja": MOZNOSTI_RAZVRSCANJA`,
   - `"privzeto_razvrscanje": PRIVZETO_RAZVRSCANJE`.

Pogoj `Listing.status == "aktivni"` ostane nespremenjen (kriterij 12). Zaščita z
`require_role` ni potrebna, ker je seznam oglasov javen.

## 3. `frontend/templates/listings.html`

V obrazec `form.search` pred gumb "Filtriraj" dodamo:

```jinja
<label>Razvrsti po
  <select name="sort">
    {% for vrednost, (oznaka, _, _) in moznosti_razvrscanja.items() %}
    <option value="{{ vrednost }}" {% if sort == vrednost %}selected{% endif %}>{{ oznaka }}</option>
    {% endfor %}
  </select>
</label>
```

Ker je `select` znotraj istega GET obrazca, se ob kliku na "Filtriraj" pošlje skupaj z
`q`, `fuel`, `min_price` in `max_price`, stran pa se vrne na 1 (kriteriji 1, 7 in 9).

Pogoj za povezavo "Počisti" razširimo:

```jinja
{% if q or fuel or min_price or max_price or sort != privzeto_razvrscanje %}
```

Povezava ostane `/listings` brez parametrov, zato ponastavi tudi razvrščanje (kriterij 11).
Vsa besedila so v slovenščini (kriterij 13). Predloga ne vsebuje logike za preverjanje,
samo izriše, kar ji pripravi router.

## 4. Testiranje

Teste pišemo po skillu `pisanje-testov`: testna baza `avtotrg_test`, pomožne funkcije iz
`tests/conftest.py`, ime `test_<kaj_preverja>`, en test za eno stvar.

### Sprememba `tests/conftest.py`

`ustvari_oglas` dobi neobvezna parametra s trenutnimi privzetimi vrednostmi:

```python
def ustvari_oglas(db, prodajalec, make="BMW", model="320d", cena=15000,
                  status="aktivni", letnik=2018, km=120000):
```

Obstoječi klici se ne spremenijo, obstoječi testi pa se ne spremenijo in ne oslabijo.

### Preverjanje vrstnega reda v HTML

Vsak oglas dobi edinstven model (npr. `"Model-A"`, `"Model-B"`). Test preveri vrstni red s
položaji v odgovoru: `r.text.index("Model-A") < r.text.index("Model-B")`. Za krajše teste
lahko v `tests/test_razvrscanje.py` dodamo lokalno pomožno funkcijo
`vrstni_red_modelov(html, modeli)`.

### `tests/test_razvrscanje.py`

| Test | Kriterij |
|---|---|
| `test_obrazec_ima_izbiro_razvrscanja` | 1 |
| `test_razvrscanje_privzeto_najnovejsi` | 2 |
| `test_razvrscanje_po_ceni_narascajoce` | 3 |
| `test_razvrscanje_po_ceni_padajoce` | 3 |
| `test_razvrscanje_po_letniku_padajoce` | 4 |
| `test_razvrscanje_po_letniku_narascajoce` | 4 |
| `test_razvrscanje_po_kilometrih_narascajoce` | 5 |
| `test_razvrscanje_po_kilometrih_padajoce` | 5 |
| `test_razvrscanje_z_enakimi_vrednostmi_po_id` | 6 |
| `test_razvrscanje_skupaj_s_filtri` | 7 (`fuel` ali `q` izloči oglas, ostali so razvrščeni, `Oglasi (N)` je pravilen) |
| `test_razvrscanje_ohranjeno_v_povezavi_naslednja` | 8 (26 oglasov, `PER_PAGE` = 25, povezava vsebuje `sort=cena_narascajoce`) |
| `test_razvrscanje_druga_stran_nadaljuje_vrstni_red` | 8 (najdražji oglas je na strani 2 pri `cena_narascajoce`) |
| `test_izbrano_razvrscanje_je_oznaceno` | 9 |
| `test_neveljavno_razvrscanje_uporabi_privzeto` | 10 (status 200, privzeti vrstni red) |
| `test_predolga_vrednost_razvrscanja_ne_vrne_napake` | 10 (dolg niz, status 200, ne 422) |
| `test_pocisti_prikazan_pri_razvrscanju` | 11 |
| `test_razvrscanje_ne_prikaze_neaktivnih` | 12 |

### `tests/test_pomozne.py`

- `test_preveri_razvrscanje_veljavna_vrednost`
- `test_preveri_razvrscanje_neveljavna_vrednost`
- `test_preveri_razvrscanje_prazna_vrednost`

### Zagon

```bash
ruff check .
djlint frontend/templates --lint
pytest --cov=backend
```

Vsi trije ukazi morajo uspeti. Po vsakem urejanju `.py` datoteke hook dodatno zažene
`ruff format` in `ruff check --fix`. Na koncu stran še ročno preverimo na
`http://127.0.0.1:8000/listings` s podatki iz `seed.py`: kombinacija filtra, razvrščanja in
prehoda na naslednjo stran.

## Tveganja in odločitve

- **Brez indeksov:** razvrščanje po `price_eur`, `year` in `mileage_km` nima indeksa. Pri
  obsegu podatkov v projektu to ni težava. Morebiten indeks bi zahteval spremembo
  `schema.sql`, za kar sta potrebna potrditev uporabnika in nov ADR (glej "Ni v obsegu" v
  `spec.md`).
- **Brez novega ADR:** sprememba ne uvaja nove arhitekturne odločitve, ker sledi
  obstoječemu vzorcu filtrov.
- **Krožni uvoz:** zato so v `settings.py` imena stolpcev zapisana kot nizi, pretvorba v
  stolpce pa je v routerju.
