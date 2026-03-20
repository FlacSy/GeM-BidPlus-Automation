"""GEM BidPlus login flow: loginid -> captcha -> password -> OTP."""

import io
import re
from typing import Any, Optional
from urllib.parse import urlparse

import pytesseract
from PIL import Image
from patchright.sync_api import Page

from utils import config
from browser.humanization import (
    human_click_element,
    human_idle,
    human_input_mixed,
    human_type,
    random_sleep,
)
from utils.email_client import wait_for_gem_otp_from_email
from flows.base import BaseFlow
from logger import logger


class LoginFlow(BaseFlow):
    """Login: loginid + captcha -> password -> OTP -> seller-bids."""

    name = "login"

    def run(self, page: Page, **kwargs: Any) -> bool:
        login_id = kwargs.get("login_id", "")
        password = kwargs.get("password", "")
        otp = kwargs.get("otp")
        max_captcha_retries = kwargs.get("max_captcha_retries")
        return self._do_login(
            page,
            login_id=login_id,
            password=password,
            otp=otp,
            max_captcha_retries=max_captcha_retries,
        )

    def _goto_with_retry(self, page: Page, url: str) -> None:
        cfg = config.config.login
        last_error = None
        for attempt in range(cfg.goto_retries):
            try:
                logger.debug(
                    "goto %s (attempt %d/%d)", url, attempt + 1, cfg.goto_retries
                )
                page.goto(url, wait_until="domcontentloaded")
                logger.info("Loaded: %s", page.url)
                return
            except Exception as e:
                last_error = e
                logger.warning("goto attempt %d: %s", attempt + 1, e)
                if attempt < cfg.goto_retries - 1 and "ERR_CONNECTION" in str(e):
                    random_sleep(cfg.goto_retry_delay, cfg.goto_retry_delay + 2)
                else:
                    break
        if "ERR_CONNECTION" in str(last_error):
            logger.error(
                "Site unreachable. Check internet, VPN (if required for GEM.gov.in)."
            )
        raise last_error

    def _solve_captcha_ocr(self, image_bytes: bytes) -> Optional[str]:
        """Run Tesseract on captcha image; return normalized digits/letters or None."""

        def normalize(text: str) -> str:
            return re.sub(r"[^A-Z0-9]", "", text.upper())

        def try_tesseract(pil_img: Image.Image) -> Optional[str]:
            t = pytesseract.image_to_string(
                pil_img,
                config="--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
            ).strip()
            if not t:
                return None
            return normalize(t) or None

        try:
            img = Image.open(io.BytesIO(image_bytes)).convert("L")
            for pil_img, label in (
                (img, "grayscale"),
                (img.point(lambda x: 255 if x > 140 else 0, mode="1"), "binary"),
            ):
                result = try_tesseract(pil_img)
                if result:
                    logger.debug("OCR captcha (tesseract-%s): %s", label, result)
                    return result
        except Exception as e:
            logger.debug("OCR tesseract error: %s", e)
        return None

    def _get_captcha_image(self, page: Page) -> Optional[bytes]:
        cfg = config.config.login
        try:
            img_loc = page.locator(cfg.captcha_img_selector).first
            img_loc.wait_for(state="visible", timeout=config.ELEMENT_TIMEOUT)
            return img_loc.screenshot()
        except Exception as e:
            logger.debug("Captcha screenshot: %s", e)
        return None

    def _solve_and_fill_captcha(self, page: Page) -> bool:
        cfg = config.config.login
        image_bytes = self._get_captcha_image(page)
        if not image_bytes:
            logger.warning("Failed to download captcha")
            return False
        answer = self._solve_captcha_ocr(image_bytes)
        if not answer:
            logger.warning("OCR did not recognize captcha")
            return False
        loc = page.locator(cfg.captcha_input_selector)
        human_type(page, loc, answer)
        return True

    def _click_captcha_refresh(self, page: Page) -> bool:
        """Click the dedicated refresh (change-image) to load a new captcha. Returns True if clicked."""
        cfg = config.config.login
        for sel in getattr(cfg, "captcha_refresh_selectors", None) or [
            "#change-image",
            "img.captchaImgDisplaySSO",
        ]:
            try:
                loc = page.locator(sel).first
                loc.wait_for(state="visible", timeout=3000)
                if loc.is_visible():
                    human_click_element(page, loc, timeout_ms=5000)
                    return True
            except Exception:
                continue
        return False

    def _refresh_captcha(self, page: Page) -> None:
        """Clear input and try refresh link first, then fallback to clicking captcha image."""
        cfg = config.config.login
        page.locator(cfg.captcha_input_selector).fill("")
        if self._click_captcha_refresh(page):
            return
        try:
            human_click_element(page, page.locator(cfg.captcha_img_selector).first)
        except Exception:
            pass

    def _find_visible(self, page: Page, selectors: list[str]):
        for sel in selectors:
            candidate = page.locator(sel).first
            try:
                if candidate.is_visible():
                    return candidate
            except Exception:
                continue
        return None

    def _navigate_to_seller_bids_ui(self, page: Page) -> bool:
        cfg = config.config.login
        logger.info("Navigating via UI: Bids → List of Bids")
        human_idle(page, 1.0, 2.5)
        dropdown = self._find_visible(page, list(cfg.bids_dropdown_selectors))
        if dropdown is None:
            for toggle_sel in (
                ".navbar-toggle:visible",
                "button[data-toggle='collapse']:visible",
            ):
                toggle = page.locator(toggle_sel).first
                try:
                    if toggle.is_visible():
                        human_click_element(page, toggle)
                        random_sleep(0.8, 1.5)
                        break
                except Exception:
                    continue
            dropdown = self._find_visible(page, list(cfg.bids_dropdown_selectors))
        if dropdown is None:
            logger.warning("Bids dropdown not found on page")
            return False
        human_click_element(page, dropdown)
        random_sleep(0.5, 1.0)
        link = self._find_visible(page, list(cfg.list_of_bids_selectors))
        if link is None:
            human_click_element(page, dropdown)
            random_sleep(0.5, 1.0)
            link = self._find_visible(page, list(cfg.list_of_bids_selectors))
        if link is None:
            logger.warning("List of Bids link not found")
            return False
        human_click_element(page, link)
        try:
            page.wait_for_url(re.compile(r".*seller-bids.*"), timeout=30_000)
        except Exception:
            pass
        if "seller-bids" in page.url:
            logger.info("Navigated to seller-bids: %s", page.url)
            return True
        logger.warning("After click URL: %s (expected seller-bids)", page.url)
        return False

    def _close_fulfilment_popups(self, page: Page, min_popups: int = 2) -> None:
        """Close all popups after login. No upper limit; stops when no close button found. Ensures at least min_popups close attempts before stopping."""
        logger.info("Waiting for and closing popups on fulfilment/home")
        ok_selectors = (
            "a.dialogBtnOk:visible",
            "a[data-item-id='dialogBtnOk']:visible",
            "button.flaticon-modal-close:visible",
        )
        fallback_selectors = (
            "button.close:visible",
            "button.btn-close:visible",
            ".swal2-close:visible",
            "button:has-text('OK'):visible",
            "button:has-text('Ok'):visible",
            "a:has-text('OK'):visible",
            "a:has-text('Ok'):visible",
            "button:has-text('No Thanks'):visible",
        )
        closed_count = 0
        no_button_streak = 0
        max_no_button_streak = 10  # avoid infinite loop when there are no popups
        while True:
            human_idle(page, 2.5, 5.0)
            btn = None
            for sel in ok_selectors + fallback_selectors:
                candidate = page.locator(sel).last
                try:
                    if candidate.is_visible():
                        btn = candidate
                        break
                except Exception:
                    continue
            if btn is None:
                no_button_streak += 1
                if (
                    closed_count >= min_popups
                    or no_button_streak >= max_no_button_streak
                ):
                    break
                continue
            no_button_streak = 0
            try:
                human_click_element(page, btn)
            except Exception:
                btn.click(force=True)
            closed_count += 1
            random_sleep(1.0, 2.0)
        logger.info("Popups closed: %d", closed_count)

    def _do_login(
        self,
        page: Page,
        login_id: str,
        password: str,
        otp: Optional[str] = None,
        max_captcha_retries: Optional[int] = None,
    ) -> bool:
        cfg = config.config.login
        seller_bids_url = f"{config.BASE_URL}/seller-bids"
        self._goto_with_retry(page, seller_bids_url)
        human_idle(page, 2.0, 4.0)

        logger.info("Step 1: loginid + captcha")
        login_loc = page.locator(cfg.login_id_selector)
        login_loc.wait_for(state="visible", timeout=config.ELEMENT_TIMEOUT)
        human_input_mixed(page, login_loc, login_id)

        captcha_retry_limit = (
            max_captcha_retries
            if max_captcha_retries is not None
            else config.CAPTCHA_OCR_RETRIES
        )
        for _ in range(captcha_retry_limit):
            if self._solve_and_fill_captcha(page):
                break
            self._refresh_captcha(page)
        else:
            if config.CAPTCHA_MANUAL_FALLBACK:
                manual = (
                    input("OCR did not recognize captcha. Enter it manually: ")
                    .strip()
                    .upper()
                )
                if manual:
                    human_type(page, login_loc, login_id)
                    human_type(page, page.locator(cfg.captcha_input_selector), manual)
                else:
                    return False
            else:
                return False

        submit_btn = page.locator(
            "input[type='submit'][value='Login'], button[type='submit'], "
            "input[value='Login'], button:has-text('Login'), .btn:has-text('Login')"
        ).first
        human_click_element(page, submit_btn)
        human_idle(page, 2.0, 4.0)

        logger.info("Step 2: password + OTP")
        pass_loc = page.locator(cfg.password_selector)
        captcha_retries = captcha_retry_limit
        while captcha_retries > 0:
            try:
                pass_loc.wait_for(state="visible", timeout=config.ELEMENT_TIMEOUT)
                break
            except Exception:
                captcha_retries -= 1
                logger.warning(
                    "Password field did not appear, attempts left: %d", captcha_retries
                )
                if (
                    page.locator(cfg.login_id_selector).is_visible()
                    and captcha_retries > 0
                ):
                    human_input_mixed(
                        page, page.locator(cfg.login_id_selector), login_id
                    )
                    if not self._solve_and_fill_captcha(page):
                        self._refresh_captcha(page)
                        continue
                    human_click_element(page, submit_btn)
                    random_sleep(1.5, 3.0)
                elif not page.locator(cfg.login_id_selector).is_visible():
                    raise
        else:
            if (
                config.CAPTCHA_MANUAL_FALLBACK
                and page.locator(cfg.login_id_selector).is_visible()
            ):
                manual = input("Captcha failed. Enter manually: ").strip().upper()
                if not manual:
                    return False
                human_input_mixed(page, page.locator(cfg.login_id_selector), login_id)
                page.locator(cfg.captcha_input_selector).fill("")
                human_type(page, page.locator(cfg.captcha_input_selector), manual)
                human_click_element(page, submit_btn)
                random_sleep(1.5, 3.0)
                pass_loc.wait_for(state="visible", timeout=config.ELEMENT_TIMEOUT)
            else:
                return False
        human_input_mixed(page, pass_loc, password)

        otp_btn = page.locator(cfg.generate_otp_button_selector)
        human_click_element(page, otp_btn)
        logger.info("OTP requested, waiting for input")
        random_sleep(2.0, 4.0)

        otp_loc = page.locator(cfg.otp_input_selector)
        otp_loc.wait_for(state="visible", timeout=config.ELEMENT_TIMEOUT)
        try:
            page.wait_for_function(
                """(selector) => {
                    const el = document.querySelector(selector);
                    return !!el && !el.disabled;
                }""",
                cfg.otp_input_selector,
                timeout=30_000,
            )
        except Exception:
            random_sleep(1.5, 3.0)

        if otp:
            otp_value = otp
        else:
            otp_value = wait_for_gem_otp_from_email(
                timeout_sec=120, poll_interval_sec=5
            )
            if not otp_value:
                otp_value = input("Enter OTP code (6 digits): ").strip()
        human_input_mixed(page, otp_loc, otp_value, paste_probability=0.55)

        final_submit = page.locator(
            "input[type='submit'], button[type='submit'], "
            "button:has-text('Login'), .btn:has-text('Login')"
        ).first
        human_click_element(page, final_submit)
        human_idle(page, 2.5, 5.0)

        try:
            page.wait_for_url(
                re.compile(r".*(seller-bids|fulfilment/home|oauth/doLogin).*"),
                timeout=45_000,
            )
            random_sleep(0.6, 1.2)
        except Exception:
            logger.debug("Final URL after OTP not awaited: %s", page.url)

        if "seller-bids" in page.url:
            logger.info("Already on seller-bids: %s", page.url)
            return True

        current_url = page.url or ""
        parsed = urlparse(current_url)
        is_fulfilment_home = "fulfilment.gem.gov.in" in (
            parsed.netloc or current_url
        ) and "/fulfilment/home" in (parsed.path or current_url)
        if is_fulfilment_home:
            self._close_fulfilment_popups(page, min_popups=2)
            return self._navigate_to_seller_bids_ui(page)
        if "doLogin" in page.url:
            logger.warning("Redirect to doLogin — session not established")
            return False
        if (
            page.locator(cfg.login_id_selector).is_visible()
            or page.locator(cfg.password_selector).is_visible()
        ):
            logger.warning("Login form still visible — login failed")
            return False
        logger.warning("Unexpected URL after OTP: %s", current_url)
        return False
