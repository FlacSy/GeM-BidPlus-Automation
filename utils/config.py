"""GEM BidPlus config: YAML load and Pydantic schema. Secrets from env only."""

import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_CONFIG_PATH = _PROJECT_ROOT / "config.yaml"


class DebugConfig(BaseModel):
    har: bool = True
    trace: bool = False
    video: bool = False
    log_dir: str = "debug_logs"
    artifacts_subdir: str = "artifacts"


class DelaysConfig(BaseModel):
    min_delay: float = 0.3
    max_delay: float = 0.9
    min_action_delay: float = 0.5
    max_action_delay: float = 1.5
    min_typing_delay_ms: int = 80
    max_typing_delay_ms: int = 220
    min_scroll_pause: float = 0.2
    max_scroll_pause: float = 0.6


class TimeoutsConfig(BaseModel):
    page_load_ms: int = 60_000
    element_ms: int = 15_000


class CaptchaConfig(BaseModel):
    ocr_retries: int = 5
    manual_fallback: bool = True


class BrowserConfig(BaseModel):
    viewport_width: int = 1920
    viewport_height: int = 1080
    chrome_channel: str = "chrome"
    headless: bool = False
    chrome_profile_dir: str = ".chrome_profile"


class SearchConfig(BaseModel):
    search_dropdown_selector: str = ""
    exact_bid_search_link_selector: str = ""
    search_input_selector: str = ""
    search_button_selector: str = ""
    ongoing_bids_filter_selector: str = ""
    first_participate_button_selector: str = ""
    first_view_details_selector: str = ""
    compliance_modal_selector: str = ""
    compliance_q1_no_selector: str = ""
    compliance_q2_no_selector: str = ""
    compliance_q3_yes_selector: str = ""
    compliance_save_button_selector: str = ""


def _default_captcha_refresh_selectors() -> list[str]:
    return ["#change-image", "img.captchaImgDisplaySSO", "a[id='change-image']"]


class LoginConfig(BaseModel):
    login_id_selector: str = ""
    captcha_input_selector: str = ""
    captcha_img_selector: str = ""
    captcha_refresh_selectors: list[str] = Field(
        default_factory=_default_captcha_refresh_selectors
    )
    password_selector: str = ""
    generate_otp_button_selector: str = ""
    otp_input_selector: str = ""
    bids_dropdown_selectors: list[str] = []
    list_of_bids_selectors: list[str] = []
    goto_retries: int = 5
    goto_retry_delay: float = 3.0


class CatalogueConfig(BaseModel):
    participate_tech_seller_selector: str = ""
    select_catalogue_button_selector: str = ""
    save_button_selectors: list[str] = []
    save_button_wait_ms: int = 30_000
    ajax_response_timeout_ms: int = 25_000
    scroll_step_px: int = 250
    scroll_steps_max: int = 50
    loader_selector: str = ""
    continue_button_selector: str = ""


class OfferPriceConfig(BaseModel):
    default_offer_price_value: str = "3.85"
    offer_price_input_selectors: list[str] = []
    show_estimated_price_text_re: str = r"show\s+estimated\s+price"
    element_timeout_offer_ms: int = 15_000
    offer_price_page_wait_ms: int = 20_000
    show_button_after_blur_delay_min: float = 1.5
    show_button_after_blur_delay_max: float = 3.0
    show_button_wait_ms: int = 10_000
    show_button_poll_ms: int = 500
    estimated_price_modal_selector: str = ""
    estimated_price_modal_body_selector: str = ""
    proceed_button_selector: str = ""
    modal_appear_wait_ms: int = 15_000
    modal_scroll_delay_min: float = 0.5
    modal_scroll_delay_max: float = 1.0
    encrypt_save_selectors: list[str] = []
    encrypt_save_wait_ms: int = 15_000
    modal_close_wait_ms: int = 3_000

    _show_estimated_price_re: re.Pattern[str] | None = PrivateAttr(default=None)

    @property
    def show_estimated_price_re(self) -> re.Pattern[str]:
        if self._show_estimated_price_re is None:
            object.__setattr__(
                self,
                "_show_estimated_price_re",
                re.compile(self.show_estimated_price_text_re, re.IGNORECASE),
            )
        return self._show_estimated_price_re  # type: ignore


class DocumentFieldConfig(BaseModel):
    key: str
    label: str


