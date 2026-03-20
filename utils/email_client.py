"""
Email client to fetch GeM OTP from noreply@gem.gov.in.

Uses IMAP to search for the latest email containing
"Your OTP for Transaction on GeM is XXXXXX" and returns the 6-digit code.
Credentials and IMAP host come from environment (see .env.example).
"""

import imaplib
import os
import re
import time
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from typing import Optional

from logger import logger

from utils.config import config


def _gem_otp_patterns():
    """Generator: yields compiled regex from config email.otp_patterns (only the regex from config)."""
    for pattern_str in config.email.otp_patterns:
        yield re.compile(pattern_str, re.IGNORECASE | re.DOTALL)


def _extract_otp_from_text(text: str) -> Optional[str]:
    """Extract 6-digit GeM OTP from email body text."""
    if not text:
        return None
    for pattern in _gem_otp_patterns():
        m = pattern.search(text)
        if m:
            return m.group(1)
    return None


def _decode_payload(part, default_charset: str = "utf-8") -> str:
    payload = part.get_payload(decode=True)
    if not payload:
        return ""
    charset = part.get_content_charset() or default_charset
    try:
        return payload.decode(charset, errors="replace")
    except Exception:
        return payload.decode("utf-8", errors="replace")


def _strip_html(html: str) -> str:
    """Remove HTML tags and normalize whitespace so OTP line is searchable."""
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"&nbsp;", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _get_text_from_message(raw: bytes) -> str:
    """Decode email message and return body as plain text (from text/plain and/or text/html)."""
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    plain = ""
    html = ""
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            raw_body = _decode_payload(part)
            if ctype == "text/plain":
                plain += raw_body
            elif ctype == "text/html":
                html += raw_body
    else:
        ctype = msg.get_content_type()
        raw_body = _decode_payload(msg)
        if ctype == "text/html":
            html = raw_body
        else:
            plain = raw_body
    text = plain.strip() if plain else ""
    if html and not _extract_otp_from_text(text):
        text += " " + _strip_html(html)
    return text


def _get_date_from_raw(raw: bytes):
    """Return datetime from Message Date header, or None."""
    try:
        msg = BytesParser(policy=policy.default).parsebytes(raw)
        date_str = msg.get("Date")
        if date_str:
            return parsedate_to_datetime(date_str)
    except Exception:
        pass
    return None


