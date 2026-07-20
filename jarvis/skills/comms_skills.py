"""Communication: WhatsApp messages and email composition.

These open the message pre-filled so you confirm the send — reliable and
safe. Fully automated send / reading incoming messages is Phase 3.
"""
import re
import urllib.parse
import webbrowser


def send_whatsapp(phone_number: str, message: str) -> str:
    """Open WhatsApp with a pre-typed message to a phone number. User taps send.

    Args:
        phone_number: Include country code, e.g. '+919876543210'.
        message: The message text.
    """
    digits = re.sub(r"\D", "", phone_number)
    if not digits:
        return "I need a phone number with country code."
    url = f"https://wa.me/{digits}?text={urllib.parse.quote(message)}"
    webbrowser.open(url)
    return "I've opened WhatsApp with your message ready — just hit send."


def compose_email(to: str, subject: str = "", body: str = "") -> str:
    """Open a new email in the default mail app, pre-filled.

    Args:
        to: Recipient email address.
        subject: Email subject.
        body: Email body text.
    """
    params = urllib.parse.urlencode({"subject": subject, "body": body})
    webbrowser.open(f"mailto:{to.strip()}?{params}")
    return f"Opening a new email to {to}."
