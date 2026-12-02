# 002 – JSON API za kupca: tehnični načrt

Specifikacija: [spec.md](spec.md) (US-17). Načrt sledi skillu `nova-koncna-tocka`:
javna končna točka gre v `backend/routers/public.py`, kupčevi v `backend/routers/buyer.py`
z `Depends(require_role("buyer"))`. Vse poti se začnejo z `/api/` in vračajo `dict`.

## Povzetek

Pravila oddaje ponudbe izločimo iz `submit_offer` v eno pomožno funkcijo v `buyer.py`, ki ne
pozna ne HTML ne JSON: vrne ustvarjeno ponudbo ali sproži izjemo s HTTP kodo in sporočilom.
HTML route izjemo pretvori v flash in preusmeritev, API route v `HTTPException`. Globalni
handler napak v `app.py` za poti pod `/api/` vrne JSON namesto preusmeritve ali `error.html`.
Shema baze in modeli se ne spremenijo.

## Datoteke, ki se spremenijo

| Datoteka | Sprememba |
|---|---|
| `backend/app.py` | handler `http_exception_handler` vrne JSON za poti pod `/api/` |
| `backend/routers/public.py` | `_oglas_v_slovar`, nova pot `GET /api/listings/{listing_id}`, `api_listings` uporabi `_oglas_v_slovar` |
| `backend/routers/buyer.py` | `NapakaPonudbe`, `_oddaj_ponudbo`, `_moje_ponudbe`, `_ponudba_v_slovar`, model telesa `PonudbaVnos`, poti `GET /api/offers` in `POST /api/listings/{listing_id}/offers`; `submit_offer` in `buyer_offers` uporabita nove pomožne funkcije |
| `tests/conftest.py` | `ustvari_ponudbo` dobi neobvezen parameter `status="pending"` |
| `tests/test_api_kupec.py` | nova datoteka s testi za US-17 |
| `docs/05-uporabniske-zgodbe.md` | vrstica US-17 v pregledni tabeli in razdelek z zgodbo |

Ne spreminjamo: `schema.sql`, `backend/models.py`, `backend/auth.py`, `backend/settings.py`,
predlog, CI, Docker.

## 1. JSON napake: `backend/app.py`

Na začetek obstoječega handlerja dodamo vejo za API:

```python
from fastapi.responses import JSONResponse, RedirectResponse

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if request.url.path.startswith("/api/"):
        return JSONResponse(
            {"detail": exc.detail or "Napaka."},
            status_code=exc.status_code,
            headers=exc.headers,
        )
    if exc.status_code == 401:
        return RedirectResponse("/auth/login", status_code=303)
    ...  # obstoječi izris error.html ostane nespremenjen
```

- Veja mora biti **pred** preusmeritvijo ob 401, sicer bi API odjemalec dobil 303
  (kriterij 21).
- Ker handler lovi `StarletteHTTPException`, pokrije tudi napake iz `require_role`
  (401, 403), ročne `HTTPException` v routerjih in samodejne 404/405 za neznane poti pod
  `/api/` (kriterij 25).
- Napake validacije telesa (`RequestValidationError`) FastAPI že vrača kot JSON 422 v
  standardni obliki. Lastnega handlerja zanje ne dodamo (spec, razdelek "Napake").
- `require_role` v `auth.py` se ne spremeni: še naprej sproži `HTTPException(401)` oz.
  `(403)`, o obliki odgovora odloči handler glede na pot. Blokiran uporabnik dobi 401, ker
  ga `get_current_user` že zdaj obravnava kot neprijavljenega (kriterij 22).
- Poti zunaj `/api/` gredo po obstoječi poti kode (kriterij 26).

## 2. `GET /api/listings/{listing_id}`: `backend/routers/public.py`

### Skupna pretvorba oglasa

Slovar, ki ga zdaj gradi `api_listings`, prestavimo v pomožno funkcijo, da se polja za
seznam in podrobnosti ne razideta:

```python
def _oglas_v_slovar(oglas: Listing) -> dict:
    return {
        "id": oglas.id,
        "make": oglas.make,
        ...  # točno ista polja kot danes v api_listings
        "seller": oglas.seller.full_name,
        "created_at": oglas.created_at.isoformat(),
    }
```

