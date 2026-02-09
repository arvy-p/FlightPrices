"""CLI for optimal flight booking analysis."""
from __future__ import annotations

from datetime import datetime

import click

from app.amadeus_client import AmadeusClient, AmadeusClientError
from app.analysis import (
    run_day_of_week_analysis,
    run_lead_time_analysis,
    recommend_lead_time,
    recommend_weekdays,
)


@click.group()
def main() -> None:
    """Optimal flight booking time and day-of-week analyzer."""
    pass


@main.command("analyze")
@click.option(
    "--from",
    "from_airport",
    required=True,
    help="Departing airport or city name (e.g. 'London Heathrow', 'JFK').",
)
@click.option(
    "--to",
    "to_airport",
    required=True,
    help="Return airport or city name (e.g. 'New York JFK', 'Heathrow').",
)
@click.option(
    "--outbound",
    "outbound_str",
    required=True,
    help="Intended outbound date (YYYY-MM-DD).",
)
@click.option(
    "--return-date",
    "return_date_str",
    required=True,
    help="Intended return date (YYYY-MM-DD).",
)
@click.option(
    "--trip-days",
    type=int,
    default=None,
    help="If set, use this many days for return leg instead of outbound–return span (optional).",
)
@click.option(
    "--json",
    "output_json",
    is_flag=True,
    help="Output raw results as JSON.",
)
def analyze(
    from_airport: str,
    to_airport: str,
    outbound_str: str,
    return_date_str: str,
    trip_days: int | None,
    output_json: bool,
) -> None:
    """
    Analyze optimal booking time and best day of week for a round-trip.

    Resolves airport names to IATA codes, then fetches current prices for
    different lead times (2–12 weeks) and for 7 consecutive days around your
    outbound date. Recommendations are snapshot-based (current prices only).
    """
    try:
        outbound = datetime.strptime(outbound_str, "%Y-%m-%d").date()
    except ValueError:
        raise click.BadParameter("Outbound date must be YYYY-MM-DD.")
    try:
        return_date = datetime.strptime(return_date_str, "%Y-%m-%d").date()
    except ValueError:
        raise click.BadParameter("Return date must be YYYY-MM-DD.")
    if return_date <= outbound:
        raise click.BadParameter("Return date must be after outbound date.")
    trip_days_val = trip_days if trip_days is not None else (return_date - outbound).days

    client = AmadeusClient()
    try:
        origin_iata = client.airport_name_to_iata(from_airport)
        destination_iata = client.airport_name_to_iata(to_airport)
    except AmadeusClientError as e:
        raise click.ClickException(str(e))

    click.echo(f"Route: {origin_iata} ↔ {destination_iata} (trip length: {trip_days_val} days)")
    click.echo("Fetching prices for lead-time analysis (2, 4, 6, 8, 12 ...52 weeks out)...")
    lead_results = run_lead_time_analysis(client, origin_iata, destination_iata, trip_days_val)
    click.echo("Fetching prices for day-of-week analysis (7 days from your outbound date)...")
    dow_results = run_day_of_week_analysis(
        client, origin_iata, destination_iata, outbound, trip_days_val
    )

    if output_json:
        import json
        out = {
            "route": {"origin": origin_iata, "destination": destination_iata},
            "trip_days": trip_days_val,
            "lead_time": [
                {
                    "weeks_out": r.weeks_out,
                    "outbound_date": r.outbound_date.isoformat(),
                    "return_date": r.return_date.isoformat(),
                    "min_price": r.min_price,
                    "num_offers": r.num_offers,
                }
                for r in lead_results
            ],
            "day_of_week": [
                {
                    "weekday": r.weekday,
                    "outbound_date": r.outbound_date.isoformat(),
                    "return_date": r.return_date.isoformat(),
                    "min_price": r.min_price,
                    "num_offers": r.num_offers,
                }
                for r in dow_results
            ],
        }
        click.echo(json.dumps(out, indent=2))
        return

    # Text summary
    click.echo("")
    click.echo("--- Lead time (weeks before departure) vs min price ---")
    for r in lead_results:
        price_str = f"{r.min_price:.2f}" if r.min_price is not None else "N/A"
        click.echo(f"  {r.weeks_out} weeks: {price_str}  (outbound {r.outbound_date})")
    click.echo("")
    click.echo("--- Day of week vs min price ---")
    for r in dow_results:
        price_str = f"{r.min_price:.2f}" if r.min_price is not None else "N/A"
        click.echo(f"  {r.weekday}: {price_str}  (outbound {r.outbound_date})")
    click.echo("")
    click.echo("--- Recommendations ---")
    click.echo(f"  When to book: {recommend_lead_time(lead_results)}")
    best_days = recommend_weekdays(dow_results)
    if best_days:
        click.echo(f"  Cheapest weekday(s) in this snapshot: {', '.join(best_days)}")
    else:
        click.echo("  Cheapest weekday: Not enough data.")
    click.echo("")
    click.echo("(Recommendations are based on current prices only, not historical data.)")


if __name__ == "__main__":
    main()
