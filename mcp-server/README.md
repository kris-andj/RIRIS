# AvtoTrg MCP strežnik

MCP strežnik (Python, uradni SDK `mcp` s `FastMCP` in `httpx`), ki agentu omogoča iskanje
oglasov in oddajo ponudb na AvtoTrgu. Strežnik ne dostopa do baze neposredno, temveč kliče
JSON API iz specifikacije [002 – JSON API za kupca](../docs/specs/002-json-api-kupec/spec.md)
in se prijavi kot kupec prek `POST /auth/login` (piškotek seje hrani v pomnilniku; ob 401
se samodejno znova prijavi).

## Namestitev

```bash
.venv\Scripts\activate                     # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r mcp-server/requirements.txt
python run.py                              # AvtoTrg mora teči, privzeto na :8000
```

## Okoljske spremenljivke

| Spremenljivka | Obvezna | Pomen |
|---|---|---|
| `AVTOTRG_URL` | ne | naslov AvtoTrga, privzeto `http://127.0.0.1:8000` |
| `AVTOTRG_EMAIL` | da | e-pošta uporabnika za agenta (vloga `buyer`) |
| `AVTOTRG_GESLO` | da | geslo tega uporabnika |

Geslo se nastavi samo v okolju, nikoli v datoteki ali v `.mcp.json`. Za lokalni razvoj je
primeren demo kupec iz `seed.py` (npr. `kupec@avtotrg.si`), za agenta pa je bolje ustvariti
ločen račun kupca.

```powershell
$env:AVTOTRG_EMAIL = "kupec@avtotrg.si"
$env:AVTOTRG_GESLO = Read-Host "Geslo"
claude
```

## Zagon

Claude Code strežnik zažene sam iz `.mcp.json` v korenu repozitorija (vnos `avtotrg`,
ukaz `python mcp-server/server.py`, zato mora biti aktivno okolje z nameščenimi paketi).
Ročni zagon (stdio) in preizkus z MCP Inspectorjem:

```bash
python mcp-server/server.py
npx @modelcontextprotocol/inspector python mcp-server/server.py
```

## Orodja

| Orodje | Vrsta | API | Argumenti |
|---|---|---|---|
| `isci_oglase` | branje | `GET /api/listings` | `znamka` (neobvezno, ≤ 50 znakov), `limit` 1–50 (privzeto 10) |
| `podrobnosti_oglasa` | branje | `GET /api/listings/{id}` | `listing_id` ≥ 1 |
| `moje_ponudbe` | branje, prijava | `GET /api/offers` | `status` (neobvezno: `pending`, `accepted`, `rejected`, `withdrawn`) |
| `oddaj_ponudbo` | **pisanje**, prijava | `POST /api/listings/{id}/offers` | `listing_id` ≥ 1, `znesek_eur` > 0, `sporocilo` (neobvezno, ≤ 2000 znakov) |

- Argumenti se preverijo že v strežniku (Pydantic), preden gre zahtevek na API.
- Bralna orodja imajo oznako `readOnlyHint`, zato jih agent lahko kliče brez potrditve;
  `oddaj_ponudbo` ustvari ponudbo v bazi in ga mora uporabnik potrditi.
- Napake API-ja (401, 403, 404, 409, 422) in nedosegljiv strežnik se vrnejo kot berljivo
  sporočilo, npr. `AvtoTrg je vrnil napako 409: Že imate ponudbo v čakanju na tem oglasu.`

## Vir

`avtotrg://podatkovni-model` (Markdown) vrne opis tabel `users`, `listings`, `offers`,
njihovih polj, statusov oglasov in ponudb ter omejitev iz
[`docs/03-podatkovni-model.md`](../docs/03-podatkovni-model.md).

## Primer uporabe z agentom

> Poišči tri najnovejše oglase za Škodo, pokaži podrobnosti najcenejšega in nanj ponudi
> 500 € manj od cene s sporočilom "Možen ogled v soboto?". Nato pokaži moje ponudbe v čakanju.

Agent pokliče `isci_oglase(znamka="Škoda", limit=3)`, nato `podrobnosti_oglasa(listing_id=…)`,
po potrditvi `oddaj_ponudbo(listing_id=…, znesek_eur=…, sporocilo="Možen ogled v soboto?")`
in na koncu `moje_ponudbe(status="pending")`. V Claude Code je stanje strežnika vidno z
ukazom `/mcp`, vir pa se v pogovor doda z `@avtotrg:avtotrg://podatkovni-model`.
