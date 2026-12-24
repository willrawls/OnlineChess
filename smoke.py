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
    def move(page, m):
        page.click("#"+m[:2])
        page.click("#"+m[2:]+".target")
    move(b, "e7e5")
    expect(b.locator("#queue")).to_contain_text("e7e5")
    move(b, "d8h4")
    expect(b.locator("#queue")).to_contain_text("d8h4")
    expect(a.locator("#pending")).to_be_hidden()
    move(a, "f2f3")
    expect(a.locator("#history")).to_contain_text("e5")
    move(a, "g2g4")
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
    print("Two premoves, left rail, two players, mobile layout, mate, reload, pieces and rematch OK")
    if "--test-name" in sys.argv and sys.argv[1].startswith("http://127.0.0.1:"):
        owner = browser.new_page()
        owner.goto(sys.argv[1])
        owner.fill("#name","TeamBlue")
        owner.click("#create")
        expect(owner.locator("#copy")).to_have_text("TeamBlue")
        with owner.expect_download() as saved:
            owner.click("#backup")
        restored = browser.new_page()
        restored.goto(sys.argv[1])
        restored.set_input_files("#file",saved.value.path())
        expect(restored.locator("#backup")).to_be_visible()
        restored.goto(sys.argv[1])
        restored.click("#saved button")
        expect(restored.locator("#copy")).to_have_text("TeamBlue")
        guest = browser.new_page()
        guest.goto(sys.argv[1]+"/#teamblue")
        guest.click("#join")
        expect(guest.locator("#role")).to_contain_text("YOU PLAY")
        expect(guest.locator("#backup")).to_be_hidden()
        print("Name backup, restore, saved shortcut and guest link OK")
    browser.close()
