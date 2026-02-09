"""Lead-time and day-of-week analysis for optimal booking."""
from __future__ import annotations

from datetime import date, timedelta
from typing import NamedTuple

from app.amadeus_client import AmadeusClient
from app.flight_search import search_flight_offers


# Weeks from today to use for lead-time analysis
LEAD_TIME_WEEKS = (2, 4, 6, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48, 52)


class LeadTimeResult(NamedTuple):
    weeks_out: int
    outbound_date: date
    return_date: date
    min_price: float | None
    num_offers: int


class DayOfWeekResult(NamedTuple):
    weekday: str  # e.g. "Monday"
    outbound_date: date
    return_date: date
    min_price: float | None
    num_offers: int


def run_lead_time_analysis(
    client: AmadeusClient,
    origin_iata: str,
    destination_iata: str,
    trip_days: int,
) -> list[LeadTimeResult]:
    """
    For the route, get min price when departing in 2, 4, 6, 8, 12 weeks.
    Return list of (weeks_out, outbound_date, return_date, min_price, num_offers).
    """
    today = date.today()
    results: list[LeadTimeResult] = []
    for weeks in LEAD_TIME_WEEKS:
        outbound = today + timedelta(weeks=weeks)
        return_d = outbound + timedelta(days=trip_days)
        min_price, num_offers = search_flight_offers(
            client, origin_iata, destination_iata, outbound, return_d
        )
        results.append(
            LeadTimeResult(
                weeks_out=weeks,
                outbound_date=outbound,
                return_date=return_d,
                min_price=min_price,
                num_offers=num_offers,
            )
        )
    return results


def run_day_of_week_analysis(
    client: AmadeusClient,
    origin_iata: str,
    destination_iata: str,
    reference_outbound: date,
    trip_days: int,
) -> list[DayOfWeekResult]:
    """
    For 7 days starting at reference_outbound, get min price each day.
    Returns list of (weekday, outbound_date, return_date, min_price, num_offers).
    """
    weekday_names = [
        "Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday",
    ]
    results: list[DayOfWeekResult] = []
    for i in range(7):
        outbound = reference_outbound + timedelta(days=i)
        return_d = outbound + timedelta(days=trip_days)
        min_price, num_offers = search_flight_offers(
            client, origin_iata, destination_iata, outbound, return_d
        )
        weekday = weekday_names[outbound.weekday()]
        results.append(
            DayOfWeekResult(
                weekday=weekday,
                outbound_date=outbound,
                return_date=return_d,
                min_price=min_price,
                num_offers=num_offers,
            )
        )
    return results


def recommend_lead_time(results: list[LeadTimeResult]) -> str:
    """Suggest booking lead time from snapshot (e.g. '4–6 weeks')."""
    with_price = [(r.weeks_out, r.min_price) for r in results if r.min_price is not None]
    if not with_price:
        return "Not enough price data to recommend a lead time."
    best_weeks = min(with_price, key=lambda x: x[1])[0]
    # Suggest a small range around best
    if best_weeks <= 2:
        return "1–2 weeks before departure"
    if best_weeks <= 4:
        return "2–4 weeks before departure"
    if best_weeks <= 6:
        return "4–6 weeks before departure"
    if best_weeks <= 8:
        return "6–8 weeks before departure"
    return "8–12 weeks before departure"


def recommend_weekdays(results: list[DayOfWeekResult]) -> list[str]:
    """Return weekdays with lowest min price (may be more than one)."""
    with_price = [(r.weekday, r.min_price) for r in results if r.min_price is not None]
    if not with_price:
        return []
    best_price = min(p for _, p in with_price)
    return [wd for wd, p in with_price if p == best_price]
