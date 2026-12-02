"""MCP strežnik za AvtoTrg: orodja za kupca prek JSON API (US-17)."""

import os
from pathlib import Path
from typing import Annotated, Any, Literal

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

PRIVZETI_URL = "http://127.0.0.1:8000"
PODATKOVNI_MODEL = Path(__file__).resolve().parent.parent / "docs" / "03-podatkovni-model.md"

BRANJE = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
PISANJE = ToolAnnotations(
    readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False
)

mcp = FastMCP("avtotrg")


def _sporocilo_napake(odgovor: httpx.Response) -> str:
    try:
        detail = odgovor.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    if isinstance(detail, list):
        deli = []
        for napaka in detail:
            polje = ".".join(str(d) for d in napaka.get("loc", []) if d != "body")
            deli.append(f"{polje}: {napaka.get('msg', '')}" if polje else napaka.get("msg", ""))
        detail = "; ".join(deli)
    if not detail:
        detail = odgovor.reason_phrase or "neznana napaka"
    return f"AvtoTrg je vrnil napako {odgovor.status_code}: {detail}"


class OdjemalecAvtoTrg:
    """HTTP odjemalec, ki hrani piškotek seje in se po potrebi znova prijavi."""

    def __init__(self, url: str, transport: httpx.AsyncBaseTransport | None = None):
        self.url = url.rstrip("/")
        self._http = httpx.AsyncClient(
            base_url=self.url, timeout=10.0, follow_redirects=False, transport=transport
        )
        self._prijavljen = False

    async def _poslji(self, metoda: str, pot: str, **kwargs: Any) -> httpx.Response:
        try:
            return await self._http.request(metoda, pot, **kwargs)
        except httpx.HTTPError as napaka:
            raise ToolError(f"AvtoTrg ni dosegljiv na {self.url}: {napaka}") from napaka

    async def prijava(self) -> None:
        email = os.environ.get("AVTOTRG_EMAIL", "").strip()
        geslo = os.environ.get("AVTOTRG_GESLO", "")
        if not email or not geslo:
            raise ToolError("Nastavite okoljski spremenljivki AVTOTRG_EMAIL in AVTOTRG_GESLO.")
        self._http.cookies.clear()
        odgovor = await self._poslji(
            "POST", "/auth/login", data={"email": email, "password": geslo}
        )
        if odgovor.status_code != 303 or odgovor.headers.get("location") != "/":
            raise ToolError(
                "Prijava v AvtoTrg ni uspela: napačna e-pošta ali geslo ali blokiran račun."
            )
        self._prijavljen = True

    async def zahtevek(self, metoda: str, pot: str, *, prijava: bool = False, **kwargs: Any) -> Any:
        if prijava and not self._prijavljen:
            await self.prijava()
        odgovor = await self._poslji(metoda, pot, **kwargs)
        if prijava and odgovor.status_code == 401:
            self._prijavljen = False
            await self.prijava()
            odgovor = await self._poslji(metoda, pot, **kwargs)
        if odgovor.is_error:
            raise ToolError(_sporocilo_napake(odgovor))
        try:
            return odgovor.json()
        except ValueError as napaka:
            raise ToolError("AvtoTrg ni vrnil veljavnega JSON odgovora.") from napaka


_odjemalec: OdjemalecAvtoTrg | None = None


def odjemalec() -> OdjemalecAvtoTrg:
    global _odjemalec
    if _odjemalec is None:
        _odjemalec = OdjemalecAvtoTrg(os.environ.get("AVTOTRG_URL") or PRIVZETI_URL)
    return _odjemalec