class UploadDocumentsConfig(BaseModel):
    biddoc_url_pattern: str = "biddoc"
    upload_documents_link_selector: str = ""
    file_input_selectors: list[str] = []
    page_wait_ms: int = 20_000
    between_uploads_delay_min: float = 2.0
    between_uploads_delay_max: float = 4.0
    file_input_wait_ms: int = 15_000
    wait_before_save_ms: int = 12_000
    upload_loader_selector: str = ""
    document_fields: list[DocumentFieldConfig] = []
    document_filename_by_key: dict[str, list[str]] = {}
    mii_yes_selector: str = ""
    mse_yes_selector: str = ""
    mse_file_input_selector: str = ""
    mse_file_input_selectors: list[str] = []
    emd_yes_selector: str = ""
    emd_category_selector: str = ""
    emd_option_startup_value: str = "2"
    emd_file_input_selector: str = ""
    msme_filenames: list[str] = []
    dipp_filenames: list[str] = []
    save_doc_button_selector: str = ""
    save_completion_wait_ms: int = 35_000


class EmdEpbgConfig(BaseModel):
    epbgemd_url_pattern: str = "epbgemd"
    emd_epbg_link_selector: str = ""
    save_button_selectors: list[str] = []


def _default_label_to_flow_id() -> dict[str, str]:
    return {
        "Catalogue Offering": "catalogue",
        "Offer Price": "offer_price",
        "Upload Documents": "upload_documents",
        "EMD/EPBG": "emd_epbg",
        "Verify Bid Participation": "verify_bid",
    }


class FlowDetectorConfig(BaseModel):
    flow_order: list[str] = [
        "catalogue",
        "offer_price",
        "upload_documents",
        "emd_epbg",
        "verify_bid",
    ]
    label_to_flow_id: dict[str, str] = Field(default_factory=_default_label_to_flow_id)
    progress_list_selector: str = "ul.progress-indicator"
    step_item_selector: str = "ul.progress-indicator li"
    step_link_selector: str = (
        "ul.progress-indicator li a.collaspediv, ul.progress-indicator li > a"
    )
    step_active_class: str = "active"
    step_completed_class: str = "completed"


def _default_otp_patterns() -> list[str]:
    """Regex strings to extract 6-digit GeM OTP from email body (strict first, then permissive)."""
    return [
        r"Your\s+OTP\s+for\s+transaction\s+on\s+GeM\s+is\s+(\d{6})",
        r"Your\s+OTP\s+for\s+transaction\s+on\s+the\s+Government\s+e[- ]?Marketplace\s+is\s+(\d{6})",
        r"Your\s+OTP\s+.{0,200}? is\s+(\d{6})(?=[.\s,]|$)",
    ]


class EmailConfig(BaseModel):
    otp_sender: str = "noreply@gem.gov.in"
    otp_patterns: list[str] = Field(default_factory=_default_otp_patterns)


class VerifyBidConfig(BaseModel):
    seller_verify_url_pattern: str = "sellerVerify"
    verify_link_selector: str = ""
    agree_checkbox_selectors: list[str] = []
    agree_label_text_re: str = r"I\s+agree\s+to\s+the\s+Terms\s*&\s*Conditions|Bid\s+Participation\s+Draft\s+Document"
    verify_otp_button_selectors: list[str] = []
    otp_modal_container_selectors: list[str] = []
    otp_modal_wait_ms: int = 20_000
    otp_input_try_ms: int = 5_000
    otp_modal_id: str = "#myModal_OTP"
    otp_modal_input_selectors: list[str] = []
    otp_modal_submit_selectors: list[str] = []
    otp_modal_close_selectors: list[str] = []
    otp_wrong_check_wait_ms: int = 8_000
    otp_request_delay_after_click_min: float = 4.0
    otp_request_delay_after_click_max: float = 7.0

    _agree_label_re: re.Pattern[str] | None = PrivateAttr(default=None)

    @property
    def agree_label_re(self) -> re.Pattern[str]:
        if self._agree_label_re is None:
            object.__setattr__(
                self,
                "_agree_label_re",
                re.compile(self.agree_label_text_re, re.IGNORECASE),
            )
        return self._agree_label_re  # type: ignore


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    base_url: str = "https://bidplus.gem.gov.in"
    debug: DebugConfig = DebugConfig()
    delays: DelaysConfig = DelaysConfig()
    timeouts: TimeoutsConfig = TimeoutsConfig()
    captcha: CaptchaConfig = CaptchaConfig()
    browser: BrowserConfig = BrowserConfig()
    search: SearchConfig = SearchConfig()
    login: LoginConfig = LoginConfig()
    catalogue: CatalogueConfig = CatalogueConfig()
    offer_price: OfferPriceConfig = OfferPriceConfig()
    upload_documents: UploadDocumentsConfig = UploadDocumentsConfig()
    emd_epbg: EmdEpbgConfig = EmdEpbgConfig()
    email: EmailConfig = EmailConfig()
    verify_bid: VerifyBidConfig = VerifyBidConfig()
    flow_detector: FlowDetectorConfig = FlowDetectorConfig()


