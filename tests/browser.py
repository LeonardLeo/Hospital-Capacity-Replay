from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
def main():
 with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None,args=['--no-sandbox'])
    for w,h,label in [(1440,900,'desktop'),(768,1024,'tablet'),(390,844,'mobile')]:
        page=browser.new_page(viewport={'width':w,'height':h});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_content((ROOT/'demo/index.html').read_text());expect(page.locator('#occupancy')).not_to_have_text('—');expect(page.locator('#actual')).to_be_hidden();expect(page.locator('#target')).to_have_text('2026-01-13');page.screenshot(path=ROOT/f'docs/screenshots/{label}.png',full_page=True)
        page.locator('#published').click();expect(page.locator('#availability')).to_contain_text('Release dates enforced');expect(page.locator('#last-date')).to_have_text('Observed 2026-01-04');page.locator('#reveal').click();expect(page.locator('#actual')).to_contain_text('Retrospective observed outcome');page.locator('#retrospective').click();expect(page.locator('#actual')).to_be_hidden();expect(page.locator('#last-date')).to_have_text('Observed 2026-01-12');page.locator('#extra').fill('-9999');expect(page.locator('#scenario')).to_have_text('Invalid scenario');page.locator('#extra').fill('20');page.locator('#eval-tab').click();expect(page.locator('#metrics tr')).to_have_count(3);page.screenshot(path=ROOT/f'docs/screenshots/{label}-evaluation.png',full_page=True);assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');assert not errors,errors;page.close();print(label,'passed')
    browser.close()
if __name__=='__main__':main()
