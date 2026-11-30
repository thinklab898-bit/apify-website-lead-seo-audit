"""Website Lead, Tech Stack & SEO Audit Pack.

A pure-HTTP Apify Actor that turns a list of URLs into outreach-ready lead records:
verified contact details, the site's tech stack, a technical SEO audit, and a
suggested outreach angle.

Design goals:
- No headless browser and no residential proxy, so the unit economics stay flat.
- One bad URL never kills the run: every failure becomes a `status: "error"` record.
- Pay-per-event friendly: one `domain-audited` event per successfully audited domain.
"""

from __future__ import annotations

import asyncio
import re
import time
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any, Iterable
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx
from apify import Actor
from bs4 import BeautifulSoup

# --------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------

ACTOR_NAME = "website-lead-seo-audit"
CHARGE_EVENT = "domain-audited"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

REQUEST_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
    "Upgrade-Insecure-Requests": "1",
}

MAX_HTML_BYTES = 3 * 1024 * 1024
MAX_TEXT_BYTES = 512 * 1024
MAX_CONTACT_PAGES = 5
MAX_EMAILS = 25
MAX_PHONES = 10

CONTACT_PATH_SEGMENTS = {
    "contact",
    "contact-us",
    "contacto",
    "kontakt",
    "about",
    "about-us",
    "impressum",
    "문의",
    "회사소개",
    "お問い合わせ",
}
COMMON_CONTACT_PATHS = ("/contact", "/contact-us", "/about")

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,24}")
PHONE_RE = re.compile(
    r"(?<![\w./@-])(?:\+\d{1,3}[\s.\-]?)?(?:\(?\d{1,4}\)?[\s.\-]?){2,4}\d{2,4}(?![\w/%-])"
)
PHONE_CONTEXT_WORDS = (
    "tel",
    "phone",
    "telephone",
    "call",
    "contact",
    "mobile",
    "whatsapp",
    "fax",
    "hotline",
    "전화",
    "연락",
    "문의",
    "대표",
)

NOISE_EMAIL_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "domain.com",
    "yourdomain.com",
    "email.com",
    "sentry.io",
    "sentry-next.wixpress.com",
    "wixpress.com",
    "mysite.com",
    "site.com",
    "company.com",
    "test.com",
    "localhost",
}

NOISE_EMAIL_LOCAL_PARTS = {
    "yourname",
    "your.name",
    "your-email",
    "youremail",
    "your.email",
    "name",
    "email",
    "user",
    "username",
    "someone",
    "test",
    "abc",
    "xxx",
    "info@example",
    "john.doe",
    "jane.doe",
}

NOISE_EMAIL_SUFFIXES = (
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".webp",
    ".avif",
    ".css",
    ".js",
    ".mjs",
    ".ico",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
    ".json",
    ".xml",
)

SOCIAL_PLATFORMS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("linkedin", ("linkedin.com", "lnkd.in")),
    ("x", ("twitter.com", "x.com")),
    ("instagram", ("instagram.com", "instagr.am")),
    ("facebook", ("facebook.com", "fb.com", "fb.me", "m.facebook.com")),
    ("youtube", ("youtube.com", "youtu.be")),
    ("github", ("github.com",)),
    ("tiktok", ("tiktok.com",)),
)

SOCIAL_NOISE = (
    "/share",
    "sharer",
    "/intent/",
    "intent/tweet",
    "/plugins/",
    "addtoany",
    "sharearticle",
    "/tr?",
    "/dialog/",
    "/r.php",
    "platform.twitter.com",
    "pinterest.com/pin/create",
)

# --------------------------------------------------------------------------------------
# Tech stack signatures
# --------------------------------------------------------------------------------------


class TechSignature:
    __slots__ = ("name", "category", "probes", "header_probes", "avoid", "strong", "min_probes")

    def __init__(
        self,
        name: str,
        category: str,
        probes: Iterable[str],
        header_probes: Iterable[str] = (),
        avoid: Iterable[str] = (),
        strong: Iterable[str] = (),
        min_probes: int = 1,
    ) -> None:
        self.name = name
        self.category = category
        self.probes = tuple(p.lower() for p in probes)
        self.header_probes = tuple(p.lower() for p in header_probes)
        self.avoid = tuple(p.lower() for p in avoid)
        self.strong = tuple(p.lower() for p in strong)
        self.min_probes = min_probes


