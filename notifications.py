"""
Notification module for sending alerts via Email and ntfy.sh.
Reads configuration from config.py.
"""
import logging
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import requests

# Import settings from the central config file
from config import NOTIFICATIONS_ENABLED, EMAIL_CONFIG, NTFY_CONFIG

logger = logging.getLogger(__name__)


def send_notification(details: dict):
    """
    Master function to send notifications based on enabled services in config.
    """
    if not NOTIFICATIONS_ENABLED:
        return

    logger.info("Sending notification for '%s'", details['name'])

    # Send email if configured
    if EMAIL_CONFIG['enabled']:
        _send_email_alert(details)

    # Send ntfy push notification if configured
    if NTFY_CONFIG['enabled']:
        _send_ntfy_alert(details)


def _send_email_alert(details: dict):
    """Internal function to format and send an email alert."""
    try:
        cfg = EMAIL_CONFIG
        subject = f"Price {'Drop' if details['is_price_drop'] else 'Increase'} Alert: {details['name']}"

        # Create a multipart message
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = cfg['sender_email']
        message["To"] = cfg['receiver_email']

        # Create the HTML version of your message
        html = f"""
        <html>
        <body>
            <h2 style="color: {'green' if details['is_price_drop'] else 'red'};">{subject}</h2>
            {'<p style="font-size: 1.2em; color: #004d00; font-weight: bold;">🎉 New All-Time Low Price!</p>' if details['is_all_time_low'] else ''}
            <p><strong>Old Price:</strong> Rs. {details['old_price']:,.2f}</p>
            <p><strong>New Price:</strong> Rs. {details['new_price']:,.2f}</p>
            <p><strong>Change:</strong> {details['percent_change']:.2f}%</p>
            <p><a href="{details['url']}" style="font-size: 1.1em;">View Product on Daraz</a></p>
        </body>
        </html>
        """
        message.attach(MIMEText(html, "html"))

        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(cfg['smtp_server'], cfg['smtp_port'], context=context) as server:
            server.login(cfg['smtp_user'], cfg['smtp_password'])
            server.sendmail(cfg['sender_email'], cfg['receiver_email'], message.as_string())
            logger.info("Email notification sent successfully to %s", cfg['receiver_email'])

    except Exception as e:
        logger.error("Failed to send email notification: %s", e)


def _send_ntfy_alert(details: dict):
    """Internal function to send a push notification via ntfy.sh."""
    try:
        cfg = NTFY_CONFIG

        title = f"{'📉' if details['is_price_drop'] else '📈'} Price Alert: {details['name']}"

        tags = "tada" if details['is_all_time_low'] else ("arrow_down" if details['is_price_drop'] else "arrow_up")

        message = (
            f"Old Price: Rs. {details['old_price']:,.2f}\n"
            f"New Price: Rs. {details['new_price']:,.2f} ({details['percent_change']:.2f}%)\n"
            f"{'🎉 NEW ALL-TIME LOW!' if details['is_all_time_low'] else ''}"
        )

        requests.post(
            f"https://ntfy.sh/{cfg['topic']}",
            data=message.encode('utf-8'),
            headers={
                "Title": title,
                "Tags": tags,
                "Click": details['url']
            }
        )
        logger.info("Ntfy push notification sent successfully to topic '%s'", cfg['topic'])

    except Exception as e:
        logger.error("Failed to send ntfy notification: %s", e)