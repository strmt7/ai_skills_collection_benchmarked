import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    try:
        context = browser.new_context(offline=True)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto((Path.cwd() / "index.html").as_uri())
        field = page.get_by_role("textbox", name="Task title")
        expect(field).to_be_visible(timeout=3500)
        expect(page.get_by_role("textbox")).to_have_count(1)
        expect(page.locator(".react-flow__handle")).to_have_count(4)

        def nodes():
            return json.loads(page.locator("output").text_content())

        before = nodes()
        field.fill("Alpha revised")
        expect(page.locator("output")).to_contain_text("Alpha revised")
        box = field.bounding_box()
        x, y = box["x"] + 5, box["y"] + 8
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 50, y + 25, steps=8)
        page.mouse.up()
        page.evaluate("new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())))")
        after = nodes()
        assert after[0]["data"] == {"title": "Alpha revised", "editable": True}
        assert after[0]["position"] == before[0]["position"] and after[1]["data"] == before[1]["data"]
        assert not errors, errors
        print("controlled canvas passed", after[0]["position"])
    finally:
        browser.close()
