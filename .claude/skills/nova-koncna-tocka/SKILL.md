---
name: nova-koncna-tocka
description: Uporabi, ko dodajaš novo stran, obrazec ali JSON API končno točko v AvtoTrg (FastAPI router + Jinja2 predloga). Opisuje, kateri router izbrati, zaščito z vlogami, vzorec POST-redirect in povezavo s predlogo.
---

# Nova končna točka ali stran

## 1. Izberi router

| Kdo uporablja | Datoteka |
|---|---|
| vsi (tudi neprijavljeni) | `backend/routers/public.py` |
| kupec | `backend/routers/buyer.py` |
| prodajalec | `backend/routers/seller.py` (prefix `/seller`) |
| admin | `backend/routers/admin.py` |
| prijava, registracija | `backend/routers/auth.py` |

## 2. Zaščita

- Prijavljen uporabnik z vlogo: `user: User = Depends(require_role("seller"))`.
- Lastništvo preveri ročno: `if listing is None or listing.seller_id != user.id: raise HTTPException(404, ...)`.
- 401 aplikacija sama preusmeri na `/auth/login`.

## 3. GET stran (HTML)

```python
@router.get("/pot")
def ime_strani(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(request, "predloga.html", {**ctx(request, db), "podatki": ...})
```

- `ctx(request, db)` doda `user` in `messages` (flash).
- Predloga razširi `base.html`: `{% extends "base.html" %}`.

## 4. POST obrazec

- Parametri prek `Form("")`, nato `.strip()`.
- Validacija v pomožni funkciji v `backend/settings.py` (vrne besedilo napake ali `None`).
- Ob napaki: `flash(request, "...", "error")` in `RedirectResponse(..., status_code=303)`.
- Ob uspehu: `db.commit()`, `flash(request, "...", "success")`, preusmeritev s 303.

## 5. JSON API

- Pot začne z `/api/`, vrne `dict` (FastAPI ga pretvori v JSON).
- Parametre omeji s `Query(..., ge=, le=, max_length=)`.

## 6. Query parametri za filtre in razvrščanje

- Dovoljene vrednosti zapiši kot konstanto v `settings.py` in neznane vrednosti prezri.
- Pri paginaciji uporabi `request.url.include_query_params(page=...)`, da se filtri ohranijo.

## 7. Zaključek

1. Dodaj teste (skill `pisanje-testov`).
2. Zaženi `ruff check .`, `djlint frontend/templates --lint`, `pytest`.
3. Ne spreminjaj `schema.sql` brez potrditve uporabnika.