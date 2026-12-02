from backend.models import Offer, User

from .conftest import (
    prijava,
    ustvari_oglas,
    ustvari_ponudbo,
    ustvari_uporabnika,
)


def prijavljen_kupec_in_oglas(client, db, status="aktivni"):
    prodajalec = ustvari_uporabnika(db, "prod@test.si", role="seller")
    kupec = ustvari_uporabnika(db, "kupec@test.si")
    oglas = ustvari_oglas(db, prodajalec, status=status)
    prijava(client, "kupec@test.si")
    return kupec, oglas


def oddaj(client, oglas_id, telo):
    return client.post(f"/api/listings/{oglas_id}/offers", json=telo)


def test_api_oglas_vrne_podrobnosti(client, db):
    prodajalec = ustvari_uporabnika(db, "prod@test.si", role="seller")
    oglas = ustvari_oglas(db, prodajalec, make="Škoda", model="Octavia", cena=12990)
    r = client.get(f"/api/listings/{oglas.id}")
    assert r.status_code == 200
    data = r.json()
    assert data["id"] == oglas.id
    assert data["make"] == "Škoda"
    assert data["model"] == "Octavia"
    assert data["price_eur"] == 12990.0
    assert data["seller"] == "prod"
    assert data["seller_id"] == prodajalec.id
    assert data["description"] is None
    assert "updated_at" in data
    assert "email" not in data


def test_api_oglas_dostopen_brez_prijave(client, db):
    prodajalec = ustvari_uporabnika(db, "prod@test.si", role="seller")
    oglas = ustvari_oglas(db, prodajalec)
    assert client.get(f"/api/listings/{oglas.id}").status_code == 200


def test_api_oglas_prodan_je_viden(client, db):
    prodajalec = ustvari_uporabnika(db, "prod@test.si", role="seller")
    oglas = ustvari_oglas(db, prodajalec, status="prodan")
    r = client.get(f"/api/listings/{oglas.id}")
    assert r.status_code == 200
    assert r.json()["status"] == "prodan"


def test_api_oglas_neobstojec_vrne_404(client):
    r = client.get("/api/listings/999")
    assert r.status_code == 404
    assert r.json() == {"detail": "Oglas ne obstaja."}


def test_api_oglas_blokiran_vrne_404(client, db):
    prodajalec = ustvari_uporabnika(db, "prod@test.si", role="seller")
    oglas = ustvari_oglas(db, prodajalec, status="blokiran")
    assert client.get(f"/api/listings/{oglas.id}").status_code == 404


def test_api_seznam_oglasov_ima_enaka_polja(client, db):
    prodajalec = ustvari_uporabnika(db, "prod@test.si", role="seller")
    ustvari_oglas(db, prodajalec)
    oglas = client.get("/api/listings").json()["listings"][0]
    assert set(oglas) == {
        "id",
        "make",
        "model",
        "year",
        "mileage_km",
        "fuel",
        "transmission",
        "price_eur",
        "status",
        "seller",
        "created_at",
    }


def test_api_ponudbe_vrne_moje_od_najnovejse(client, db):
    kupec, oglas = prijavljen_kupec_in_oglas(client, db)
    starejsa = ustvari_ponudbo(db, oglas, kupec, 13000, status="withdrawn")
    novejsa = ustvari_ponudbo(db, oglas, kupec, 14000)
    data = client.get("/api/offers").json()
    assert data["count"] == 2
    assert [p["id"] for p in data["offers"]] == [novejsa.id, starejsa.id]


def test_api_ponudbe_ne_vrne_tujih(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db)
    drugi = ustvari_uporabnika(db, "drugi@test.si")
    ustvari_ponudbo(db, oglas, drugi)
    assert client.get("/api/offers").json()["count"] == 0


def test_api_ponudbe_filter_po_statusu(client, db):
    kupec, oglas = prijavljen_kupec_in_oglas(client, db)
    ustvari_ponudbo(db, oglas, kupec, 13000, status="rejected")
    cakajoca = ustvari_ponudbo(db, oglas, kupec, 14000)
    data = client.get("/api/offers", params={"status": "pending"}).json()
    assert [p["id"] for p in data["offers"]] == [cakajoca.id]


def test_api_ponudbe_neveljaven_status_vrne_422(client, db):
    prijavljen_kupec_in_oglas(client, db)
    r = client.get("/api/offers", params={"status": "neznan"})
    assert r.status_code == 422
    assert r.json() == {"detail": "Neveljaven status ponudbe."}


def test_api_ponudbe_prazen_seznam(client, db):
    prijavljen_kupec_in_oglas(client, db)
    r = client.get("/api/offers")
    assert r.status_code == 200
    assert r.json() == {"count": 0, "offers": []}


def test_api_ponudbe_vsebujejo_podatke_oglasa(client, db):
    kupec, oglas = prijavljen_kupec_in_oglas(client, db)
    ustvari_ponudbo(db, oglas, kupec, 14000)
    ponudba = client.get("/api/offers").json()["offers"][0]
    assert ponudba["listing_id"] == oglas.id
    assert ponudba["listing"]["model"] == "320d"
    assert ponudba["amount_eur"] == 14000.0
    assert ponudba["decided_at"] is None


def test_api_oddaja_ponudbe_uspesna_vrne_201(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db)
    r = oddaj(client, oglas.id, {"amount_eur": 14500, "message": "Pozdravljeni"})
    assert r.status_code == 201
    data = r.json()
    assert data["status"] == "pending"
    assert data["amount_eur"] == 14500.0
    assert data["message"] == "Pozdravljeni"
    assert db.query(Offer).one().id == data["id"]


