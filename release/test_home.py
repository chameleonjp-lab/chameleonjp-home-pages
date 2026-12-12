"""Run with Python Playwright against _site. All requests stay local."""
from pathlib import Path
from sys import argv
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

SITE = 'https://chameleonjp.com/'
ROOT = Path(argv[1] if len(argv) > 1 else '_site').resolve()


def verify(browser, phone, blocked=False):
    width, height, placement = (
        (320, 100, 'f3e893bb219433ff7fdc3ae990f66694') if phone else
        (728, 90, '3ee6e57e9d86ee3109e3ea3a273e69b0')
    )
    page = browser.new_page(is_mobile=phone, has_touch=phone,
                            viewport={'width': 402 if phone else 1280, 'height': 800})
    requests, errors = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))

    def serve(route):
        url = urlsplit(route.request.url)
        if url.geturl() == 'https://fixture.invalid/creative.js':
            return route.fulfill(content_type='application/javascript',
                body=f"""document.write('<div id="test" style="width:{width}px;height:{height}px"></div>')""")
        if url.hostname == 'adm.shinobi.jp':
            requests.append(url.geturl())
            if blocked:
                return route.abort()
            # Reproduce the provider's nested write and protocol-relative script.
            return route.fulfill(content_type='application/javascript', body=f"""
                const child = document.createElement('iframe');
                child.width = {width};
                child.height = {height};
                document.body.append(child);
                const doc = child.contentWindow.document;
                doc.open();
                doc.write('<style>body{{margin:0}}</style><body><script src="//fixture.invalid/creative.js"></script>');
                doc.close();
            """)
        file = (ROOT / (url.path.lstrip('/') or 'index.html')).resolve()
        if url.hostname != 'chameleonjp.com' or ROOT not in file.parents or not file.is_file():
            errors.append(url.path)
            return route.abort()
        return route.fulfill(path=file)

    page.route('**/*', serve)
    page.goto(SITE)
    cover = page.locator('meta[property="og:image"]').get_attribute('content')
    assert cover.startswith(SITE + 'og/')
    expect(page.locator('meta[name="twitter:image"]')).to_have_attribute('content', cover)
    assert page.evaluate("""async src => {
      const image = new Image(); image.src = src; await image.decode();
      return [image.naturalWidth, image.naturalHeight];
    }""", cover) == [1200, 630]
    slot = page.locator('footer.site-footer + #supporterAd')
    expect(slot).to_be_visible()
    assert not requests
    speaker = page.locator('[data-sound]')
    expect(speaker).to_have_attribute('aria-pressed', 'true')
    speaker.click()
    expect(speaker).to_have_attribute('aria-pressed', 'false')
    page.evaluate('scrollTo(0, document.documentElement.scrollHeight)')
    if blocked:
        expect(page.locator('#supporterAd')).to_have_count(0)
    else:
        frame = slot.locator('iframe[title="広告"]')
        tag = frame.content_frame.frame_locator('iframe')
        banner = tag.frame_locator('iframe').locator('#test')
        expect(banner).to_be_visible()
        assert frame.evaluate("el => el.src.startsWith('data:text/html') && !el.hasAttribute('srcdoc')")
        assert tag.locator('body').evaluate("""() => {
            const blocked = read => {
                try { read(); return false; } catch (e) { return e.name === 'SecurityError'; }
            };
            return self.origin === 'null' && blocked(() => top.document) && blocked(() => localStorage.length);
        }""")
        sizes = [(402,874),(320,568),(390,844),(430,932),(874,402)] if phone else [(1280,800),(728,600)]
        for w, h in sizes:
            page.set_viewport_size({'width': w, 'height': h})
            frame.scroll_into_view_if_needed()
            box = frame.bounding_box()
            assert (box['width'], box['height']) == (width, height)
            assert abs(box['x'] - (w - width) / 2) < .5
            assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth')
            inner = banner.bounding_box()
            assert (inner['width'], inner['height']) == (width, height)
            assert all(abs(inner[k] - box[k]) < .5 for k in ('x', 'y'))
        page.set_viewport_size({'width': width - 1, 'height': 568})
        expect(slot).to_be_hidden()
        page.set_viewport_size({'width': width, 'height': 568})
        expect(banner).to_be_visible()
    assert requests == ['https://adm.shinobi.jp/s/' + placement], requests
    toggle = page.locator('footer [data-motion-toggle]')
    toggle.click()
    expect(toggle).to_have_attribute('aria-pressed', 'true')
    expect(speaker).to_have_attribute('aria-pressed', 'false')
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as p:
        for engine in [p.chromium, p.webkit]:
            browser = engine.launch()
            for mobile in [True, False]:
                for blocked in [True, False]:
                    verify(browser, mobile, blocked)
                    print(engine.name, 'phone' if mobile else 'desktop', 'blocked' if blocked else 'loaded', 'OK', flush=True)
            browser.close()
