"""Flight search wrapper: get minimum price for a route and dates."""
from __future__ import annotations

from datetime import date

import requests

from app.amadeus_client import AmadeusClient


def search_flight_offers(
    client: AmadeusClient,
    origin_iata: str,
    destination_iata: str,
    outbound_date: date,
    return_date: date,
    adults: int = 1,
) -> tuple[float | None, int]:
    """
    Call Amadeus Flight Offers Search for round-trip and return
    (min_price, num_offers). Returns (None, 0) if no offers or API returns 400/404.
    """
    path = "/v2/shopping/flight-offers"
    params = {
        "originLocationCode": origin_iata,
        "destinationLocationCode": destination_iata,
        "departureDate": outbound_date.isoformat(),
        "returnDate": return_date.isoformat(),
        "adults": str(adults),
    }
    try:
        data = client._get(path, params)
    except requests.exceptions.HTTPError as e:
        if e.response is not None and e.response.status_code in (400, 404):
            return None, 0
        raise
    offers = data.get("data", [])
    if not offers:
        return None, 0
    prices: list[float] = []
    for offer in offers:
        price_obj = offer.get("price") or {}
        total = price_obj.get("grandTotal")
        if total is not None:
            try:
                prices.append(float(total))
            except (TypeError, ValueError):
                continue
    return (min(prices), len(offers)) if prices else (None, len(offers))
