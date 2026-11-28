# 001 – Razvrščanje oglasov

| | |
|---|---|
| **Uporabniška zgodba** | US-16 |
| **Povezana funkcionalnost** | F-03 Iskanje in filtriranje (razširitev US-04) |
| **Vloga** | Kupec (seznam je javen, zato velja tudi za goste) |
| **Status** | osnutek |

## Uporabniška zgodba

### US-16 — Razvrščanje seznama oglasov

Kot kupec želim razvrstiti seznam oglasov po ceni, letniku in prevoženih kilometrih,
da hitreje najdem ustrezen avto.

## Opis

Na strani `/listings` so oglasi zdaj vedno razvrščeni od najnovejših do najstarejših
(`created_at DESC, id DESC`, US-04, kriterij 3). Kupec bo lahko v iskalnem obrazcu izbral
drug vrstni red. Izbira se pošlje kot GET parameter `sort` skupaj z obstoječimi parametri
`q`, `fuel`, `min_price` in `max_price`. Ohrani se pri paginaciji in pri ponovnem
filtriranju.

### Možnosti razvrščanja

| Vrednost `sort` | Oznaka v spustnem seznamu | Vrstni red v SQL |
|---|---|---|
| `najnovejsi` (privzeto) | Najnovejši | `created_at DESC, id DESC` |
| `cena_narascajoce` | Cena: najnižja najprej | `price_eur ASC, id DESC` |
| `cena_padajoce` | Cena: najvišja najprej | `price_eur DESC, id DESC` |
| `letnik_padajoce` | Letnik: najnovejši najprej | `year DESC, id DESC` |
| `letnik_narascajoce` | Letnik: najstarejši najprej | `year ASC, id DESC` |
| `km_narascajoce` | Kilometri: najmanj najprej | `mileage_km ASC, id DESC` |
| `km_padajoce` | Kilometri: največ najprej | `mileage_km DESC, id DESC` |

Na koncu vsakega vrstnega reda je `id DESC`. Tako je vrstni red pri enakih vrednostih
(npr. dva avta z isto ceno) vedno enak in se oglasi med stranmi ne podvajajo ali izgubljajo.

Dovoljene vrednosti in njihovo preslikavo v stolpce določimo na enem mestu v
`backend/settings.py` (npr. `SORT_OPTIONS`) skupaj s pomožno funkcijo, ki neveljavno
vrednost pretvori v privzeto. Predloga samo izriše možnosti, ne odloča o njih.

## Sprejemni kriteriji

1. Iskalni obrazec na `/listings` ima spustni seznam "Razvrsti po" z možnostmi iz zgornje
   tabele. Privzeto je izbrano "Najnovejši".
2. Brez parametra `sort` je vrstni red enak kot zdaj (od najnovejših do najstarejših).
3. Pri `sort=cena_narascajoce` so oglasi razvrščeni od najnižje do najvišje cene, pri
   `sort=cena_padajoce` pa obratno.
4. Pri `sort=letnik_padajoce` so oglasi razvrščeni od najnovejšega do najstarejšega
   letnika, pri `sort=letnik_narascajoce` pa obratno.
5. Pri `sort=km_narascajoce` so oglasi razvrščeni od najmanj do največ prevoženih
   kilometrov, pri `sort=km_padajoce` pa obratno.
6. Pri oglasih z enako vrednostjo razvrščanja odloča `id` padajoče, zato je vrstni red
   vedno enak.
7. Razvrščanje deluje skupaj z iskanjem (`q`) in filtri (`fuel`, `min_price`, `max_price`):
   razvrsti se samo filtriran nabor, število zadetkov (`total`) se ne spremeni.
8. Povezavi "Prejšnja" in "Naslednja" ohranita parameter `sort` skupaj z iskanjem in
   filtri. Na drugi strani se nadaljuje isti vrstni red, brez podvojenih ali manjkajočih
   oglasov.
9. Po oddaji obrazca je v spustnem seznamu izbrana trenutna možnost razvrščanja.
10. Neveljavna ali prazna vrednost `sort` ne povzroči napake (ne 422 in ne 500). Uporabi se
    privzeto razvrščanje in v spustnem seznamu je izbrano "Najnovejši".
11. Povezava "Počisti" se prikaže tudi, kadar je izbrano samo razvrščanje, ki ni privzeto,
    in ponastavi tudi razvrščanje.
12. Še naprej so prikazani samo oglasi v statusu `aktivni` (US-04, kriterij 4).
13. Vsa besedila v obrazcu so v slovenščini.

## Testi (vodilo za implementacijo)

V `tests/` z ustreznimi pomožnimi funkcijami iz `tests/conftest.py`, en test za en kriterij,
na primer:

- `test_razvrscanje_privzeto_najnovejsi`
- `test_razvrscanje_po_ceni_narascajoce`
- `test_razvrscanje_po_ceni_padajoce`
- `test_razvrscanje_po_letniku`
- `test_razvrscanje_po_kilometrih`
- `test_razvrscanje_z_enakimi_vrednostmi_po_id`
- `test_razvrscanje_skupaj_s_filtri`
- `test_razvrscanje_ohranjeno_pri_paginaciji`
- `test_razvrscanje_neveljavna_vrednost_uporabi_privzeto`
- pomožna funkcija v `settings.py`: veljavne in neveljavne vrednosti

## Ni v obsegu

- Razvrščanje v JSON API `GET /api/listings` (US-15 ostane nespremenjen).
- Razvrščanje drugih seznamov: profil prodajalca (`/sellers/{id}`), seznami prodajalca
  in admina, ponudbe.
- Razvrščanje po več stolpcih hkrati ali po drugih poljih (znamka, gorivo, menjalnik,
  prodajalec).
- Razvrščanje s klikom na glavo stolpca v tabeli in JavaScript (stran ostane
  server-rendered, obrazec se pošlje z gumbom "Filtriraj").
- Shranjevanje izbranega razvrščanja med obiski (v seji, piškotku ali profilu).
- Spremembe sheme baze, novi indeksi ali migracije (`schema.sql`). Če bi se pokazale
  težave z zmogljivostjo, je to ločena odločitev (nov ADR).
- Sprememba velikosti strani (`PER_PAGE` ostane 25).
