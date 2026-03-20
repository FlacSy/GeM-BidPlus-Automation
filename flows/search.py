"""Search on Bid Listing, Participate, Compliance modal, View Details."""

from typing import Any, Optional

from patchright.sync_api import Page

from utils import config
from browser.humanization import (
    human_click_element,
    human_idle,
    human_input_mixed,
    random_sleep,
)
from flows.base import BaseFlow
from logger import logger


class SearchFlow(BaseFlow):
    """Search by bid number: Exact Bid Search → Participate → Compliance (No, No, Yes)."""

    name = "search"

    def run(self, page: Page, **kwargs: Any) -> bool:
        """Full cycle: search by search_value, click Participate, fill Compliance modal."""
        search_value = (kwargs.get("search_value") or "").strip()
        timeout_ms = kwargs.get("timeout_ms")
        if not search_value:
            logger.warning("SearchFlow: empty search value")
            return False
        if not self.exact_bid_search(page, search_value, timeout_ms=timeout_ms):
            return False
        if not self.click_first_participate(page, timeout_ms=timeout_ms):
            return False
        self.fill_compliance_modal(page, timeout_ms=timeout_ms)
        return True

    def ensure_ongoing_bids_filter(
        self, page: Page, timeout_ms: Optional[int] = None
    ) -> bool:
        timeout = timeout_ms if timeout_ms is not None else config.ELEMENT_TIMEOUT
        cfg = config.config.search
        try:
            loc = page.locator(cfg.ongoing_bids_filter_selector).first
            loc.wait_for(state="attached", timeout=timeout)
            if not loc.is_checked():
                loc.check(force=True)
                random_sleep(0.8, 1.5)
                logger.info("Ongoing Bids filter enabled (Available for participation)")
            return True
        except Exception as e:
            logger.warning("Failed to enable ongoing_bids filter: %s", e)
            return False

    def exact_bid_search(
        self,
        page: Page,
        search_value: str,
        *,
        timeout_ms: Optional[int] = None,
    ) -> bool:
        timeout = timeout_ms if timeout_ms is not None else config.ELEMENT_TIMEOUT
        cfg = config.config.search
        search_value = (search_value or "").strip()
        if not search_value:
            return False
        human_idle(page, 0.8, 1.5)
        self.ensure_ongoing_bids_filter(page, timeout_ms=timeout)

        dropdown = page.locator(cfg.search_dropdown_selector).first
        try:
            dropdown.wait_for(state="visible", timeout=timeout)
        except Exception as e:
            logger.error("Search type dropdown not found: %s", e)
            return False
        human_click_element(page, dropdown, timeout_ms=timeout)
        random_sleep(0.4, 0.9)

        exact_bid_link = page.locator(cfg.exact_bid_search_link_selector).first
        try:
            exact_bid_link.wait_for(state="visible", timeout=timeout)
            human_click_element(page, exact_bid_link, timeout_ms=timeout)
        except Exception as e:
            logger.error("Exact Bid Search item not found: %s", e)
            return False
        random_sleep(0.3, 0.7)

        search_input = page.locator(cfg.search_input_selector)
        try:
            search_input.wait_for(state="visible", timeout=timeout)
            human_input_mixed(
                page,
                search_input,
                search_value,
                paste_probability=0.25,
                timeout_ms=timeout,
            )
        except Exception as e:
            logger.error("Failed to enter value in search field: %s", e)
            return False
        random_sleep(0.2, 0.5)

        search_btn = page.locator(cfg.search_button_selector).first
        try:
            search_btn.wait_for(state="visible", timeout=timeout)
            human_click_element(page, search_btn, timeout_ms=timeout)
        except Exception as e:
            logger.error("Search button not found: %s", e)
            return False
        logger.info("Search done: Exact Bid Search, value '%s'", search_value)
        human_idle(page, 1.5, 3.0)
        return True

    def fill_compliance_modal(
        self, page: Page, timeout_ms: Optional[int] = None
    ) -> bool:
        timeout = timeout_ms if timeout_ms is not None else config.ELEMENT_TIMEOUT
        cfg = config.config.search
        try:
            modal = page.locator(cfg.compliance_modal_selector)
            modal.wait_for(state="visible", timeout=timeout)
        except Exception as e:
            logger.warning("Compliance modal did not appear (skipping): %s", e)
            return False
        human_idle(page, 0.5, 1.0)
        for label, locator in (
            ("1. No", page.locator(cfg.compliance_q1_no_selector)),
            ("2. No", page.locator(cfg.compliance_q2_no_selector)),
            ("3. Yes", page.locator(cfg.compliance_q3_yes_selector)),
        ):
            try:
                locator.wait_for(state="visible", timeout=timeout)
                human_click_element(page, locator, timeout_ms=timeout)
                random_sleep(0.2, 0.5)
            except Exception as e:
                logger.error("Failed to select %s: %s", label, e)
                return False
        save_btn = page.locator(cfg.compliance_save_button_selector).first
        try:
            save_btn.wait_for(state="visible", timeout=timeout)
            human_click_element(page, save_btn, timeout_ms=timeout)
        except Exception as e:
            logger.error("Failed to click Save in Compliance modal: %s", e)
            return False
        logger.info("Compliance modal: No, No, Yes → Save")
        human_idle(page, 1.0, 2.0)
        return True

    def click_first_participate(
        self, page: Page, timeout_ms: Optional[int] = None
    ) -> bool:
        timeout = timeout_ms if timeout_ms is not None else config.ELEMENT_TIMEOUT
        cfg = config.config.search
        human_idle(page, 1.0, 2.0)
        participate_btn = page.locator(cfg.first_participate_button_selector).first
        try:
            participate_btn.wait_for(state="visible", timeout=timeout)
        except Exception as e:
            logger.error("Participate button not found: %s", e)
            return False
        human_click_element(page, participate_btn, timeout_ms=timeout)
        logger.info("Clicked Participate on first result")
        human_idle(page, 1.0, 2.0)
        return True

    def click_first_view_details(
        self, page: Page, timeout_ms: Optional[int] = None
    ) -> Optional[Page]:
        timeout = timeout_ms if timeout_ms is not None else config.ELEMENT_TIMEOUT
        cfg = config.config.search
        human_idle(page, 1.0, 2.0)
        first_link = page.locator(cfg.first_view_details_selector).first
        try:
            first_link.wait_for(state="visible", timeout=timeout)
        except Exception as e:
            logger.error("First result (View Details) not found: %s", e)
            return None
        with page.context.expect_page() as new_page_info:
            human_click_element(page, first_link, timeout_ms=timeout)
        try:
            new_page = new_page_info.value
            new_page.wait_for_load_state("domcontentloaded", timeout=timeout)
            logger.info("Opened Bid detail page: %s", new_page.url)
            human_idle(new_page, 0.8, 1.5)
            return new_page
        except Exception as e:
            logger.warning("New tab did not open after View Details click: %s", e)
            return None
