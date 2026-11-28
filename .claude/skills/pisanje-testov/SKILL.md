---
name: pisanje-testov
description: Uporabi, ko pišeš ali popravljaš pytest teste za AvtoTrg (nove funkcionalnosti, popravki napak, routerji, pomožne funkcije). Opisuje testno bazo, pomožne funkcije iz conftest.py in konvencije poimenovanja.
---

# Pisanje testov za AvtoTrg

## Kje so testi

- `tests/conftest.py` – fixture-i in pomožne funkcije
- `tests/test_pomozne.py` – testi pomožnih funkcij brez HTTP (npr. `parse_money`, `valid_listing_form`)
- `tests/test_aplikacija.py` – testi prek `TestClient` (prijava, oglasi, ponudbe)
- Za novo funkcionalnost ustvari nov modul `tests/test_<funkcionalnost>.py`.

## Testna baza

- Testi tečejo na bazi `avtotrg_test` (konča se z `_test`, sicer se testi ne zaženejo).
- `conftest.py` pred vsemi testi naloži `schema.sql`, pred vsakim testom pa izprazni tabele.
- Lokalno, samo prvič: `docker exec avtotrg-postgres createdb -U avtotrg avtotrg_test`.

## Fixture-i in pomožne funkcije

| Ime | Uporaba |
|---|---|
| `client` | `TestClient` z ohranjeno sejo |
| `db` | SQLAlchemy seja za pripravo in preverjanje podatkov |
| `ustvari_uporabnika(db, email, role="buyer", blokiran=False)` | geslo je `geslo1234` |
| `ustvari_oglas(db, prodajalec, make=..., model=..., cena=..., status=...)` | |
| `ustvari_ponudbo(db, oglas, kupec, znesek=...)` | status `pending` |
| `prijava(client, email)` | prijavi uporabnika |

Uvoz: `from .conftest import prijava, ustvari_oglas, ustvari_ponudbo, ustvari_uporabnika`.

## Konvencije

- Ime: `test_<kaj_preverja>` v slovenščini brez šumnikov, npr. `test_negativna_ponudba_se_zavrne`.
- En test preverja eno obnašanje. Najprej priprava, potem akcija, na koncu `assert`.
- Za vsako sprejemno merilo iz `spec.md` vsaj en test, tudi za napačen vnos.
- Po POST zahtevku, ki spremeni bazo, pred preverjanjem pokliči `db.expire_all()`.
- Za preusmeritve uporabi `follow_redirects=False` in preveri `r.headers["location"]`.
- Brez komentarjev, ki ponavljajo kodo.

## Postopek

1. Preberi sprejemna merila v `docs/specs/<id>/spec.md` ali `docs/05-uporabniske-zgodbe.md`.
2. Napiši teste.
3. Zaženi `pytest` in `ruff check .`.
4. Če test pade zaradi napake v kodi, popravi kodo, ne testa.