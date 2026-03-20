"""Humanization: random delays, character-by-character typing, Bezier mouse movement, clicks and scroll with pauses. Sync API for patchright."""

import random
import time
from typing import TYPE_CHECKING, Optional, Tuple

if TYPE_CHECKING:
    from patchright.sync_api import Page, Locator


def random_sleep(min_sec: float, max_sec: float) -> None:
    """Random pause within the given range."""
    time.sleep(random.uniform(min_sec, max_sec))


def human_click_element(
    page: "Page",
    locator: "Locator",
    button: str = "left",
    click_count: int = 1,
    timeout_ms: int = 10_000,
) -> None:
    """
    Native click via Patchright: hover → pause → click.
    Patchright generates trusted events indistinguishable from a real user.
    """
    locator.wait_for(state="visible", timeout=timeout_ms)
    locator.scroll_into_view_if_needed(timeout=timeout_ms)
    random_sleep(0.15, 0.45)
    locator.hover(timeout=timeout_ms)
    random_sleep(0.08, 0.3)
    locator.click(button=button, click_count=click_count, timeout=timeout_ms)
    random_sleep(0.12, 0.35)


def human_type(
    page: "Page",
    locator: "Locator",
    text: str,
    min_delay_ms: int = 80,
    max_delay_ms: int = 220,
    clear_first: bool = True,
    timeout_ms: int = 10_000,
) -> None:
    """
    Type text character by character with random delays; slightly longer pause after space.
    """
    locator.wait_for(state="visible", timeout=timeout_ms)
    if clear_first:
        human_click_element(page, locator)
        random_sleep(0.15, 0.4)
        locator.press("Control+a")
        time.sleep(random.uniform(0.05, 0.15))
        locator.press("Backspace")
        random_sleep(0.1, 0.25)
    for i, ch in enumerate(text):
        delay_ms = random.randint(min_delay_ms, max_delay_ms)
        if ch == " ":
            delay_ms = int(delay_ms * 1.2) + random.randint(20, 80)
        elif random.random() < 0.03:
            delay_ms += random.randint(50, 150)
        locator.press_sequentially(ch, delay=delay_ms)


def human_input_mixed(
    page: "Page",
    locator: "Locator",
    text: str,
    clear_first: bool = True,
    timeout_ms: int = 10_000,
    paste_probability: float = 0.35,
) -> None:
    locator.wait_for(state="visible", timeout=timeout_ms)
    human_click_element(page, locator, timeout_ms=timeout_ms)
    random_sleep(0.1, 0.25)
    if clear_first:
        locator.press("Control+a")
        random_sleep(0.03, 0.12)
        locator.press("Backspace")
        random_sleep(0.08, 0.2)

    i = 0
    while i < len(text):
        remaining = len(text) - i
        chunk = text[i : i + min(random.randint(2, 5), remaining)]

        if remaining >= 3 and random.random() < paste_probability:
            page.keyboard.insert_text(chunk)
            random_sleep(0.05, 0.2)
        else:
            for ch in chunk:
                delay_ms = random.randint(70, 190)
                locator.press_sequentially(ch, delay=delay_ms)
        i += len(chunk)


def human_idle(page: "Page", min_sec: float = 1.5, max_sec: float = 4.0) -> None:
    """
    Simulate 'user looking at page': pause + random light scroll or mouse move (not always).
    """
    random_sleep(min_sec, max_sec)
    action = random.random()
    if action < 0.3:
        page.mouse.wheel(0, random.randint(-40, 60))
        random_sleep(0.1, 0.3)
    elif action < 0.5:
        vp = page.viewport_size or {"width": 1280, "height": 800}
        page.mouse.move(
            random.uniform(200, vp["width"] - 200),
            random.uniform(200, vp["height"] - 200),
        )
        random_sleep(0.1, 0.25)


def human_scroll(page: "Page", delta_y: int = 300, steps: Optional[int] = None) -> None:
    """Scroll in chunks with pauses (simulate inertia)."""
    steps = steps or max(5, abs(delta_y) // 80)
    step = delta_y / steps
    for _ in range(steps):
        page.mouse.wheel(0, step)
        time.sleep(random.uniform(0.05, 0.15))
    random_sleep(0.2, 0.5)


def human_scroll_to_element(page: "Page", locator: "Locator") -> None:
    """Scroll page to element with pauses."""
    locator.scroll_into_view_if_needed(timeout=10_000)
    random_sleep(0.2, 0.6)
