"""FastAPI router the backend mounts: app.include_router(hissa_packets.api.router)."""
from fastapi import APIRouter, Response

from .lendability import LendabilityCard, LendabilityInput, build_card, card_pdf

router = APIRouter(prefix="/lendability", tags=["lendability"])


@router.post("/card", response_model=LendabilityCard)
def card(body: LendabilityInput) -> LendabilityCard:
    return build_card(body)


@router.post("/card.pdf")
def card_pdf_route(body: LendabilityInput) -> Response:
    pdf, _ = card_pdf(build_card(body))
    return Response(pdf, media_type="application/pdf")
