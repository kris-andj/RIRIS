# 002 – JSON API za kupca: naloge

Specifikacija: [spec.md](spec.md) · Načrt: [plan.md](plan.md)

Naloge se izvajajo po vrsti. Po vsaki nalogi s kodo mora `ruff check .` uspeti.
`schema.sql`, `backend/models.py` in `backend/auth.py` se ne spreminjajo.

## JSON napake (`backend/app.py`)

- [x] 1. Uvozi `JSONResponse`.
- [x] 2. V `http_exception_handler` pred preusmeritvijo ob 401 dodaj vejo za poti pod
  `/api/`, ki vrne `{"detail": ...}` s kodo in glavami izjeme.

## Podrobnosti oglasa (`backend/routers/public.py`)

- [x] 3. Dodaj `_oglas_v_slovar(oglas)` z istimi polji, kot jih zdaj vrača `api_listings`.
- [x] 4. `api_listings` naj uporabi `_oglas_v_slovar`; odgovor ostane enak.
- [x] 5. Dodaj `GET /api/listings/{listing_id}`: 404 za neobstoječ ali `blokiran` oglas,
  sicer `_oglas_v_slovar` + `seller_id`, `description`, `updated_at`.

## Oddaja ponudbe (`backend/routers/buyer.py`)

- [x] 6. Dodaj izjemo `NapakaPonudbe(koda, sporocilo)`.
- [x] 7. Dodaj `_oddaj_ponudbo(db, listing_id, kupec, znesek, sporocilo)` s pravili iz
  `submit_offer` v istem vrstnem redu: 404, 409 (neaktiven), 403, 422, 409 (podvojena).
- [x] 8. Predelaj `submit_offer`, da kliče `_oddaj_ponudbo` in `NapakaPonudbe` pretvori v
  flash in preusmeritev 303.
- [x] 9. Zaženi `pytest`; obstoječa testa `test_kupec_odda_ponudbo` in
  `test_negativna_ponudba_se_zavrne` morata uspeti brez sprememb.
- [x] 10. Dodaj model telesa `PonudbaVnos` (`amount_eur: int | float | str`,
  `message: str | None = None`).
- [x] 11. Dodaj `_ponudba_v_slovar(ponudba)` v obliki iz `spec.md`.
- [x] 12. Dodaj `POST /api/listings/{listing_id}/offers` (`status_code=201`,
  `require_role("buyer")`), ki `NapakaPonudbe` pretvori v `HTTPException`.

## Seznam ponudb (`backend/routers/buyer.py`)

- [x] 13. Dodaj `_moje_ponudbe(db, kupec, status)` z razvrstitvijo
  `created_at DESC, id DESC`.
- [x] 14. `buyer_offers` naj uporabi `_moje_ponudbe`; neveljaven status še naprej prezre.
- [x] 15. Dodaj `GET /api/offers` (`require_role("buyer")`): 422 za neveljaven `status`,
  sicer `{"count": N, "offers": [...]}`.

## Testi (`tests/`)

- [x] 16. V `tests/conftest.py` razširi `ustvari_ponudbo` z neobveznim parametrom
  `status="pending"`.
- [x] 17. Ustvari `tests/test_api_kupec.py`.
- [x] 18. Dodaj teste za `GET /api/listings/{id}` (kriteriji 1–5).
- [x] 19. Dodaj teste za `GET /api/offers` (kriteriji 6–10).
- [x] 20. Dodaj teste za uspešno oddajo in validacijo telesa (kriteriji 11–14).
- [x] 21. Dodaj teste za poslovna pravila: 404, 409 neaktiven, 403 lasten oglas,
  409 podvojena (kriteriji 15–18).
- [x] 22. Dodaj testa, da napaka ne ustvari ponudbe in da je API ponudba vidna na
  `/buyer/offers` (kriterija 19 in 20).
- [x] 23. Dodaj teste za avtentikacijo in vloge: 401 JSON brez seje, 401 pred 422,
  blokiran kupec 401, prodajalec 403 (kriteriji 21–23).
- [x] 24. Dodaj test za JSON 404 na neznani poti pod `/api/` (kriterij 25).
- [x] 25. Dodaj regresijski test `test_html_brez_prijave_se_preusmeri_na_login`
  (kriterij 26).

## Dokumentacija

- [x] 26. V `docs/05-uporabniske-zgodbe.md` dodaj vrstico US-17 v pregledno tabelo.
- [x] 27. V `docs/05-uporabniske-zgodbe.md` dodaj razdelek US-17 s povezavo na `spec.md`
  in sprejemnimi kriteriji.

## Zaključek

- [x] 28. Zaženi `ruff check .` in popravi morebitne napake.
- [x] 29. Zaženi `djlint frontend/templates --lint` in popravi morebitne napake.
- [x] 30. Zaženi `pytest --cov=backend`; vsi testi (stari in novi) morajo uspeti.
- [x] 31. Ročno preveri API s podatki iz `seed.py`: prijava s `curl -c`, nato vse tri
  končne točke s `curl -b`, tudi primer napake.
- [x] 32. Commit s sporočilom `feat: JSON API za kupca (oglas, ponudbe, oddaja)`.
