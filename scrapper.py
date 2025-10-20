"""
Robust Daraz.np scraper using Selenium.
Features:
- webdriver-manager for automatic driver installation.
- Headless operation for server/background use.
- Retry logic with exponential backoff for network resilience.
- Multiple, fallback CSS selectors to adapt to minor site changes.
- Centralized driver management to reduce overhead.
"""
import logging
import re
import time
from typing import Dict, List, Optional, Tuple

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

from config import HEADERS

logger = logging.getLogger(__name__)

# --- Configuration ---
MAX_RETRIES = 3
BACKOFF_FACTOR = 1.5
PAGE_LOAD_TIMEOUT = 30
WAIT_TIMEOUT = 20
POLITE_DELAY_S = 2

# --- Driver Singleton ---
_DRIVER: Optional[webdriver.Chrome] = None

def get_driver() -> webdriver.Chrome:
    """Initializes and returns a singleton Chrome driver instance."""
    global _DRIVER
    if _DRIVER is None:
        logger.info("Initializing new Selenium Chrome driver...")
        opts = Options()
        opts.add_argument("--headless=new")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--blink-settings=imagesEnabled=false") # Disable images
        opts.add_argument(f"user-agent={HEADERS['User-Agent']}")
        opts.add_experimental_option("excludeSwitches", ["enable-logging"])

        try:
            svc = Service(ChromeDriverManager().install())
            _DRIVER = webdriver.Chrome(service=svc, options=opts)
            _DRIVER.set_page_load_timeout(PAGE_LOAD_TIMEOUT)
            logger.info("Chrome driver initialized successfully.")
        except Exception as e:
            logger.critical("Failed to initialize Chrome driver: %s", e)
            logger.critical(
                "Please ensure Chrome is installed or manually provide chromedriver."
                "On Termux, try: pkg install chromium"
            )
            raise
    return _DRIVER

def close_driver():
    """Closes the singleton driver instance if it exists."""
    global _DRIVER
    if _DRIVER:
        logger.info("Closing Chrome driver.")
        _DRIVER.quit()
        _DRIVER = None

def _extract_price(soup: BeautifulSoup) -> Optional[float]:
    """Tries multiple selectors to find and parse the product price."""
    selectors = [
        "span.pdp-price",
        ".pdp-price span",
        "div.pdp-product-price span",
        "[data-testid='pdp-price']"
    ]
    for sel in selectors:
        element = soup.select_one(sel)
        if element and element.text:
            match = re.search(r"Rs\.?\s*([\d,]+(?:\.\d+)?)", element.text)
            if match:
                return float(match.group(1).replace(",", ""))
    return None

def _extract_title(soup: BeautifulSoup) -> str:
    """Tries multiple selectors to find the product title."""
    selectors = [
        "h1.pdp-mod-product-badge-title",
        "h1.pdp-product-title",
        "[data-testid='pdp-product-name']"
    ]
    for sel in selectors:
        element = soup.select_one(sel)
        if element and element.text:
            return element.text.strip()
    return "Unknown Product"

def get_product_details(url: str) -> Tuple[Optional[str], Optional[float]]:
    """
    Scrapes a single product URL with retries to get its title and price.
    """
    for attempt in range(MAX_RETRIES):
        try:
            driver = get_driver()
            driver.get(url)

            wait = WebDriverWait(driver, WAIT_TIMEOUT)
            wait.until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "span.pdp-price, [data-testid='pdp-price']")
                )
            )

            soup = BeautifulSoup(driver.page_source, "lxml")
            title = _extract_title(soup)
            price = _extract_price(soup)

            if price is None:
                raise ValueError("Price element found but could not parse value.")

            return title, price

        except Exception as e:
            logger.warning("Scrape attempt %d/%d for %s failed: %s", attempt + 1, MAX_RETRIES, url, e)
            if attempt < MAX_RETRIES - 1:
                time.sleep(BACKOFF_FACTOR * (2 ** attempt)) # Exponential backoff
            else:
                logger.error("All %d scrape attempts failed for %s", MAX_RETRIES, url)
                return None, None
    return None, None # Should be unreachable

def scrape_all_products(products_to_track: List[Dict]) -> List[Dict]:
    """
    Iterates through a list of products and scrapes data for each.
    """
    results = []
    total = len(products_to_track)
    for i, product in enumerate(products_to_track):
        name, url = product['name'], product['url']
        logger.info("Scraping '%s' (%d/%d)...", name, i + 1, total)

        title, price = get_product_details(url)

        if title and price:
            results.append({"name": title, "url": url, "price": price})
            logger.info("✓ Success: '%s' is Rs %.2f", title, price)
        else:
            logger.error("✗ Failed to scrape '%s'", name)

        if i < total - 1:
            time.sleep(POLITE_DELAY_S)

    return results