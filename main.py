"""
Daraz Price Tracker - Main Entry Point

This script provides a CLI to scrape product prices, schedule scraping jobs,
and generate reports.
"""
import argparse
import json
import logging
import logging.config
import sys
import time
from typing import List, Dict

import schedule

from config import LOGGING_CONFIG, PRODUCTS_FILE
from database import init_database, update_product_price, get_all_products_with_history
from reporting import generate_reports
from scrapper import scrape_all_products, close_driver

from notifications import send_notification
from database import get_price_stats_for_url

# --- Setup Logging ---
logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)


def load_products_from_file() -> List[Dict]:
    """Loads the list of products to track from the JSON file."""
    try:
        with open(PRODUCTS_FILE, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        logger.error("'%s' not found. Please create it.", PRODUCTS_FILE)
        return []
    except json.JSONDecodeError:
        logger.error("Could not decode '%s'. Please ensure it's valid JSON.", PRODUCTS_FILE)
        return []


# Replace the ENTIRE run_scrape_job function with this one
def run_scrape_job():
    """
    Executes a single, full scraping run:
    1. Loads products from file.
    2. Scrapes each product.
    3. Updates the database.
    4. Sends notifications about price changes.
    """
    logger.info("Starting scheduled scrape job...")
    products_to_track = load_products_from_file()
    if not products_to_track:
        logger.warning("No products to track. Exiting job.")
        return

    try:
        scraped_results = scrape_all_products(products_to_track)

        if not scraped_results:
            logger.warning("Scraping completed with no results.")
            return

        for item in scraped_results:
            new_price = item['price']
            previous_price = update_product_price(item['name'], item['url'], new_price)

            # --- NOTIFICATION LOGIC ---
            if previous_price and new_price != previous_price:
                percent_change = ((new_price - previous_price) / previous_price) * 100

                # Check for all-time low price
                stats = get_price_stats_for_url(item['url'])
                is_all_time_low = stats and new_price <= stats['min']

                notification_details = {
                    'name': item['name'],
                    'url': item['url'],
                    'old_price': previous_price,
                    'new_price': new_price,
                    'percent_change': percent_change,
                    'is_price_drop': new_price < previous_price,
                    'is_all_time_low': is_all_time_low,
                }
                send_notification(notification_details)

        logger.info("Scrape job finished successfully.")

    except Exception as e:
        logger.critical("An unhandled error occurred during the scrape job: %s", e, exc_info=True)
    finally:
        close_driver()

def main():
    """Parses command-line arguments and executes the requested action."""
    parser = argparse.ArgumentParser(description="Daraz Price Tracker CLI")
    subparsers = parser.add_subparsers(dest="command", required=True, help="Available commands")

    # --- 'scrape' command ---
    scrape_parser = subparsers.add_parser("scrape", help="Run the scraper once immediately.")
    scrape_parser.set_defaults(func=run_scrape_job)

    # --- 'schedule' command ---
    schedule_parser = subparsers.add_parser("schedule", help="Run the scraper on a daily schedule.")
    schedule_parser.set_defaults(func=lambda: start_scheduler())

    # --- 'report' command ---
    report_parser = subparsers.add_parser("report", help="Generate reports from existing database data.")
    report_parser.set_defaults(func=lambda: generate_reports(get_all_products_with_history()))

    args = parser.parse_args()

    init_database()

    # Execute the function associated with the chosen command
    args.func()


def start_scheduler():
    """Configures and starts the job scheduler."""
    logger.info("Scheduler started. First job will run daily at 09:00.")

    # --- Configure your schedule here ---
    schedule.every().day.at("09:00").do(run_scrape_job)
    # Example: run every 4 hours
    # schedule.every(4).hours.do(run_scrape_job)

    # Run the job once at startup so you don't have to wait for the first schedule
    run_scrape_job()

    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("Shutting down tracker.")
        close_driver()  # Ensure driver is closed on manual exit
        sys.exit(0)