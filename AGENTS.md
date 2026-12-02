# AGENTS.md – navodila za kodirnega agenta

Projekt **AvtoTrg**: spletna platforma za trgovanje z rabljenimi avtomobili.
FastAPI + SQLAlchemy 2.0 + PostgreSQL, obličje so Jinja2 predloge (server-rendered).

## Namestitev in zagon

```bash
docker compose up -d                      # PostgreSQL 18 na portu 5433
python -m venv .venv
.venv\Scripts\activate                    # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt
docker exec -i avtotrg-postgres psql -U avtotrg -d avtotrg_db < schema.sql
python seed.py
python run.py                             # http://127.0.0.1:8000
```

## Lint in testi

```bash
ruff check .                              # backend (Python)
djlint frontend/templates --lint          # frontend (Jinja2 predloge)
docker exec avtotrg-postgres createdb -U avtotrg avtotrg_test   # samo prvič
pytest --cov=backend                      # testi na bazi avtotrg_test
```

Konfiguracija za Ruff, djLint in pytest je v `pyproject.toml`.

Če je port 5433 zaseden (npr. z bazo drugega projekta), tujih kontejnerjev ne ustavljaj. Za teste zaženi začasen `postgres:18` kontejner na drugem portu, nastavi `DATABASE_URL` na `.../avtotrg_test` in kontejner po testih odstrani.

Na Windows pred `python seed.py` nastavi `$env:PYTHONUTF8 = "1"`, sicer izpis šumnikov v konzoli pade.

**Pravilo:** pred oddajo sprememb vedno zaženi `ruff check .`, `djlint frontend/templates --lint` in `pytest`. Vse mora uspeti. Če kaj pade, popravi in zaženi znova.

## Struktura projekta

| Pot | Vsebina |
|---|---|
| `backend/app.py` | FastAPI aplikacija, middleware, registracija routerjev |
| `backend/settings.py` | konfiguracija, baza, predloge, pomožne funkcije (`parse_money`, `valid_listing_form`) |
| `backend/models.py` | SQLAlchemy modeli `User`, `Listing`, `Offer` |
| `backend/auth.py` | seja, `require_role`, `flash`, `ctx` |
| `backend/routers/` | `auth`, `public`, `buyer`, `seller`, `admin` – en router na vlogo |
| `frontend/templates/` | Jinja2 predloge (`base.html` je osnovna) |
| `frontend/static/style.css` | stili |
| `tests/` | pytest testi (`conftest.py` ima pomožne funkcije) |
| `schema.sql` | shema baze (enumi, tabele, indeksi) |
| `seed.py`, `init_db.py` | demo podatki, inicializacija v produkciji |
| `.github/workflows/ci-cd.yml` | CI/CD: lint, build, test, deploy |
| `docs/specs/` | specifikacije novih funkcionalnosti |

## Dokumentacija

| Datoteka | Kdaj jo prebereš |
|---|---|
| `docs/02-funkcionalnosti-in-obseg.md` | pred dodajanjem nove funkcionalnosti |
| `docs/03-podatkovni-model.md` | pred delom z modeli ali bazo |
| `docs/04-arhitektura-in-tehnoloski-sklad.md` | pred večjimi spremembami |
| `docs/05-uporabniske-zgodbe.md` | za sprejemne kriterije (US-01 … US-17) |
| `docs/adr/` | pred arhitekturno odločitvijo; nova odločitev = nov ADR |
| `docs/specs/<id>/` | `spec.md`, `plan.md`, `tasks.md` za funkcionalnost, na kateri delaš |

## Konvencije

- Imena v kodi so slovenska brez šumnikov (`oglas`, `ponudba`, `ustvari_oglas`), obstoječa angleška imena modelov in polj ostanejo.
- Besedila za uporabnika (flash sporočila, predloge) so v slovenščini.
- Novi route-i gredo v router za ustrezno vlogo, zaščita z `Depends(require_role(...))`.
- Po POST obrazcu: `flash(...)` in `RedirectResponse(..., status_code=303)`.
- Validacija vnosov v pomožnih funkcijah v `settings.py`, ne v predlogah.
- Statusi so samo tisti iz `settings.py` (`LISTING_STATUSES`, `OFFER_STATUSES`).
- Testi: ime `test_<kaj_preverja>`, en test preverja eno stvar, uporabi pomožne funkcije iz `tests/conftest.py`.
- Brez komentarjev, ki samo ponavljajo kodo. Vrstica največ 100 znakov.
- Commit sporočila: `feat:`, `fix:`, `docs:`, `test:`, `ci:` + kratek opis v slovenščini.

## Česa agent ne sme spreminjati brez izrecne potrditve uporabnika

- `.github/workflows/` (CI/CD cevovod)
- `schema.sql` in strukturo baze (migracije)
- `docker-compose.yml`, `Dockerfile`, `init_db.py`
- `.env` in katerekoli datoteke s skrivnostmi
- `.claude/settings.json`, `.mcp.json`
- obstoječe teste ni dovoljeno brisati ali oslabiti, da bi šli skozi

## Varnost in hooki

- Agent ne bere datotek `.env`, `.env.*`, `*.pem`, `*.key`.
- Prepovedani ukazi: `rm -rf`, `git push --force`, `git reset --hard`, `docker volume rm`.
- Za urejanje datotek iz prejšnjega razdelka agent vedno vpraša uporabnika.
- Po vsakem urejanju `.py` datoteke hook `.claude/hooks/ruff_po_urejanju.py` zažene `ruff format` in `ruff check --fix`.
- Gesla in tokeni nikoli ne gredo v kodo ali konfiguracijo; uporabi okoljske spremenljivke.
- Vse to je nastavljeno v `.claude/settings.json`.
- Agent ne potiska vej (`git push`) in ne odpira pull requestov; to naredi uporabnik sam.

## Skilli

- `.claude/skills/pisanje-testov/` – kako napisati teste po konvencijah projekta
- `.claude/skills/nova-koncna-tocka/` – kako dodati novo stran ali API končno točko

## MCP

`.mcp.json` nastavi PostgreSQL MCP strežnik za lokalno bazo. Povezava se prebere iz okoljske spremenljivke `MCP_DATABASE_URL`, nikoli ni zapisana v datoteki:

```powershell
$env:MCP_DATABASE_URL = "postgresql://avtotrg:avtotrg@localhost:5433/avtotrg_db"
claude
```