# Website Lead, Tech Stack & SEO Audit

Paste a list of website URLs and get **outreach-ready lead records**: verified public emails, phone numbers and social profiles, the site's tech stack, a technical SEO audit, a lead score, and a ready-to-use outreach angle — one clean JSON record per domain.

No headless browser. No residential proxies. Just fast HTTP, so a run of 1,000 domains costs a few dollars and finishes in minutes.

## What you get for every domain

| Field | Example | Why it matters |
| --- | --- | --- |
| `domain` / `finalUrl` | `allbirds.com` | Canonical domain after redirects |
| `httpStatus`, `responseTimeMs`, `isHttps` | `200`, `386`, `true` | Technical health at a glance |
| `emails` | `["help@allbirds.com"]` | Deduplicated, noise-filtered (no image paths, hashes or placeholder addresses) |
| `phones` | `["+14243638064"]` | From `tel:` links and phone-formatted text |
| `socialLinks` | `{"linkedin": "...", "instagram": "..."}` | LinkedIn, X/Twitter, Instagram, Facebook, YouTube, GitHub, TikTok |
| `hasContactForm` | `true` | Whether the site can actually capture leads |
| `techStack` + `techStackDetails` | `["Shopify", "Google Tag Manager"]` | Platform, CMS, framework, analytics, pixels, chat, booking — with the evidence that triggered each detection |
| `analyticsIds` | `{"ga4": ["G-XXXXXXX"], "metaPixel": ["1234567890"]}` | Real measurement IDs, handy for a tracking audit |
| `seo` | title, meta description, H1 count, canonical, Open Graph, schema.org, robots.txt, sitemap | Everything a technical SEO audit looks at first |
| `auditFlags` | `["no-schema-org", "images-missing-alt"]` | Machine-readable list of fixable issues |
| `leadScore` | `84` | 0–100: how reachable the company is × how visible its fixable gaps are |
| `outreachAngle` | *"allbirds.com is a Shopify site… Suggested angle: pitch schema markup and rich-results setup."* | A paragraph you can paste into a cold email or CRM |

## Sample output

A real dataset item from a run on `apify.com` (fields trimmed for readability):

```json
{
  "status": "ok",
  "inputUrl": "https://apify.com/",
  "finalUrl": "https://apify.com/",
  "domain": "apify.com",
  "httpStatus": 200,
  "responseTimeMs": 315,
  "isHttps": true,
  "emails": ["support@apify.com", "hello@apify.com"],
  "phones": [],
  "socialLinks": {
    "github": "https://github.com/apify/crawlee",
    "linkedin": "https://linkedin.com/company/apify",
    "youtube": "https://www.youtube.com/apify",
    "tiktok": "https://www.tiktok.com/@apifytech"
  },
  "hasContactForm": true,
  "contactPagesChecked": [
    "https://apify.com/",
    "https://apify.com/about",
    "https://apify.com/contact",
    "https://apify.com/contact-sales",
    "https://apify.com/contact-sales/demo",
    "https://apify.com/contact-us"
  ],
  "techStack": ["Next.js", "Google Tag Manager", "HubSpot", "Intercom"],
  "techStackDetails": [
    { "name": "Next.js", "category": "JavaScript framework", "evidence": "/_next/" },
    { "name": "Google Tag Manager", "category": "Tag manager", "evidence": "googletagmanager.com/gtm" },
    { "name": "HubSpot", "category": "CRM & marketing", "evidence": "js.hs-scripts.com" },
    { "name": "Intercom", "category": "Live chat", "evidence": "widget.intercom.io" }
  ],
  "analyticsIds": { "ga4": [], "universalAnalytics": [], "googleTagManager": ["GTM-MNGXGGB"], "metaPixel": [], "tiktokPixel": [], "hotjar": [] },
  "seo": {
    "title": "Apify: Marketplace of ready-to-run tools for AI",
    "titleLength": 47,
    "metaDescriptionLength": 143,
    "h1Count": 1,
    "h2Count": 11,
    "hasCanonical": true,
    "hasOpenGraph": true,
    "hasSchemaOrg": true,
    "hasViewportMeta": true,
    "hasRobotsTxt": true,
    "hasSitemapXml": true,
    "lang": "en",
    "wordCount": 1610,
    "imageCount": 78,
    "imagesMissingAlt": 0,
    "responseTimeMs": 315
  },
  "auditFlags": [],
  "leadScore": 55,
  "outreachAngle": "apify.com is a Next.js site. No major on-page SEO issues detected, so lead with performance, content or conversion work. Directly reachable via 2 public email addresses, a contact form, social profiles (github, linkedin, tiktok, youtube). Suggested angle: pitch conversion-rate optimisation review. Lead score 55/100.",
  "auditedAt": "2026-11-30T12:44:16+00:00"
}
```

