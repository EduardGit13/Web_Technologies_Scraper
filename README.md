# Web Technologies Scraper
This is a Python-based web technology detection pipeline built using Playwright and open-source Wappalyzer signaturer (7707 technology rules).
Given a Parquet list of root domains, the tool renders each website in a headless Chromium browser, collects network, DOM, and JavaScript runtime evidence, matches signatures via regular expressions, and exports every detected technology alongside concrete proof of detection.

## Project Structure

tech_scraper/
├── data/
│   └── domains.parquet        # Input dataset (200 root domains)
├── rules/
│   └── technologies.json      # Merged open-source Wappalyzer signatures (7,707 rules)
├── output/
│   ├── results.json           # Detailed per-domain results with full proof arrays
│   └── results.csv            # Flattened CSV summary for sales & analytics workflows
├── fetch_rules.py             # Downloads and merges Wappalyzer JSON rule files
├── scraper.py                 # Headless Playwright browser evidence collector
├── detector.py                # Regex rule matcher and proof generator
├── main.py                    # Concurrent orchestrator (asyncio) and JSON/CSV exporter
├── requirements.txt           # Python dependencies
├── .gitignore                 # Excludes venv/ and __pycache__/
└── README.md

# Setup & Usage

1. Create and activate a virtual environment:
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

2. Install dependencies and Playwright's Chromium binary:

pip install -r requirements.txt
playwright install chromium

3. Download the Wappalyzer rules

python fetch_rules.py

4. Run the scraper & detector across all the domains:

python main.py


# Results

Domains Crawled: 200

Rules evaluated: 7707

Unique technologies discovered: 302

Verifiable Proof Format: Every detected technology stores up to 3 concrete proofs in results.json (and summarized in results.csv), each containing:

source: The signal channel (header, cookie, meta, script_src, js_global, html, or implied_by)

matched_value: The exact string captured from the live site

pattern: The exact Wappalyzer regex rule that triggered the match


# Q&A

1. What were the main issues with your current implementation and how would you tackle them?

The issue was that launching a headless Chromium for every single domain is memory heavy and limits local concurrency and the fix was introducing a two tier scraping funnel that sends a fast async HTTP request first to inspect response headers, raw HTML and static <script> tags.
So the program only sipins up a headless Playwright tab when the site requires JavaScript rendering/ uses a SPA framework/ blocks HTTP requests.

Another issue was that some sites blocked headless browsers or failed `https://`, returning 0 detections so I added an `http://` fallback; next, add rotating residential proxies, stealth browser headers, and exponential-backoff retries.

2. How would you scale this solution for millions of domains crawled in a timely manner (1–2 months)?

Crawling 5 million domains in 30–60 days requires around 1–2 domains/second (~150,000/day), which requires moving from a local `asyncio` script to a distributed cloud pipeline:

- Message Queue (`AWS SQS` / `RabbitMQ`): Push domains into a durable queue with a dead-letter queue for failed retries.

- Auto-Scaling Container Workers (`Docker` + `Kubernetes / ECS`): Split stateless workers into a fast HTTP pool (~75% of static traffic) and a Playwright browser pool* (~25% JS-heavy sites), scaling horizontally by queue depth.

- Caching & Storage: Cache shared CDN script fingerprints in Redis to avoid duplicate regex work, and stream output batches directly to Parquet or ClickHouse for instant SQL querying.

3. How would you discover new technologies in the future?

To detect newly launched SaaS tools and Shopify apps without waiting for manual Wappalyzer updates, I would build an automated Unmatched Signal Discovery Pipeline:

- Log Unmatched Artifacts: Record external `<script src="...">` domains, custom `X-*` headers, and non-standard `window.*` globals that do not match `technologies.json`.

- Frequency Clustering: Aggregate unmatched script hosts across crawls and flag domains that suddenly appear across hundreds of websites.