`api_listings` uporabi `[_oglas_v_slovar(o) for o in listings]`; odgovor ostane bajt za bajt
enak (kriterij 5, obstoječi test `test_api_vrne_samo_aktivne_oglase`).

### Nova pot

```python
@router.get("/api/listings/{listing_id}")
def api_listing(listing_id: int, db: Session = Depends(get_db)):
    oglas = db.get(Listing, listing_id)
    if oglas is None or oglas.status == "blokiran":
        raise HTTPException(404, "Oglas ne obstaja.")
    return {
        **_oglas_v_slovar(oglas),
        "seller_id": oglas.seller_id,
        "description": oglas.description,
        "updated_at": oglas.updated_at.isoformat(),
    }
```

- Brez `require_role`, ker je pot javna (kriterij 2).
- Pogoj za 404 je enak kot v `show_listing`, zato sta HTML in API usklajena (kriteriji 3, 4).
- Pot `/api/listings/{listing_id}` se ne pokriva z `/api/listings`, vrstni red registracije
  ni pomemben. `listing_id: int` pri neštevilskem id vrne 422 v obliki FastAPI.

## 3. Ponovna uporaba logike oddaje ponudbe: `backend/routers/buyer.py`

### Problem

Pravila iz US-05 so zdaj vpeta v `submit_offer` in vsaka kršitev neposredno pokliče
`flash` in vrne `RedirectResponse`. API potrebuje ista pravila, vendar z JSON odgovorom in
različnimi HTTP kodami. Kopija pravil v API route bi kršila kriterij 27.

### Rešitev: pomožna funkcija brez odvisnosti od oblike odgovora

```python
class NapakaPonudbe(Exception):
    def __init__(self, koda: int, sporocilo: str):
        super().__init__(sporocilo)
        self.koda = koda
        self.sporocilo = sporocilo


def _oddaj_ponudbo(db: Session, listing_id: int, kupec: User, znesek, sporocilo) -> Offer:
    oglas = db.get(Listing, listing_id)
    if oglas is None or oglas.status == "blokiran":
        raise NapakaPonudbe(404, "Oglas ne obstaja.")
    if oglas.status != "aktivni":
        raise NapakaPonudbe(409, "Oglas ni več aktiven.")
    if oglas.seller_id == kupec.id:
        raise NapakaPonudbe(403, "Ne morete oddati ponudbe na lasten oglas.")
    amount = parse_money(znesek)
    if amount is None or amount <= 0:
        raise NapakaPonudbe(422, "Znesek mora biti pozitivno število.")
    if db.scalar(select(Offer).where(...pending ponudba istega kupca na tem oglasu...)):
        raise NapakaPonudbe(409, "Že imate ponudbo v čakanju na tem oglasu.")
    ponudba = Offer(..., message=(sporocilo or "").strip() or None, status="pending", ...)
    db.add(ponudba)
    db.commit()
    return ponudba
```

- Vrstni red preverjanj je enak kot danes v `submit_offer`, zato se HTML obnašanje ne
  spremeni (kriterij 26).
- Funkcija ne kliče `flash` in ne pozna `Request`, zato API ne pušča flash sporočil v seji
  (kriterij 19). Ob napaki se `db.commit()` ne izvede, zato ponudba ne nastane.
- Funkcija ostane v `buyer.py`, ker jo uporabljata samo routa v tem routerju. Ne
  uvajamo mape `services/` iz ADR 0003, ki je v kodi še ni (glej
  `docs/07-pregled-projekta.md`); to je ločena odločitev. `settings.py` ni primerno mesto,
  ker ne sme uvažati `models.py` (krožni uvoz).
- Znesek gre skozi isti `parse_money` kot pri obrazcu (spec, "Oblika podatkov").

### HTML route `submit_offer`

```python
try:
    _oddaj_ponudbo(db, listing_id, user, amount_eur, message)
except NapakaPonudbe as napaka:
    flash(request, napaka.sporocilo, "error")
    return RedirectResponse(f"/listings/{listing_id}", status_code=303)
flash(request, "Ponudba oddana. Spremljate jo lahko v svojih ponudbah.", "success")
return RedirectResponse("/buyer/offers", status_code=303)
```

