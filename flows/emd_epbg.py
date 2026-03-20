"""EMD/EPBG: go to page and click Save."""

import re
from typing import Any, Optional

from patchright.sync_api import Page

from utils import config
from browser.humanization import (
    human_click_element,
    human_idle,
    human_scroll_to_element,
    random_sleep,
)
from flows.base import BaseFlow
from logger import logger


class EmdEpbgFlow(BaseFlow):
    """Navigate to EMD/EPBG page and click Save."""

    name = "emd_epbg"

    def run(self, page: Page, **kwargs: Any) -> bool:
        timeout_ms = kwargs.get("timeout_ms")
        return self.process(page, timeout_ms=timeout_ms)

    def process(self, page: Page, timeout_ms: Optional[int] = None) -> bool:
        cfg = config.config.emd_epbg
        timeout = timeout_ms if timeout_ms is not None else config.ELEMENT_TIMEOUT
        human_idle(page, 0.3, 0.6)

        if cfg.epbgemd_url_pattern not in (page.url or ""):
            try:
                link = (
                    page.locator(cfg.emd_epbg_link_selector)
                    .filter(has_text=re.compile(r"EMD\s*/\s*EPBG", re.I))
                    .first
                )
                link.wait_for(state="visible", timeout=timeout)
                human_click_element(page, link, timeout_ms=timeout)
                page.wait_for_load_state("domcontentloaded", timeout=timeout)
                human_idle(page, 1.0, 2.0)
            except Exception as e:
                logger.warning("EMD/EPBG: navigation failed: %s", e)
                return False
        if cfg.epbgemd_url_pattern not in (page.url or ""):
            logger.warning("EMD/EPBG: page not open")
            return False

        def _accept(dialog):
            dialog.accept()

        page.on("dialog", _accept)

        save_btn = None
        for selector in cfg.save_button_selectors:
            try:
                loc = page.locator(selector).first
                if loc.count() > 0 and loc.is_visible():
                    save_btn = loc
                    break
            except Exception:
                continue
        if save_btn is None:
            try:
                save_btn = page.get_by_role(
                    "button", name=re.compile(r"Save", re.I)
                ).first
                if not save_btn.is_visible():
                    save_btn = None
            except Exception:
                pass
        if save_btn is None:
            logger.warning("EMD/EPBG: Save button not found")
            return False
        try:
            human_scroll_to_element(page, save_btn)
            random_sleep(0.2, 0.4)
            human_click_element(page, save_btn, timeout_ms=timeout)
            logger.info("EMD/EPBG: Save button clicked")
            human_idle(page, 1.0, 2.0)
            return True
        except Exception as e:
            logger.warning("EMD/EPBG: failed to click Save: %s", e)
            return False