@mcp.tool(annotations=BRANJE)
async def isci_oglase(
    znamka: Annotated[
        str | None,
        Field(
            description="Točna znamka avtomobila, npr. 'Škoda'. Prazno = vse znamke.", max_length=50
        ),
    ] = None,
    limit: Annotated[int, Field(description="Največ oglasov v odgovoru (1-50).", ge=1, le=50)] = 10,
) -> dict[str, Any]:
    """Poišče aktivne oglase rabljenih avtomobilov na AvtoTrgu, od najnovejšega naprej.

    Vrne {"count", "total", "listings"}; vsak oglas ima id, znamko, model, letnik,
    kilometre, gorivo, menjalnik, ceno v EUR in prodajalca. Ne zahteva prijave.
    """
    parametri: dict[str, Any] = {"limit": limit}
    if znamka and znamka.strip():
        parametri["make"] = znamka.strip()
    return await odjemalec().zahtevek("GET", "/api/listings", params=parametri)


@mcp.tool(annotations=BRANJE)
async def podrobnosti_oglasa(
    listing_id: Annotated[int, Field(description="ID oglasa (iz isci_oglase).", ge=1)],
) -> dict[str, Any]:
    """Vrne podrobnosti enega oglasa: vsa polja iz iskanja ter opis, seller_id in updated_at.

    Deluje za oglase v statusu aktivni, rezerviran in prodan. Ne zahteva prijave.
    """
    return await odjemalec().zahtevek("GET", f"/api/listings/{listing_id}")


@mcp.tool(annotations=BRANJE)
async def moje_ponudbe(
    status: Annotated[
        Literal["pending", "accepted", "rejected", "withdrawn"] | None,
        Field(description="Neobvezen filter po statusu ponudbe."),
    ] = None,
) -> dict[str, Any]:
    """Vrne ponudbe prijavljenega kupca (uporabnik iz AVTOTRG_EMAIL), od najnovejše naprej.

    Odgovor je {"count", "offers"}; vsaka ponudba ima znesek, sporočilo, status
    (pending, accepted, rejected, withdrawn) in kratek povzetek oglasa.
    """
    parametri = {"status": status} if status else None
    return await odjemalec().zahtevek("GET", "/api/offers", prijava=True, params=parametri)


@mcp.tool(annotations=PISANJE)
async def oddaj_ponudbo(
    listing_id: Annotated[int, Field(description="ID aktivnega oglasa.", ge=1)],
    znesek_eur: Annotated[float, Field(description="Ponujeni znesek v EUR, večji od 0.", gt=0)],
    sporocilo: Annotated[
        str | None, Field(description="Neobvezno sporočilo prodajalcu.", max_length=2000)
    ] = None,
) -> dict[str, Any]:
    """Odda novo ponudbo v imenu prijavljenega kupca na izbrani oglas (PIŠE v bazo).

    Ponudba dobi status pending. Oglas mora biti aktiven, ne sme biti kupčev lasten in
    kupec na njem ne sme že imeti ponudbe v čakanju. Vrne ustvarjeno ponudbo.
    """
    telo: dict[str, Any] = {"amount_eur": znesek_eur}
    if sporocilo and sporocilo.strip():
        telo["message"] = sporocilo.strip()
    return await odjemalec().zahtevek(
        "POST", f"/api/listings/{listing_id}/offers", prijava=True, json=telo
    )


@mcp.resource(
    "avtotrg://podatkovni-model",
    name="podatkovni-model",
    description="Tabele users, listings, offers, njihova polja, statusi in omejitve.",
    mime_type="text/markdown",
)
def podatkovni_model() -> str:
    try:
        vsebina = PODATKOVNI_MODEL.read_text(encoding="utf-8")
    except OSError as napaka:
        raise ValueError(f"Datoteke {PODATKOVNI_MODEL.name} ni mogoče prebrati.") from napaka
    uvod = (
        "Entitete in tabele: User = users, Listing = listings, Offer = offers.\n"
        "Statusi oglasa: aktivni, rezerviran, prodan, blokiran.\n"
        "Statusi ponudbe: pending, accepted, rejected, withdrawn.\n\n"
    )
    return uvod + vsebina


if __name__ == "__main__":
    mcp.run()
