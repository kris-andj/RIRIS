# 001 – Razvrščanje oglasov: naloge

Specifikacija: [spec.md](spec.md) · Načrt: [plan.md](plan.md)

Naloge se izvajajo po vrsti. Po vsaki nalogi s kodo mora `ruff check .` uspeti.

## Pomožne funkcije (`backend/settings.py`)

- [x] 1. Dodaj konstanto `PRIVZETO_RAZVRSCANJE = "najnovejsi"`.
- [x] 2. Dodaj konstanto `MOZNOSTI_RAZVRSCANJA` s sedmimi možnostmi (oznaka, stolpec, smer)
  v vrstnem redu iz `spec.md`.
- [x] 3. Dodaj funkcijo `preveri_razvrscanje(raw) -> str`, ki vrne veljaven ključ ali
  privzeto vrednost.
- [x] 4. V `tests/test_pomozne.py` dodaj `test_preveri_razvrscanje_veljavna_vrednost`,
  `test_preveri_razvrscanje_neveljavna_vrednost` in
  `test_preveri_razvrscanje_prazna_vrednost`.

## Router (`backend/routers/public.py`)

- [x] 5. Uvozi nove konstante in `preveri_razvrscanje` iz `settings.py`.
- [x] 6. Dodaj pomožno funkcijo `_vrstni_red(sort)`, ki vrne stolpec v izbrani smeri in
  `Listing.id.desc()`.
- [x] 7. V `list_listings` dodaj parameter `sort: str = Query("")` brez `max_length`.
- [x] 8. Na začetku `list_listings` normaliziraj vrednost s `preveri_razvrscanje(sort)`.
- [x] 9. Zamenjaj fiksni `order_by` s `stmt.order_by(*_vrstni_red(sort))`.
- [x] 10. V kontekst predloge dodaj `sort`, `moznosti_razvrscanja` in
  `privzeto_razvrscanje`.

## Predloga (`frontend/templates/listings.html`)

- [x] 11. V iskalni obrazec pred gumb "Filtriraj" dodaj spustni seznam "Razvrsti po"
  (`name="sort"`), v katerem je izbrana trenutna možnost označena kot `selected`.
- [x] 12. Razširi pogoj za povezavo "Počisti" s `sort != privzeto_razvrscanje`.
- [x] 13. Zaženi `djlint frontend/templates --lint`.

## Testi (`tests/`)

- [x] 14. V `tests/conftest.py` razširi `ustvari_oglas` z neobveznima parametroma
  `letnik=2018` in `km=120000`.
- [x] 15. Ustvari `tests/test_razvrscanje.py` s pomožno funkcijo za preverjanje vrstnega
  reda modelov v HTML.
- [x] 16. Dodaj teste za obrazec in privzeti vrstni red (kriterija 1 in 2).
- [x] 17. Dodaj teste za razvrščanje po ceni v obeh smereh (kriterij 3).
- [x] 18. Dodaj teste za razvrščanje po letniku v obeh smereh (kriterij 4).
- [x] 19. Dodaj teste za razvrščanje po kilometrih v obeh smereh (kriterij 5).
- [x] 20. Dodaj test za enake vrednosti, razvrščene po `id` (kriterij 6).
- [x] 21. Dodaj test za razvrščanje skupaj s filtri in pravilnim številom zadetkov
  (kriterij 7).
- [x] 22. Dodaj testa za paginacijo: povezava ohrani `sort`, druga stran nadaljuje vrstni
  red (kriterij 8).
- [x] 23. Dodaj test za označeno izbrano možnost (kriterij 9).
- [x] 24. Dodaj testa za neveljavno in predolgo vrednost `sort` (kriterij 10).
- [x] 25. Dodaj test za povezavo "Počisti" pri razvrščanju (kriterij 11).
- [x] 26. Dodaj test, da neaktivni oglasi niso prikazani (kriterij 12).

## Dokumentacija

- [x] 27. V `docs/05-uporabniske-zgodbe.md` dodaj vrstico US-16 v pregledno tabelo.
- [x] 28. V `docs/05-uporabniske-zgodbe.md` dodaj razdelek US-16 s sprejemnimi kriteriji
  iz `spec.md`.

## Zaključek

- [x] 29. Zaženi `ruff check .` in popravi morebitne napake.
- [x] 30. Zaženi `djlint frontend/templates --lint` in popravi morebitne napake.
- [x] 31. Zaženi `pytest --cov=backend`; vsi testi (stari in novi) morajo uspeti.
- [x] 32. Ročno preveri `/listings` s podatki iz `seed.py`: filter, razvrščanje in prehod
  na naslednjo stran.
- [x] 33. Commit s sporočilom `feat: razvrscanje oglasov po ceni, letniku in kilometrih`.