TECH_SIGNATURES: tuple[TechSignature, ...] = (
    TechSignature(
        "Shopify",
        "E-commerce platform",
        (
            "cdn.shopify.com",
            "shopify.theme",
            "shopify-section",
            "shopify-payment-button",
            "data-shopify",
            "shopifyanalytics",
            "shopify.routes.root",
        ),
        strong=("shopify.theme", "shopify-section", "shopify-payment-button", "data-shopify", "shopifyanalytics"),
        min_probes=2,
    ),
    TechSignature(
        "WordPress",
        "CMS",
        ("/wp-content/", "/wp-includes/", "wp-json", "wp-emoji"),
        header_probes=("x-powered-by: wordpress",),
    ),
    TechSignature(
        "Wix",
        "Website builder",
        ("static.wixstatic.com", "x-wix-", "wix-image", "wixsite.com", "wix-code", "wixapps"),
        strong=("static.wixstatic.com", "x-wix-"),
        min_probes=2,
    ),
    TechSignature(
        "Squarespace",
        "Website builder",
        ("static1.squarespace.com", "static.squarespace.com", "squarespace-cdn.com", "sqs-block"),
        strong=("static1.squarespace.com", "static.squarespace.com"),
        min_probes=2,
    ),
    TechSignature(
        "Webflow",
        "Website builder",
        ("data-wf-site", "data-wf-page", "assets.website-files.com", "assets-global.website-files.com", "webflow.io"),
        strong=("data-wf-site", "assets.website-files.com", "assets-global.website-files.com"),
        min_probes=2,
    ),
    TechSignature(
        "Ghost",
        "CMS",
        ('content="ghost', "ghost/api", "cdn.ghost.io", "ghost-sdk", "ghost.io"),
        strong=('content="ghost', "ghost-sdk"),
        min_probes=2,
    ),
    TechSignature(
        "Framer",
        "Website builder",
        ("framerusercontent.com", "data-framer", "framer.com/m/", "framer-"),
        strong=("framerusercontent.com", "data-framer"),
        min_probes=2,
    ),
    TechSignature("Next.js", "JavaScript framework", ("__next_data__", "/_next/", "__next_f", "next/dist")),
    TechSignature(
        "React",
        "JavaScript library",
        ("data-reactroot", "__react", "react-dom", "react.production.min.js", "reactjs.org"),
        avoid=("__next_data__",),
    ),
    TechSignature("Vue.js", "JavaScript framework", ("__vue__", "vue.js", "vue.min.js", "data-v-", "vue.runtime")),
    TechSignature(
        "Tailwind CSS",
        "CSS framework",
        ("tailwindcss", "tailwind.min.css", "@tailwind", "tailwind.config"),
    ),
    TechSignature("Google Tag Manager", "Tag manager", ("googletagmanager.com/gtm", "gtm.js", "gtm-")),
    TechSignature("Google Analytics", "Analytics", ("googletagmanager.com/gtag/js", "gtag(", "google-analytics.com")),
    TechSignature("Meta Pixel", "Advertising pixel", ("connect.facebook.net", "fbq(", "facebook.net/en_us/fbevents")),
    TechSignature("TikTok Pixel", "Advertising pixel", ("analytics.tiktok.com", "ttq.load", "ttq.page")),
    TechSignature("Hotjar", "Behaviour analytics", ("static.hotjar.com", "hjid", "hotjar.com/c/hotjar")),
    TechSignature("HubSpot", "CRM & marketing", ("js.hs-scripts.com", "hsforms", "hubspot.com/forms", "hs-analytics")),
    TechSignature("Intercom", "Live chat", ("widget.intercom.io", "intercomsettings", "intercomcdn.com")),
    TechSignature("Crisp", "Live chat", ("client.crisp.chat", "crisp.chat/l.js")),
    TechSignature("Calendly", "Booking", ("assets.calendly.com", "calendly.com/assets/external/widget.js")),
)

TAILWIND_CLASS_RE = re.compile(
    r'class="[^"]*\b(?:sm|md|lg|xl|2xl):(?:flex|grid|hidden|block|text-|p[xy]?-|m[xy]?-|w-|items-|justify-)'
)
TAILWIND_UTILITY_RE = re.compile(
    r'class="[^"]*\b(?:flex|grid|px-\d|py-\d|mx-auto|text-(?:sm|lg|xl|2xl)|bg-\w+-\d{2,3})\b'
)

# --------------------------------------------------------------------------------------
# SEO audit flags
# --------------------------------------------------------------------------------------

FLAG_LABELS: dict[str, str] = {
    "no-https": "site not served over HTTPS",
    "slow-response": "slow server response (>2s)",
    "http-error": "page returned an HTTP error",
    "missing-title": "missing page title",
    "title-too-long": "title longer than 60 characters",
    "title-too-short": "title shorter than 20 characters",
    "missing-meta-description": "no meta description",
    "meta-description-too-long": "meta description longer than 160 characters",
    "meta-description-too-short": "meta description shorter than 50 characters",
    "missing-h1": "no H1 heading",
    "multiple-h1": "more than one H1 heading",
    "no-canonical": "no canonical tag",
    "no-open-graph": "no Open Graph tags",
    "no-schema-org": "no schema.org structured data",
    "no-robots-txt": "no robots.txt",
    "no-sitemap": "no XML sitemap",
    "no-viewport-meta": "no mobile viewport meta tag",
    "images-missing-alt": "images without alt text",
    "no-contact-channel": "no public email, phone or contact form",
    "no-analytics": "no analytics or tag manager detected",
}

OPPORTUNITY_FLAGS = (
    "missing-title",
    "title-too-long",
    "title-too-short",
    "missing-meta-description",
    "meta-description-too-long",
    "missing-h1",
    "multiple-h1",
    "no-canonical",
    "no-open-graph",
    "no-schema-org",
    "no-robots-txt",
    "no-sitemap",
    "no-viewport-meta",
    "images-missing-alt",
    "no-analytics",
    "slow-response",
    "no-https",
)

FLAG_TO_SERVICE: dict[str, str] = {
    "no-schema-org": "schema markup and rich-results setup",
    "no-open-graph": "social preview (Open Graph) implementation",
    "missing-meta-description": "on-page SEO rewrite with proper titles and descriptions",
    "meta-description-too-long": "on-page SEO rewrite with proper titles and descriptions",
    "title-too-long": "on-page SEO rewrite with proper titles and descriptions",
    "title-too-short": "on-page SEO rewrite with proper titles and descriptions",
    "missing-title": "on-page SEO rewrite with proper titles and descriptions",
    "no-sitemap": "technical SEO cleanup (robots.txt and XML sitemap)",
    "no-robots-txt": "technical SEO cleanup (robots.txt and XML sitemap)",
    "missing-h1": "heading-structure and content audit",
    "multiple-h1": "heading-structure and content audit",
    "images-missing-alt": "accessibility and image SEO pass",
    "no-viewport-meta": "mobile experience audit",
    "slow-response": "performance and hosting tune-up",
    "no-analytics": "analytics and conversion tracking setup",
    "no-https": "HTTPS migration and security hardening",
    "no-canonical": "duplicate-content and canonical cleanup",
}


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def normalize_url(raw: str) -> str:
    """Return a request-ready absolute URL, or raise ValueError on unusable input."""
    value = (raw or "").strip()
    if not value:
        raise ValueError("empty URL")
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://", value):
        value = "https://" + value.lstrip("/")
    parts = urlsplit(value)
    if parts.scheme.lower() not in ("http", "https"):
        raise ValueError(f"unsupported scheme '{parts.scheme}'")
    if not parts.hostname:
        raise ValueError("missing host name")
    if re.search(r"[\s<>\"'{}|\\^`]", parts.netloc) or any(len(label) > 63 for label in parts.hostname.split(".")):
        raise ValueError("invalid host name")
    netloc = parts.netloc
    path = parts.path or "/"
    return urlunsplit((parts.scheme.lower(), netloc, path, parts.query, ""))


