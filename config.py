"""
Configuration settings for the Daraz Price Tracker.
"""
import logging
import os  # <-- ADD THIS IMPORT

# --- Environment Detection ---
# This flag will be True if the script is running in Termux, otherwise False.
IS_TERMUX = 'TERMUX_VERSION' in os.environ

# --- File Paths ---
DATABASE_PATH = "price_tracker.db"
PRODUCTS_FILE = "products.json"
LOG_FILE = "tracker.log"
PLOT_DIR = "plots"

# --- Scraper Settings ---
# Headers to mimic a real browser
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
    'Sec-Fetch-Dest': 'document',
    'Sec-Fetch-Mode': 'navigate',
    'Sec-Fetch-Site': 'none',
    'Sec-Fetch-User': '?1',
    'Cache-Control': 'max-age=0',
}

# --- Logging Configuration ---
LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {
            "format": "%(asctime)s | %(levelname)-8s | %(name)-15s | %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "default",
            "level": logging.INFO,
        },
        "file": {
            "class": "logging.FileHandler",
            "formatter": "default",
            "filename": LOG_FILE,
            "level": logging.INFO,
        },
    },
    "loggers": {
        # Root logger
        "": {
            "handlers": ["console", "file"],
            "level": logging.INFO,
        },
        # Quieter library logging
        "selenium": {
            "level": logging.WARNING,
        },
        "urllib3": {
            "level": logging.WARNING,
        },
    },
}

# --- Notification Settings ---
NOTIFICATIONS_ENABLED = True  # Set to False to disable all notifications

EMAIL_CONFIG = {
    'enabled': False,  # Set to False to disable email notifications
    'smtp_server': "smtp.gmail.com",
    'smtp_port': 465,  # For SSL
    'smtp_user': "your_email@gmail.com",
    # IMPORTANT: Use a Google App Password, not your regular password!
    # See: https://support.google.com/accounts/answer/185833
    'smtp_password': "your_google_app_password",
    'sender_email': "your_email@gmail.com",
    'receiver_email': "email_to_receive_alerts@example.com",
}

NTFY_CONFIG = {
    'enabled': True,  # Set to False to disable ntfy push notifications
    # Choose a unique, hard-to-guess topic name
    # Subscribe to this topic in the ntfy app on your phone
    'topic': "daraz_price_alerts_a1b2c3d4e5",
}