## Perfect for

- **SEO and web agencies** building prospect lists with a technical angle that is already written for them.
- **B2B lead-gen operators** who need contactable domains, not just raw scraped HTML.
- **n8n / Make / Zapier automations** that push qualified domains into a CRM or a cold-email tool.
- **AI agents via MCP** that need a one-call tool returning structured company intelligence.
- **Freelancers** checking a prospect's site in 10 seconds before a discovery call.

## Common workflows

**1. Agency prospect list with a technical hook.** Feed 500 domains from a directory scrape, keep records where `leadScore >= 70`, group by `techStack`, and send each segment the angle already written in `outreachAngle` (for example "pitch schema markup" to Shopify stores without structured data).

**2. Find stores on a specific platform.** Audit an e-commerce list and filter `techStack` for `Shopify`, `WooCommerce`, `Wix` or `Webflow`. `analyticsIds` tells you which of them have real tracking set up and which are running on a bare page — the second group buys measurement work.

**3. Weekly re-audit of existing clients.** Schedule a run over your client domains every Monday, diff `auditFlags` against last week's dataset, and alert only when a new fixable issue appears (missing canonical, images without alt text, schema.org dropped).

**4. Before a discovery call.** Paste one URL into the pre-filled form, press Start, and read the record in under a minute.

## Quick start

```json
{
  "urls": ["https://apify.com", "https://example.com"],
  "checkContactPages": true,
  "checkRobotsAndSitemap": true,
  "maxConcurrency": 5,
  "timeoutSecs": 15
}
```

### Input

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `urls` | array of strings | pre-filled with `https://apify.com`, `https://example.com` | Websites to audit. `http(s)://` is added when missing. Duplicate domains are audited once. |
| `checkContactPages` | boolean | `true` | Also fetch up to 5 linked contact/about pages to enrich emails, phones, socials and forms. Turn it off for one request per domain. |
| `checkRobotsAndSitemap` | boolean | `true` | Fetch `/robots.txt` and the first XML sitemap for technical SEO readiness. |
| `maxConcurrency` | integer (1–20) | `5` | Domains processed in parallel. |
| `timeoutSecs` | integer (5–60) | `15` | Per-request timeout. |

### Output

One JSON object per input URL in the default dataset. Every record has a `status`:

- `ok` — the page was fetched, parsed and audited (charged).
- `error` — the URL could not be audited (not charged).
- `skipped` — the URL was not attempted because the run's maximum charge was reached (not charged).

A `RUN_SUMMARY` record in the key-value store holds run totals: URLs submitted, audited, failed and skipped, domains charged, average response time, and how many leads had an email, phone or contact form.

## Errors and skips

Failures never break the run. They look like this:

```json
{
  "status": "error",
  "inputUrl": "https://no-such-domain.example/",
  "finalUrl": null,
  "domain": "no-such-domain.example",
  "errorType": "network-error",
  "errorMessage": "ConnectError: [Errno -2] Name or service not known",
  "httpStatus": null,
  "auditedAt": "2026-11-30T12:37:57+00:00"
}
```

`errorType` is one of `invalid-url`, `timeout`, `too-many-redirects`, `network-error`, `http-status`, `not-html`, `parse-error`, `unexpected-error`, or `charge-limit-reached` (for `status: "skipped"`).

## Lead score

`leadScore` = reachability + opportunity, capped at 100:

- +30 has at least one public email
- +15 has a phone number
- +15 has a contact form
- +10 has at least one social profile
- +7 per fixable SEO/technical gap, up to +30

Roughly: **70+** hot (easy to reach, visible gaps), **40–69** warm, **under 40** cold or already well-optimised. It is a heuristic, not a verified buying-intent signal.

## Pricing