Edina vidna razlika: za neobstoječ ali blokiran oglas je flash zdaj "Oglas ne obstaja."
namesto "Oglas ni več aktiven.". Preusmeritev na `/listings/{id}` v tem primeru tako ali
tako konča na strani 404, kjer se flash ne izriše, zato razlika v praksi ni vidna.

### Telo zahtevka

```python
class PonudbaVnos(BaseModel):
    amount_eur: int | float | str
    message: str | None = None
```

- Sprejme JSON število ali niz (npr. `"12.990,50"`); `_oddaj_ponudbo` dobi `str(amount_eur)`.
- Manjkajoč `amount_eur`, `null`, objekt ali telo, ki ni JSON, FastAPI zavrne s 422 še pred
  klicem funkcije (kriterij 13). Odvečna polja se prezrejo.
- Model ostane v `buyer.py`; ločena datoteka `schemas.py` za en model ni upravičena.

### API route za oddajo

```python
@router.post("/api/listings/{listing_id}/offers", status_code=201)
def api_oddaj_ponudbo(
    listing_id: int,
    vnos: PonudbaVnos,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("buyer")),
):
    try:
        ponudba = _oddaj_ponudbo(db, listing_id, user, str(vnos.amount_eur), vnos.message)
    except NapakaPonudbe as napaka:
        raise HTTPException(napaka.koda, napaka.sporocilo)
    return _ponudba_v_slovar(ponudba)
```

FastAPI razreši odvisnost `require_role` pred validacijo telesa, zato zahtevek brez seje z
neveljavnim telesom vrne 401, ne 422 (kriterij 21; preverimo s testom).

### Seznam ponudb

Poizvedbo iz `buyer_offers` izločimo, da jo uporabita obe poti:

```python
def _moje_ponudbe(db: Session, kupec: User, status: str = "") -> list[Offer]:
    stmt = select(Offer).where(Offer.buyer_id == kupec.id)
    if status:
        stmt = stmt.where(Offer.status == status)
    return db.scalars(stmt.order_by(Offer.created_at.desc(), Offer.id.desc())).all()
```

- `buyer_offers` (HTML) kliče `_moje_ponudbe(db, user, status if status in OFFER_STATUSES
  else "")`, torej neveljaven status še naprej tiho prezre.
- `Offer.id.desc()` dodamo zaradi stabilnega vrstnega reda pri enakem `created_at` (v
  testih se to zgodi pogosto). Za HTML to ne spremeni ničesar vidnega.

```python
@router.get("/api/offers")
def api_moje_ponudbe(
    db: Session = Depends(get_db),
    user: User = Depends(require_role("buyer")),
    status: str = Query("", max_length=20),
):
    if status and status not in OFFER_STATUSES:
        raise HTTPException(422, "Neveljaven status ponudbe.")
    ponudbe = _moje_ponudbe(db, user, status)
    return {"count": len(ponudbe), "offers": [_ponudba_v_slovar(p) for p in ponudbe]}
```

Odstopanje od skilla (razdelek 6, "neznane vrednosti prezri"): API po kriteriju 9 vrne 422,
ker strojni odjemalec potrebuje jasno napako. HTML stran pravilo skilla še naprej upošteva.

### Pretvorba ponudbe

`_ponudba_v_slovar(ponudba)` vrne obliko iz spec.md: `amount_eur` in `price_eur` kot
`float` (enako kot US-15), `created_at` in `decided_at` z `.isoformat()` oz. `None`, ter
skrajšan `listing` (`id`, `make`, `model`, `year`, `price_eur`, `status`).

## 4. Testiranje

Teste pišemo po skillu `pisanje-testov`: testna baza `avtotrg_test`, pomožne funkcije iz
`tests/conftest.py` (`ustvari_uporabnika`, `ustvari_oglas`, `ustvari_ponudbo`, `prijava`),
ime `test_<kaj_preverja>`, en test za eno stvar. API kličemo s `client.get(...)` in
`client.post(..., json={...})`; `TestClient` sam hrani piškotek seje po `prijava(...)`.

### Sprememba `tests/conftest.py`

`ustvari_ponudbo(db, oglas, kupec, znesek=14000, status="pending")`. Obstoječi klici se ne
spremenijo; potrebujemo jo za filter po statusu (kriterij 8).

### `tests/test_api_kupec.py`