def get_gem_otp_from_email(
    imap_host: Optional[str] = None,
    imap_user: Optional[str] = None,
    imap_password: Optional[str] = None,
    use_ssl: bool = True,
    imap_port: Optional[int] = None,
    sender: Optional[str] = None,
    timeout_sec: int = 30,
    unseen_only: bool = False,
) -> Optional[str]:
    """
    Connect to IMAP, fetch the latest email from the given sender,
    and extract the GeM OTP (6 digits) from the body.

    Args:
        imap_host: IMAP server (e.g. imap.gmail.com). Default: GEM_EMAIL_IMAP_HOST.
        imap_user: Email login. Default: GEM_EMAIL_USER.
        imap_password: Password or app password. Default: GEM_EMAIL_PASSWORD.
        use_ssl: Use IMAP over SSL. Default: True (port 993).
        imap_port: Override port (default 993 if use_ssl else 143).
        sender: From address to search (default from config.email.otp_sender).
        timeout_sec: IMAP connection/operation timeout.
        unseen_only: If True, only look at UNSEEN messages (for waiting for new OTP email).

    Returns:
        The 6-digit OTP string if found, else None.
    """
    imap_host = (imap_host or os.environ.get("GEM_EMAIL_IMAP_HOST", "")).strip()
    imap_user = (imap_user or os.environ.get("GEM_EMAIL_USER", "")).strip()
    imap_password = (imap_password or os.environ.get("GEM_EMAIL_PASSWORD", "")).strip()
    if not imap_host or not imap_user or not imap_password:
        logger.info(
            "Email OTP: skipped — set GEM_EMAIL_IMAP_HOST, GEM_EMAIL_USER, GEM_EMAIL_PASSWORD in .env (password with spaces must be in quotes)"
        )
        return None

    sender = (sender or config.email.otp_sender).strip()
    use_ssl_env = os.environ.get("GEM_EMAIL_USE_SSL", "").strip().lower()
    if use_ssl_env:
        use_ssl = use_ssl_env in ("1", "true", "yes")
    port = imap_port
    if port is None:
        port = 993 if use_ssl else 143

    mailbox = None
    try:
        if use_ssl:
            mailbox = imaplib.IMAP4_SSL(imap_host, port=port, timeout=timeout_sec)
        else:
            mailbox = imaplib.IMAP4(imap_host, port=port, timeout=timeout_sec)
        mailbox.login(imap_user, imap_password)
        mailbox.select("INBOX")

        # Prefer unread (new OTP), then any from sender (unless unseen_only)
        if unseen_only:
            status, messages = mailbox.search(None, f'(FROM "{sender}" UNSEEN)')
            if status != "OK" or not messages[0]:
                return None
        else:
            for search_criteria in (f'(FROM "{sender}" UNSEEN)', f'(FROM "{sender}")'):
                status, messages = mailbox.search(None, search_criteria)
                if status == "OK" and messages[0]:
                    break
            else:
                logger.warning("Email OTP: no messages from %s in INBOX", sender)
                return None

        msg_ids = messages[0].split()
        if not msg_ids:
            return None

        # Sort by UID descending (newest first); then fetch up to N most recent and pick by Date
        try:
            msg_ids_sorted = sorted(msg_ids, key=lambda x: int(x), reverse=True)
        except (ValueError, TypeError):
            msg_ids_sorted = list(msg_ids)[-15:]  # fallback: last 15 in list order
        max_scan = min(15, len(msg_ids_sorted))
        candidates = []  # list of (date, otp); date None = treat as oldest

        for uid in msg_ids_sorted[:max_scan]:
            status, data = mailbox.fetch(uid, "(RFC822)")
            if status != "OK" or not data or not data[0]:
                continue
            raw = data[0][1]
            if not raw:
                continue
            text = _get_text_from_message(raw)
            otp = _extract_otp_from_text(text)
            if not otp:
                continue
            msg_date = _get_date_from_raw(raw)
            candidates.append((msg_date, otp))

        if not candidates:
            logger.warning(
                "Email OTP: no email from %s in last %d messages contained OTP",
                sender,
                max_scan,
            )
            return None
        # Return OTP from the message with the latest Date (prefer messages with Date header)
        best = max(candidates, key=lambda x: (x[0] is not None, x[0]))
        otp = best[1]
        logger.info("Email OTP: got OTP from email (from %s)", sender)
        return otp
    except imaplib.IMAP4.error as e:
        err = str(e).strip()
        if "AUTHENTICATIONFAILED" in err.upper() or "Login failed" in err:
            logger.warning(
                'Email OTP: IMAP login failed. For Gmail use an App Password; if it contains spaces, put it in double quotes in .env: GEM_EMAIL_PASSWORD="xxx xxx xxx"'
            )
        else:
            logger.warning("Email OTP: IMAP error: %s", e)
        return None
    except Exception as e:
        logger.warning("Email OTP: %s", e)
        return None
    finally:
        if mailbox:
            try:
                mailbox.logout()
            except Exception:
                pass


def wait_for_gem_otp_from_email(
    timeout_sec: int = 120,
    poll_interval_sec: int = 5,
) -> Optional[str]:
    """
    After the user has clicked "Request OTP" on the site, poll IMAP until a new
    (unread) email from noreply@gem.gov.in contains an OTP, or timeout.

    Use this for login OTP so the script waits for the new letter instead of
    asking for manual input right away.

    Args:
        timeout_sec: Stop after this many seconds (default 120).
        poll_interval_sec: Check email every N seconds (default 5).

    Returns:
        The 6-digit OTP string if found, else None.
    """
    if not (
        os.environ.get("GEM_EMAIL_IMAP_HOST")
        and os.environ.get("GEM_EMAIL_USER")
        and os.environ.get("GEM_EMAIL_PASSWORD")
    ):
        return None
    deadline = time.monotonic() + timeout_sec
    logger.info(
        "Waiting for OTP email from %s (up to %s s, check every %s s)...",
        config.email.otp_sender,
        timeout_sec,
        poll_interval_sec,
    )
    while time.monotonic() < deadline:
        otp = get_gem_otp_from_email(unseen_only=True)
        if otp:
            return otp
        time.sleep(poll_interval_sec)
    logger.warning("Email OTP: no new OTP email received within %s s", timeout_sec)
    return None
