# this file (README.md) was created using AI for ease of use and readability

# Price Monitor

Tracks product prices from any website, stores history in SQLite, and generates trend charts. Set it up with a cron job and always know when prices drop.

## What It Does

- Scrapes prices from any website using CSS selectors
- Stores every price point in a local SQLite database
- Generates line charts showing price trends over time
- Highlights lowest and highest prices on the chart
- Exports full history to CSV

## Quick Start

```bash
pip install -r requirements.txt

# generate 30 days of demo data to see it in action
python monitor.py demo

# view price history
python monitor.py history

# generate chart
python monitor.py chart
```

## Scraping Real Prices

Edit `config.json` with your targets:

```json
{
  "targets": [
    {
      "name": "MacBook Air M3",
      "url": "https://www.amazon.com/dp/B0CX23V2ZK",
      "selector": ".a-price .a-offscreen",
      "source": "amazon.com",
      "currency": "USD"
    }
  ]
}
```

Then run:

```bash
python monitor.py scrape
```

Automate with cron (every 6 hours):

```bash
0 */6 * * * cd /path/to/price-monitor && python monitor.py scrape
```

## Commands

| Command | What it does |
|---------|-------------|
| `scrape` | Fetch current prices from all configured targets |
| `demo` | Generate 30 days of sample data |
| `history` | Print price history table |
| `history --product "MacBook"` | Filter history by product |
| `chart` | Generate `price_chart.png` with trend lines |
| `chart --product "MacBook"` | Chart for one product |
| `chart --days 7` | Last 7 days only |
| `export` | Save history to `price_history.csv` |

## Sample Chart

![Price Chart](price_chart.png)

## File Structure

```
price-monitor/
├── monitor.py          # main script (scraper + db + charts)
├── config.json         # scraping targets
├── requirements.txt
├── prices.db           # auto-created SQLite database
├── price_chart.png     # generated chart
└── README.md
```
