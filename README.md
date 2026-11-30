# Website Lead, Tech Stack & SEO Audit Pack

Paste a list of website URLs and get **outreach-ready lead records**: verified public emails, phone numbers and social profiles, the site's tech stack, a technical SEO audit, a lead score, and a ready-to-use outreach angle — one clean JSON record per domain.

No headless browser. No residential proxies. Just fast HTTP, so a run of 1,000 domains costs cents and finishes in minutes.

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

Failures never break the run: any unreachable, timed-out or non-HTML URL produces a record with `status: "error"`, an `errorType` and a human-readable `errorMessage` — and it is **not** charged.

## Perfect for

- **SEO and web agencies** building prospect lists with a technical angle that is already written for them.
- **B2B lead-gen operators** who need contactable domains, not just raw scraped HTML.
- **n8n / Make / Zapier automations** that push qualified domains into a CRM or a cold-email tool.
- **AI agents via MCP** that need a one-call tool returning structured company intelligence.
- **Freelancers** checking a prospect's site in 10 seconds before a discovery call.

## Quick start

```json
{
  "urls": ["https://thinklab898-bit.github.io", "https://apify.com"],
  "checkContactPages": true,
  "checkRobotsAndSitemap": true,
  "maxConcurrency": 5,
  "timeoutSecs": 15
}
```

### Input

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `urls` | array of strings | – (required) | Websites to audit. `http(s)://` is added when missing. Duplicate domains are audited once. |
| `checkContactPages` | boolean | `true` | Also fetch up to 5 linked contact/about pages to enrich emails, phones, socials and forms. |
| `checkRobotsAndSitemap` | boolean | `true` | Fetch `/robots.txt` and the first XML sitemap for technical SEO readiness. |
| `maxConcurrency` | integer (1–20) | `5` | Domains processed in parallel. |
| `timeoutSecs` | integer (5–60) | `15` | Per-request timeout. |

## Sample output

```json
{
  "status": "ok",
  "inputUrl": "https://www.allbirds.com/",
  "finalUrl": "https://www.allbirds.com/",
  "domain": "allbirds.com",
  "httpStatus": 200,
  "responseTimeMs": 386,
  "isHttps": true,
  "emails": ["help@allbirds.com"],
  "phones": ["+14243638064"],
  "socialLinks": {
    "instagram": "https://www.instagram.com/allbirds",
    "facebook": "https://www.facebook.com/weareallbirds",
    "x": "https://twitter.com/allbirds",
    "tiktok": "https://www.tiktok.com/@weareallbirds",
    "youtube": "https://www.youtube.com/channel/UCnGErLCau5qNJ0Xwe6uEyTw"
  },
  "hasContactForm": true,
  "contactPagesChecked": ["https://www.allbirds.com/", "https://www.allbirds.com/help"],
  "techStack": ["Shopify", "Google Tag Manager", "Tailwind CSS"],
  "techStackDetails": [
    { "name": "Shopify", "category": "E-commerce platform", "evidence": "cdn.shopify.com" },
    { "name": "Google Tag Manager", "category": "Tag manager", "evidence": "googletagmanager.com/gtm" }
  ],
  "analyticsIds": { "ga4": [], "universalAnalytics": [], "googleTagManager": ["GTM-XXXXXXX"], "metaPixel": [], "tiktokPixel": [], "hotjar": [] },
  "seo": {
    "title": "Allbirds: Comfortable, Sustainable Shoes & Apparel",
    "titleLength": 51,
    "metaDescription": "…",
    "metaDescriptionLength": 148,
    "h1Count": 1,
    "h1": "Your next favorite shoes",
    "h2Count": 9,
    "hasCanonical": true,
    "hasOpenGraph": true,
    "hasSchemaOrg": false,
    "hasViewportMeta": true,
    "hasRobotsTxt": true,
    "robotsTxtUrl": "https://www.allbirds.com/robots.txt",
    "hasSitemapXml": true,
    "sitemapUrl": "https://www.allbirds.com/sitemap.xml",
    "sitemapUrlsInRobots": 1,
    "lang": "en",
    "wordCount": 1240,
    "imageCount": 41,
    "imagesMissingAlt": 3,
    "responseTimeMs": 386
  },
  "auditFlags": ["no-schema-org", "images-missing-alt"],
  "leadScore": 84,
  "outreachAngle": "allbirds.com is a Shopify site. 2 fixable SEO/technical issues, top ones: no schema.org structured data, images without alt text. Directly reachable via 1 public email address, a phone number, a contact form, social profiles (facebook, instagram, tiktok, x, youtube). Suggested angle: pitch schema markup and rich-results setup. Lead score 84/100.",
  "auditedAt": "2026-11-30T12:37:57+00:00"
}
```

Errors and skipped URLs look like this:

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

A `RUN_SUMMARY` record in the key-value store holds run totals: URLs audited, failed and skipped, domains charged, average response time, and how many leads had an email, phone or contact form.

## Lead score

`leadScore` = reachability + opportunity, capped at 100:

- +30 has at least one public email
- +15 has a phone number
- +15 has a contact form
- +10 has at least one social profile
- +7 per fixable SEO/technical gap, up to +30

Roughly: **70+** hot (easy to reach, visible gaps), **40–69** warm, **under 40** cold or already well-optimised. It is a heuristic, not a verified buying-intent signal.

## Pricing: pay per event

This Actor is built for **pay-per-event** pricing with a single event: **`domain-audited`**.

- One event is charged per domain that is successfully fetched, parsed and pushed to the dataset.
- Failed, invalid, non-HTML and skipped URLs are free.
- Charging calls are idempotency-keyed per domain, and the Actor stops early with `status: "skipped"` records once your run's charge limit is reached.

To enable it, open the Actor in Apify Console → **Publication → Monetization**, choose *Pay per event*, and add an event named exactly `domain-audited`. Without that configuration the Actor still runs normally — charges are simply ignored (this is what you see in local runs).

## Use it from an AI agent (MCP)

The Actor has no permissions and no special requirements, so it is available through the [Apify MCP server](https://mcp.apify.com):

```
https://mcp.apify.com
```

Add that URL to Claude, Cursor, VS Code or any MCP client, authorize with your Apify account, and ask e.g. *"Audit allbirds.com and hubspot.com and tell me which is the better SEO lead."* The agent discovers and runs this Actor as a tool.

## Use it from n8n, Make or your own code

Synchronous run that returns dataset items directly:

```bash
curl -X POST "https://api.apify.com/v2/acts/YOUR_USERNAME~website-lead-seo-audit/run-sync-get-dataset-items?token=YOUR_TOKEN" \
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

## Version

`1.0` — website lead + tech stack + SEO audit, pure HTTP, pay-per-event ready.

Licensed under the MIT License (see `LICENSE`).
