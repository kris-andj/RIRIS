"""Javni pogledi: seznam oglasov, detajl, profil prodajalca, JSON API."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..auth import ctx, get_current_user
from ..models import Listing, Offer, User
from ..settings import (
    FUELS,
    MOZNOSTI_RAZVRSCANJA,
    PER_PAGE,
    PRIVZETO_RAZVRSCANJE,
    get_db,
    parse_money,
    preveri_razvrscanje,
    templates,
)

router = APIRouter()


def _vrstni_red(sort: str):
    _, ime_stolpca, smer = MOZNOSTI_RAZVRSCANJA[sort]
    stolpec = getattr(Listing, ime_stolpca)
    return (stolpec.asc() if smer == "asc" else stolpec.desc(), Listing.id.desc())


@router.get("/", include_in_schema=False)
def index():
    return RedirectResponse("/listings", status_code=303)


@router.get("/listings")
def list_listings(
    request: Request,
    db: Session = Depends(get_db),
    q: str = Query("", max_length=60),
    fuel: str = Query("", max_length=20),
    min_price: str = Query(""),
    max_price: str = Query(""),
    page: int = Query(1, ge=1),
    sort: str = Query(""),
):
    sort = preveri_razvrscanje(sort)
    stmt = select(Listing).where(Listing.status == "aktivni")
    if q:
        stmt = stmt.where(or_(Listing.make.ilike(f"%{q}%"), Listing.model.ilike(f"%{q}%")))
    if fuel and fuel in FUELS:
        stmt = stmt.where(Listing.fuel == fuel)
    min_p = parse_money(min_price) if min_price else None
    if min_p is not None:
        stmt = stmt.where(Listing.price_eur >= min_p)
    max_p = parse_money(max_price) if max_price else None
    if max_p is not None:
        stmt = stmt.where(Listing.price_eur <= max_p)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    last_page = max(1, -(-total // PER_PAGE))
    page = min(page, last_page)

    listings = db.scalars(
        stmt.order_by(*_vrstni_red(sort)).offset((page - 1) * PER_PAGE).limit(PER_PAGE)
    ).all()

    prev_url = str(request.url.include_query_params(page=page - 1)) if page > 1 else None
    next_url = str(request.url.include_query_params(page=page + 1)) if page < last_page else None

    return templates.TemplateResponse(
        request,
        "listings.html",
        {
            **ctx(request, db),
            "listings": listings,
            "q": q,
            "fuel": fuel,
            "min_price": min_price,
            "max_price": max_price,
            "page": page,
            "last_page": last_page,
            "total": total,
            "prev_url": prev_url,
            "next_url": next_url,
            "fuels": FUELS,
            "sort": sort,
            "moznosti_razvrscanja": MOZNOSTI_RAZVRSCANJA,
            "privzeto_razvrscanje": PRIVZETO_RAZVRSCANJE,
        },
    )


@router.get("/listings/{listing_id}")
def show_listing(request: Request, listing_id: int, db: Session = Depends(get_db)):
    listing = db.get(Listing, listing_id)
    if listing is None or listing.status == "blokiran":
        raise HTTPException(404, "Oglas ne obstaja.")

    user = get_current_user(request, db)
    my_offer = None
    if user and user.role == "buyer":
        my_offer = db.scalar(
            select(Offer).where(
                Offer.listing_id == listing.id,
                Offer.buyer_id == user.id,
                Offer.status == "pending",
            )
        )
    return templates.TemplateResponse(
        request,
        "listing_detail.html",
        {**ctx(request, db), "listing": listing, "my_offer": my_offer},
    )


@router.get("/sellers/{seller_id}")
def show_seller(request: Request, seller_id: int, db: Session = Depends(get_db)):
    seller = db.get(User, seller_id)
    if seller is None or seller.role != "seller" or seller.is_blocked:
        raise HTTPException(404, "Prodajalec ne obstaja.")
    listings = db.scalars(
        select(Listing)
        .where(Listing.seller_id == seller.id, Listing.status == "aktivni")
        .order_by(Listing.created_at.desc())
    ).all()
    return templates.TemplateResponse(
        request,
        "seller_public.html",
        {**ctx(request, db), "seller": seller, "listings": listings},
    )


def _oglas_v_slovar(oglas: Listing) -> dict:
    return {
        "id": oglas.id,
        "make": oglas.make,
        "model": oglas.model,
        "year": oglas.year,
        "mileage_km": oglas.mileage_km,
        "fuel": oglas.fuel,
        "transmission": oglas.transmission,
        "price_eur": float(oglas.price_eur),
        "status": oglas.status,
        "seller": oglas.seller.full_name,
        "created_at": oglas.created_at.isoformat(),
    }


@router.get("/api/listings")
def api_listings(
    db: Session = Depends(get_db),
    make: str = Query("", max_length=50),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    stmt = select(Listing).where(Listing.status == "aktivni")
    if make:
        stmt = stmt.where(Listing.make == make)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    listings = db.scalars(
        stmt.order_by(Listing.created_at.desc(), Listing.id.desc()).offset(offset).limit(limit)
    ).all()
    return {
        "count": len(listings),
        "total": total,
        "listings": [_oglas_v_slovar(oglas) for oglas in listings],
    }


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
