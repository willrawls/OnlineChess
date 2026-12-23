import sys
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge")
    a = browser.new_page()
    b = browser.new_page(viewport={"width":390,"height":844})
    for page in [a,b]:
        page.on("pageerror", lambda e: print(e))
        page.set_default_timeout(12000)
    a.goto(sys.argv[1])
    print(a.title(), a.locator(".square img").count())
    a.click("#new")
    a.wait_for_selector("#copy")
    code = a.inner_text("#copy")
    b.goto(sys.argv[1])
    b.fill("#code",code)
    b.click("#join")
    expect(a.locator("#role")).not_to_have_text("COLORS PENDING")
    if a.inner_text("#role") == "YOU PLAY BLACK":
        a,b = b,a
    expect(a.locator("#role")).to_have_text("YOU PLAY WHITE")
    expect(b.locator("#role")).to_have_text("YOU PLAY BLACK")
    for page in (a,b):
        rail = page.locator(".rail").bounding_box()
        board = page.locator("#board").bounding_box()
        assert rail["x"] + rail["width"] < board["x"]
        assert abs(rail["height"] - board["height"]) < 1
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    for page, m in [(a,"f2f3"),(b,"e7e5"),(a,"g2g4"),(b,"d8h4")]:
        page.click("#"+m[:2])
        page.click("#"+m[2:]+".target")
    expect(a.locator("#status")).to_have_text("Black wins by checkmate",timeout=10000)
    a.reload()
    for page in [a,b]:
        expect(page.locator("#status")).to_have_text("Black wins by checkmate",timeout=10000)
        page.wait_for_function("Array.from(document.images).every(i=>i.naturalWidth>0)")
    b.click("#new")
    for page in (a,b):
        expect(page.locator("#history")).to_have_text("No moves yet", timeout=10000)
        expect(page.locator("#copy")).to_have_text(code)
    assert {p.inner_text("#role") for p in (a,b)} == {"YOU PLAY WHITE","YOU PLAY BLACK"}
    print("Left rail, two players, mobile layout, mate, reload, pieces and rematch OK")
    browser.close()