| Test | Kriterij |
|---|---|
| `test_api_oglas_vrne_podrobnosti` | 1 |
| `test_api_oglas_dostopen_brez_prijave` | 2 |
| `test_api_oglas_prodan_je_viden` | 3 |
| `test_api_oglas_neobstojec_vrne_404` | 4 |
| `test_api_oglas_blokiran_vrne_404` | 4 |
| `test_api_ponudbe_vrne_moje_od_najnovejse` | 6 |
| `test_api_ponudbe_ne_vrne_tujih` | 7 |
| `test_api_ponudbe_filter_po_statusu` | 8 |
| `test_api_ponudbe_neveljaven_status_vrne_422` | 9 |
| `test_api_ponudbe_prazen_seznam` | 10 |
| `test_api_oddaja_ponudbe_uspesna_vrne_201` | 11 (tudi: ponudba v bazi je `pending`) |
| `test_api_oddaja_ponudbe_sprejme_znesek_kot_niz` | 11, 12 (`"12.990,50"`) |
| `test_api_oddaja_ponudbe_neveljaven_znesek_vrne_422` | 12 |
| `test_api_oddaja_ponudbe_manjka_znesek_vrne_422` | 13 |
| `test_api_oddaja_ponudbe_prazno_sporocilo_je_null` | 14 |
| `test_api_oddaja_ponudbe_blokiran_oglas_vrne_404` | 15 |
| `test_api_oddaja_ponudbe_neaktiven_oglas_vrne_409` | 16 |
| `test_api_oddaja_ponudbe_lasten_oglas_vrne_403` | 17 (prodajalcu admin spremeni vlogo v `buyer`) |
| `test_api_oddaja_ponudbe_podvojena_vrne_409` | 18 |
| `test_api_oddaja_ponudbe_napaka_ne_ustvari_ponudbe` | 19 |
| `test_api_oddana_ponudba_vidna_na_html_strani` | 20 |
| `test_api_brez_prijave_vrne_401_json` | 21 (brez `Location`, `Content-Type` je JSON) |
| `test_api_brez_prijave_z_neveljavnim_telesom_vrne_401` | 21 |
| `test_api_blokiran_kupec_vrne_401` | 22 |
| `test_api_prodajalec_vrne_403` | 23 |
| `test_api_neznana_pot_vrne_json_404` | 25 |
| `test_html_brez_prijave_se_preusmeri_na_login` | 26 |

Za kriterij 24 zadošča, da vsi testi z odjemalcem uporabijo pravo prijavo prek
`prijava(client, ...)`, ne ročno nastavljene seje.

Kriterij 27 (ena implementacija pravil) preverimo s pregledom kode; obnašanje HTML poti
pokrivajo obstoječi testi `test_kupec_odda_ponudbo` in `test_negativna_ponudba_se_zavrne`,
ki morajo ostati nespremenjeni in zeleni.

### Zagon

```bash
ruff check .
djlint frontend/templates --lint
pytest --cov=backend
```

Vsi trije ukazi morajo uspeti. Po vsakem urejanju `.py` datoteke hook dodatno zažene
`ruff format` in `ruff check --fix`. Na koncu API ročno preverimo na lokalnem strežniku s
podatki iz `seed.py`: prijava s `curl -c` in klic vseh treh končnih točk s `curl -b`.

## Tveganja in odločitve

- **Hkratni zahtevki:** pravilo "največ ena `pending` ponudba kupca na oglas" se preverja
  samo v aplikaciji; v bazi ni edinstvenega indeksa (`idx_offers_pending` ni `UNIQUE`). Dva
  hkratna zahtevka lahko ustvarita dve ponudbi. To velja že danes za HTML obrazec. Popravek
  bi zahteval spremembo `schema.sql`; uporabnik je odločil, da ostane izven obsega (spec.md,
  "Ni v obsegu").
- **CSRF:** `POST` z JSON telesom uporablja isti piškotek seje kot obrazci. Starlette
  `SessionMiddleware` privzeto nastavi `SameSite=Lax`, kar prepreči pošiljanje piškotka pri
  medstranskih `POST` zahtevkih. Dodatna zaščita je po spec.md izven obsega.
- **Nov ADR:** ni potreben. JSON API v monolitu že obstaja (US-15, ADR 0001), avtentikacija
  ostane seja, routerji ostanejo po vlogah (ADR 0002).
