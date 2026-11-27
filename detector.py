import json
import re

def load_rules(path = "rules/technologies.json"):
    with open(path,"r", encoding = "utf-8") as f:
        return json.load(f)

def clean_pattern(pattern):
    return pattern.split(r"\;")[0]

def as_list(value):
    if isinstance(value, list):
        return value
    if isinstance(value,str):
        return [value]
    return []

def check_regex(pattern,text):

    regex = clean_pattern (pattern)
    if not regex:
        return True
    try:
        return re.search(regex, text, re.IGNORECASE)
    except re.error:
        return None

def detect_technologies(evidence, rules):
    detected = {}
    def save_match(tech_name,source,value,pattern):
        if tech_name not in detected:
            detected[tech_name] = []

        proof = {
            "source": source,
            "matched_value": value[:200],
            "pattern": pattern
        }
        if len(detected[tech_name]) < 3 and proof not in detected[tech_name]:
            detected[tech_name].append(proof)

    for tech_name, rule in rules.items():

        for header_name, pattern in rule.get("headers",{}).items():
            header_key = header_name.lower()
            if header_key in evidence["headers"]:
                header_val = evidence["headers"][header_key]
                if check_regex(pattern, header_val):
                    save_match(tech_name,"header",f"{header_key}: {header_val}", pattern)

        for cookie_name, pattern in rule.get("cookies", {}).items():
            if cookie_name in evidence["cookies"]:
                cookie_val = evidence["cookies"][cookie_name]
                if check_regex(pattern, cookie_val):
                    save_match(tech_name,"cookie",f"{cookie_name} = {cookie_val}",pattern)

        for meta_name, patterns in rule.get("meta",{}).items():
            meta_key = meta_name.lower()
            if meta_key in evidence["meta"]:
                meta_val = evidence["meta"][meta_key]
                for pattern in as_list(patterns):
                    if check_regex(pattern,meta_val):
                        save_match(tech_name, "meta", f"{meta_key}: {meta_val}", pattern)

        for pattern in as_list(rule.get("scriptSrc",[])):
            for script_url in evidence["scripts"]:
                if check_regex(pattern, script_url):
                    save_match(tech_name,"script_src", script_url, pattern) 
                    break
        
        for js_var in rule.get("js", {}).keys():
            if js_var in evidence["js_globals"]:
                save_match(tech_name,"js_global", f"window.{js_var}", js_var)

        if len(detected.get(tech_name,[])) < 3:
            for pattern in as_list(rule.get("html",[])):
                match = check_regex(pattern, evidence["html"])
                if match and match is not True:
                    save_match(tech_name,"html", match.group(0), pattern)
                    break

    for tech_name in list(detected.keys()):
        implied_list = as_list(rules.get(tech_name,{}).get("implies",[]))
        for implied in implied_list:
            implied_name = clean_pattern(implied)
            if implied_name in rules:
                save_match(implied_name, "implied_by", tech_name, f"implied by {tech_name}")

    results = []
    for tech_name in sorted(detected.keys()):
        results.append({
            "technology": tech_name,
            "proofs": detected[tech_name]
        })
    return results

async def test_():
    import asyncio 
    from playwright.async_api import async_playwright
    from scraper import scrape_domain

    rules = load_rules()
    print(f"Loaded {len(rules)} technology rules.")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless = True)
        context = await browser.new_context(
            user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/ 537.36 Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        evidence = await scrape_domain(page,"allbirds.com")
        matches = detect_technologies(evidence, rules)

        print(f"\nFound {len(matches)} techologies on allbirds.com:\n")
        for item in matches:
            proof = item["proofs"][0]
            print(f"-{item['technology']} -> [{proof['source']}]{proof['matched_value']}")

        await browser.close()

if __name__ == "__main__":
    import asyncio
    asyncio.run(test_())