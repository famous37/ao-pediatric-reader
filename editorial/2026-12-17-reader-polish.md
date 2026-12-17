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