def test_api_oddaja_ponudbe_sprejme_znesek_kot_niz(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db)
    r = oddaj(client, oglas.id, {"amount_eur": "12.990,50"})
    assert r.status_code == 201
    assert r.json()["amount_eur"] == 12990.5


def test_api_oddaja_ponudbe_neveljaven_znesek_vrne_422(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db)
    r = oddaj(client, oglas.id, {"amount_eur": -10})
    assert r.status_code == 422
    assert r.json() == {"detail": "Znesek mora biti pozitivno število."}


def test_api_oddaja_ponudbe_neberljiv_znesek_vrne_422(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db)
    assert oddaj(client, oglas.id, {"amount_eur": "nan"}).status_code == 422


def test_api_oddaja_ponudbe_manjka_znesek_vrne_422(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db)
    assert oddaj(client, oglas.id, {"message": "Brez zneska"}).status_code == 422


def test_api_oddaja_ponudbe_logicna_vrednost_vrne_422(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db)
    assert oddaj(client, oglas.id, {"amount_eur": True}).status_code == 422


def test_api_oddaja_ponudbe_telo_ni_json_vrne_422(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db)
    r = client.post(
        f"/api/listings/{oglas.id}/offers",
        content="amount_eur=14000",
        headers={"Content-Type": "application/json"},
    )
    assert r.status_code == 422


def test_api_oddaja_ponudbe_prazno_sporocilo_je_null(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db)
    r = oddaj(client, oglas.id, {"amount_eur": 14000, "message": "   "})
    assert r.json()["message"] is None


def test_api_oddaja_ponudbe_blokiran_oglas_vrne_404(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db, status="blokiran")
    r = oddaj(client, oglas.id, {"amount_eur": 14000})
    assert r.status_code == 404
    assert r.json() == {"detail": "Oglas ne obstaja."}


def test_api_oddaja_ponudbe_neobstojec_oglas_vrne_404(client, db):
    prijavljen_kupec_in_oglas(client, db)
    assert oddaj(client, 999, {"amount_eur": 14000}).status_code == 404


def test_api_oddaja_ponudbe_neaktiven_oglas_vrne_409(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db, status="rezerviran")
    r = oddaj(client, oglas.id, {"amount_eur": 14000})
    assert r.status_code == 409
    assert r.json() == {"detail": "Oglas ni več aktiven."}


def test_api_oddaja_ponudbe_lasten_oglas_vrne_403(client, db):
    lastnik = ustvari_uporabnika(db, "lastnik@test.si", role="seller")
    oglas = ustvari_oglas(db, lastnik)
    lastnik.role = "buyer"
    db.commit()
    prijava(client, "lastnik@test.si")
    r = oddaj(client, oglas.id, {"amount_eur": 14000})
    assert r.status_code == 403
    assert r.json() == {"detail": "Ne morete oddati ponudbe na lasten oglas."}


def test_api_oddaja_ponudbe_podvojena_vrne_409(client, db):
    kupec, oglas = prijavljen_kupec_in_oglas(client, db)
    ustvari_ponudbo(db, oglas, kupec)
    r = oddaj(client, oglas.id, {"amount_eur": 15000})
    assert r.status_code == 409
    assert r.json() == {"detail": "Že imate ponudbo v čakanju na tem oglasu."}


def test_api_oddaja_ponudbe_napaka_ne_ustvari_ponudbe(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db, status="prodan")
    oddaj(client, oglas.id, {"amount_eur": 14000})
    assert db.query(Offer).count() == 0


def test_api_oddaja_ponudbe_napaka_ne_pusti_flash_sporocila(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db, status="prodan")
    oddaj(client, oglas.id, {"amount_eur": 14000})
    assert "Oglas ni več aktiven." not in client.get("/buyer/offers").text


def test_api_oddana_ponudba_vidna_na_html_strani(client, db):
    _, oglas = prijavljen_kupec_in_oglas(client, db)
    oddaj(client, oglas.id, {"amount_eur": 14000})
    assert "320d" in client.get("/buyer/offers").text


def test_api_brez_prijave_vrne_401_json(client):
    r = client.get("/api/offers", follow_redirects=False)
    assert r.status_code == 401
    assert "location" not in r.headers
    assert r.headers["content-type"].startswith("application/json")
    assert r.json() == {"detail": "Prijava je obvezna."}


def test_api_brez_prijave_z_neveljavnim_telesom_vrne_401(client):
    r = client.post("/api/listings/1/offers", json={}, follow_redirects=False)
    assert r.status_code == 401


def test_api_blokiran_kupec_vrne_401(client, db):
    prijavljen_kupec_in_oglas(client, db)
    kupec = db.query(User).filter_by(email="kupec@test.si").one()
    kupec.is_blocked = True
    db.commit()
    assert client.get("/api/offers").status_code == 401


def test_api_prodajalec_vrne_403(client, db):
    ustvari_uporabnika(db, "prod@test.si", role="seller")
    prijava(client, "prod@test.si")
    r = client.get("/api/offers")
    assert r.status_code == 403
    assert r.json() == {"detail": "Dostop zavrnjen."}


def test_api_admin_ne_more_oddati_ponudbe(client, db):
    prodajalec = ustvari_uporabnika(db, "prod@test.si", role="seller")
    oglas = ustvari_oglas(db, prodajalec)
    ustvari_uporabnika(db, "admin@test.si", role="admin")
    prijava(client, "admin@test.si")
    assert oddaj(client, oglas.id, {"amount_eur": 14000}).status_code == 403


def test_api_neznana_pot_vrne_json_404(client):
    r = client.get("/api/neobstaja")
    assert r.status_code == 404
    assert r.headers["content-type"].startswith("application/json")


def test_html_brez_prijave_se_preusmeri_na_login(client):
    r = client.get("/buyer/offers", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/auth/login"