def _env_bool(name: str, default: bool) -> bool:
    return os.environ.get(name, "").lower() in ("1", "true", "yes")


def _load_yaml() -> dict[str, Any]:
    if not _CONFIG_PATH.is_file():
        return {}
    with open(_CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_config() -> AppConfig:
    data = _load_yaml()
    cfg = AppConfig.model_validate(data)

    # Flat attributes for backward compatibility (config.ELEMENT_TIMEOUT etc.)
    project_root = str(_PROJECT_ROOT)
    log_dir = os.path.join(project_root, cfg.debug.log_dir)
    artifacts_dir = os.path.join(log_dir, cfg.debug.artifacts_subdir)

    setattr(cfg, "LOG_DIR", log_dir)
    setattr(cfg, "ARTIFACTS_DIR", artifacts_dir)
    setattr(cfg, "HAR_DIR", os.path.join(artifacts_dir, "har"))
    setattr(cfg, "TRACE_DIR", os.path.join(artifacts_dir, "trace"))
    setattr(cfg, "SCREENSHOT_DIR", os.path.join(artifacts_dir, "screenshots"))
    setattr(cfg, "VIDEO_DIR", os.path.join(artifacts_dir, "video"))

    setattr(
        cfg,
        "DEBUG",
        _env_bool("GEM_DEBUG", cfg.debug.har or cfg.debug.trace or cfg.debug.video),
    )
    setattr(cfg, "DEBUG_HAR", _env_bool("GEM_DEBUG_HAR", cfg.debug.har))
    setattr(cfg, "DEBUG_TRACE", _env_bool("GEM_DEBUG_TRACE", cfg.debug.trace))
    setattr(cfg, "DEBUG_VIDEO", _env_bool("GEM_DEBUG_VIDEO", cfg.debug.video))

    setattr(cfg, "ELEMENT_TIMEOUT", cfg.timeouts.element_ms)
    setattr(cfg, "PAGE_LOAD_TIMEOUT", cfg.timeouts.page_load_ms)
    setattr(cfg, "BASE_URL", cfg.base_url)
    setattr(cfg, "HEADLESS", cfg.browser.headless)
    setattr(cfg, "CHROME_CHANNEL", cfg.browser.chrome_channel)
    setattr(cfg, "VIEWPORT_WIDTH", cfg.browser.viewport_width)
    setattr(cfg, "VIEWPORT_HEIGHT", cfg.browser.viewport_height)

    user_data = os.environ.get("GEM_USER_DATA_DIR", "").strip()
    if not user_data:
        user_data = os.path.join(project_root, cfg.browser.chrome_profile_dir)
    setattr(cfg, "USER_DATA_DIR", user_data)

    captcha_retries = os.environ.get("GEM_CAPTCHA_OCR_RETRIES", "")
    setattr(
        cfg,
        "CAPTCHA_OCR_RETRIES",
        int(captcha_retries) if captcha_retries.isdigit() else cfg.captcha.ocr_retries,
    )
    setattr(
        cfg,
        "CAPTCHA_MANUAL_FALLBACK",
        _env_bool("GEM_CAPTCHA_MANUAL_FALLBACK", cfg.captcha.manual_fallback),
    )

    return cfg


config = load_config()


def _ensure_debug_dirs() -> None:
    if config.DEBUG:
        for d in (
            config.LOG_DIR,
            config.ARTIFACTS_DIR,
            config.HAR_DIR,
            config.TRACE_DIR,
            config.SCREENSHOT_DIR,
            config.VIDEO_DIR,
        ):
            os.makedirs(d, exist_ok=True)


def _run_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


config._ensure_debug_dirs = _ensure_debug_dirs
config._run_id = _run_id

import sys

_mod = sys.modules[__name__]
for _attr in (
    "BASE_URL",
    "DEBUG",
    "DEBUG_HAR",
    "DEBUG_TRACE",
    "DEBUG_VIDEO",
    "LOG_DIR",
    "ARTIFACTS_DIR",
    "HAR_DIR",
    "TRACE_DIR",
    "SCREENSHOT_DIR",
    "VIDEO_DIR",
    "ELEMENT_TIMEOUT",
    "PAGE_LOAD_TIMEOUT",
    "USER_DATA_DIR",
    "HEADLESS",
    "CHROME_CHANNEL",
    "VIEWPORT_WIDTH",
    "VIEWPORT_HEIGHT",
    "CAPTCHA_OCR_RETRIES",
    "CAPTCHA_MANUAL_FALLBACK",
    "_ensure_debug_dirs",
    "_run_id",
):
    if hasattr(config, _attr):
        setattr(_mod, _attr, getattr(config, _attr))
