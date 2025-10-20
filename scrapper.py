"""
Universal Daraz.np scraper using Selenium.
- Automatically uses Chromium when run in Termux (Android).
- Automatically uses Firefox when run on other systems (e.g., Linux Desktop).
- ENHANCED: Increased timeouts and uses faster page load strategy.
"""
import logging
import re
import time
from typing import Dict, List, Optional, Tuple, Union

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait

from config import HEADERS, IS_TERMUX

if IS_TERMUX:
    from selenium.webdriver.chrome.options import Options as ChromeOptions
    from selenium.webdriver.chrome.service import Service as ChromeService
    from webdriver_manager.chrome import ChromeDriverManager
else:
    from selenium.webdriver.firefox.options import Options as FirefoxOptions
    from selenium.webdriver.firefox.service import Service as FirefoxService
    from webdriver_manager.firefox import GeckoDriverManager

logger = logging.getLogger(__name__)

# --- Configuration ---
MAX_RETRIES = 3
BACKOFF_FACTOR = 1.5
# FIX 1: Increased page load timeout from 30 to 60 seconds
PAGE_LOAD_TIMEOUT = 60
WAIT_TIMEOUT = 20
POLITE_DELAY_S = 2

_DRIVER: Optional[Union[webdriver.Chrome, webdriver.Firefox]] = None

def get_driver() -> Union[webdriver.Chrome, webdriver.Firefox]:
    global _DRIVER
    if _DRIVER is not None:
        return _DRIVER

    if IS_TERMUX:
        logger.info("Termux environment detected. Initializing Chromium driver...")
        opts = ChromeOptions()
        opts.add_argument("--headless=new")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--blink-settings=imagesEnabled=false") # Disables images
        opts.add_argument(f"user-agent={HEADERS['User-Agent']}")
        # FIX 2: Use faster page load strategy for Chrome
        opts.page_load_strategy = 'eager'
        opts.add_experimental_option("excludeSwitches", ["enable-logging"])
        try:
            svc = ChromeService(ChromeDriverManager().install())
            _DRIVER = webdriver.Chrome(service=svc, options=opts)
            logger.info("Chromium driver initialized successfully.")
        except Exception as e:
            logger.critical("Failed to initialize Chromium driver: %s", e)
            logger.critical("In Termux, please ensure you have run 'pkg install chromium'.")
            raise
    else:
        logger.info("Desktop environment detected. Initializing Firefox driver...")
        opts = FirefoxOptions()
        opts.add_argument("--headless")
        opts.set_preference("general.useragent.override", HEADERS['User-Agent'])
        # FIX 3: Disable images in Firefox for faster loading
        opts.set_preference("permissions.default.image", 2)
        # FIX 2: Use faster page load strategy for Firefox
        opts.page_load_strategy = 'eager'
        try:
            svc = FirefoxService(GeckoDriverManager().install())
            _DRIVER = webdriver.Firefox(service=svc, options=opts)
            logger.info("Firefox driver initialized successfully.")
        except Exception as e:
            logger.critical("Failed to initialize Firefox driver: %s", e)
            logger.critical("On Debian/Ubuntu, ensure you have run 'sudo apt install firefox-esr'.")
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

# ============================================================================
# The rest of the file remains EXACTLY THE SAME.
# The scraping logic below is browser-agnostic.
# ============================================================================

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
            logger.error("✗ Failed to scrape '%s'", name)
        if i < total - 1: time.sleep(POLITE_DELAY_S)
    return results