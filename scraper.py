import asyncio 
from playwright.async_api import async_playwright

async def scrape_domain(page, domain, timeout_ms = 20000):

    url = domain if domain.startswith(("http://", "https://" )) else f"https://{domain}"

    evidence = {
    "domain" : domain, "final_url" : url, "status" : None, "error" : None, 
    "headers" : {},"scripts" : [], "cookies" : {}, "html" : "", "meta" : {}, 
    "js_globals" : []
}

    async def block_heavy_assets(route):
        if route.request.resource_type in ("image", "stylesheet","font", "media"):
            await route.abort()
        else:
            await route.continue_()
    await page.route("**/*", block_heavy_assets)

    def on_request(request):
        if request.resource_type == "script" or ".js" in request.url.lower():
            if request.url not in evidence["scripts"]:
                evidence["scripts"].append(request.url)

    page.on("request",on_request)
    try:
        try:
            response = await page.goto(url, wait_until = "domcontentloaded", timeout = timeout_ms)
        except Exception:
            response = await page.goto(f"http://{domain}", wait_until = "domcontentloaded", timeout = timeout_ms)

        await page.wait_for_timeout(2500)

        if response:
            evidence["status"] = response.status
            evidence["final_url"] = response.url
            evidence["headers"] = {k.lower(): v for k,v in response.headers.items()}

        evidence["html"] = await page.content()

        dom_scripts = await page.evaluate(""" 
        () => Array.from(document.querySelectorAll('script[src]')).map(s => s.src)""")
        for s in dom_scripts:
            if s not in evidence["scripts"]:
                evidence["scripts"].append(s)

        evidence["meta"] = await page.evaluate("""
            () => {
                const metas = {};
                document.querySelectorAll('meta[name], meta[property]').forEach(m => {
                    const key = (m.getAttribute('name') || m.getAttribute('property')).toLowerCase();
                    const val = m.getAttribute('content') || '';
                    if (key) metas[key] = val;
                });
                return metas;
                }
            """)

        js_keys = await page.evaluate("""
            () => {
            const keys = new Set();
            for(const key of Object.keys(window)) {
                keys.add(key);
            try{
                const val = window[key];
                if( val && typeof val === 'object' && !Array.isArray(val) ){
                    for ( const subKey of Object.keys(val).slice(0,20)){
                        keys.add(`${key}.${subKey}`);
                    }
                }
            }
            catch(e) {
            }
        }
        return Array.from(keys);    
    }
    """)
        evidence["js_globals"] = js_keys

        cookies = await page.context.cookies()
        evidence["cookies"] = {c["name"]: c["value"] for c in cookies}
    except Exception as e:
        evidence["error"] = str(e)

    return evidence


async def test_():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless = True)
        context = await browser.new_context(
            user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome 120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        result = await scrape_domain(page, "allbirds.com")
        print("Status:", result["status"])
        print("Error:", result["error"])
        print("Headers found:", len(result["headers"]))
        print("Scripts found:", len(result["scripts"]))
        print("Cookies found:", list(result["cookies"].keys())[:10])
        print("Sample JS globals:", [k for k in result["js_globals"] if "Shopify" in k][:10])

        await browser.close()
if __name__ == "__main__":
    asyncio.run(test_())


