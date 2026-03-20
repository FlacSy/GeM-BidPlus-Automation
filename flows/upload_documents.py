"""Upload Documents: go to biddoc and upload files to fields."""

import os
import re
import time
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
from flows.flow_detector import detect_bid_participation_state
from logger import logger

DOCUMENTS_DIR_ENV = "GEM_UPLOAD_DOCUMENTS_DIR"
DOCUMENT_FILE_ENV = "GEM_UPLOAD_DOCUMENT_FILE"


class UploadDocumentsFlow(BaseFlow):
    """Go to biddoc, upload files by field, MII/MSE/EMD, Save."""

    name = "upload_documents"

    def run(self, page: Page, **kwargs: Any) -> int:
        file_path = kwargs.get("file_path")
        timeout_ms = kwargs.get("timeout_ms")
        return self.process(page, file_path=file_path, timeout_ms=timeout_ms)

    def _get_documents_dir(self) -> Optional[str]:
        doc_dir = os.environ.get(DOCUMENTS_DIR_ENV, "").strip()
        if not doc_dir:
            return None
        if not os.path.isabs(doc_dir):
            _flows_dir = os.path.dirname(os.path.abspath(__file__))
            _project_root = os.path.dirname(_flows_dir)
            doc_dir = os.path.join(_project_root, doc_dir)
        return doc_dir if os.path.isdir(doc_dir) else None

    def _resolve_file_in_dir(self, doc_dir: str, filenames: list[str]) -> Optional[str]:
        for name in filenames:
            p = os.path.join(doc_dir, name)
            if os.path.isfile(p):
                return p
        return None

    def _path_for_field(self, index: int) -> Optional[str]:
        ud = config.config.upload_documents
        fields = ud.document_fields
        key = fields[index].key if index < len(fields) else f"field_{index}"
        env_key_upper = key.upper().replace("-", "_")
        path = os.environ.get(f"GEM_UPLOAD_DOC_{env_key_upper}", "").strip()
        if path and os.path.isfile(path):
            return path
        path = os.environ.get(f"GEM_UPLOAD_DOC_{index + 1}", "").strip()
        if path and os.path.isfile(path):
            return path
        doc_dir = os.environ.get(DOCUMENTS_DIR_ENV, "").strip()
        if doc_dir:
            if not os.path.isdir(doc_dir) and not os.path.isabs(doc_dir):
                base = os.path.dirname(os.path.abspath(__file__))
                doc_dir = os.path.join(base, doc_dir)
            if os.path.isdir(doc_dir):
                candidates = list(ud.document_filename_by_key.get(key, []))
                candidates.extend(
                    [f"{index + 1}.pdf", f"{index + 1}.PDF", f"{key}.pdf", f"{key}.PDF"]
                )
                for name in candidates:
                    p = os.path.join(doc_dir, name)
                    if os.path.isfile(p):
                        return p
        path = os.environ.get(DOCUMENT_FILE_ENV, "").strip()
        if path and os.path.isfile(path):
            return path
        return None

    def _find_file_inputs(self, page: Page) -> list:
        ud = config.config.upload_documents
        seen: set[str] = set()
        inputs = []
        for selector in ud.file_input_selectors:
            try:
                for loc in page.locator(selector).all():
                    try:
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

    def _find_file_input_by_label(
        self, page: Page, label_text: str, timeout_ms: int = 5000
    ) -> Optional[Any]:
        """Find input[type=file] that belongs to the row/section with the given label text."""
        if not (label_text or label_text.strip()):
            return None
        search_text = (
            label_text.strip()[:80] if len(label_text) > 80 else label_text.strip()
        )
        try:
            base = page.get_by_text(search_text, exact=False).first
            base.wait_for(state="attached", timeout=timeout_ms)
            for xpath in [
                "xpath=ancestor::tr[1]",
                "xpath=ancestor::div[contains(@class,'form-group')][1]",
                "xpath=ancestor::div[contains(@class,'row')][1]",
                "xpath=ancestor::div[1]",
            ]:
                try:
                    container = base.locator(xpath).first
                    container.wait_for(state="attached", timeout=500)
                    inp = container.locator("input[type='file']").first
                    inp.wait_for(state="attached", timeout=500)
                    return inp
                except Exception:
                    continue
            return None
        except Exception as e:
            logger.debug("Upload Documents: find by label %r: %s", search_text[:50], e)
            return None

    def _fill_mii_mse_emd(self, page: Page, timeout_ms: Optional[int] = None) -> None:
        timeout = timeout_ms if timeout_ms is not None else config.ELEMENT_TIMEOUT
        ud = config.config.upload_documents
        doc_dir = self._get_documents_dir()
        try:
            human_click_element(
                page, page.locator(ud.mii_yes_selector).first, timeout_ms=timeout
            )
            logger.info("Upload Documents: MII — Yes")
            random_sleep(0.3, 0.6)
        except Exception as e:
            logger.warning("Upload Documents: MII: %s", e)
        try:
            human_click_element(
                page, page.locator(ud.mse_yes_selector).first, timeout_ms=timeout
            )
            logger.info("Upload Documents: MSE — Yes")
            random_sleep(0.8, 1.5)
        except Exception as e:
            logger.warning("Upload Documents: MSE: %s", e)
        msme_path = None
        if doc_dir and ud.msme_filenames:
            msme_path = self._resolve_file_in_dir(doc_dir, ud.msme_filenames)
        if not msme_path:
            msme_path = os.environ.get("GEM_UPLOAD_DOC_MSME", "").strip()
        if msme_path and os.path.isfile(msme_path):
            mse_input = None
            selectors = getattr(ud, "mse_file_input_selectors", None) or []
            if not selectors:
                selectors = [ud.mse_file_input_selector]
            for sel in selectors:
                try:
                    loc = page.locator(sel).first
                    loc.wait_for(state="visible", timeout=5000)
                    if loc.is_visible():
                        mse_input = loc
                        break
                except Exception:
                    continue
            if mse_input is None:
                try:
                    mse_input = page.locator(ud.mse_file_input_selector).first
                    mse_input.wait_for(state="visible", timeout=timeout)
                except Exception as e:
                    logger.warning(
                        "Upload Documents: MSE category certificate input not found: %s",
                        e,
                    )
            if mse_input:
                try:
                    mse_input.set_input_files(msme_path)
                    logger.info(
                        "Upload Documents: MSE category certificate — %s",
                        os.path.basename(msme_path),
                    )
                    random_sleep(0.4, 0.8)
                except Exception as e:
                    logger.warning("Upload Documents: MSME file upload: %s", e)
        elif doc_dir is None and not os.environ.get("GEM_UPLOAD_DOC_MSME"):
            logger.info(
                "Upload Documents: MSE certificate skipped — set GEM_UPLOAD_DOCUMENTS_DIR or GEM_UPLOAD_DOC_MSME"
            )
        emd_visible = False
        try:
            loc = page.locator(ud.emd_yes_selector).first
            loc.wait_for(state="visible", timeout=3000)
            if loc.is_visible():
                emd_visible = True
                human_click_element(page, loc, timeout_ms=timeout)
                page.locator(ud.emd_category_selector).first.select_option(
                    value=ud.emd_option_startup_value
                )
                random_sleep(0.3, 0.6)
        except Exception as e:
            logger.info(
                "Upload Documents: EMD section not present or not visible, skipping (%s)",
                e,
            )
        if emd_visible:
            dipp_path = None
            if doc_dir and ud.dipp_filenames:
                dipp_path = self._resolve_file_in_dir(doc_dir, ud.dipp_filenames)
            if not dipp_path:
                dipp_path = os.environ.get("GEM_UPLOAD_DOC_DIPP", "").strip()
            if dipp_path and os.path.isfile(dipp_path):
                try:
                    page.locator(ud.emd_file_input_selector).first.set_input_files(
                        dipp_path
                    )
                    random_sleep(0.4, 0.8)
                except Exception as e:
                    logger.warning("Upload Documents: DIPP: %s", e)
        human_idle(page, 0.3, 0.6)

    def process(
        self,
        page: Page,
        file_path: Optional[str] = None,
        timeout_ms: Optional[int] = None,
    ) -> int:
        ud = config.config.upload_documents
        timeout = timeout_ms if timeout_ms is not None else config.ELEMENT_TIMEOUT
        global_fallback = (file_path or os.environ.get(DOCUMENT_FILE_ENV, "")).strip()
        if global_fallback and not os.path.isfile(global_fallback):
            logger.warning(
                "Upload Documents: global file not found: %s", global_fallback
            )
            global_fallback = ""
        human_idle(page, 0.5, 1.0)

        if ud.biddoc_url_pattern not in (page.url or ""):
            try:
                link = (
                    page.locator(ud.upload_documents_link_selector)
                    .filter(has_text=re.compile(r"Upload\s+Documents", re.I))
                    .first
                )
                link.wait_for(state="visible", timeout=timeout)
                link.click()
                page.wait_for_load_state("domcontentloaded", timeout=timeout)
                human_idle(page, 1.0, 2.0)
            except Exception as e:
                logger.warning("Upload Documents: navigation failed: %s", e)
                return 0
        if ud.biddoc_url_pattern not in (page.url or ""):
            return 0

        deadline = time.monotonic() + (ud.page_wait_ms / 1000.0)
        file_inputs = []
        while time.monotonic() < deadline:
            file_inputs = self._find_file_inputs(page)
            if file_inputs:
                break
            random_sleep(0.4, 0.8)
        if not file_inputs:
            logger.warning("Upload Documents: upload fields not found")
            return 0

        logger.info("Upload Documents: %d fields to upload", len(file_inputs))
        fields = ud.document_fields
        uploaded = 0
        label_based_keys = {"certificate_incorporation", "financial_document"}
        for i in range(max(len(file_inputs), len(fields))):
            path = global_fallback if global_fallback else self._path_for_field(i)
            if not path:
                continue
            key = fields[i].key if i < len(fields) else f"field_{i}"
            inp = None
            if key in label_based_keys and i < len(fields):
                inp = self._find_file_input_by_label(
                    page, fields[i].label, timeout_ms=timeout
                )
            if inp is None and i < len(file_inputs):
                inp = file_inputs[i]
            if inp is None:
                continue
            try:
                inp.scroll_into_view_if_needed(timeout=timeout)
                random_sleep(0.2, 0.5)
                inp.set_input_files(path)
                uploaded += 1
                logger.info(
                    "Upload Documents: field %d (%s) — %s",
                    i + 1,
                    key,
                    os.path.basename(path),
                )
                random_sleep(ud.between_uploads_delay_min, ud.between_uploads_delay_max)
            except Exception as e:
                logger.warning("Upload Documents: field %d (%s): %s", i + 1, key, e)

        human_idle(page, 0.3, 0.6)
        self._fill_mii_mse_emd(page, timeout_ms=timeout)
        human_idle(page, 0.3, 0.6)

        wait_before_save_ms = getattr(ud, "wait_before_save_ms", 12_000)
        loader_selector = getattr(ud, "upload_loader_selector", None) or ""
        if loader_selector:
            try:
                loader = page.locator(loader_selector).first
                if loader.count() > 0:
                    loader.wait_for(state="hidden", timeout=wait_before_save_ms)
                    logger.info("Upload Documents: loader hidden, uploads ready")
                    random_sleep(2.0, 3.0)
            except Exception:
                pass
        wait_sec = wait_before_save_ms / 1000.0
        human_idle(page, wait_sec, wait_sec + 1.0)

        def _accept(dialog):
            try:
                dialog.accept()
            except Exception as e:
                if "already handled" not in str(e).lower():
                    logger.debug("Upload Documents: dialog accept: %s", e)

        page.on("dialog", _accept)
        try:
            save_btn = page.locator(ud.save_doc_button_selector).first
            save_btn.wait_for(state="visible", timeout=timeout)
            human_scroll_to_element(page, save_btn)
            random_sleep(0.2, 0.4)
            human_click_element(page, save_btn, timeout_ms=timeout)
            logger.info("Upload Documents: Save button clicked")
            human_idle(page, 1.0, 2.0)

            wait_ms = getattr(ud, "save_completion_wait_ms", 35_000)
            deadline = time.monotonic() + (wait_ms / 1000.0)
            while time.monotonic() < deadline:
                state = detect_bid_participation_state(page, timeout_ms=3000)
                if state is None:
                    random_sleep(1.0, 2.0)
                    continue
                if state.current_flow_id != "upload_documents":
                    logger.info(
                        "Upload Documents: step advanced to %s", state.current_flow_id
                    )
                    break
                if "upload_documents" in state.completed_flow_ids:
                    logger.info("Upload Documents: step marked completed in sidebar")
                    break
                random_sleep(2.0, 3.0)
        except Exception as e:
            logger.warning("Upload Documents: Save: %s", e)
        human_idle(page, 0.5, 1.0)
        return uploaded
