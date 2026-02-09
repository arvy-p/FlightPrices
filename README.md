# FlightPrices

Find the **optimal time to book** a flight (how far in advance) and whether a **particular day of the week** tends to be cheaper for your route. You provide departing and returning airport names and your intended travel dates; the tool uses current price data to suggest when to book and which weekday to fly.

## What you need

- **Python 3.10+**
- **Amadeus API credentials** (free tier available)

## Setup

1. **Get Amadeus API keys**
   - Go to [Amadeus for Developers](https://developers.amadeus.com/).
   - Register and create an app in your workspace to get an **API Key** and **API Secret**.
   - The test environment uses cached data and is free; production uses live data and has a monthly free quota.

2. **Clone and install**
   ```bash
   cd FlightPrices
   pip install -r requirements.txt
   ```

3. **Configure credentials**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set:
   - `AMADEUS_API_KEY=your_api_key_here`
   - `AMADEUS_API_SECRET=your_api_secret_here`

## Usage

Run the analyzer from the project root (so that `app` is importable and `.env` is found):

```bash
python -m app analyze --from "London Heathrow" --to "New York JFK" --outbound 2025-03-15 --return-date 2025-03-22
```

- **`--from`**: Departing airport or city name (e.g. `"Heathrow"`, `"JFK"`, `"Paris"`).
- **`--to`**: Return airport or city name.
- **`--outbound`**: Intended outbound date (`YYYY-MM-DD`).
- **`--return-date`**: Intended return date (`YYYY-MM-DD`).

Optional:

- **`--trip-days N`**: Use a fixed trip length of `N` days instead of the span between outbound and return (useful if you only care about lead-time and day-of-week, not exact dates).
- **`--json`**: Print raw results as JSON (lead-time and day-of-week tables) instead of the text summary.

Example with JSON output:

```bash
python -m app analyze --from "LHR" --to "JFK" --outbound 2025-04-01 --return-date 2025-04-08 --json
```

## Reference: airport names for --from / --to

These names and IATA codes are recognised by Amadeus; use either in `--from` and `--to`.

**Melbourne Tullamarine**

- **Name:** Melbourne Airport / Melbourne Tullamarine  
- **IATA:** MEL  
- **Example:** `--from "Melbourne"` or `--to "MEL"`

**South Indian international airports**

| Airport | IATA | Suggested name for CLI |
|--------|------|------------------------|
| Chennai International | MAA | Chennai or MAA |
| Kempegowda, Bengaluru | BLR | Bangalore or BLR |
| Rajiv Gandhi, Hyderabad | HYD | Hyderabad or HYD |
| Cochin, Kochi | COK | Kochi or COK |
| Thiruvananthapuram | TRV | Thiruvananthapuram or TRV |
| Coimbatore | CJB | Coimbatore or CJB |
| Calicut, Kozhikode | CCJ | Calicut or CCJ |
| Mangalore | IXE | Mangalore or IXE |
| Tiruchirappalli | TRZ | Tiruchirappalli or TRZ |
| Goa (Dabolim) | GOI | Goa or GOI |

## How to interpret the results

- **When to book**: The tool queries current prices for the same round-trip at 2, 4, 6, 8, and 12 weeks before departure. It recommends a **lead-time range** (e.g. “4–6 weeks before departure”) where the **current** snapshot showed the lowest price. This is not based on historical data; it reflects only today’s view of future departures.

- **Best day of week**: It queries 7 consecutive days starting from your outbound date and compares the minimum price for each day. It then suggests the **weekday(s)** that were cheapest in that snapshot. Again, this is a snapshot of current prices, not a long-term average.

- **Recommendations are snapshot-based**: “Optimal” here means “best in the set of options we just queried right now.” For truly historical optimal lead time (e.g. “prices usually lowest 6 weeks out over the past year”), you would need to run the tool regularly and store results over time; that is not part of this version.

## Project layout

- `app/config.py` – Loads `.env` (Amadeus key/secret and optional base URL).
- `app/amadeus_client.py` – OAuth2 and Airport/City Search (name → IATA).
- `app/flight_search.py` – Flight Offers Search wrapper (min price for route + dates).
- `app/analysis.py` – Lead-time (2/4/6/8/12 weeks) and day-of-week analysis and recommendations.
- `app/cli.py` – `analyze` command; `app/__main__.py` allows `python -m app analyze ...`.
