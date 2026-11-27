import asyncio
import csv
import json
import os
import pandas as pd
from playwright.async_api import async_playwright
from scraper import scrape_domain
from detector import load_rules, detect_technologies

INPUT_FILE = "data/domains.parquet"
OUTPUT_JSON = "output/results.json"
OUTPUT_CSV = "output/results.csv"
CONCURRENCY = 5

def read_domains(filepath):
    if filepath.endswith(".parquet"):
        df = pd.read_parquet(filepath)
        return df["root_domain"].dropna().astype(str).str.strip().tolist()

    domains = []
    with open(filepath,"r", encoding = "utf-8") as f:
        if filepath.endswith(".csv"):
            reader = csv.reader(f)
            for row in reader:
                if row and row[0].strip() and row[0].strip().lower() != "domain":
                    domains.append(row[0].strip())
        else:
            for line in f:
                clean = line.strip()
                if clean and not clean.startswith("#"):
                    domains.append(clean)
    return domains

async def process_domain(semaphore, context, domain, rules, index, total):
    async with semaphore:
        page = await context.new_page()
        try:
            evidence = await scrape_domain(page,domain)
            matches = detect_technologies(evidence, rules)
            print(f"[{index}/{total}]{domain} -> {len(matches)} technologies found")
            return {
                "domain" : domain,
                "final_url": evidence["final_url"],
                "status" : evidence["status"],
                "error": evidence["error"],
                "technologies_count": len(matches),
                "technologies": matches,
            }
        finally:
            await page.close()

async def main():
    os.makedirs("output", exist_ok = True)

    domains = read_domains(INPUT_FILE)
    rules = load_rules()
    print(f"Loaded {len(domains)} domains and {len(rules)} technology rules.\n")

    semaphore = asyncio.Semaphore(CONCURRENCY)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless = True)
        context = await browser.new_context(
            user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
        )

        tasks = [
            process_domain(semaphore, context, domain, rules, i+1, len(domains))
            for i, domain in enumerate(domains)
        ]
        all_results = await asyncio.gather(*tasks)

        await browser.close()

        with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
            json.dump(all_results, f, indent=2)

        with open(OUTPUT_CSV, "w",newline = "", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["domain","status", "technologies_count", "technologies","sample_proofs","error"])
            for item in all_results:
                tech_names = ", ".join(t["technology"] for t in item["technologies"])
                sample_proofs = " | ".join(
                    f"{t['technology']}({t['proofs'][0]['source']} : {t['proofs'][0]['matched_value']})"
                    for t in item["technologies"]
                    if t["proofs"]
                )
                writer.writerow([
                    item["domain"],
                    item["status"],
                    item["technologies_count"],
                    tech_names,
                    sample_proofs,
                    item["error"] or "",
                ])
        unique_techs = set()
        for item in all_results:
            for t in item["technologies"]:
                unique_techs.add(t["technology"])

        print("\n---DONE---")
        print(f"Domains processed: {len(all_results)}")
        print(f"Unique technologies discovered across all domains: {len(unique_techs)}")
        print(f"Saved detailed JSON to: {OUTPUT_JSON}")
        print(f"Saved CSV summary to: {OUTPUT_CSV}")

if __name__ == "__main__":
    asyncio.run(main())
