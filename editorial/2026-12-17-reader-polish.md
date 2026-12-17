# Clinical reader polish · QA checkpoint 1

Branch: `work/ua-clinical-reader-polish`. Baseline R60: `9f6f3bf550a31de2296738ae30e54f3f79a08092`.
Only reader code, tests and the editorial spelling/search lexicon change. No clinical source files, image bytes, releases or deployment configuration are replaced.

## What changed

- Generate UA terms consistently in the reader templates, regional names, glossary and search titles from an explicit reviewed form list. Case-sensitive genitives and imaging in clinical prose are **not** subject to blanket replacement. The seven imaging pairs are house terminology, not a renaming of CT, MRI or fluoroscopy.
- Search the actual paired article, but return a link and snippet in the current interface language. Ignore extraction metadata and hidden source-alt disclosures. Use canonical route identity rather than comparable opening words to avoid dropping legitimate articles. Preserve exact classification identifiers; suggest a single unambiguous dictionary correction instead of silently rewriting queries.
- Fit all four stage labels without breaking a word: 2 × 2 at viewport widths through 480 CSS pixels, 4 × 1 above that threshold. Check each word with DOM ranges. Preserve paired language routes and the usual header; omit the extra EN action only inside the compact UA reading menu.
- Keep R60 asset URLs accessible. Do not change the stable live entry point or add a service worker before versioned cache QA.

## How to check

Use the existing CI toolchain (Beautiful Soup 4.13.4, Playwright, Chromium), a clean temporary output path and a local installation of axe-core:

```sh
python3 scripts/import_browser.py --verify site
node scripts/test_reader_logic.cjs
python3 scripts/build_navigation.py site "$TMPDIR/ao-pediatric-reader" scripts/reader.css
python3 scripts/test_editorial_search.py "$TMPDIR/ao-pediatric-reader" --screenshots "$TMPDIR/screens" --axe ./node_modules/axe-core/axe.min.js
python3 scripts/test_navigation.py "$TMPDIR/ao-pediatric-reader"
```

Local Chromium search observations (not completeness claims or medical counts): «Пулюй», «рентген», «рентґен», X-ray: **539** each; гіпс/ґіпс: **502**; гвинт/ґвинт: **225**; діагноз/діягноз: **361**. Baseline «Пулюй» returned 12 false positives including the verb «маніпулюйте». The tests compare result counts and ordered first-page destinations for equivalent terms, not transient counts hard-coded as permanent clinical truths.

Coverage: 14 browser search viewports from 320 to 3840 px, illustrated samples from 12 anatomical regions at 320 and 1280 px, five automated accessibility states. These are headless browser checks, not physical-device or full WCAG conformance tests. The source verifier retains three documented historical ESIN exceptions. Local preview enrichment was offline: 255 exact higher-resolution local matches; 25 remaining at original resolution, not yet upgraded. Visual and independent clinical review of the full corpus, real Android/iOS/browser checks, performance measurement, final build and publication remain open.

## Release gate

No publication with this checkpoint. Preserve attribution and source links. Reconfirm the scope of applicable permissions for the translated content and illustrations before any public release; [AO Surgery Reference FAQ](https://surgeryreference.aofoundation.org/further-reading/faq). Use the last verified release as a rollback point, and verify both the regular and embedded publication post-deployment. Next: full navigation CI and cross-engine QA, review the first paired editorial batch and per-region samples, and separately track mapping/label checks of the illustrations.

## QA checkpoint 2 · stable route geometry on WPE WebKit 18.4

- Candidate prior to this change: `6e359bc8a8dd9c9c4bd1863d79e6dbe0eb885c27`.
  [CI 50025096423](https://github.com/famous37/ao-pediatric-reader/actions/runs/50025096423) passed syntax, immutable source verification, generated local references, Chromium, Firefox and the existing reader regression tests. WPE WebKit 18.4 failed the 481-pixel layout assertion. This did not change the published reader.
- Reproduced locally with the exact Playwright 1.51.0 WebKit 2140 headless build. After resizing 480 → 481 its media query already returned false, but the page retained two rows after multiple paints and 550 ms. The reverse transition also kept stale styling. The new isolated query container only covers the four-stage path, with a fallback for engines without container queries. Test both directions without relaxing label-fitting or row-count requirements.
- The locally rebuilt UA and EN paths now pass in WPE WebKit 18.4: 29 queries, 14 viewport widths, 12 regions, five axe states, zero reported violations. This is engine-level QA, not Safari hardware. Geometry and cross-checks use synthetic viewport sizes, not physical devices. The generated local reference scan covers 2,021 HTML files, 96,386 references including 8,049 anchors, and 20,232 image elements. No missing file, fragment or duplicate ID was found. Counts are not evidence of clinical accuracy.
- Next: verify the full branch run, reduce transfer and interaction costs on paired search, keep the backwards-compatible index, and measure before/after in the same local environment. No publication, clinical data changes or assignment of rights.
