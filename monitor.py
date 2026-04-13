import argparse
import sqlite3
import csv
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import requests
from bs4 import BeautifulSoup
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates


DB_PATH = Path(__file__).parent / "prices.db"
CONFIG_PATH = Path(__file__).parent / "config.json"



def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product TEXT NOT NULL,
            price REAL NOT NULL,
            currency TEXT DEFAULT 'USD',
            source TEXT,
            url TEXT,
            scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    return conn


def save_price(conn, product: str, price: float, currency: str, source: str, url: str):
    conn.execute(
        "INSERT INTO prices (product, price, currency, source, url) VALUES (?, ?, ?, ?, ?)",
        (product, price, currency, source, url),
    )
    conn.commit()


def get_history(conn, product: str = None, days: int = 30) -> list[dict]:
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    if product:
        cur = conn.execute(
            "SELECT product, price, currency, source, scraped_at FROM prices "
            "WHERE product LIKE ? AND scraped_at >= ? ORDER BY scraped_at",
            (f"%{product}%", cutoff),
        )
    else:
        cur = conn.execute(
            "SELECT product, price, currency, source, scraped_at FROM prices "
            "WHERE scraped_at >= ? ORDER BY scraped_at",
            (cutoff,),
        )
    cols = ["product", "price", "currency", "source", "scraped_at"]
    return [dict(zip(cols, row)) for row in cur.fetchall()]



def load_config() -> list[dict]:
    if not CONFIG_PATH.exists():
        print(f"No config.json found. Creating example config...")
        create_example_config()
    with open(CONFIG_PATH) as f:
        return json.load(f)["targets"]


def create_example_config():
    config = {
        "targets": [
            {
                "name": "Example Product",
                "url": "https://example.com/product",
                "selector": ".price",
                "source": "example.com",
                "currency": "USD",
            }
        ]
    }
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2)
    print(f"Created {CONFIG_PATH} — edit it with your target URLs and CSS selectors.")


