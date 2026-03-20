"""Offer Price: fill price fields and click SHOW ESTIMATED PRICE on finalize page."""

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
from flows.base import BaseFlow
from logger import logger


class OfferPriceFlow(BaseFlow):
    """Fill price (default 3.85), SHOW ESTIMATED PRICE, Proceed modal, ENCRYPT&SAVE."""

    name = "offer_price"

    def run(self, page: Page, **kwargs: Any) -> bool:
        value = kwargs.get("value")
        timeout_ms = kwargs.get("timeout_ms")
        return self.fill_and_show_estimated(page, value=value, timeout_ms=timeout_ms)

    def _find_offer_price_inputs(self, page: Page) -> list:
        cfg = config.config.offer_price
        seen: set[str] = set()
        inputs = []
        for selector in cfg.offer_price_input_selectors:
            try:
                for loc in page.locator(selector).all():
                    try:
                        if not loc.is_visible():
                            continue
                        name = (loc.get_attribute("name") or "").strip()
                        id_attr = (loc.get_attribute("id") or "").strip()
                        key = f"{name}|{id_attr}" or selector
                        if key and key in seen:
                            continue
                        if key:
                            seen.add(key)
                        inputs.append(loc)
                    except Exception:
                        continue
            except Exception:
                continue
        return inputs

    def _find_show_estimated_price_button(self, page: Page):
        cfg = config.config.offer_price
        name_re = cfg.show_estimated_price_re
        by_text = page.get_by_text(name_re)
        try:
            if by_text.first.is_visible():
                return by_text.first
        except Exception:
            pass
        for getter in [
            lambda: page.get_by_role("button", name=name_re).first,
            lambda: page.get_by_role("link", name=name_re).first,
        ]:
            try:
                loc = getter()
                if loc.is_visible():
                    return loc
            except Exception:
                pass
        try:
            for loc in by_text.all():
                if loc.is_visible():
                    return loc
        except Exception:
            pass
        return None

    def _scroll_modal_and_click_proceed(self, page: Page, timeout_ms: int) -> bool:
        cfg = config.config.offer_price
        try:
            modal = page.locator(cfg.estimated_price_modal_selector)
            modal.wait_for(state="visible", timeout=cfg.modal_appear_wait_ms)
        except Exception as e:
            logger.warning("Offer Price: Total Price modal did not appear: %s", e)
            return False
        random_sleep(cfg.modal_scroll_delay_min, cfg.modal_scroll_delay_max)
        body = page.locator(cfg.estimated_price_modal_body_selector).first
        try:
            body.evaluate("el => { el.scrollTop = el.scrollHeight; }")
            random_sleep(0.3, 0.6)
        except Exception:
            pass
        proceed_btn = page.locator(cfg.proceed_button_selector).first
        try:
            proceed_btn.wait_for(state="visible", timeout=timeout_ms)
            human_scroll_to_element(page, proceed_btn)
            random_sleep(0.2, 0.4)
            human_click_element(page, proceed_btn, timeout_ms=timeout_ms)
            logger.info("Clicked Proceed in Total Price modal")
            human_idle(page, 1.0, 2.0)
            return True
        except Exception as e:
            try:
                by_text = page.locator(cfg.estimated_price_modal_selector).get_by_role(
                    "button", name=re.compile(r"Proceed", re.I)
                )
                if by_text.first.is_visible():
                    human_click_element(page, by_text.first, timeout_ms=timeout_ms)
                    return True
            except Exception:
                pass
            logger.warning("Offer Price: failed to click Proceed: %s", e)
            return False

    def _wait_and_click_encrypt_save(self, page: Page, timeout_ms: int) -> bool:
        cfg = config.config.offer_price
        try:
            page.locator(cfg.estimated_price_modal_selector).wait_for(
                state="hidden", timeout=cfg.modal_close_wait_ms
            )
        except Exception:
            pass
        random_sleep(0.5, 1.0)
        encrypt_btn = None
        deadline = time.monotonic() + (cfg.encrypt_save_wait_ms / 1000.0)
        while time.monotonic() < deadline:
            for selector in cfg.encrypt_save_selectors:
                try:
                    loc = page.locator(selector).first
                    if loc.count() > 0 and loc.is_visible():
                        encrypt_btn = loc
                        break
                except Exception:
                    continue
            if encrypt_btn is not None:
                break
            try:
                by_role = page.get_by_role(
                    "button", name=re.compile(r"Encrypt\s*&\s*Save", re.I)
                )
                if by_role.first.is_visible():
                    encrypt_btn = by_role.first
                    break
            except Exception:
                pass
            try:
                by_input = page.locator(
                    "input[type='button'], input[type='submit']"
                ).filter(has_text=re.compile(r"Encrypt|Save", re.I))
                if by_input.first.is_visible():
                    encrypt_btn = by_input.first
                    break
            except Exception:
                pass
            random_sleep(0.3, 0.5)
        if encrypt_btn is None:
            logger.warning("Offer Price: ENCRYPT&SAVE button not found")
            return False

        def _accept(dialog):
            dialog.accept()

        page.on("dialog", _accept)
        try:
            human_scroll_to_element(page, encrypt_btn)
            random_sleep(0.2, 0.4)
            human_click_element(page, encrypt_btn, timeout_ms=timeout_ms)
            logger.info("Clicked ENCRYPT&SAVE button")
            human_idle(page, 1.0, 2.0)
            return True
        except Exception as e:
            logger.warning("Offer Price: failed to click ENCRYPT&SAVE: %s", e)
            return False

    def fill_and_show_estimated(
        self,
        page: Page,
        value: Optional[str] = None,
        timeout_ms: Optional[int] = None,
    ) -> bool:
        cfg = config.config.offer_price
        timeout = timeout_ms if timeout_ms is not None else config.ELEMENT_TIMEOUT
        value = (value or "").strip() or cfg.default_offer_price_value
        human_idle(page, 0.8, 1.5)

        deadline = time.monotonic() + (cfg.offer_price_page_wait_ms / 1000.0)
        inputs = []
        while time.monotonic() < deadline:
            if "finalize" in (page.url or ""):
                inputs = self._find_offer_price_inputs(page)
                if inputs:
                    break
            random_sleep(0.3, 0.6)
        if not inputs:
            inputs = self._find_offer_price_inputs(page)

        if not inputs:
            logger.warning("Offer Price: price inputs not found")
        else:
            logger.info("Offer Price: found %d price inputs", len(inputs))
            for i, inp in enumerate(inputs):
                try:
                    inp.scroll_into_view_if_needed(timeout=timeout)
                    random_sleep(0.15, 0.35)
                    human_input_mixed(
                        page, inp, value, paste_probability=0.3, timeout_ms=timeout
                    )
                    random_sleep(0.2, 0.5)
                except Exception as e:
                    logger.warning("Offer Price: input %d: %s", i + 1, e)
            last_inp = inputs[-1]
            try:
                last_inp.evaluate("el => el.blur()")
            except Exception:
                try:
                    page.keyboard.press("Tab")
                except Exception:
                    pass
            random_sleep(
                cfg.show_button_after_blur_delay_min,
                cfg.show_button_after_blur_delay_max,
            )

        human_idle(page, 0.3, 0.6)
        deadline_btn = time.monotonic() + (cfg.show_button_wait_ms / 1000.0)
        btn = None
        while time.monotonic() < deadline_btn:
            btn = self._find_show_estimated_price_button(page)
            if btn is not None:
                break
            random_sleep(
                cfg.show_button_poll_ms / 1000.0,
                (cfg.show_button_poll_ms + 200) / 1000.0,
            )
        if btn is None:
            logger.warning("Offer Price: SHOW ESTIMATED PRICE button not found")
            return len(inputs) > 0
        try:
            human_scroll_to_element(page, btn)
            random_sleep(0.2, 0.5)
            human_click_element(page, btn, timeout_ms=timeout)
            logger.info("Clicked SHOW ESTIMATED PRICE button")
            human_idle(page, 1.0, 2.0)
            self._scroll_modal_and_click_proceed(page, timeout)
            self._wait_and_click_encrypt_save(page, timeout)
            return True
        except Exception as e:
            logger.warning("Offer Price: %s", e)
            return False
