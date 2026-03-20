"""Verify Bid Participation: consent checkbox, Verify with OTP, enter OTP in modal."""

import re
import time
from typing import Any, Optional

from patchright.sync_api import Page

from utils import config
from browser.humanization import (
    human_click_element,
    human_idle,
    human_input_mixed,
    human_scroll_to_element,
    random_sleep,
)
from utils.email_client import wait_for_gem_otp_from_email
from flows.base import BaseFlow
from logger import logger


class VerifyBidFlow(BaseFlow):
    """Verify Bid: I agree checkbox, Verify with OTP button, enter OTP in modal."""

    name = "verify_bid"

    def run(self, page: Page, **kwargs: Any) -> bool:
        otp = kwargs.get("otp")
        timeout_ms = kwargs.get("timeout_ms")
        return self.process(page, otp=otp, timeout_ms=timeout_ms)

    def _find_agree_checkbox(self, page: Page):
        vb = config.config.verify_bid
        agree_re = vb.agree_label_re
        try:
            by_label = page.get_by_label(agree_re)
            if by_label.first.count() > 0:
                return by_label.first
        except Exception:
            pass
        try:
            for loc in page.locator("input[type='checkbox']").all():
                try:
                    if not loc.is_visible():
                        continue
                    parent = loc.locator(
                        "xpath=ancestor::*[contains(., 'agree') or contains(., 'Terms') or contains(., 'Bid Participation')][1]"
                    )
                    if parent.count() > 0:
                        return loc
                except Exception:
                    continue
        except Exception:
            pass
        try:
            if page.get_by_text(agree_re).first.count() > 0:
                for loc in page.locator("input[type='checkbox']").all():
                    if loc.is_visible():
                        return loc
        except Exception:
            pass
        return None

    def process(
        self,
        page: Page,
        otp: Optional[str] = None,
        timeout_ms: Optional[int] = None,
    ) -> bool:
        vb = config.config.verify_bid
        timeout = timeout_ms if timeout_ms is not None else config.ELEMENT_TIMEOUT
        human_idle(page, 0.3, 0.6)

        if vb.seller_verify_url_pattern not in (page.url or ""):
            try:
                link = (
                    page.locator(vb.verify_link_selector)
                    .filter(has_text=re.compile(r"Verify\s+Bid\s+Participation", re.I))
                    .first
                )
                link.wait_for(state="visible", timeout=timeout)
                human_click_element(page, link, timeout_ms=timeout)
                page.wait_for_load_state("domcontentloaded", timeout=timeout)
                human_idle(page, 1.0, 2.0)
            except Exception as e:
                logger.warning("Verify Bid: navigation failed: %s", e)
                return False
        if vb.seller_verify_url_pattern not in (page.url or ""):
            logger.warning("Verify Bid: sellerVerify page not open")
            return False

        checkbox = self._find_agree_checkbox(page)
        if checkbox is None:
            try:
                checkbox = page.locator("input[type='checkbox']").first
                if not checkbox.is_visible():
                    checkbox = None
            except Exception:
                pass
        if checkbox is not None:
            try:
                human_scroll_to_element(page, checkbox)
                random_sleep(0.2, 0.4)
                if not checkbox.is_checked():
                    try:
                        checkbox.check(force=True)
                    except Exception:
                        human_click_element(page, checkbox, timeout_ms=timeout)
                logger.info("Verify Bid: consent checkbox checked")
                random_sleep(0.5, 1.0)
            except Exception as e:
                logger.warning("Verify Bid: checkbox: %s", e)
        else:
            logger.warning("Verify Bid: consent checkbox not found")

        verify_btn = None
        for selector in vb.verify_otp_button_selectors:
            try:
                loc = page.locator(selector).first
                if loc.count() > 0 and loc.is_visible():
                    verify_btn = loc
                    break
            except Exception:
                continue
        if verify_btn is None:
            try:
                verify_btn = page.get_by_role(
                    "button", name=re.compile(r"Verify\s+with\s+OTP", re.I)
                ).first
                if not verify_btn.is_visible():
                    verify_btn = None
            except Exception:
                pass
        if verify_btn is None:
            logger.warning("Verify Bid: Verify with OTP button not found")
            return False

        def _click_verify_with_otp(do_scroll: bool) -> bool:
            try:
                if do_scroll:
                    human_scroll_to_element(page, verify_btn)
                    random_sleep(0.2, 0.4)
                human_click_element(page, verify_btn, timeout_ms=timeout)
                logger.info("Verify Bid: Verify with OTP button clicked")
                return True
            except Exception:
                try:
                    verify_btn.click(force=True)
                    return True
                except Exception as e2:
                    logger.warning("Verify Bid: click failed: %s", e2)
                    return False

        delay_after_otp_click_min = getattr(
            vb, "otp_request_delay_after_click_min", 4.0
        )
        delay_after_otp_click_max = getattr(
            vb, "otp_request_delay_after_click_max", 7.0
        )
        wrong_check_wait_ms = getattr(vb, "otp_wrong_check_wait_ms", 8000)

        if not _click_verify_with_otp(do_scroll=True):
            return False
        human_idle(page, delay_after_otp_click_min, delay_after_otp_click_max)

        deadline = time.monotonic() + (vb.otp_modal_wait_ms / 1000.0)
        while time.monotonic() < deadline:
            for selector in vb.otp_modal_container_selectors:
                try:
                    loc = page.locator(selector).first
                    if loc.count() > 0 and loc.is_visible():
                        break
                except Exception:
                    continue
            else:
                random_sleep(0.4, 0.8)
                continue
            break
        else:
            human_idle(page, 4.0, 6.0)

        otp_input = None
        for selector in vb.otp_modal_input_selectors:
            try:
                loc = page.locator(selector).first
                loc.wait_for(state="visible", timeout=vb.otp_input_try_ms)
                if loc.is_visible():
                    otp_input = loc
                    break
            except Exception:
                continue
        if otp_input is None:
            logger.warning("Verify Bid: OTP input not found")
            return False

        if otp is not None:
            otp_value = otp
        else:
            otp_value = wait_for_gem_otp_from_email(timeout_sec=90, poll_interval_sec=5)
            if not otp_value:
                otp_value = input("Enter OTP for Verify Bid (6 digits): ").strip()
        if not otp_value:
            logger.warning("Verify Bid: OTP not entered")
            return False
        try:
            human_input_mixed(
                page, otp_input, otp_value, paste_probability=0.6, timeout_ms=timeout
            )
            random_sleep(0.3, 0.6)
        except Exception as e:
            logger.warning("Verify Bid: OTP input: %s", e)
            return False

        submit_btn = None
        for selector in vb.otp_modal_submit_selectors:
            try:
                loc = page.locator(selector).first
                if loc.count() > 0 and loc.is_visible():
                    submit_btn = loc
                    break
            except Exception:
                continue
        if submit_btn is None:
            try:
                submit_btn = (
                    page.locator(vb.otp_modal_id)
                    .locator("input[value='Verify'], input.verifyotp_bid")
                    .first
                )
                if not submit_btn.is_visible():
                    submit_btn = None
            except Exception:
                pass
        if submit_btn is None:
            return False
        try:
            human_click_element(page, submit_btn, timeout_ms=timeout)
        except Exception:
            try:
                submit_btn.click(force=True)
            except Exception as e2:
                logger.warning("Verify Bid: OTP submit button: %s", e2)
                return False
        logger.info("Verify Bid: OTP submitted")
        human_idle(
            page, wrong_check_wait_ms / 1000.0, (wrong_check_wait_ms + 500) / 1000.0
        )
        return True
