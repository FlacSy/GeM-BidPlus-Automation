"""
Detect current Bid Participation step from sidebar: li.completed / li.active and link text.
Allows running only the required flow and skipping already completed steps.
"""

from dataclasses import dataclass
from typing import Optional

from patchright.sync_api import Page

from utils import config
from logger import logger


@dataclass
class BidParticipationState:
    """State of Bid Participation steps on the page."""

    current_flow_id: Optional[str]
    completed_flow_ids: list[str]
    all_flow_ids: list[str]

    @property
    def flows_remaining(self) -> list[str]:
        """List of flow ids still to run (current and all following)."""
        if self.current_flow_id is None:
            return []
        try:
            idx = self.all_flow_ids.index(self.current_flow_id)
            return self.all_flow_ids[idx:]
        except ValueError:
            return []

    @property
    def all_completed(self) -> bool:
        return (
            len(self.completed_flow_ids) == len(self.all_flow_ids)
            and self.current_flow_id is None
        )


def _normalize_label(text: str) -> str:
    return (text or "").strip()


def _flow_id_from_label(label: str) -> Optional[str]:
    fd = config.config.flow_detector
    normalized = _normalize_label(label)
    return fd.label_to_flow_id.get(normalized)


def detect_bid_participation_state(
    page: Page, timeout_ms: int = 5000
) -> Optional[BidParticipationState]:
    """
    Detect from Bid Participation sidebar which step is active (li.active)
    and which are completed (li.completed). Returns BidParticipationState or None
    if the step block is not found (not a Bid Participation page or different layout).
    """
    fd = config.config.flow_detector
    try:
        list_el = page.locator(fd.progress_list_selector).first
        list_el.wait_for(state="attached", timeout=timeout_ms)
    except Exception as e:
        logger.debug("Flow detector: progress-indicator block not found: %s", e)
        return None

    completed: list[str] = []
    current_flow_id: Optional[str] = None
    seen_order: list[str] = []

    try:
        items = page.locator(fd.step_item_selector).all()
    except Exception as e:
        logger.debug("Flow detector: failed to get step elements: %s", e)
        return None

    for li in items:
        try:
            link = li.locator("a").first
            if link.count() == 0:
                continue
            label = link.inner_text()
            flow_id = _flow_id_from_label(label)
            if flow_id is None:
                continue
            if flow_id not in seen_order:
                seen_order.append(flow_id)

            classes = li.get_attribute("class") or ""
            if fd.step_active_class in classes:
                current_flow_id = flow_id
            elif fd.step_completed_class in classes:
                if flow_id not in completed:
                    completed.append(flow_id)
        except Exception as e:
            logger.debug("Flow detector: error parsing step: %s", e)
            continue

    if not seen_order:
        return None

    all_flow_ids = [f for f in fd.flow_order if f in seen_order]
    if not all_flow_ids:
        all_flow_ids = seen_order

    state = BidParticipationState(
        current_flow_id=current_flow_id,
        completed_flow_ids=completed,
        all_flow_ids=all_flow_ids,
    )
    logger.info(
        "Flow detector: current=%s, completed=%s, remaining=%s",
        state.current_flow_id,
        state.completed_flow_ids,
        state.flows_remaining,
    )
    return state


def detect_current_flow_from_url(page: Page) -> Optional[str]:
    """
    Fallback: determine current flow from URL when sidebar is not found.
    """
    url = (page.url or "").lower()
    if "biddoc" in url:
        return "upload_documents"
    if "epbgemd" in url:
        return "emd_epbg"
    if "sellerverify" in url or "sellerVerify" in url:
        return "verify_bid"
    if "finalize" in url:
        return "offer_price"
    if "sellerbid" in url and ("catalogue" in url or "select" in url):
        return "catalogue"
    return None


def get_current_flow_id(page: Page, timeout_ms: int = 5000) -> Optional[str]:
    """
    Return the flow id that should run now: from sidebar or from URL.
    """
    state = detect_bid_participation_state(page, timeout_ms=timeout_ms)
    if state is not None and state.current_flow_id is not None:
        return state.current_flow_id
    return detect_current_flow_from_url(page)
