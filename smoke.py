import sys
from urllib.parse import unquote
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge")
    a = browser.new_page()
    b = browser.new_page(viewport={"width":390,"height":844})
    for page in [a,b]:
        page.add_init_script("""
            window.played = [];
            const start = AudioBufferSourceNode.prototype.start;
            AudioBufferSourceNode.prototype.start = function(...args) {
              window.played.push([this.buffer.duration, args[0]]);
              return start.apply(this, args);
            };
        """)
        page.on("pageerror", lambda e: print(e))
        page.set_default_timeout(12000)
    a.goto(sys.argv[1])
    print(a.title(), a.locator(".square img").count())
    a.context.grant_permissions(["clipboard-read","clipboard-write"])
    a.bring_to_front()
    a.click("#create")
    expect(a.locator("#copyStatus")).to_have_text("Link copied to clipboard.")
    link = a.url
    assert a.evaluate("navigator.clipboard.readText()") == link
    assert a.inner_text("#address") == link
    for channel, prefix in [("sms","sms:"), ("email","mailto:"),
                            ("telegram","https://t.me/"), ("whatsapp","https://wa.me/")]:
        href = a.get_attribute("#"+channel,"href")
        assert href.startswith(prefix) and link in unquote(href) and "#" not in href
    assert a.get_attribute("#discord","href") == "https://discord.com/channels/@me"
    a.click("#invite button:text('Done')")
    a.click("#link")
    expect(a.locator("#address")).to_have_text(link)
    a.click("#invite button:text('Done')")
    a.wait_for_selector("#copy")
    code = a.inner_text("#copy")
    assert link.endswith("/#"+code)
    b.goto(link)
    expect(b.locator("#code")).to_have_value(code)
    b.click("#join")
    expect(a.locator("#role")).not_to_have_text("COLORS PENDING")
    if a.inner_text("#role") == "YOU PLAY BLACK":
        a,b = b,a
    expect(a.locator("#role")).to_have_text("YOU PLAY WHITE")
    expect(b.locator("#role")).to_have_text("YOU PLAY BLACK")
    for page in (a,b):
        assert not page.locator(".rail,#new").count()
        assert page.locator("#board").bounding_box()["width"] == page.locator(".table").bounding_box()["width"]
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    def move(page, m):
        page.click("#"+m[:2])
        page.click("#"+m[2:]+".target")
    for page, name in [(a,"Alex Vale"),(b,"Sam Reed")]:
        page.once("dialog", lambda dialog: dialog.accept(name))
        page.click("#editName")
        for client in (a,b):
            expect(client.locator("#players")).to_contain_text(name,timeout=8000)
    move(b, "e7e5")
    expect(b.locator("#queue")).to_contain_text("e7e5")
    move(b, "d8h4")
    expect(b.locator("#queue")).to_contain_text("d8h4")
    expect(a.locator("#pending")).to_be_hidden()
    for page in (a,b):
        assert page.evaluate("played.length") == 0
    move(a, "f2f3")
    expect(a.locator("#history")).to_contain_text("e5")
    move(a, "g2g4")
    expect(a.locator("#status")).to_have_text("Black wins by checkmate",timeout=10000)
    for page in (a,b):
        page.wait_for_function("played.length >= 4")
        sounds = page.evaluate("played")
        assert len(sounds) == 4 and sounds[-1][0] > 0.7, sounds
        assert sounds[1][1] - sounds[0][1] >= 0.2
    a.click("#sound")
    a.reload()
    expect(a.locator("#sound")).to_have_text("Sound off")
    assert a.evaluate("played.length") == 0
    for page in [a,b]:
        expect(page.locator("#status")).to_have_text("Black wins by checkmate",timeout=10000)
        page.wait_for_function("Array.from(document.images).every(i=>i.naturalWidth>0)")
        page.context.grant_permissions(["clipboard-read","clipboard-write"])
        page.bring_to_front()
        page.click("#copyMoves")
        expect(page.locator("#copyMoves")).to_have_text("Copied!")
        assert page.evaluate("navigator.clipboard.readText()").splitlines() == ["White: Alex Vale","Black: Sam Reed","","1. f3 e5","2. g4 Qh4#"]
    b.click("#again")
    for page in (a,b):
        expect(page.locator("#history")).to_have_text("No moves yet", timeout=10000)
        expect(page.locator("#copy")).to_have_text(code)
        expect(page.locator("#copyMoves")).to_be_disabled()
    assert {p.inner_text("#role") for p in (a,b)} == {"YOU PLAY WHITE","YOU PLAY BLACK"}
    for page in (a,b):
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    white = a if a.inner_text("#role") == "YOU PLAY WHITE" else b
    move(white, "e2e4")
    expect(a.locator("#history")).to_contain_text("e4")
    b.wait_for_function("played.length === 5")
    assert a.evaluate("played.length") == 0
    a.click("#sound")
    print("Move and mate audio, premove timing, mute, reload OK")
    print("Move list clipboard, share URLs, two premoves, two players, mobile layout, mate, reload, pieces and rematch OK")
    if "--test-name" in sys.argv and sys.argv[1].startswith("http://127.0.0.1:"):
        owner = browser.new_page(viewport={"width":360,"height":740}, user_agent="Android Mobile")
        owner.add_init_script("""Object.defineProperty(navigator, "clipboard", {value:undefined});
            Object.defineProperty(navigator, "share", {value:async data=>window.shared=data});
            Object.defineProperty(navigator, "canShare", {value:()=>true});""")
        owner.goto(sys.argv[1])
        owner.fill("#name","TeamBlue")
        owner.click("#create")
        expect(owner.locator("#copy")).to_have_text("TeamBlue")
        expect(owner.locator("#copyStatus")).to_contain_text("manually")
        assert owner.inner_text("#address") == sys.argv[1]+"/#TeamBlue"
        assert owner.locator("#invite").evaluate("el=>el.scrollWidth<=el.clientWidth")
        owner.click("#discord")
        assert owner.evaluate("window.shared.url") == owner.url
        owner.click("#invite button:text('Done')")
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
        owner.click("#fresh")
        expect(owner.locator("#invite")).to_be_visible()
        assert owner.url != guest.url and owner.inner_text("#address") == owner.url
        assert owner.inner_text("#copy") != "TeamBlue"
        print("Mobile share, blocked clipboard, fresh invitation OK")
        print("Name backup, restore, saved shortcut and guest link OK")
    if "--computer" in sys.argv:
        for field, button, elo in [("name","create","300"), ("code","join","3000")]:
            cpu = browser.new_page(viewport={"width":390,"height":844})
            cpu.goto(sys.argv[1])
            cpu.fill("#"+field, elo)
            expect(cpu.locator("#"+button)).to_contain_text("Play computer")
            cpu.click("#"+button)
            expect(cpu.locator("#role")).to_contain_text(elo+" ELO")
            expect(cpu.locator("#invite")).to_be_hidden()
            expect(cpu.locator("#link")).to_be_hidden()
            expect(cpu.locator("#status")).to_contain_text("Your move", timeout=20000)
            name = cpu.inner_text("#top")
            assert len(name.split()) == 2
            side = cpu.inner_text("#bottom").split()[0]
            cpu.click("#e2" if side=="White" else "#e7")
            cpu.click("#e4.target" if side=="White" else "#e5.target")
            expect(cpu.locator("#history")).to_contain_text("e4" if side=="White" else "e5")
            expect(cpu.locator("#status")).to_contain_text("Your move", timeout=20000)
            expect(cpu.locator("#players")).to_contain_text(name)
            cpu.context.grant_permissions(["clipboard-read","clipboard-write"])
            cpu.bring_to_front()
            cpu.click("#copyMoves")
            expect(cpu.locator("#copyMoves")).to_have_text("Copied!")
            assert name in cpu.evaluate("navigator.clipboard.readText()").splitlines()[int(side=="White")]
            moves = cpu.inner_text("#history")
            cpu.reload()
            expect(cpu.locator("#top")).to_have_text(name)
            expect(cpu.locator("#history")).to_have_text(moves)
            print(elo, name, "human", side, moves)
            cpu.close()
    browser.close()
