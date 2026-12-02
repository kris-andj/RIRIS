"""Kupčeve poti: oddaja ponudbe, pregled in umik."""

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, StrictFloat, StrictInt, StrictStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import ctx, flash, require_role
from ..models import Listing, Offer, User
from ..settings import OFFER_STATUSES, get_db, now_utc, parse_money, templates

router = APIRouter()


class NapakaPonudbe(Exception):
    def __init__(self, koda: int, sporocilo: str):
        super().__init__(sporocilo)
        self.koda = koda
        self.sporocilo = sporocilo


class PonudbaVnos(BaseModel):
    amount_eur: StrictInt | StrictFloat | StrictStr
    message: StrictStr | None = None


def _oddaj_ponudbo(
    db: Session, listing_id: int, kupec: User, znesek: str, sporocilo: str | None
) -> Offer:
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

    obstojeca = db.scalar(
        select(Offer).where(
            Offer.listing_id == oglas.id,
            Offer.buyer_id == kupec.id,
            Offer.status == "pending",
        )
    )
    if obstojeca:
        raise NapakaPonudbe(409, "Že imate ponudbo v čakanju na tem oglasu.")

    ponudba = Offer(
        listing_id=oglas.id,
        buyer_id=kupec.id,
        amount_eur=amount,
        message=(sporocilo or "").strip() or None,
        status="pending",
        created_at=now_utc(),
    )
    db.add(ponudba)
    db.commit()
    return ponudba


def _moje_ponudbe(db: Session, kupec: User, status: str = "") -> list[Offer]:
    stmt = select(Offer).where(Offer.buyer_id == kupec.id)
    if status:
        stmt = stmt.where(Offer.status == status)
    return list(db.scalars(stmt.order_by(Offer.created_at.desc(), Offer.id.desc())).all())


def _ponudba_v_slovar(ponudba: Offer) -> dict:
    oglas = ponudba.listing
    return {
        "id": ponudba.id,
        "listing_id": ponudba.listing_id,
        "listing": {
            "id": oglas.id,
            "make": oglas.make,
            "model": oglas.model,
            "year": oglas.year,
            "price_eur": float(oglas.price_eur),
            "status": oglas.status,
        },
        "amount_eur": float(ponudba.amount_eur),
        "message": ponudba.message,
        "status": ponudba.status,
        "created_at": ponudba.created_at.isoformat(),
        "decided_at": ponudba.decided_at.isoformat() if ponudba.decided_at else None,
    }


@router.post("/listings/{listing_id}/offers")
async def submit_offer(
    request: Request,
    listing_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("buyer")),
    amount_eur: str = Form(""),
    message: str = Form(""),
):
    try:
        _oddaj_ponudbo(db, listing_id, user, amount_eur, message)
    except NapakaPonudbe as napaka:
        flash(request, napaka.sporocilo, "error")
        return RedirectResponse(f"/listings/{listing_id}", status_code=303)
    flash(request, "Ponudba oddana. Spremljate jo lahko v svojih ponudbah.", "success")
    return RedirectResponse("/buyer/offers", status_code=303)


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
        raise HTTPException(napaka.koda, napaka.sporocilo) from None
    return _ponudba_v_slovar(ponudba)


@router.get("/buyer/dashboard")
def buyer_dashboard(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("buyer")),
):
    recent = db.scalars(
        select(Offer).where(Offer.buyer_id == user.id).order_by(Offer.created_at.desc()).limit(10)
    ).all()
    counts = {
        "pending": db.scalar(
            select(func.count())
            .select_from(Offer)
            .where(Offer.buyer_id == user.id, Offer.status == "pending")
        )
        or 0,
        "accepted": db.scalar(
            select(func.count())
            .select_from(Offer)
            .where(Offer.buyer_id == user.id, Offer.status == "accepted")
        )
        or 0,
    }
    return templates.TemplateResponse(
        request,
        "buyer_dashboard.html",
        {**ctx(request, db), "recent": recent, "counts": counts},
    )


@router.get("/buyer/offers")
def buyer_offers(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("buyer")),
    status: str = Query("", max_length=20),
):
    offers = _moje_ponudbe(db, user, status if status in OFFER_STATUSES else "")
    return templates.TemplateResponse(
        request,
        "buyer_offers.html",
        {**ctx(request, db), "offers": offers, "status_filter": status, "statuses": OFFER_STATUSES},
    )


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


@router.post("/offers/{offer_id}/withdraw")
async def withdraw_offer(
    request: Request,
    offer_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("buyer")),
):
    offer = db.get(Offer, offer_id)
    if offer is None or offer.buyer_id != user.id:
        raise HTTPException(404, "Ponudba ne obstaja.")
    if offer.status != "pending":
        flash(request, "Ponudbe ni več mogoče umakniti.", "error")
        return RedirectResponse("/buyer/offers", status_code=303)
    offer.status = "withdrawn"
    offer.decided_at = now_utc()
    db.commit()
    flash(request, "Ponudba umaknjena.", "success")
    return RedirectResponse("/buyer/offers", status_code=303)