def scrape_price(target: dict) -> float | None:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    try:
        resp = requests.get(target["url"], headers=headers, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        el = soup.select_one(target["selector"])
        if not el:
            print(f"  Selector '{target['selector']}' not found on {target['url']}")
            return None

        raw = el.get_text(strip=True)
        price_str = "".join(c for c in raw if c.isdigit() or c == ".")
        return float(price_str)

    except requests.RequestException as e:
        print(f"  Request failed for {target['url']}: {e}")
        return None
    except (ValueError, AttributeError) as e:
        print(f"  Could not parse price from {target['url']}: {e}")
        return None


def run_scrape():

    targets = load_config()
    conn = init_db()
    results = []

    print(f"Scraping {len(targets)} target(s)...\n")

    for t in targets:
        name = t["name"]
        print(f"  [{name}] Fetching {t['url']}...")
        price = scrape_price(t)

        if price is not None:
            save_price(conn, name, price, t.get("currency", "USD"), t.get("source", ""), t["url"])
            results.append({"product": name, "price": price})
            print(f"  [{name}] Price: {price} {t.get('currency', 'USD')}")
        else:
            print(f"  [{name}] Failed to get price")

    conn.close()
    print(f"\nDone. Saved {len(results)} price(s) to {DB_PATH}")
    return results




def generate_demo_data():
    import random

    conn = init_db()

    products = {
        "MacBook Air M3": {"base": 1099, "swing": 50, "currency": "USD", "source": "amazon.com"},
        "Sony WH-1000XM5": {"base": 348, "swing": 30, "currency": "USD", "source": "amazon.com"},
        "Samsung 4K Monitor": {"base": 449, "swing": 40, "currency": "USD", "source": "bestbuy.com"},
    }

    now = datetime.now()
    for product, info in products.items():
        price = info["base"]
        for day in range(30, -1, -1):
            ts = (now - timedelta(days=day)).strftime("%Y-%m-%d %H:%M:%S")

            change = random.uniform(-info["swing"] * 0.3, info["swing"] * 0.2)
            if random.random() < 0.1: 
                change = -info["swing"] * random.uniform(0.5, 1.0)
            price = max(info["base"] * 0.8, min(info["base"] * 1.2, price + change))
            price = round(price, 2)

            conn.execute(
                "INSERT INTO prices (product, price, currency, source, url, scraped_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (product, price, info["currency"], info["source"], "https://example.com", ts),
            )

    conn.commit()
    conn.close()
    print(f"Generated 31 days of demo data for {len(products)} products.")



def generate_chart(product_filter: str = None, days: int = 30):

    conn = init_db()
    rows = get_history(conn, product_filter, days)
    conn.close()

    if not rows:
        print("No data to chart.")
        return


    products = {}
    for r in rows:
        products.setdefault(r["product"], []).append(r)

    fig, ax = plt.subplots(figsize=(12, 6))
    colors = ["#2196F3", "#FF5722", "#4CAF50", "#9C27B0", "#FF9800"]

    for i, (name, data) in enumerate(products.items()):
        dates = [datetime.fromisoformat(d["scraped_at"]) for d in data]
        prices = [d["price"] for d in data]
        color = colors[i % len(colors)]

        ax.plot(dates, prices, marker="o", markersize=3, linewidth=2, label=name, color=color)


        min_price = min(prices)
        max_price = max(prices)
        min_idx = prices.index(min_price)
        max_idx = prices.index(max_price)

        ax.annotate(
            f"${min_price:.0f}",
            xy=(dates[min_idx], min_price),
            textcoords="offset points",
            xytext=(0, -15),
            fontsize=8,
            color=color,
            fontweight="bold",
            ha="center",
        )
        ax.annotate(
            f"${max_price:.0f}",
            xy=(dates[max_idx], max_price),
            textcoords="offset points",
            xytext=(0, 10),
            fontsize=8,
            color=color,
            fontweight="bold",
            ha="center",
        )

    ax.set_title("Price History", fontsize=16, fontweight="bold", pad=15)
    ax.set_xlabel("Date", fontsize=11)
    ax.set_ylabel("Price (USD)", fontsize=11)
    ax.legend(fontsize=10, loc="upper right")
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=max(1, days // 10)))
    fig.autofmt_xdate()

    plt.tight_layout()
    out_path = Path(__file__).parent / "price_chart.png"
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Chart saved to {out_path}")




def export_csv():
    conn = init_db()
    rows = get_history(conn, days=365)
    conn.close()

    if not rows:
        print("No data to export.")
        return

    out_path = Path(__file__).parent / "price_history.csv"
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print(f"Exported {len(rows)} rows to {out_path}")



def show_history(product: str = None, days: int = 30):
    conn = init_db()
    rows = get_history(conn, product, days)
    conn.close()

    if not rows:
        print("No price history found.")
        return

    print(f"\n{'Product':<25} {'Price':>10} {'Currency':>8} {'Source':<15} {'Date'}")
    print("-" * 80)
    for r in rows:
        dt = r["scraped_at"][:16]
        print(f"{r['product']:<25} {r['price']:>10.2f} {r['currency']:>8} {r['source']:<15} {dt}")
    print(f"\nTotal: {len(rows)} records")



def main():
    parser = argparse.ArgumentParser(description="Track product prices over time")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("scrape", help="Scrape prices from configured targets")
    sub.add_parser("demo", help="Generate demo price data (30 days)")

    hist = sub.add_parser("history", help="Show price history")
    hist.add_argument("--product", help="Filter by product name")
    hist.add_argument("--days", type=int, default=30, help="Number of days (default: 30)")

    chart = sub.add_parser("chart", help="Generate price trend chart")
    chart.add_argument("--product", help="Filter by product name")
    chart.add_argument("--days", type=int, default=30, help="Number of days (default: 30)")

    sub.add_parser("export", help="Export history to CSV")

    args = parser.parse_args()

    if args.command == "scrape":
        run_scrape()
    elif args.command == "demo":
        generate_demo_data()
    elif args.command == "history":
        show_history(args.product, args.days)
    elif args.command == "chart":
        generate_chart(args.product, args.days)
    elif args.command == "export":
        export_csv()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
