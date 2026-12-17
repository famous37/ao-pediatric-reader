"""Public generator regression: direct links must expose and select the addressed heading."""
import json
import re

from bs4 import BeautifulSoup


def rows(file):
    return json.loads(file.read_text(encoding="utf-8").split("=", 1)[1].strip().removesuffix(";"))


def fixtures(root):
    # Discover one real multistep route per represented anatomical region.
    # Infer the anchor from stored source, not from the runtime's selected option.
    articles = rows(root / "ua/fulltext-data.js")
    index = rows(root / "navigation/search-meta.js")
    items = {}
    source_by_id = {}
    for row, meta in zip(articles, index, strict=True):
        path, region = row[0], meta[0]
        if region == "general" or (region in items and path != "supplement/33627c09bcf387992604.uk.html"):
            continue
        raw = (root / path).read_text(encoding="utf-8")
        if raw.count("data-id=") < 4:
            continue
        dom = BeautifulSoup(raw, "html.parser")
        candidates = [n for n in dom.select("main div[data-id], main section[data-id]")
                      if n.find("h2", recursive=False) is not None]
        ancestors = {id(n) for n in candidates}
        top = [n for n in candidates if not any(id(p) in ancestors for p in n.parents)]
        if len(top) < 4:
            continue
        i = len(top) // 2
        def anchor(n):
            return n.get("id") or "sr-section-" + re.sub(r"[^A-Za-z0-9_-]", "", n["data-id"])
        items.setdefault(region, (path, anchor(top[i])))
        # A real case in the public baseline where figure captions ABOVE the
        # requested step finish loading after the first layout.
        if path == "supplement/33627c09bcf387992604.uk.html":
            source_by_id["late-figure-caption"] = (path, anchor(top[3]))
    assert len(items) == 12 and len(source_by_id) == 1, (list(items), list(source_by_id))
    return {**items, **source_by_id}


MEASURE = """id => {
    const control = document.querySelector('#sr-procedure-select');
    const heading = document.getElementById(id)?.querySelector(':scope > h2');
    const rect = heading?.getBoundingClientRect();
    return {
        selected: control.value, hash: location.hash, xOverflow: document.documentElement.scrollWidth - innerWidth,
        headingTop: rect && rect.top, headingBottom: rect && rect.bottom,
        toolbarBottom: control.closest('nav').getBoundingClientRect().bottom
    };
}"""


def exercise(browser, base, root, screenshot=None):
    cases = fixtures(root)
    metrics = {}
    confirmed = set()
    page = browser.new_page(reduced_motion="reduce")
    try:
        for width, height in ((320, 568), (568, 320), (844, 390), (1366, 768)):
            page.set_viewport_size(dict(width=width, height=height))
            for label, (path, anchor) in cases.items():
                documents = []
                def capture(response):
                    if response.request.is_navigation_request() and response.request.frame == page.main_frame:
                        documents.append((response.url.split("#", 1)[0], response.status))
                page.on("response", capture)
                try:
                    page.goto(base + path + "#" + anchor, wait_until="load")
                finally:
                    page.remove_listener("response", capture)
                # Some engines return no Response from goto() when the article JS
                # updates history during commit. Verify the real document transfer.
                if (base + path, 200) in documents:
                    confirmed.add(path)
                else:
                    assert path in confirmed and (base + path, 304) in documents, (label, path, page.url, documents)
                page.locator("#sr-procedure-select").wait_for()
                page.wait_for_function("([w,h]) => innerWidth === w && innerHeight === h", arg=[width,height])
                # Waiting for frames and font readiness, not for the assertion
                # to become true: a wrong selection or a hidden heading fails.
                page.evaluate("""async () => {
                    await document.fonts.ready;
                    await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(done))));
                }""")
                actual = page.evaluate(MEASURE, anchor)
                good = (actual["hash"] == "#" + anchor and actual["selected"] == anchor
                        and actual["xOverflow"] <= 1 and actual["headingTop"] is not None
                        and actual["headingTop"] >= actual["toolbarBottom"] - 1
                        and actual["headingBottom"] <= height + 1)
                if screenshot and (not good or label == "proximal-forearm"):
                    screenshot(page, "step-entry-" + str(width) + "-" + label)
                assert good, (label, width, height, actual)
                metrics.setdefault(f"{width}x{height}", []).append(label)
    finally:
        page.close()
    return metrics