def site_domain(url: str) -> str:
    try:
        host = (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def same_site(url: str, base_url: str) -> bool:
    return bool(url) and site_domain(url) == site_domain(base_url) and bool(site_domain(url))


def origin_of(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def decode_body(body: bytes, headers: dict[str, str]) -> str:
    """Decode HTML bytes using the header charset, the meta charset, then sane fallbacks."""
    charset = None
    match = re.search(r"charset=[\"']?([\w\-]+)", headers.get("content-type", ""), re.IGNORECASE)
    if match:
        charset = match.group(1).lower()
    if not charset:
        match = re.search(rb"<meta[^>]+charset=[\"']?([\w\-]+)", body[:8192], re.IGNORECASE)
        if match:
            charset = match.group(1).decode("ascii", "ignore").lower()
    for encoding in (charset, "utf-8", "cp949", "euc-kr", "latin-1"):
        if not encoding:
            continue
        try:
            return body.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("utf-8", errors="replace")


def is_html_response(headers: dict[str, str], body_text: str) -> bool:
    content_type = headers.get("content-type", "").lower()
    if "html" in content_type or "xml" in content_type:
        return True
    if content_type and not content_type.startswith("text/"):
        return False
    head = body_text.lstrip()[:1024].lower()
    return head.startswith("<!doctype html") or head.startswith("<html") or "<head" in head


def looks_like_html(text: str) -> bool:
    head = text.lstrip()[:512].lower()
    return head.startswith("<!doctype html") or head.startswith("<html") or "<head" in head


def clean_emails(candidates: Iterable[str]) -> list[str]:
    seen: OrderedDict[str, None] = OrderedDict()
    for raw in candidates:
        email = raw.strip().strip(".,;:<>()[]{}\"'").lower()
        if email.count("@") != 1:
            continue
        local, _, domain = email.partition("@")
        if not local or not domain or ".." in email:
            continue
        if len(local) > 64 or len(email) > 254:
            continue
        if domain in NOISE_EMAIL_DOMAINS or any(domain.endswith("." + d) for d in NOISE_EMAIL_DOMAINS):
            continue
        if domain.rsplit(".", 1)[-1] in {"png", "jpg", "jpeg", "gif", "svg", "webp", "css", "js", "ico", "woff", "ttf"}:
            continue
        if email.endswith(NOISE_EMAIL_SUFFIXES):
            continue
        if local in NOISE_EMAIL_LOCAL_PARTS:
            continue
        if re.fullmatch(r"[0-9a-f]{16,}", local):  # build hashes and UUID fragments
            continue
        if re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-", local):
            continue
        if len(local) < 2:
            continue
        seen.setdefault(email, None)
        if len(seen) >= MAX_EMAILS:
            break
    return list(seen)


def _looks_like_phone(raw: str, context: str) -> bool:
    """Reject the bare digit runs that regexes otherwise mistake for phone numbers."""
    value = raw.strip()
    digits = re.sub(r"\D", "", value)
    if not 9 <= len(digits) <= 15:
        return False
    if len(set(digits)) <= 2:
        return False
    if digits.startswith(("0000", "1234")):
        return False
    if re.fullmatch(r"(?:19|20)\d{2}[\s.\-]?(?:0[1-9]|1[0-2])[\s.\-]?(?:0[1-9]|[12]\d|3[01])", value):
        return False
    has_separator = bool(re.search(r"[\s.\-()]", value))
    has_plus = value.startswith("+")
    near_keyword = any(word in context.lower() for word in PHONE_CONTEXT_WORDS)
    if not (has_plus or has_separator or near_keyword):
        return False  # e.g. order ids and tracking numbers pasted as one long digit run
    if not has_plus and re.search(r"\d{5,}", digits) and not near_keyword:
        return False
    return True


def clean_phones(candidates: Iterable[str]) -> list[str]:
    seen: OrderedDict[str, None] = OrderedDict()
    for raw in candidates:
        value = raw.strip()
        digits = re.sub(r"\D", "", value)
        if not 9 <= len(digits) <= 15:
            continue
        if len(set(digits)) <= 2:
            continue
        if digits.startswith("0000") or digits.startswith("1234"):
            continue
        normalized = ("+" if value.startswith("+") else "") + digits
        dedupe_key = digits[-10:]
        seen.setdefault(dedupe_key, normalized)
        if len(seen) >= MAX_PHONES:
            break
    return list(seen.values())


def classify_social(href: str) -> tuple[str, str] | None:
    """Return (platform, cleaned_url) for social profile links, else None."""
    if not href:
        return None
    absolute = href.strip()
    if absolute.startswith("//"):
        absolute = "https:" + absolute
    if not re.match(r"^https?://", absolute, re.IGNORECASE):
        return None
    lowered = absolute.lower()
    if any(noise in lowered for noise in SOCIAL_NOISE):
        return None
    netloc = (urlsplit(absolute).netloc or "").lower()
    host = netloc.split(":")[0]
    host = host[4:] if host.startswith("www.") else host
    for platform, hosts in SOCIAL_PLATFORMS:
        if any(host == h or host.endswith("." + h) for h in hosts):
            cleaned = urlunsplit(("https", urlsplit(absolute).netloc, urlsplit(absolute).path.rstrip("/") or "/", "", ""))
            return platform, cleaned
    return None


# --------------------------------------------------------------------------------------
# Extraction
# --------------------------------------------------------------------------------------


def extract_tech_stack(html: str, soup: BeautifulSoup, headers: dict[str, str]) -> tuple[list[str], list[dict[str, str]]]:
    lowered = html.lower()
    assets = " ".join(
        (tag.get("src") or "") + " " + (tag.get("href") or "")
        for tag in soup.find_all(["script", "link", "img"])
    ).lower()
    haystack = lowered + "\n" + assets
    header_haystack = "\n".join(f"{key.lower()}: {value}" for key, value in headers.items()).lower()

    found: list[dict[str, str]] = []
    names: list[str] = []

    for signature in TECH_SIGNATURES:
        matches = [probe for probe in signature.probes if probe in haystack]
        has_strong = any(probe in haystack for probe in signature.strong)
        evidence = matches[0] if matches else None
        if evidence is not None and not has_strong and len(matches) < signature.min_probes:
            evidence = None
        if evidence is None:
            evidence = next((probe for probe in signature.header_probes if probe in header_haystack), None)
            if evidence is not None:
                evidence = f"header: {evidence}"
        if evidence is None:
            continue
        if any(probe in haystack for probe in signature.avoid):
            continue
        # Google Analytics is only meaningful when a tag id or loader is really present.
        if signature.name == "Google Analytics" and not re.search(r"\b(?:G-[A-Z0-9]{6,14}|UA-\d{4,10}-\d{1,4})\b", html):
            if "gtag(" not in lowered and "google-analytics.com" not in haystack:
                continue
        found.append({"name": signature.name, "category": signature.category, "evidence": evidence})
        names.append(signature.name)

    if "Tailwind CSS" not in names and TAILWIND_CLASS_RE.search(html) and TAILWIND_UTILITY_RE.search(html):
        found.append(
            {
                "name": "Tailwind CSS",
                "category": "CSS framework",
                "evidence": "responsive utility classes in markup (heuristic)",
            }
        )
        names.append("Tailwind CSS")

    return names, found


def extract_analytics_ids(html: str) -> dict[str, list[str]]:
    def unique(values: Iterable[str]) -> list[str]:
        return sorted({value.strip() for value in values if value.strip()})

    return {
        "ga4": unique(re.findall(r"\bG-[A-Z0-9]{6,14}\b", html)),
        "universalAnalytics": unique(re.findall(r"\bUA-\d{4,10}-\d{1,4}\b", html)),
        "googleTagManager": unique(re.findall(r"\bGTM-[A-Z0-9]{4,12}\b", html)),
        "metaPixel": unique(re.findall(r"fbq\(\s*['\"]init['\"]\s*,\s*['\"](\d{6,20})['\"]", html)),
        "tiktokPixel": unique(re.findall(r"ttq\.load\(\s*['\"]([A-Z0-9]{10,30})['\"]", html)),
        "hotjar": unique(re.findall(r"hjid\s*:\s*(\d{4,12})", html)),
    }


def extract_seo(soup: BeautifulSoup, html: str, final_url: str, response_time_ms: int) -> tuple[dict[str, Any], list[str]]:
    title_tag = soup.find("title")
    title = title_tag.get_text(" ", strip=True) if title_tag else ""
    title = re.sub(r"\s+", " ", title)

    meta_description = ""
    description_tag = soup.find("meta", attrs={"name": re.compile(r"^\s*description\s*$", re.IGNORECASE)})
    if description_tag is None:
        description_tag = soup.find("meta", attrs={"property": re.compile(r"^\s*og:description\s*$", re.IGNORECASE)})
    if description_tag and description_tag.get("content"):
        meta_description = re.sub(r"\s+", " ", description_tag["content"]).strip()

    h1_tags = soup.find_all("h1")
    h2_tags = soup.find_all("h2")
    images = [img for img in soup.find_all("img") if (img.get("src") or img.get("data-src"))]
    images_missing_alt = len([img for img in images if not (img.get("alt") or "").strip()])

    has_canonical = soup.find("link", attrs={"rel": lambda value: value and "canonical" in [v.lower() for v in (value if isinstance(value, list) else [value])]}) is not None
    has_open_graph = soup.find("meta", attrs={"property": re.compile(r"^\s*og:", re.IGNORECASE)}) is not None
    has_schema_org = bool(soup.find("script", attrs={"type": re.compile(r"ld\+json", re.IGNORECASE)})) or bool(
        soup.find(attrs={"itemtype": re.compile(r"schema\.org", re.IGNORECASE)})
    )

    html_tag = soup.find("html")
    lang = (html_tag.get("lang") if html_tag and html_tag.get("lang") else "") or ""
    has_viewport = soup.find("meta", attrs={"name": re.compile(r"^\s*viewport\s*$", re.IGNORECASE)}) is not None

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    body_text = soup.get_text(" ", strip=True)
    word_count = len(re.findall(r"\w+", body_text))

    seo = {
        "title": title,
        "titleLength": len(title),
        "metaDescription": meta_description,
        "metaDescriptionLength": len(meta_description),
        "h1Count": len(h1_tags),
        "h1": re.sub(r"\s+", " ", h1_tags[0].get_text(" ", strip=True))[:200] if h1_tags else "",
        "h2Count": len(h2_tags),
        "hasCanonical": has_canonical,
        "hasOpenGraph": has_open_graph,
        "hasSchemaOrg": has_schema_org,
        "hasViewportMeta": has_viewport,
        "hasRobotsTxt": False,
        "robotsTxtUrl": None,
        "hasSitemapXml": False,
        "sitemapUrl": None,
        "sitemapUrlsInRobots": 0,
        "lang": lang,
        "wordCount": word_count,
        "imageCount": len(images),
        "imagesMissingAlt": images_missing_alt,
        "responseTimeMs": response_time_ms,
    }

    flags: list[str] = []
    if not final_url.startswith("https://"):
        flags.append("no-https")
    if response_time_ms > 2000:
        flags.append("slow-response")
    if not title:
        flags.append("missing-title")
    elif len(title) > 60:
        flags.append("title-too-long")
    elif len(title) < 20:
        flags.append("title-too-short")
    if not meta_description:
        flags.append("missing-meta-description")
    elif len(meta_description) > 160:
        flags.append("meta-description-too-long")
    elif len(meta_description) < 50:
        flags.append("meta-description-too-short")
    if len(h1_tags) == 0:
        flags.append("missing-h1")
    elif len(h1_tags) > 1:
        flags.append("multiple-h1")
    if not has_canonical:
        flags.append("no-canonical")
    if not has_open_graph:
        flags.append("no-open-graph")
    if not has_schema_org:
        flags.append("no-schema-org")
    if not has_viewport:
        flags.append("no-viewport-meta")
    if images and images_missing_alt:
        flags.append("images-missing-alt")

    return seo, flags


def extract_contacts(soup: BeautifulSoup, html: str) -> tuple[list[str], list[str], dict[str, str], bool]:
    text = soup.get_text(" ", strip=True)
    mailto_hrefs = []
    tel_hrefs = []
    social_links: dict[str, str] = {}
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        lowered = href.lower()
        if lowered.startswith("mailto:"):
            mailto_hrefs.append(href[7:].split("?")[0])
        elif lowered.startswith("tel:"):
            tel_hrefs.append(href[4:].split("?")[0])
        else:
            classified = classify_social(urljoin("https://placeholder.invalid/", href))
            if classified:
                platform, cleaned = classified
                social_links.setdefault(platform, cleaned)

    json_ld_text = " ".join(
        script.get_text(" ", strip=True)
        for script in soup.find_all("script", attrs={"type": re.compile(r"ld\+json", re.IGNORECASE)})
    )

    email_candidates = list(mailto_hrefs) + EMAIL_RE.findall(text) + EMAIL_RE.findall(json_ld_text)
    emails = clean_emails(email_candidates)

    phone_candidates = list(tel_hrefs)
    for match in PHONE_RE.finditer(text):
        context = text[max(0, match.start() - 60) : match.start()]
        if _looks_like_phone(match.group(0), context):
            phone_candidates.append(match.group(0))
    phones = clean_phones(phone_candidates)

    return emails, phones, social_links, detect_contact_form(soup)


def detect_contact_form(soup: BeautifulSoup) -> bool:
    for form in soup.find_all("form"):
        action = (form.get("action") or "").lower()
        inputs = form.find_all("input")
        input_types = {(item.get("type") or "text").lower() for item in inputs}
        has_message_field = form.find("textarea") is not None or bool(input_types & {"email", "tel"})
        has_submit = form.find("button") is not None or "submit" in input_types
        if has_message_field and has_submit:
            return True
        if has_message_field and any(word in action for word in ("contact", "quote", "inquiry", "enquiry", "message")):
            return True
    return False


def is_contact_path(path: str) -> bool:
    segments = [segment.lower() for segment in path.strip("/").split("/") if segment]
    if not segments or len(segments) > 2:
        return False
    return any(
        segment in CONTACT_PATH_SEGMENTS or segment.startswith(("contact-", "about-")) for segment in segments
    )


def find_contact_pages(soup: BeautifulSoup, base_url: str) -> list[str]:
    pages: OrderedDict[str, None] = OrderedDict()
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        absolute = urljoin(base_url, href).split("#")[0]
        if not same_site(absolute, base_url):
            continue
        if is_contact_path(urlsplit(absolute).path):
            pages.setdefault(absolute, None)
    for path in COMMON_CONTACT_PATHS:
        pages.setdefault(urljoin(origin_of(base_url) + "/", path.lstrip("/")), None)
    return list(pages)[:MAX_CONTACT_PAGES]


# --------------------------------------------------------------------------------------
# HTTP layer
# --------------------------------------------------------------------------------------


async def fetch_limited(
    client: httpx.AsyncClient, url: str, max_bytes: int
) -> tuple[int | None, str, dict[str, str], str]:
    """Fetch a URL, reading at most `max_bytes` of the body. Returns (status, final_url, headers, body)."""
    async with client.stream("GET", url) as response:
        chunks: list[bytes] = []
        size = 0
        async for chunk in response.aiter_bytes():
            chunks.append(chunk)
            size += len(chunk)
            if size >= max_bytes:
                break
        body_bytes = b"".join(chunks)
        headers = {key.lower(): value for key, value in response.headers.items()}
        final_url = str(response.url)
        return response.status_code, final_url, headers, decode_body(body_bytes, headers)


async def check_robots_and_sitemap(client: httpx.AsyncClient, origin: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "hasRobotsTxt": False,
        "robotsTxtUrl": None,
        "hasSitemapXml": False,
        "sitemapUrl": None,
        "sitemapUrlsInRobots": 0,
    }
    robots_url = f"{origin}/robots.txt"
    sitemap_candidates: list[str] = []
    try:
        status, _, headers, body = await fetch_limited(client, robots_url, MAX_TEXT_BYTES)
        if status and status < 400 and body.strip() and not looks_like_html(body):
            result["hasRobotsTxt"] = True
            result["robotsTxtUrl"] = robots_url
            sitemap_candidates.extend(re.findall(r"(?im)^\s*sitemap:\s*(\S+)", body))
            result["sitemapUrlsInRobots"] = len(sitemap_candidates)
    except (httpx.HTTPError, OSError) as exc:
        Actor.log.debug(f"robots.txt check failed for {origin}: {exc}")

    sitemap_candidates.extend([f"{origin}/sitemap.xml", f"{origin}/sitemap_index.xml"])
    for candidate in sitemap_candidates[:3]:
        try:
            status, final_url, headers, body = await fetch_limited(client, candidate, MAX_TEXT_BYTES)
            if status and status < 400 and ("<urlset" in body.lower() or "<sitemapindex" in body.lower()):
                result["hasSitemapXml"] = True
                result["sitemapUrl"] = final_url
                break
        except (httpx.HTTPError, OSError) as exc:
            Actor.log.debug(f"sitemap check failed for {candidate}: {exc}")
    return result


# --------------------------------------------------------------------------------------
# Scoring and outreach angle
# --------------------------------------------------------------------------------------


def score_lead(emails: list[str], phones: list[str], social_links: dict[str, str], has_contact_form: bool, audit_flags: list[str]) -> int:
    """0-100: how reachable the company is and how visible its fixable gaps are."""
    score = 0
    if emails:
        score += 30
    if phones:
        score += 15
    if has_contact_form:
        score += 15
    if social_links:
        score += 10
    opportunities = [flag for flag in audit_flags if flag in OPPORTUNITY_FLAGS]
    score += min(30, 7 * len(opportunities))
    return min(100, score)


def build_outreach_angle(
    domain: str,
    tech_stack: list[str],
    emails: list[str],
    phones: list[str],
    social_links: dict[str, str],
    has_contact_form: bool,
    audit_flags: list[str],
    lead_score: int,
) -> str:
    platform = next(
        (
            name
            for name in tech_stack
            if name in {"Shopify", "WordPress", "Wix", "Squarespace", "Webflow", "Ghost", "Framer", "Next.js"}
        ),
        None,
    )
    platform_text = f"{platform} site" if platform else "hand-built site"

    channels: list[str] = []
    if emails:
        channels.append(f"{len(emails)} public email address{'es' if len(emails) > 1 else ''}")
    if phones:
        channels.append("a phone number")
    if has_contact_form:
        channels.append("a contact form")
    if social_links:
        channels.append(f"social profiles ({', '.join(sorted(social_links))})")

    if channels:
        reach = f"Directly reachable via {', '.join(channels)}."
    else:
        reach = "No public email, phone or contact form, so find a named decision maker on LinkedIn before pitching."

    opportunities = [flag for flag in audit_flags if flag in OPPORTUNITY_FLAGS]
    top_flags = opportunities[:3]
    if top_flags:
        gaps = ", ".join(FLAG_LABELS.get(flag, flag) for flag in top_flags)
        gap_text = f"{len(opportunities)} fixable SEO/technical issues, top ones: {gaps}."
    else:
        gap_text = "No major on-page SEO issues detected, so lead with performance, content or conversion work."

    service = FLAG_TO_SERVICE.get(top_flags[0], "technical SEO audit") if top_flags else "conversion-rate optimisation review"
    if not emails and not has_contact_form:
        service = "lead-capture setup (contact form and tracked conversion)"

    return f"{domain} is a {platform_text}. {gap_text} {reach} Suggested angle: pitch {service}. Lead score {lead_score}/100."


# --------------------------------------------------------------------------------------
# Per-URL audit
# --------------------------------------------------------------------------------------


class ChargeState:
    """Tracks pay-per-event charges and stops work once the user's budget is used up."""

    def __init__(self) -> None:
        self.charged = 0
        self.exhausted = False
        self.disabled = False

    async def charge(self, idempotency_key: str) -> bool:
        """Charge one `domain-audited` event. Returns False when the run budget is exhausted."""
        if self.exhausted:
            return False
        if self.disabled:
            return True
        try:
            result = await Actor.charge(event_name=CHARGE_EVENT, idempotency_key=idempotency_key)
        except Exception as exc:  # noqa: BLE001 - local runs and older SDKs must not break the audit
            self.disabled = True
            Actor.log.warning(f"Charging is unavailable in this environment, continuing without billing: {exc}")
            return True
        self.charged += int(getattr(result, "charged_count", 1) or 0)
        if getattr(result, "event_charge_limit_reached", False):
            self.exhausted = True
            Actor.log.warning("The run's charge limit was reached; remaining URLs will be skipped.")
            return False
        return True


async def audit_url(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    raw_url: str,
    check_contact_pages: bool,
    check_seo_files: bool,
    charge_state: ChargeState,
) -> dict[str, Any]:
    """Run one domain audit, holding a concurrency slot for the whole domain.

    Holding the slot across the domain's requests keeps `maxConcurrency` a domain limit and lets a
    task see that the charge budget ran out before it starts spending requests.
    """
    async with semaphore:
        return await _audit_url(client, raw_url, check_contact_pages, check_seo_files, charge_state)


async def _audit_url(
    client: httpx.AsyncClient,
    raw_url: str,
    check_contact_pages: bool,
    check_seo_files: bool,
    charge_state: ChargeState,
) -> dict[str, Any]:
    audited_at = utc_now_iso()
    try:
        url = normalize_url(raw_url)
    except ValueError as exc:
        Actor.log.warning(f"Skipping invalid URL {raw_url!r}: {exc}")
        return {
            "status": "error",
            "inputUrl": raw_url,
            "finalUrl": None,
            "domain": None,
            "errorType": "invalid-url",
            "errorMessage": str(exc),
            "httpStatus": None,
            "auditedAt": audited_at,
        }

    domain = site_domain(url)

    if charge_state.exhausted:
        return {
            "status": "skipped",
            "inputUrl": raw_url,
            "finalUrl": None,
            "domain": domain,
            "errorType": "charge-limit-reached",
            "errorMessage": "Skipped because the run's charge limit was reached.",
            "httpStatus": None,
            "auditedAt": audited_at,
        }

    started = time.perf_counter()
    try:
        status, final_url, headers, body = await fetch_limited(client, url, MAX_HTML_BYTES)
    except httpx.TimeoutException as exc:
        Actor.log.warning(f"Timeout while fetching {url}: {exc}")
        return {
            "status": "error",
            "inputUrl": raw_url,
            "finalUrl": None,
            "domain": domain,
            "errorType": "timeout",
            "errorMessage": f"Request timed out: {exc.__class__.__name__}",
            "httpStatus": None,
            "auditedAt": audited_at,
        }
    except httpx.TooManyRedirects as exc:
        Actor.log.warning(f"Too many redirects for {url}: {exc}")
        return {
            "status": "error",
            "inputUrl": raw_url,
            "finalUrl": None,
            "domain": domain,
            "errorType": "too-many-redirects",
            "errorMessage": "The site redirected too many times.",
            "httpStatus": None,
            "auditedAt": audited_at,
        }
    except (httpx.HTTPError, OSError) as exc:
        Actor.log.warning(f"Network error while fetching {url}: {exc}")
        return {
            "status": "error",
            "inputUrl": raw_url,
            "finalUrl": None,
            "domain": domain,
            "errorType": "network-error",
            "errorMessage": f"{exc.__class__.__name__}: {exc}",
            "httpStatus": None,
            "auditedAt": audited_at,
        }
    except Exception as exc:  # noqa: BLE001 - one bad URL must never crash the run
        Actor.log.exception(f"Unexpected error while fetching {url}")
        return {
            "status": "error",
            "inputUrl": raw_url,
            "finalUrl": None,
            "domain": domain,
            "errorType": "unexpected-error",
            "errorMessage": f"{exc.__class__.__name__}: {exc}",
            "httpStatus": None,
            "auditedAt": audited_at,
        }

    response_time_ms = int((time.perf_counter() - started) * 1000)

    if status is None or status >= 400:
        return {
            "status": "error",
            "inputUrl": raw_url,
            "finalUrl": final_url,
            "domain": domain,
            "errorType": "http-status",
            "errorMessage": f"The page returned HTTP {status}.",
            "httpStatus": status,
            "auditedAt": audited_at,
        }

    if not body.strip() or not is_html_response(headers, body):
        return {
            "status": "error",
            "inputUrl": raw_url,
            "finalUrl": final_url,
            "domain": domain,
            "errorType": "not-html",
            "errorMessage": f"Response is not HTML (content-type: {headers.get('content-type', 'unknown')}).",
            "httpStatus": status,
            "auditedAt": audited_at,
        }

    try:
        soup = BeautifulSoup(body, "lxml")
        emails, phones, social_links, has_contact_form = extract_contacts(soup, body)
        tech_stack, tech_details = extract_tech_stack(body, soup, headers)
        analytics_ids = extract_analytics_ids(body)
        seo, audit_flags = extract_seo(soup, body, final_url, response_time_ms)
    except Exception as exc:  # noqa: BLE001 - parsing problems are reported, not raised
        Actor.log.exception(f"Failed to parse HTML from {final_url}")
        return {
            "status": "error",
            "inputUrl": raw_url,
            "finalUrl": final_url,
            "domain": domain,
            "errorType": "parse-error",
            "errorMessage": f"{exc.__class__.__name__}: {exc}",
            "httpStatus": status,
            "auditedAt": audited_at,
        }

    contact_pages_checked: list[str] = [final_url]
    if check_contact_pages:
        candidate_pages = [page for page in find_contact_pages(soup, final_url) if page.rstrip("/") != final_url.rstrip("/")]
        for page in candidate_pages:
            if page in contact_pages_checked:
                continue
            try:
                page_status, page_final_url, page_headers, page_body = await fetch_limited(
                    client, page, MAX_HTML_BYTES
                )
            except (httpx.HTTPError, OSError) as exc:
                Actor.log.debug(f"Contact page fetch failed for {page}: {exc}")
                continue
            contact_pages_checked.append(page)
            if not page_status or page_status >= 400 or not page_body.strip():
                continue
            if not is_html_response(page_headers, page_body):
                continue
            try:
                page_soup = BeautifulSoup(page_body, "lxml")
                page_emails, page_phones, page_socials, page_form = extract_contacts(page_soup, page_body)
            except Exception as exc:  # noqa: BLE001
                Actor.log.debug(f"Contact page parse failed for {page}: {exc}")
                continue
            emails = clean_emails(list(emails) + page_emails)
            phones = clean_phones(list(phones) + page_phones)
            for platform, link in page_socials.items():
                social_links.setdefault(platform, link)
            has_contact_form = has_contact_form or page_form

    if check_seo_files:
        try:
            seo.update(await check_robots_and_sitemap(client, origin_of(final_url)))
        except Exception as exc:  # noqa: BLE001
            Actor.log.warning(f"robots.txt/sitemap check failed for {final_url}: {exc}")

    # Only report the technical-SEO flags we actually checked, never a "missing" verdict by omission.
    if check_seo_files:
        if not seo["hasRobotsTxt"]:
            audit_flags.append("no-robots-txt")
        if not seo["hasSitemapXml"]:
            audit_flags.append("no-sitemap")
    if not emails and not phones and not has_contact_form:
        audit_flags.append("no-contact-channel")
    if not any(analytics_ids.values()) and "Google Analytics" not in tech_stack and "Google Tag Manager" not in tech_stack:
        audit_flags.append("no-analytics")

    lead_score = score_lead(emails, phones, social_links, has_contact_form, audit_flags)
    outreach_angle = build_outreach_angle(
        domain, tech_stack, emails, phones, social_links, has_contact_form, audit_flags, lead_score
    )

    await charge_state.charge(domain or site_domain(final_url))

    return {
        "status": "ok",
        "inputUrl": raw_url,
        "finalUrl": final_url,
        "domain": domain,
        "httpStatus": status,
        "responseTimeMs": response_time_ms,
        "isHttps": final_url.startswith("https://"),
        "emails": emails,
        "phones": phones,
        "socialLinks": social_links,
        "hasContactForm": has_contact_form,
        "contactPagesChecked": contact_pages_checked,
        "techStack": tech_stack,
        "techStackDetails": tech_details,
        "analyticsIds": analytics_ids,
        "seo": seo,
        "auditFlags": audit_flags,
        "leadScore": lead_score,
        "outreachAngle": outreach_angle,
        "auditedAt": audited_at,
    }


# --------------------------------------------------------------------------------------
# Entrypoint
# --------------------------------------------------------------------------------------


def clamp(value: Any, minimum: int, maximum: int, default: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, number))


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}
        raw_urls = actor_input.get("urls") or []
        check_contact_pages = bool(actor_input.get("checkContactPages", True))
        check_robots = bool(actor_input.get("checkRobotsAndSitemap", True))
        max_concurrency = clamp(actor_input.get("maxConcurrency"), 1, 20, 5)
        timeout_secs = clamp(actor_input.get("timeoutSecs"), 5, 60, 15)

        if isinstance(raw_urls, str):
            raw_urls = [raw_urls]
        urls: list[str] = []
        seen: set[str] = set()
        duplicates = 0
        for raw in raw_urls:
            if not isinstance(raw, str) or not raw.strip():
                continue
            try:
                normalized = normalize_url(raw)
            except ValueError:
                urls.append(str(raw))  # reported as an invalid-url record below
                continue
            if normalized in seen:
                duplicates += 1
                continue
            seen.add(normalized)
            urls.append(raw)

        started_at = utc_now_iso()
        Actor.log.info(
            f"Auditing {len(urls)} URL(s) with maxConcurrency={max_concurrency}, timeout={timeout_secs}s, "
            f"contactPages={check_contact_pages}, robotsAndSitemap={check_robots}"
        )

        if not urls:
            Actor.log.error("No URLs supplied. Add at least one http(s) URL to the `urls` input field.")
            await Actor.set_value(
                "RUN_SUMMARY",
                {"urlsSubmitted": 0, "urlsAudited": 0, "urlsFailed": 0, "error": "no-urls-supplied"},
            )
            return

        semaphore = asyncio.Semaphore(max_concurrency)
        charge_state = ChargeState()
        limits = httpx.Limits(max_connections=max_concurrency * 2, max_keepalive_connections=max_concurrency)
        timeout = httpx.Timeout(timeout_secs, connect=min(timeout_secs, 10))
        results: list[dict[str, Any]] = []

        async with httpx.AsyncClient(
            headers=REQUEST_HEADERS,
            follow_redirects=True,
            timeout=timeout,
            limits=limits,
            http2=False,
        ) as client:
            tasks = [
                asyncio.create_task(
                    audit_url(
                        client,
                        semaphore,
                        url,
                        check_contact_pages,
                        check_robots,
                        charge_state,
                    )
                )
                for url in urls
            ]
            for task, url in zip(tasks, urls):
                try:
                    results.append(await task)
                except Exception as exc:  # noqa: BLE001 - last-resort guard
                    Actor.log.exception(f"Unhandled failure for {url}")
                    results.append(
                        {
                            "status": "error",
                            "inputUrl": url,
                            "finalUrl": None,
                            "domain": None,
                            "errorType": "unhandled-error",
                            "errorMessage": f"{exc.__class__.__name__}: {exc}",
                            "httpStatus": None,
                            "auditedAt": utc_now_iso(),
                        }
                    )

        for record in results:
            await Actor.push_data(record)

        succeeded = [record for record in results if record.get("status") == "ok"]
        failed = [record for record in results if record.get("status") == "error"]
        skipped = [record for record in results if record.get("status") == "skipped"]
        response_times = [record["responseTimeMs"] for record in succeeded if record.get("responseTimeMs") is not None]

        summary = {
            "actor": ACTOR_NAME,
            "urlsSubmitted": len(urls),
            "duplicatesRemoved": duplicates,
            "urlsAudited": len(succeeded),
            "urlsFailed": len(failed),
            "urlsSkipped": len(skipped),
            "domainsCharged": charge_state.charged,
            "avgResponseTimeMs": round(sum(response_times) / len(response_times)) if response_times else None,
            "withEmail": sum(1 for record in succeeded if record.get("emails")),
            "withPhone": sum(1 for record in succeeded if record.get("phones")),
            "withContactForm": sum(1 for record in succeeded if record.get("hasContactForm")),
            "averageLeadScore": round(sum(record["leadScore"] for record in succeeded) / len(succeeded), 1) if succeeded else None,
            "startedAt": started_at,
            "finishedAt": utc_now_iso(),
        }
        await Actor.set_value("RUN_SUMMARY", summary)

        Actor.log.info(
            f"Finished: {len(succeeded)} audited, {len(failed)} failed, {len(skipped)} skipped, "
            f"{charge_state.charged} event(s) charged."
        )
        if failed:
            Actor.log.warning(
                "Failed URLs: " + ", ".join(f"{record.get('inputUrl')} ({record.get('errorType')})" for record in failed)
            )
