"""Launch browser in stealth mode: Patchright + Chrome persistent context."""

import os
import random
from typing import Optional, Tuple

from patchright.sync_api import sync_playwright

from utils import config
from logger import logger


def launch_stealth_browser(
    headless: Optional[bool] = None,
    channel: Optional[str] = None,
    slow_mo: Optional[float] = None,
    har_path: Optional[str] = None,
    video_dir: Optional[str] = None,
) -> Tuple:
    """
    Launch Patchright Chrome via launch_persistent_context — recommended
    way to avoid antibot. Returns (playwright, browser, context, page).
    """
    headless = config.HEADLESS if headless is None else headless
    channel = channel or config.CHROME_CHANNEL
    slow_mo = slow_mo if slow_mo is not None else random.uniform(15, 45)

    if config.DEBUG:
        config._ensure_debug_dirs()
        run_id = config._run_id()
        if config.DEBUG_HAR:
            har_path = har_path or os.path.join(config.HAR_DIR, f"session_{run_id}.har")
        if config.DEBUG_VIDEO:
            video_dir = video_dir or os.path.join(config.VIDEO_DIR, f"session_{run_id}")
        logger.info("DEBUG: HAR=%s, video=%s", har_path, video_dir)

    user_data_dir = config.USER_DATA_DIR
    os.makedirs(user_data_dir, exist_ok=True)

    pw = sync_playwright().start()

    context_options = {
        "channel": channel,
        "headless": headless,
        "args": [
            "--no-first-run",
            "--no-default-browser-check",
            "--test-type",
            "--disable-dev-shm-usage",
            "--window-size=%d,%d" % (config.VIEWPORT_WIDTH, config.VIEWPORT_HEIGHT),
        ],
        "slow_mo": slow_mo,
        "locale": "en-IN",
        "timezone_id": "Asia/Kolkata",
        "no_viewport": True,
        "extra_http_headers": {
            "Accept-Language": "en-IN,en;q=0.9",
        },
    }
    if har_path:
        context_options["record_har_path"] = har_path
        context_options["record_har_content"] = "attach"
    if video_dir:
        context_options["record_video_dir"] = video_dir

    context = pw.chromium.launch_persistent_context(
        user_data_dir=user_data_dir,
        **context_options,
    )

    context.set_default_timeout(config.ELEMENT_TIMEOUT)
    context.set_default_navigation_timeout(config.PAGE_LOAD_TIMEOUT)

    page = context.pages[0] if context.pages else context.new_page()

    return pw, None, context, page


def close_stealth_browser(pw, browser, context=None) -> None:
    """Close context and stop Playwright cleanly."""
    try:
        if context:
            context.close()
            logger.debug("Context closed, HAR saved")
    except Exception as e:
        logger.debug("Error closing context: %s", e)
    try:
        if browser:
            browser.close()
    except Exception:
        pass
    try:
        pw.stop()
    except Exception:
        pass
