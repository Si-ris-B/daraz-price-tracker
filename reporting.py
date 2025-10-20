"""
Generates reports and plots for tracked product prices.
"""
import logging
import os
import re
from typing import List

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from config import PLOT_DIR

logger = logging.getLogger(__name__)


def _sanitize_filename(name: str) -> str:
    """Removes invalid characters from a string to make it a valid filename."""
    name = re.sub(r'[\s/\\?%*:|"<>]', '_', name)
    return name[:100]  # Truncate to a reasonable length


def generate_reports(products: List[dict]):
    """
    Generates and prints a console report and saves price trend plots for all products.
    """
    if not products:
        logger.warning("No product data available to generate reports.")
        return

    logger.info("Generating reports for %d products...", len(products))

    # --- Generate Console Report ---
    print("\n" + "=" * 25 + " PRICE TRACKER REPORT " + "=" * 25)
    for product in products:
        print(f"\n--- {product['name']} ---")
        print(f"URL: {product['url']}")

        if not product['history']:
            print("Status: No price history recorded.")
            continue

        df = pd.DataFrame(product['history'], columns=['timestamp', 'price'])
        df['timestamp'] = pd.to_datetime(df['timestamp'])

        latest_price = df['price'].iloc[-1]
        min_price = df['price'].min()
        max_price = df['price'].max()
        avg_price = df['price'].mean()

        print(f"Latest Price: Rs. {latest_price:,.2f}")
        print(f"Price Range:  Rs. {min_price:,.2f} (min) to Rs. {max_price:,.2f} (max)")
        print(f"Average Price:Rs. {avg_price:,.2f}")
    print("\n" + "=" * 72)

    # --- Generate Plots ---
    if not os.path.exists(PLOT_DIR):
        os.makedirs(PLOT_DIR)
        logger.info("Created plot directory: %s", PLOT_DIR)

    sns.set_theme(style="whitegrid")

    for product in products:
        if len(product['history']) < 2:
            logger.info("Skipping plot for '%s': not enough data points.", product['name'])
            continue

        df = pd.DataFrame(product['history'], columns=['timestamp', 'price'])
        df['timestamp'] = pd.to_datetime(df['timestamp'])

        plt.figure(figsize=(12, 7))
        plot = sns.lineplot(data=df, x='timestamp', y='price', marker='o', color='royalblue')

        plt.title(f"Price Trend for: {product['name']}", fontsize=16)
        plt.xlabel("Date", fontsize=12)
        plt.ylabel("Price (Rs.)", fontsize=12)
        plt.xticks(rotation=30, ha='right')
        plt.tight_layout(pad=2)

        filename = f"{_sanitize_filename(product['name'])}.png"
        filepath = os.path.join(PLOT_DIR, filename)

        try:
            plt.savefig(filepath, dpi=120)
            logger.info("Saved plot to %s", filepath)
        except Exception as e:
            logger.error("Failed to save plot %s: %s", filepath, e)
        finally:
            plt.close()