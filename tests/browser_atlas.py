"""Browser regression checks against the generated NHS atlas."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
def main():
    screenshots=ROOT/"results"/"atlas-screenshots"
    screenshots.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for w,h,label in [(1440,1000,"desktop"),(768,1024,"tablet"),(390,844,"mobile")]:
            page=browser.new_page(viewport={"width":w,"height":h},accept_downloads=True)
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto((ROOT/"results/atlas.html").as_uri())
            expect(page.locator("#m-occ")).to_have_text("94.8%")
            expect(page.locator("#m-open")).to_have_text("95,225")
            page.screenshot(path=screenshots/f"{label}-monthly.png",full_page=True)
            page.locator("#level").select_option("Provider")
            page.locator("#search").fill("RHM")
            expect(page.locator("#m-table tr")).to_have_count(1)
            page.locator("#m-table button").click()
            expect(page.locator("#org")).to_have_value("RHM")
            with page.expect_download() as download:
                page.locator("#download").click()
            assert download.value.suggested_filename.endswith(".csv")
            page.locator("#nav-daily").click()
            expect(page.locator("#daily")).to_be_visible()
            expect(page.locator("#d-calendar .day")).to_have_count(28)
            expect(page.locator("#actual")).to_be_hidden()
            expect(page.locator("#d-target")).to_have_text("2026-02-02")
            page.locator("#reveal").click()
            expect(page.locator("#actual")).to_contain_text("Consolidated observed outcome")
            page.locator("#trust").select_option("ENG")
            expect(page.locator("#d-occ")).not_to_have_text("—")
            page.locator("#trust").select_option("RHM")
            page.locator("#day-prev").click()
            expect(page.locator("#actual")).to_be_hidden()
            page.locator("#day").fill("2026-01-12")
            page.locator("#day").dispatch_event("change")
            expect(page.locator("#d-target")).to_have_text("2026-01-13")
            page.locator("#model").select_option("weekday")
            expect(page.locator("#d-cal")).to_contain_text("Same weekday")
            page.screenshot(path=screenshots/f"{label}-daily.png",full_page=True)
            page.locator("#nav-eval").click()
            expect(page.locator("#e-target")).to_have_text("77")
            expect(page.locator("#e-table tr")).to_have_count(3)
            expect(page.locator("#cohort-table tr")).to_have_count(3)
            expect(page.locator("#diag-table tr")).to_have_count(4)
            expect(page.locator("#diag-summary")).to_contain_text("10,033")
            page.locator("#diag-period").select_option("2026-02")
            expect(page.locator("#diag-summary")).not_to_contain_text("10,033")
            page.locator("#diag-scope").select_option("selected")
            expect(page.locator("#diag-period")).to_be_disabled()
            expect(page.locator("#diag-table tr")).to_have_count(4)
            page.locator("#eval-trust").select_option("ENG")
            expect(page.locator("#diag-table tr")).to_have_count(0)
            page.locator("#diag-scope").select_option("all")
            page.locator("#diag-period").select_option("all")
            page.locator("#eval-trust").select_option("RHM")
            expect(page.locator("#diag-summary")).to_contain_text("10,033")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), label
            page.screenshot(path=screenshots/f"{label}-evaluation.png",full_page=True)
            page.locator("#nav-source").click()
            expect(page.locator("#manifest tr")).to_have_count(24)
            expect(page.locator("#daily-audit details").first).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), label
            assert not errors,errors
            page.close()
            print(label,"NHS atlas passed")
        browser.close()
if __name__=="__main__":main()
