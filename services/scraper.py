import re
import os
import tempfile
from typing import List, Dict, Optional
from playwright.sync_api import sync_playwright, Page
from playwright_stealth import Stealth


STEALTH = Stealth()


PRICE_PATTERNS = [
    # Generic currency patterns
    r'\$\s*([\d,]+\.?\d*)',
    r'USD\s*([\d,]+\.?\d*)',
    r'INR\s*([\d,]+\.?\d*)',
    r'₹\s*([\d,]+\.?\d*)',
    r'£\s*([\d,]+\.?\d*)',
    r'€\s*([\d,]+\.?\d*)',
    # Plain number after "price" keyword
    r'(?:price|cost|rate)[^\d]*([\d,]+\.?\d*)',
]

# Common price selectors across popular sites
PRICE_SELECTORS = [
    # Amazon
    "span.a-price .a-offscreen",
    "span#priceblock_ourprice",
    "span#priceblock_dealprice",
    ".a-price-whole",
    # Generic
    "[itemprop='price']",
    "[data-price]",
    ".price",
    ".product-price",
    ".offer-price",
    "#price",
    ".current-price",
    ".sale-price",
    ".product__price",
    # Robu, Maker stores
    ".woocommerce-Price-amount",
    ".price ins .amount",
]


def _extract_price_from_text(text: str) -> Optional[float]:
    for pattern in PRICE_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            raw = match.group(1).replace(",", "")
            try:
                return float(raw)
            except ValueError:
                continue
    return None


def _extract_manual_price(item: Dict) -> Optional[float]:
    # Allow caller-provided pricing in CSV for protected pages.
    for key in ("price", "unit_price", "cost", "estimated_price"):
        value = item.get(key)
        if value is None:
            continue
        if isinstance(value, (int, float)):
            return float(value)
        parsed = _extract_price_from_text(str(value))
        if parsed is not None:
            return parsed
        try:
            return float(str(value).replace(",", "").strip())
        except ValueError:
            continue
    return None


def _scrape_single(page: Page, item: Dict, screenshot_dir: str) -> Dict:
    fallback_price = _extract_manual_price(item)
    result = {
        **item,
        "price": fallback_price,
        "price_raw": f"{fallback_price:.2f}" if fallback_price is not None else "N/A",
        "screenshot_path": None,
        "error": None,
    }
    url = item["url"]

    try:
        page.goto(url, timeout=60000, wait_until="domcontentloaded")
        page.wait_for_timeout(5000)  # let JS render and Cloudflare challenge complete

        # Try CSS selectors first
        price_text = None
        for selector in PRICE_SELECTORS:
            try:
                el = page.locator(selector).first
                if el.count() > 0:
                    price_text = el.inner_text(timeout=3000)
                    if price_text.strip():
                        break
            except Exception:
                continue

        # Fallback: scrape meta tags
        if not price_text:
            price_text = page.evaluate("""() => {
                const meta = document.querySelector('meta[property="product:price:amount"]') ||
                             document.querySelector('meta[itemprop="price"]') ||
                             document.querySelector('meta[name="twitter:data1"]');
                return meta ? meta.getAttribute('content') : null;
            }""")

        # Fallback: search visible page text
        if not price_text:
            price_text = page.evaluate("""() => document.body.innerText""")

        if price_text:
            result["price"] = _extract_price_from_text(price_text)
            if result["price"]:
                result["price_raw"] = f"{result['price']:.2f}"

        # Screenshot
        ss_path = os.path.join(screenshot_dir, f"{_safe_filename(item['name'])}.png")
        page.screenshot(path=ss_path, full_page=False)
        result["screenshot_path"] = ss_path

    except Exception as e:
        result["error"] = str(e)

    return result


def _safe_filename(name: str) -> str:
    return re.sub(r'[^\w\-]', '_', name)[:60]


def scrape_products(bom_items: List[Dict]) -> tuple[List[Dict], str]:
    screenshot_dir = tempfile.mkdtemp(prefix="bom_screenshots_")
    results = []

    with STEALTH.use_sync(sync_playwright()) as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-setuid-sandbox"]
        )
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) "
                "Gecko/20100101 Firefox/115.0"
            ),
            extra_http_headers={
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
                "Accept-Encoding": "gzip, deflate, br",
                "DNT": "1",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
                "Sec-Fetch-User": "?1",
                "Cache-Control": "max-age=0",
            }
        )

        for item in bom_items:
            page = context.new_page()
            try:
                results.append(_scrape_single(page, item, screenshot_dir))
            finally:
                page.close()

        context.close()
        browser.close()

    return list(results), screenshot_dir
