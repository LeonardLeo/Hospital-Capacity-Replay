"""Keyboard, narrow viewport and chart-data checks for the offline atlas."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
VIEWS=("monthly","daily","eval","research","transfer","winter-context","source")

def main():
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(viewport={"width":320,"height":800},accept_downloads=True)
        errors=[]
        network=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.on("request",lambda request:network.append(request.url) if request.url.startswith(("http://","https://")) else None)
        page.goto((ROOT/"results/atlas.html").as_uri())
        page.keyboard.press("Tab")
        expect(page.locator(".skip-link")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#main-content")).to_be_focused()
        for width in (320,390,768,1440):
            page.set_viewport_size({"width":width,"height":900})
            for view in VIEWS:
                page.locator("#nav-"+view).focus()
                page.keyboard.press("Enter")
                expect(page.locator("#"+view)).to_be_visible()
                expect(page.locator("#nav-"+view)).to_have_attribute("aria-pressed","true")
                expect(page.locator("nav button[aria-pressed=true]")).to_have_count(1)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),(width,view)
                assert page.locator("#"+view+" h1").count()==1
                # All visible interactive controls must have a computed name.
                for control in page.locator("#"+view+" button:visible, #"+view+" input:visible, #"+view+" select:visible").all():
                    assert control.evaluate("""e=>!!(e.getAttribute('aria-label')||e.getAttribute('aria-labelledby')||(e.tagName==='BUTTON'&&e.innerText.trim())||(e.labels&&[...e.labels].some(l=>l.textContent.trim())))"""),(width,view,control.get_attribute("id"))
            print("Layout and keyboard navigation passed at",width)
        page.locator("#nav-monthly").click()
        chart=page.locator("#m-plot")
        chart.locator("summary").focus()
        page.keyboard.press("Enter")
        expect(chart.locator("details")).to_have_attribute("open","")
        expect(chart.locator("tbody tr")).to_have_count(24)
        expect(chart.locator("tbody tr").last).to_contain_text("2026-03")
        expect(chart.locator("thead th").nth(1)).to_have_text("Selected organisation")
        page.locator("#nav-daily").click()
        day=page.locator("#d-plot")
        day.locator("summary").click()
        expect(day.locator("tbody tr")).to_have_count(29)
        expect(day.locator("tbody tr").last.locator("td").nth(1)).to_have_text("Unavailable")
        page.locator("#reveal").click()
        outcome=page.locator("#actual").inner_text()
        for width in (390,768):
            page.set_viewport_size({"width":width,"height":900})
            page.wait_for_function("Number(document.querySelector('#d-plot svg').getAttribute('viewBox').split(' ')[2]) <= "+str(width))
            expect(page.locator("#actual")).to_have_text(outcome)
            expect(day.locator("details")).to_have_attribute("open","")
            expect(day.locator("tbody tr").last.locator("td").nth(1)).to_have_text("Unavailable")
        page.locator("#day-prev").click()
        expect(page.locator("#actual")).to_be_hidden()
        page.locator("#nav-winter-context").click()
        page.locator("#iuc-rates summary").click()
        expect(page.locator("#iuc-rates tbody tr")).to_have_count(18)
        expect(page.locator("#iuc-rates thead th").nth(2)).to_have_text("Abandonment")
        expect(page.locator("#iuc-rates tbody tr").last).to_contain_text("4.657%")
        page.locator("#nav-research").click()
        plot=page.locator("#robust-days")
        plot.focus()
        expect(plot).to_be_focused()
        page.set_viewport_size({"width":320,"height":800})
        assert plot.evaluate("e=>e.scrollWidth > e.clientWidth")
        plot.evaluate("e=>e.scrollLeft=100")
        assert plot.evaluate("e=>e.scrollLeft>0")
        assert not network,network
        assert not errors,errors
        print("Offline operation, keyboard data access, resize and chart scroll passed")
        browser.close()

if __name__=="__main__":main()
