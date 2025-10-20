"""
Database module for initializing and interacting with the SQLite database.
"""
import logging
import sqlite3
from typing import List, Tuple, Optional

from config import DATABASE_PATH

logger = logging.getLogger(__name__)


def init_database():
    """Initialize the database and create tables if they don't exist."""
    try:
        with sqlite3.connect(DATABASE_PATH) as conn:
            cursor = conn.cursor()
            # Create products table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    url TEXT UNIQUE NOT NULL,
                    current_price REAL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            # Create price_history table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS price_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    price REAL NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE CASCADE
                )
            ''')
            conn.commit()
            logger.info("Database initialized successfully.")
    except sqlite3.Error as e:
        logger.error("Database initialization failed: %s", e)
        raise


def update_product_price(name: str, url: str, price: float):
    """
    Save or update product information and record the new price in history.
    Returns the previous price if it existed, otherwise None.
    """
    previous_price: Optional[float] = None
    try:
        with sqlite3.connect(DATABASE_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, current_price FROM products WHERE url=?", (url,))
            result = cursor.fetchone()

            if result:
                product_id, previous_price = result
                cursor.execute("UPDATE products SET name=?, current_price=? WHERE id=?", (name, price, product_id))
            else:
                cursor.execute("INSERT INTO products (name, url, current_price) VALUES (?, ?, ?)", (name, price, url))
                product_id = cursor.lastrowid

            cursor.execute("INSERT INTO price_history (product_id, price) VALUES (?, ?)", (product_id, price))
            conn.commit()
            logger.debug("Updated price for %s to %.2f", name, price)
            return previous_price

    except sqlite3.Error as e:
        logger.error("Failed to update price for %s: %s", url, e)
        return None


def get_all_products_with_history() -> List[dict]:
    """Fetches all products and their complete price history."""
    try:
        with sqlite3.connect(DATABASE_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT id, name, url, current_price FROM products ORDER BY name')
            products = cursor.fetchall()

            results = []
            for product_id, name, url, current_price in products:
                cursor.execute(
                    'SELECT timestamp, price FROM price_history WHERE product_id=? ORDER BY timestamp ASC',
                    (product_id,)
                )
                history = cursor.fetchall()
                results.append({
                    "id": product_id,
                    "name": name,
                    "url": url,
                    "current_price": current_price,
                    "history": history
                })
            return results
    except sqlite3.Error as e:
        logger.error("Failed to fetch products with history: %s", e)
        return []


def get_price_stats_for_url(url: str) -> Optional[dict]:
    """Get the min and max price for a specific product URL."""
    try:
        with sqlite3.connect(DATABASE_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT MIN(ph.price), MAX(ph.price)
                FROM price_history ph
                JOIN products p ON ph.product_id = p.id
                WHERE p.url = ?
            ''', (url,))
            stats = cursor.fetchone()
            if stats and stats[0] is not None:
                return {"min": stats[0], "max": stats[1]}
            return None
    except sqlite3.Error as e:
        logger.error("Failed to fetch price stats for %s: %s", url, e)
        return None