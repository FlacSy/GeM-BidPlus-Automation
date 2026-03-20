<div align="center">

  # 🏛️ GeM BidPlus Automation

  **End-to-end bid participation automation for the Government e-Marketplace of India.**

  *From login and captcha solving to document upload and OTP verification — fully automated.*

  [![Python Versions](https://img.shields.io/badge/python-3.11+-blue?style=flat-square)](https://www.python.org/)
  [![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)](LICENSE)
  [![Patchright](https://img.shields.io/badge/browser-Patchright-orange?style=flat-square)](https://github.com/nicefeel/patchright)

  [Features](#-features) • [Installation](#-installation) • [Quick Start](#-quick-start) • [Configuration](#%EF%B8%8F-configuration) • [Architecture](#-architecture) • [Contributing](#-contributing)

</div>

---

## 🚀 Features

**GeM BidPlus Automation** handles the entire bid participation workflow on [bidplus.gem.gov.in](https://bidplus.gem.gov.in) so you don't have to click through it manually.

* 🔐 **Smart Login** — Captcha OCR via Tesseract with manual fallback, OTP auto-fetch from email (IMAP)
* 🔍 **Bid Search** — Exact bid search and one-click participation
* 📋 **Catalogue Offering** — Automatic catalogue selection, encrypt & save
* 💰 **Offer Price** — Price entry, estimated price modal handling, encrypt & save
* 📄 **Document Upload** — Bulk upload mapped by document field keys with flexible file resolution
* 🏦 **EMD/EPBG** — Navigate and save
* ✅ **Bid Verification** — Consent checkbox, OTP verification (auto-fetch or manual)
* 🧠 **Smart Flow Detection** — Reads the sidebar progress indicator to resume from the current step
* 🛡️ **Anti-Detection** — [Patchright](https://github.com/nicefeel/patchright) (Playwright fork) with human-like delays, typing, scrolling, and mouse movement

---

## 📦 Installation

### Prerequisites

| Dependency | Purpose |
|---|---|
| **Python 3.11+** | Runtime |
| **Google Chrome** | Browser (stable channel) |
| **[Tesseract OCR](https://github.com/tesseract-ocr/tesseract)** | Captcha recognition |

### Install Tesseract

```bash
# Ubuntu / Debian
sudo apt install tesseract-ocr

# macOS
brew install tesseract

# Windows — https://github.com/UB-Mannheim/tesseract/wiki
```

### Install the project

```bash
git clone https://github.com/FlacSy/gem-automation.git
cd gem-automation

python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

pip install -r requirements.txt
patchright install chromium
```

---

## ⚡ Quick Start

### 1. Set up credentials

```bash
cp .env.example .env
# Edit .env with your GeM login, password, and (optionally) email for OTP
```

### 2. Run

```bash
python main.py
```

The script will:
1. Open Chrome and navigate to GeM BidPlus
2. Log in (captcha → password → OTP)
3. Search for the specified bid and click **Participate**
4. Run through all bid participation steps automatically
5. Wait for you to press **Enter** before closing the browser

### 3. Debug mode

```bash
GEM_DEBUG=1 python main.py
```

Enables verbose logging and saves artifacts (HAR, traces, screenshots) to `debug_logs/artifacts/`.

---

## ⚙️ Configuration

### Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GEM_LOGIN` | No\* | GeM login ID |
| `GEM_PASSWORD` | No\* | GeM password |
| `GEM_SEARCH_BID` | No\* | Bid number for exact search |
| `GEM_EMAIL_IMAP_HOST` | No | IMAP server (default: `imap.gmail.com`) |
| `GEM_EMAIL_USER` | No | Email for OTP retrieval |
| `GEM_EMAIL_PASSWORD` | No | IMAP app password |
| `GEM_EMAIL_USE_SSL` | No | Use SSL for IMAP (`1` / `0`) |
| `GEM_UPLOAD_DOCUMENTS_DIR` | No | Directory with documents to upload |
| `GEM_UPLOAD_DOC_<KEY>` | No | Path to a specific document by field key |
| `GEM_DEBUG` | No | Enable debug mode (`1` / `0`) |
| `GEM_VERIFY_OTP` | No | Pre-set OTP for bid verification |

\* Prompted interactively in the console if not set.

### config.yaml

All CSS selectors, timeouts, delays, and flow-specific settings live in `config.yaml`. You rarely need to modify this file unless the GeM portal changes its markup.

---

## 📄 Document Upload

The upload flow maps document fields (defined in `config.yaml` → `upload_documents.document_fields`) to files on disk. Resolution order:

1. **Environment variable** — `GEM_UPLOAD_DOC_<KEY>` (e.g. `GEM_UPLOAD_DOC_EXPERIENCE_CRITERIA=/path/to/file.pdf`)
2. **Directory scan** — matching filename from `GEM_UPLOAD_DOCUMENTS_DIR` (see `document_filename_by_key` in config)
3. **Fallback** — `GEM_UPLOAD_DOCUMENT_FILE`

---

## 🏗 Architecture

```
gem-automation/
├── main.py                  # Entry point
├── config.yaml              # Selectors, timeouts, delays
├── logger.py                # Logging (file + console in DEBUG)
├── browser/
│   ├── stealth_browser.py   # Patchright Chrome launch
│   └── humanization.py      # Human-like interactions
├── flows/
│   ├── base.py              # BaseFlow ABC
│   ├── flow_detector.py     # Bid participation state detection
│   ├── login.py             # Login flow
│   ├── search.py            # Search & participate
│   ├── catalogue.py         # Catalogue offering
│   ├── offer_price.py       # Offer price
│   ├── upload_documents.py  # Document upload
│   ├── emd_epbg.py          # EMD/EPBG
│   └── verify_bid.py        # Verify bid with OTP
└── utils/
    ├── config.py            # YAML + Pydantic config loader
    └── email_client.py      # IMAP OTP fetcher
```

### Flow Execution Pipeline

```
Login → Search → [ Flow Detector ] → Catalogue → Offer Price → Upload Docs → EMD/EPBG → Verify Bid
                       ↑                                                              |
                       └──────────────── re-detect after each step ───────────────────┘
```

The **Flow Detector** reads the sidebar (`ul.progress-indicator`) to determine which step is current and which are already completed, so the automation always resumes from the right place.

---

## ⚠️ Disclaimer

This tool is provided for **educational and research purposes**. Use it responsibly and in compliance with GeM's terms of service. The authors are not responsible for any misuse or consequences arising from the use of this software.

---

## 🤝 Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

1. Fork the repository
2. Create your feature branch
3. Commit your changes
4. Open a Pull Request

Please open an [Issue](https://github.com/FlacSy/gem-automation/issues) for bugs or feature requests.

## 📄 License

This project is licensed under the **MIT License** — see [LICENSE](LICENSE) for details.

<div align="center">

<sub>Developed with ❤️ by <a href="https://github.com/FlacSy">FlacSy</a></sub>

</div>