Pay per event. One event, **`domain-audited`**, is charged per domain that is successfully fetched, parsed and pushed to the dataset:

| Plan | Price per 1,000 audited domains |
| --- | --- |
| Free | $10.00 |
| Starter (Bronze discount, 10% off) | $9.00 |
| Scale (Silver discount, 20% off) | $8.00 |
| Business (Gold discount, 30% off) | $7.00 |

- That is **$0.01 per audited domain** on the Free plan.
- Failed, invalid, non-HTML and skipped URLs are not charged. Each domain is charged at most once per run, even if it appears twice.
- The Actor respects the maximum charge per run (`maxTotalChargeUsd`): once the limit is reached, the remaining URLs are returned as `status: "skipped"` with `errorType: "charge-limit-reached"` instead of spending more.
- The `apify-actor-start` event costs $0.00005 per run, and platform usage costs are included in the price.

## Use it with an AI agent (MCP)

The Actor has no permissions and no special requirements, so it is available through the [Apify MCP server](https://mcp.apify.com):

```
https://mcp.apify.com
```

Add that URL to Claude, Cursor, VS Code or any MCP client, authorize with your Apify account, and ask e.g. *"Audit allbirds.com and hubspot.com and tell me which is the better SEO lead."* The agent discovers and runs this Actor as a tool.

## Use it with n8n, Make or your own code

Synchronous run that returns dataset items directly:

```bash
curl -X POST "https://api.apify.com/v2/acts/thinklab898~apify-website-lead-seo-audit/run-sync-get-dataset-items?token=YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"urls": ["https://example.com"], "checkContactPages": true}'
```

In **n8n** use the Apify node (Operation: *Run Actor*) or an HTTP Request node with the URL above. In **Make**, use the HTTP module with the same endpoint. The response is a JSON array of lead records, ready for Google Sheets, Airtable, HubSpot or Instantly.

## How it works

1. Each URL is fetched with a realistic browser User-Agent, redirects followed, and body reads capped at 3 MB.
2. The homepage HTML is parsed with BeautifulSoup + lxml; contact-like links (`/contact`, `/contact-us`, `/about`) are fetched for enrichment when enabled.
3. Emails, phones, socials and forms are extracted with noise filters (image paths, build hashes, placeholder addresses, order-ID-like digit runs).
4. Tech stack is detected from page markup, script/link URLs and response headers, with confidence thresholds so a passing mention does not become a false positive.
5. `robots.txt` and the first XML sitemap are checked, then SEO fields and `auditFlags` are computed from the parsed document.
6. A successful domain is charged once and pushed to the dataset.

## Limitations (honest ones)

- **No JavaScript rendering.** Sites that render content only client-side may return less contact and SEO data. For those, run the site through a browser-based scraper first.
- **Public data only.** Only contact details published on the crawled pages are returned; the Actor does not guess email patterns or query third-party data brokers.
- **Detection is signature-based.** A technology may be missed if it is obfuscated, and an embedded third-party widget can occasionally appear as part of the stack.
- **Sitemap check** looks at `robots.txt` sitemap entries and `/sitemap.xml` / `/sitemap_index.xml`; other sitemap locations are not guessed.
- **Skipped checks produce no verdict.** If you turn off `checkRobotsAndSitemap` or `checkContactPages`, the matching flags (`no-robots-txt`, `no-sitemap`, `no-contact-channel`) are omitted instead of being reported as failures.
- **Be a good citizen.** Sites behind aggressive bot protection will return errors rather than data. Keep `maxConcurrency` modest for small shared hosts.

## Local development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
apify run            # or: python -m src
```

Run `python -m src` from this directory; the input is read from `storage/key_value_stores/default/INPUT.json` and results land in `storage/datasets/default/`.

## Version and changelog

Current version: **1.1** (2026-12-04).

- **1.1** — Pre-filled example input (`https://apify.com`, `https://example.com`) so the Actor runs successfully in one click; verified sample output and pricing table in this README; Store discounts for Starter/Scale/Business.
- **1.0** — Initial release: contact scraping, tech stack detection, technical SEO audit, lead score and outreach angle, pure HTTP, pay-per-event ready.

Build numbers (`0.0.x`) shown in Apify Console are assigned by the build system to each build of this source; the version above is the Actor's own.

Licensed under the MIT License (see `LICENSE`).
