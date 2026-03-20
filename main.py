import getpass
import os
import time

from dotenv import load_dotenv

load_dotenv()

from utils import config
from browser import close_stealth_browser, launch_stealth_browser
from utils.email_client import get_gem_otp_from_email
from flows import (
    FLOW_RUNNERS,
    login_flow,
    search_flow,
)
from flows.flow_detector import (
    detect_bid_participation_state,
    detect_current_flow_from_url,
)
from logger import logger


def _save_page_html(page, run_id: str, suffix: str = "final") -> None:
    if not page:
        return
    try:
        config._ensure_debug_dirs()
        html_dir = os.path.join(config.ARTIFACTS_DIR, "html")
        os.makedirs(html_dir, exist_ok=True)
        html_path = os.path.join(html_dir, f"page_{suffix}_{run_id}.html")
        content = page.content()
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(content)
        logger.info("HTML saved: %s (%d bytes)", html_path, len(content))
    except Exception as e:
        logger.warning("HTML not saved: %s", e)


def _run_bid_participation_from_current_step(page) -> None:
    """
    Detects current Bid Participation step from sidebar and runs flows from it to the end:
    detect → run current flow → re-detect until all steps are completed.
    """
    otp_env = os.environ.get("GEM_VERIFY_OTP", "").strip() or None
    last_run_flow_id = None
    otp_fetched_from_email = False
    same_count = 0

    while True:
        state = detect_bid_participation_state(page)
        if state is None:
            logger.debug("Flow detector: page is not Bid Participation, exiting")
            break
        if state.all_completed:
            logger.info("Flow detector: all Bid Participation steps completed")
            break

        current = state.current_flow_id
        if not current:
            current = detect_current_flow_from_url(page)
        if not current or current not in FLOW_RUNNERS:
            logger.debug(
                "Flow detector: current flow not determined or unknown: %s", current
            )
            break

        if last_run_flow_id == current:
            same_count += 1
            if same_count >= 2:
                logger.warning(
                    "Flow detector: current step unchanged twice in a row (%s), exiting",
                    current,
                )
                break
        else:
            same_count = 0
        last_run_flow_id = current

        runner = FLOW_RUNNERS[current]
        logger.info("Running flow: %s", current)
        try:
            if current == "verify_bid":
                runner.run(page, otp=otp_env)
            else:
                runner.run(page)
        except Exception as e:
            logger.exception("Flow %s failed with error: %s", current, e)
            break
        time.sleep(1.5)


def _save_artifacts_on_error(page, context, run_id: str, exc: Exception) -> None:
    if not config.DEBUG or not page:
        return
    try:
        trace_path = os.path.join(config.TRACE_DIR, f"error_{run_id}.zip")
        context.tracing.stop(path=trace_path)
        logger.info("Trace: %s (patchright show-trace %s)", trace_path, trace_path)
    except Exception as e:
        logger.warning("Trace not saved: %s", e)
    try:
        shot_path = os.path.join(config.SCREENSHOT_DIR, f"error_{run_id}.png")
        page.screenshot(path=shot_path)
        logger.info("Screenshot: %s", shot_path)
    except Exception as e:
        logger.warning("Screenshot not saved: %s", e)
    logger.error("Error: %s | URL: %s", exc, page.url if page else "N/A")


def main():
    login_id = os.environ.get("GEM_LOGIN", "").strip() or input("Login ID: ").strip()
    password = os.environ.get("GEM_PASSWORD", "").strip() or getpass.getpass(
        "Password: "
    )

    run_id = config._run_id()
    pw, browser, context, page = launch_stealth_browser()

    if config.DEBUG and config.DEBUG_TRACE:
        context.tracing.start(screenshots=True, snapshots=True)
        logger.info(
            "DEBUG: tracing enabled | run_id=%s | artifacts: %s",
            run_id,
            config.ARTIFACTS_DIR,
        )

    trace_saved = False
    try:
        ok = login_flow.run(page, login_id=login_id, password=password, otp=None)
        if ok:
            logger.info("Login successful.")
            _save_page_html(page, run_id)
            search_value = os.environ.get("GEM_SEARCH_BID", "").strip()
            if not search_value:
                search_value = input("Bid number (Exact Bid Search): ").strip()
            if search_value:
                if search_flow.run(page, search_value=search_value):
                    _run_bid_participation_from_current_step(page)
                _save_page_html(page, run_id)
            else:
                logger.info("Search skipped (no value provided).")
        else:
            logger.warning("Login failed.")
            _save_page_html(page, run_id, suffix="fail")
    except Exception as e:
        logger.exception("Fatal error: %s", e)
        if config.DEBUG_TRACE:
            _save_artifacts_on_error(page, context, run_id, e)
            trace_saved = True
        if config.DEBUG:
            logger.info("Artifacts: %s", config.ARTIFACTS_DIR)
        _save_page_html(page, run_id, suffix="error")
        raise
    finally:
        input("Press Enter to close the browser...")
        if config.DEBUG and config.DEBUG_TRACE and not trace_saved:
            try:
                trace_path = os.path.join(config.TRACE_DIR, f"session_{run_id}.zip")
                context.tracing.stop(path=trace_path)
                logger.info("Trace: %s", trace_path)
            except Exception:  # TODO: proper error handling
                pass
        close_stealth_browser(pw, browser, context)


if __name__ == "__main__":
    main()
