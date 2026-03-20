"""Catalogue Offering: for each row Select Catalogue -> ENCRYPT & SAVE."""

import re
import time
from typing import Any, Optional

from patchright.sync_api import Page

from utils import config
from browser.humanization import (
    human_click_element,
    human_idle,
    human_scroll,
    human_scroll_to_element,
    random_sleep,
)
from flows.base import BaseFlow
from logger import logger


class CatalogueFlow(BaseFlow):
    """Process all catalogue rows: Select Catalogue → ENCRYPT & SAVE → Continue."""

    name = "catalogue"

    def run(self, page: Page, **kwargs: Any) -> int:
        timeout_ms = kwargs.get("timeout_ms")
        return self.process_all_rows(page, timeout_ms=timeout_ms)

    def _find_save_button(self, page: Page):
        cfg = config.config.catalogue
        name_re = re.compile(r"ENCRYPT|Save", re.IGNORECASE)
        try:
            by_text = page.get_by_role("button", name=name_re)
            if by_text.first.is_visible():
                return by_text.first
        except Exception:
            pass
        try:
            by_text = page.locator(
                "input[type='button'], input[type='submit'], button"
            ).filter(has_text=name_re)
            if by_text.first.is_visible():
                return by_text.first
        except Exception:
            pass
        for selector in cfg.save_button_selectors:
            try:
                loc = page.locator(selector).first
                if loc.count() > 0 and loc.is_visible():
                    return loc
            except Exception:
                continue
        return None

    def _wait_ajax_then_save_button(self, page: Page, timeout_ms: int) -> bool:
        cfg = config.config.catalogue
        try:
            page.locator(cfg.loader_selector).wait_for(
                state="hidden", timeout=timeout_ms
            )
        except Exception:
            pass
        random_sleep(0.8, 1.5)
        deadline = time.monotonic() + (timeout_ms / 1000.0)
        while time.monotonic() < deadline:
            save_btn = self._find_save_button(page)
            if save_btn is not None:
                try:
                    save_btn.scroll_into_view_if_needed(timeout=5000)
                    random_sleep(0.2, 0.5)
                    return True
                except Exception:
                    pass
            human_scroll(page, delta_y=cfg.scroll_step_px)
            random_sleep(0.2, 0.4)
        return False

    def process_all_rows(self, page: Page, timeout_ms: Optional[int] = None) -> int:
        timeout = timeout_ms if timeout_ms is not None else config.ELEMENT_TIMEOUT
        cfg = config.config.catalogue
        human_idle(page, 1.0, 2.0)

        select_buttons = page.locator(cfg.select_catalogue_button_selector)
        try:
            select_buttons.first.wait_for(state="visible", timeout=timeout)
        except Exception as e:
            logger.warning("Select Catalogue buttons not found: %s", e)
            return 0

        rows = page.locator(cfg.participate_tech_seller_selector)
        count = rows.count()
        if count == 0:
            logger.info("No .participateTechseller rows found")
            return 0

        logger.info("Found %d rows with Select Catalogue", count)
        processed = 0

        for i in range(count):
            rows = page.locator(cfg.participate_tech_seller_selector)
            if i >= rows.count():
                break
            row = rows.nth(i)
            try:
                row.wait_for(state="visible", timeout=timeout)
            except Exception as e:
                logger.warning("Row %d: container not visible: %s", i + 1, e)
                continue
            try:
                human_scroll_to_element(page, row)
            except Exception:
                pass
            random_sleep(0.3, 0.6)

            def _is_specs_response(response):
                return "getSelectedServiceSpecs" in (response.url or "")

            try:
                with page.expect_response(
                    _is_specs_response, timeout=cfg.ajax_response_timeout_ms
                ):
                    human_click_element(page, row, timeout_ms=timeout)
            except Exception as e:
                logger.warning(
                    "Row %d: getSelectedServiceSpecs response not received: %s",
                    i + 1,
                    e,
                )
            random_sleep(0.5, 1.0)

            if not self._wait_ajax_then_save_button(page, cfg.save_button_wait_ms):
                logger.warning("Row %d: ENCRYPT & SAVE button not found", i + 1)
                continue
            save_btn = self._find_save_button(page)
            if save_btn is None:
                continue
            try:
                save_btn.scroll_into_view_if_needed(timeout=timeout)
                random_sleep(0.15, 0.35)
                human_click_element(page, save_btn, timeout_ms=timeout)
            except Exception as e:
                logger.warning("Row %d: failed to click ENCRYPT & SAVE: %s", i + 1, e)
                continue
            processed += 1
            logger.info(
                "Processed row %d/%d (Select Catalogue → ENCRYPT & SAVE)", i + 1, count
            )
            human_idle(page, 1.0, 2.0)
            if i + 1 < count:
                next_row = page.locator(cfg.participate_tech_seller_selector).nth(i + 1)
                try:
                    human_scroll_to_element(page, next_row)
                    random_sleep(0.3, 0.6)
                except Exception:
                    pass

        if processed > 0:
            try:
                continue_btn = page.locator(cfg.continue_button_selector).first
                continue_btn.wait_for(state="visible", timeout=timeout)
                human_scroll_to_element(page, continue_btn)
                random_sleep(0.3, 0.6)
                human_click_element(page, continue_btn, timeout_ms=timeout)
                logger.info("Clicked Continue button")
                human_idle(page, 1.0, 2.0)
            except Exception as e:
                logger.warning("Continue button not found or not clicked: %s", e)
        return processed
