"""
Daraz.np scraper using Selenium with Firefox.
This simplified, robust version works universally on any standard Linux
environment (Desktop, or Proot-Distro on Termux) where Firefox is installed.
"""
import logging
import re
import time
from typing import Dict, List, Optional, Tuple

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait
# --- webdriver-manager is REMOVED ---
# from webdriver_manager.firefox import GeckoDriverManager

from config import HEADERS

logger = logging.getLogger(__name__)

# --- Configuration ---
MAX_RETRIES = 3
BACKOFF_FACTOR = 1.5
PAGE_LOAD_TIMEOUT = 60
WAIT_TIMEOUT = 20
POLITE_DELAY_S = 2

_DRIVER: Optional[webdriver.Firefox] = None


def get_driver() -> webdriver.Firefox:
    global _DRIVER
    if _DRIVER is not None:
        return _DRIVER

    logger.info("Initializing Selenium Firefox driver using explicit path...")
    opts = FirefoxOptions()
    opts.add_argument("--headless")
    opts.set_preference("general.useragent.override", HEADERS['User-Agent'])
    opts.set_preference("permissions.default.image", 2)
    opts.page_load_strategy = 'eager'

    try:
        # --- THE FINAL FIX ---
        # We explicitly tell the Service object the exact location of the driver.
        # This bypasses all automatic discovery.
        GECKODRIVER_PATH = "/usr/local/bin/geckodriver"
        svc = FirefoxService(executable_path=GECKODRIVER_PATH)

        _DRIVER = webdriver.Firefox(service=svc, options=opts)
        logger.info("Firefox driver initialized successfully.")
    except Exception as e:
        logger.critical("Failed to initialize Firefox driver: %s", e)
        # Add a helpful new error message
        logger.critical(
            "Check if geckodriver is executable and if all its dependencies are met (`ldd /usr/local/bin/geckodriver`).")
        raise

    _DRIVER.set_page_load_timeout(PAGE_LOAD_TIMEOUT)
    return _DRIVER

def close_driver():
    """Closes the singleton driver instance if it exists."""
    global _DRIVER
    if _DRIVER:
        logger.info("Closing WebDriver.")
        _DRIVER.quit()
        _DRIVER = None

# --- The rest of the file is unchanged ---

def _extract_price(soup: BeautifulSoup) -> Optional[float]:
    selectors = ["span.pdp-price", ".pdp-price span", "div.pdp-product-price span", "[data-testid='pdp-price']"]
    for sel in selectors:
        element = soup.select_one(sel)
        if element and element.text:
            match = re.search(r"Rs\.?\s*([\d,]+(?:\.\d+)?)", element.text)
            if match: return float(match.group(1).replace(",", ""))
    return None

def _extract_title(soup: BeautifulSoup) -> str:
    selectors = ["h1.pdp-mod-product-badge-title", "h1.pdp-product-title", "[data-testid='pdp-product-name']"]
    for sel in selectors:
        element = soup.select_one(sel)
        if element and element.text: return element.text.strip()
    return "Unknown Product"

def get_product_details(url: str) -> Tuple[Optional[str], Optional[float]]:
    for attempt in range(MAX_RETRIES):
        try:
            driver = get_driver()
            driver.get(url)
            wait = WebDriverWait(driver, WAIT_TIMEOUT)
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "span.pdp-price, [data-testid='pdp-price']")))
            soup = BeautifulSoup(driver.page_source, "lxml")
            title = _extract_title(soup)
            price = _extract_price(soup)
            if price is None: raise ValueError("Price element found but could not parse value.")
            return title, price
        except Exception as e:
            logger.warning("Scrape attempt %d/%d for %s failed: %s", attempt + 1, MAX_RETRIES, url, e)
            if attempt < MAX_RETRIES - 1: time.sleep(BACKOFF_FACTOR * (2 ** attempt))
            else: logger.error("All %d scrape attempts failed for %s", MAX_RETRIES, url)
    return None, None

def scrape_all_products(products_to_track: List[Dict]) -> List[Dict]:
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
            logger.error("✗ Failed to scrape '%s'", name.encode('utf-8', 'ignore').decode('utf-8'))
        if i < total - 1: time.sleep(POLITE_DELAY_S)
    return results