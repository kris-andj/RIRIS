from .conftest import ustvari_oglas, ustvari_uporabnika


def vrstni_red_modelov(html, modeli):
    return sorted(modeli, key=html.index)


def pripravi_tri_oglase(db):
    prodajalec = ustvari_uporabnika(db, "prodajalec@avtotrg.si", role="seller")
    ustvari_oglas(db, prodajalec, model="Alfa", cena=20000, letnik=2015, km=90000)
    ustvari_oglas(db, prodajalec, model="Bravo", cena=10000, letnik=2021, km=150000)
    ustvari_oglas(db, prodajalec, model="Charlie", cena=15000, letnik=2010, km=30000)


def test_obrazec_ima_izbiro_razvrscanja(client):
    r = client.get("/listings")
    assert 'name="sort"' in r.text
    assert "Razvrsti po" in r.text


def test_razvrscanje_privzeto_najnovejsi(client, db):
    pripravi_tri_oglase(db)
    r = client.get("/listings")
    assert vrstni_red_modelov(r.text, ["Alfa", "Bravo", "Charlie"]) == [
        "Charlie",
        "Bravo",
        "Alfa",
    ]


def test_razvrscanje_po_ceni_narascajoce(client, db):
    pripravi_tri_oglase(db)
    r = client.get("/listings", params={"sort": "cena_narascajoce"})
    assert vrstni_red_modelov(r.text, ["Alfa", "Bravo", "Charlie"]) == [
        "Bravo",
        "Charlie",
        "Alfa",
    ]


def test_razvrscanje_po_ceni_padajoce(client, db):
    pripravi_tri_oglase(db)
    r = client.get("/listings", params={"sort": "cena_padajoce"})
    assert vrstni_red_modelov(r.text, ["Alfa", "Bravo", "Charlie"]) == [
        "Alfa",
        "Charlie",
        "Bravo",
    ]


def test_razvrscanje_po_letniku_padajoce(client, db):
    pripravi_tri_oglase(db)
    r = client.get("/listings", params={"sort": "letnik_padajoce"})
    assert vrstni_red_modelov(r.text, ["Alfa", "Bravo", "Charlie"]) == [
        "Bravo",
        "Alfa",
        "Charlie",
    ]


def test_razvrscanje_po_letniku_narascajoce(client, db):
    pripravi_tri_oglase(db)
    r = client.get("/listings", params={"sort": "letnik_narascajoce"})
    assert vrstni_red_modelov(r.text, ["Alfa", "Bravo", "Charlie"]) == [
        "Charlie",
        "Alfa",
        "Bravo",
    ]


def test_razvrscanje_po_kilometrih_narascajoce(client, db):
    pripravi_tri_oglase(db)
    r = client.get("/listings", params={"sort": "km_narascajoce"})
    assert vrstni_red_modelov(r.text, ["Alfa", "Bravo", "Charlie"]) == [
        "Charlie",
        "Alfa",
        "Bravo",
    ]


def test_razvrscanje_po_kilometrih_padajoce(client, db):
    pripravi_tri_oglase(db)
    r = client.get("/listings", params={"sort": "km_padajoce"})
    assert vrstni_red_modelov(r.text, ["Alfa", "Bravo", "Charlie"]) == [
        "Bravo",
        "Alfa",
        "Charlie",
    ]


def test_razvrscanje_z_enakimi_vrednostmi_po_id(client, db):
    prodajalec = ustvari_uporabnika(db, "prodajalec@avtotrg.si", role="seller")
    ustvari_oglas(db, prodajalec, model="Prvi", cena=12000)
    ustvari_oglas(db, prodajalec, model="Drugi", cena=12000)
    r = client.get("/listings", params={"sort": "cena_narascajoce"})
    assert vrstni_red_modelov(r.text, ["Prvi", "Drugi"]) == ["Drugi", "Prvi"]


def test_razvrscanje_skupaj_z_iskanjem(client, db):
    prodajalec = ustvari_uporabnika(db, "prodajalec@avtotrg.si", role="seller")
    ustvari_oglas(db, prodajalec, make="Audi", model="Alfa", cena=30000)
    ustvari_oglas(db, prodajalec, make="Audi", model="Bravo", cena=10000)
    ustvari_oglas(db, prodajalec, make="BMW", model="Charlie", cena=20000)
    r = client.get("/listings", params={"q": "audi", "sort": "cena_narascajoce"})
    assert "Charlie" not in r.text
    assert vrstni_red_modelov(r.text, ["Alfa", "Bravo"]) == ["Bravo", "Alfa"]


def test_razvrscanje_ne_spremeni_stevila_zadetkov(client, db):
    prodajalec = ustvari_uporabnika(db, "prodajalec@avtotrg.si", role="seller")
    ustvari_oglas(db, prodajalec, make="Audi", model="Alfa", cena=30000)
    ustvari_oglas(db, prodajalec, make="Audi", model="Bravo", cena=10000)
    ustvari_oglas(db, prodajalec, make="BMW", model="Charlie", cena=20000)
    r = client.get("/listings", params={"q": "audi", "sort": "km_padajoce"})
    assert "Oglasi (2)" in r.text


def pripravi_dve_strani(db):
    prodajalec = ustvari_uporabnika(db, "prodajalec@avtotrg.si", role="seller")
    for i in range(1, 27):
        ustvari_oglas(db, prodajalec, model=f"Oglas-{i:02d}", cena=1000 * i)


def test_razvrscanje_ohranjeno_v_povezavi_naslednja(client, db):
    pripravi_dve_strani(db)
    r = client.get("/listings", params={"sort": "cena_narascajoce"})
    assert "sort=cena_narascajoce" in r.text
    assert "page=2" in r.text


def test_razvrscanje_druga_stran_nadaljuje_vrstni_red(client, db):
    pripravi_dve_strani(db)
    r = client.get("/listings", params={"sort": "cena_narascajoce", "page": 2})
    assert "Oglas-26" in r.text
    assert "Oglas-25" not in r.text


def test_izbrano_razvrscanje_je_oznaceno(client):
    r = client.get("/listings", params={"sort": "cena_padajoce"})
    assert 'value="cena_padajoce" selected' in r.text


def test_neveljavno_razvrscanje_uporabi_privzeto(client, db):
    pripravi_tri_oglase(db)
    r = client.get("/listings", params={"sort": "neznano"})
    assert r.status_code == 200
    assert 'value="najnovejsi" selected' in r.text
    assert vrstni_red_modelov(r.text, ["Alfa", "Bravo", "Charlie"]) == [
        "Charlie",
        "Bravo",
        "Alfa",
    ]


def test_predolga_vrednost_razvrscanja_ne_vrne_napake(client):
    r = client.get("/listings", params={"sort": "x" * 500})
    assert r.status_code == 200


def test_pocisti_prikazan_pri_razvrscanju(client):
    r = client.get("/listings", params={"sort": "km_padajoce"})
    assert 'href="/listings">Počisti' in r.text


def test_pocisti_ni_prikazan_pri_privzetem_razvrscanju(client):
    r = client.get("/listings")
    assert "Počisti" not in r.text


def test_razvrscanje_ne_prikaze_neaktivnih(client, db):
    prodajalec = ustvari_uporabnika(db, "prodajalec@avtotrg.si", role="seller")
    ustvari_oglas(db, prodajalec, model="Aktiven", cena=10000)
    ustvari_oglas(db, prodajalec, model="Prodan", cena=5000, status="prodan")
    r = client.get("/listings", params={"sort": "cena_narascajoce"})
    assert "Aktiven" in r.text
    assert "Prodan" not in r.text
