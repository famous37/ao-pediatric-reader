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

## QA checkpoint 3 · same bilingual search content, smaller transport

- Base: `e797c1b06c9d41a1a6414f688e5abfbc71047e3c`. [CI 50028565111](https://github.com/famous37/ao-pediatric-reader/actions/runs/50028565111) passed both resize directions on Chromium, Firefox and WebKit. The complete existing reader regression suite also passed on that revision.
- Keep the previous index for existing readers and engines without streaming decompression. Current UA/EN pages use a single URL versioned by the exact content and one full response per successful search load. A stale shell gets one legacy request after a missing binary (404); a malformed 200 shows an unavailable message without fetching a second large index. Both languages passed four transport cases each in Chromium and WebKit: embedded, missing decoder, stale shell, damaged response.
- Offline local generation: 1,926 paired articles, 121 fracture cards, 12 regions, 5,097 unchanged images. The output scan checked 2,021 HTML documents and 96,384 local references including 8,049 anchors and 20,232 image elements. Two static index script tags became dynamic versioned requests. The new Node test validates both URLs, the content digest, all 963 × 7 original fields, both folded bodies, and 70 complete ranked result comparisons. The current 29 UI queries, 14 widths and five axe states passed on local Chromium and WebKit 18.4. A clean sample is not a whole-site accessibility certification.
- Search experiment: Chromium 158.0.8127.0, web-vitals 6.2.3 injected by the local test harness only, cold uncompressed localhost HTTP server, disabled cache, three runs per profile and route per build. The **index resource** measured by ResourceTiming went from 12,437,118 to 957,077 encoded payload bytes; transferSize including the browser's header allowance from 12,437,418 to 957,377 bytes. These are not measurements of Pages transfer compression.
- Search route `/ua/fulltext-v100.html?q=ESIN`: wait for the first result, fonts and two frames, then use the same three follow-up queries. Time to ready is separate from initial paint and the INP of subsequent actions. Medians, milliseconds except CLS:

| profile | ready | LCP | INP | CLS |
| --- | ---: | ---: | ---: | ---: |
| 1366 × 768 | 450 → 366 | 396 → 312 | 136 → 32 | .068 → .055 |
| 360 × 800, CPU ×4, 45 ms latency, 20 Mbit/s | 7149 → 2133 | 6900 → 2056 | 400 → 128 | .103 → .046 |

One constrained search LCP still reached 2,912 ms. Homepage and article controls, same constrained profile: median LCP 408 → 404 and 420 → 480 ms; INP 16 → 24 and 72 → 80 ms; CLS .001 and .028 respectively on both builds. Do not infer a speedup on those routes. The lab is not a physical device, a production CDN, or a real-user percentile. There is no telemetry in the reader.

Reproduce after building to a test folder named `ao-pediatric-reader`, using the same Playwright browser, clean ambient load and network profile on both versions:

```sh
node scripts/check_search_index.cjs "$OUTPUT/ao-pediatric-reader"
npm install --prefix "$OUTPUT/perf-tools" --ignore-scripts --no-audit --no-fund web-vitals@6.2.3
python scripts/measure_reader_lab.py "$OUTPUT/ao-pediatric-reader" \
  "$OUTPUT/perf-tools/node_modules/web-vitals/dist/web-vitals.iife.js" "$OUTPUT/lab.json" \
  --executable "$CHROMIUM"
```

Next: inspect this candidate's branch CI, continue source-level review and direct illustration localization privately, and test reading/navigation accessibility, offline behaviour and devices. No change to main or live content. Rights review remains a publication gate.


## 2026-12-17 • Verify method cards and availability in both languages

Base d642a046f0b45b900e3a8c9f69f6a089359f772b, [branch CI passed](https://github.com/famous37/ao-pediatric-reader/actions/runs/50030228174). This patch changes the generator, browser scripts and QA only. No article HTML, image file or private clinical text is committed.

- Distinguish the 474 paired indication gaps from absence of clinical indications. A keyboard-accessible disclosure now states explicitly that **this edition** lacks the text. No advice has been inferred. The [13-E/4.1M procedure](https://surgeryreference.aofoundation.org/orthopedic-trauma/pediatric-trauma/distal-humerus/13-e-41m/open-reduction-screw-fixation) itself is under revision at AO. Both UIs now link to the exact notice and no longer offer it as if a surgical protocol were available. Never substitute a related procedure.
- Apply the existing glossary to 178 exact treatment headings and 117 simple image alternatives in the UI. Only literal approved pairs are passed to the renderer. Keep three previously reviewed overrides of misattributed source alt text; do not turn those source descriptions into captions or search matches. No structural attributes, quantities or clinical paragraphs changed.
- Repaired false results for names with particles and roman-number boundaries. In this snapshot Le Fort produced 221 unrelated matches before; now both Le Fort and Le-Fort I return none. A query for the actual immobilization diagram returns its correct page. Comparing the 963 × 7 source index fields with the previous candidate, only three UA search bodies differ; the patient-safety warning about pin placement remains searchable. No English corpus text changed.
- Local static check: 2,021 HTML documents; 96,384 local references; 8,049 anchor checks; 20,232 images with alt attributes. All 121 UA + 121 EN menus were paired to their exact destination and AO origin (474 × 2 card links). Asset presence is not clinical sign-off. The 956,711-byte compressed index passes round-trip and 78 ranking comparisons.
- Chromium 158 exercised all 242 menu pages / 948 cards; WebKit 18.4 exercised 18 pages / 68 cards plus all static pair checks. Each engine also opened the anatomy map, followed the 32-D/4.1 diagnosis to treatment and back via three different procedures at 320 and 1280 px, and checked the AO revision notice. No page, 404, or layout errors in this set. The search/navigation suite passed in both engines (33 queries, 14 widths, eight transport scenarios and no axe violations in the same five states). These are automated Linux browser runs, not physical device coverage. Firefox and the full existing CI regression on this SHA are pending at commit time.

Reproduce: `python scripts/test_method_cards.py "$OUTPUT/ao-pediatric-reader" --screenshots "$OUTPUT/screenshots"` in the QA environment. Next: inspect this branch run, continue private source reconciliation, including technique-specific warnings, and test the remaining reader/device/offline scenarios. Main and the public site are unchanged; publishing clinical changes remains gated.


## Full-size gallery fit and zoom • working branch only

Baseline: `05ada95ce2a038e385135e153faffac26ce87047`, [regression 50035668794](https://github.com/famous37/ao-pediatric-reader/actions/runs/50035668794) successful. The new geometry assertion reproduced an earlier defect in that build: at 1366×768 a redundant non-zoomed height cap reduced the UA gallery image box to approximately 723×522 despite the fitted 723×638 dimensions. Zooming then jumped beyond the expected ratio. Removed only that stale constraint; object-fit and the viewer’s available-space calculation still preserve native proportions.

Local Linux Chromium 158 and WebKit 18.4 both passed 10 gallery cases each (UA/EN; 320×720, 844×390, 768×1024, 1366×768, 1920×1080) with a portrait PNG and a labelled SVG. Tests verify fit against the actual native image, 150% keyboard zoom, image language round trip where supported, reset, Escape, focus and scroll restoration. At 1366×768 the Chromium UA case measured 723×638 at fit and 1085×957 at 150%. The existing browser test entry point runs these checks in branch CI. These are not device or Safari results.

No article, clinical asset or original English source changed in this commit. Offline generator and checks: 2,021 pages, 96,384 local references, 8,049 anchors, 20,232 image elements, 5,097 preserved image files, 78 ranking comparisons, 956,711 bytes for the paired packed search index. Next: confirm the new branch CI including Firefox, continue private editorial reconciliation and staged viewer checks. No deployment; publishing remains gated.

## Image geometry, native procedure navigation & real method clicks

Run 50039085235: Chromium and the original reader checks passed. The new Firefox gallery test asked the browser to decode a still-lazy image; WebKit timed out following a treatment link. A delayed-response replay on the actual 10-option menu demonstrated a separate, reproducible movement of its first three actions during decode (WebKit 18.4: up to 7.97 CSS px at 320, 9.89 at 1280). This is a real defect, not proof of the sole cause of that CI timeout.

- Reserve 19,986 actual image slots in 1,926 paired articles using local PNG dimensions or the SVG viewport. No article body, author credit, clinical illustration or alt text is rewritten. Preserve existing gallery controls and noncropping fit. The About page now distinguishes a Ukrainian key from an on-image label; 616 variants are not 616 verified final localizations.
- Hold the test images and compare the first three CTA positions before and after real image responses. Retain actual UI clicks, correct page/return state and destination checks. Also verify each target centre is unobstructed. Wait for a selected source and usable image dimensions before testing the actual decode, not just a visible dialog.
- A native procedure select in WebKit could stretch a 320px document to 374px despite its own correctly sized bounding rectangle. Apply layout containment only to this control. Test long-option selection, native previous/next and the actual scrollable document at 320, 375 and 1280. Follow-up: check the selected section heading against the sticky header stack on direct jumps.

Generated locally from the unchanged public source. UI 149994f29e66; 2,021 routes, 96,384 local references, 8,049 anchors, 20,232 image elements, 5,097 identical image assets. Packed search 956,711 bytes; 78 comparisons. Chromium 158 on Linux: 242 rendered menus, 948 cards. Firefox 135 and WebKit 18.4: 18 rendered menus, 68 cards each; all 242 checked structurally. Six UI round trips per engine. Measured movement on that menu: 0 px Chromium and WebKit, <0.001 px Firefox. Each engine: 33 queries, 14 widths, 12 regions, 10 gallery cases, 8 index transport cases, five axe states without reported violations. No physical device or full WCAG conformance claim. Branch Actions still to be checked. No publication or private editorial files.

## Step navigation: keep the active heading visible, including on Back

Previous [branch CI](https://github.com/famous37/ao-pediatric-reader/actions/runs/50042913183) passed at f028c2a2e9bbec0c13be2be6f601c870841ff425. It did not yet check the actual heading below a stack of sticky toolbars. The UA procedure at `supplement/33627c09bcf387992604.uk.html` exposed this on the fourth step: WebKit 320px, heading top ≈146 vs. bottom of controls 249. Restoring that step on Back could be overridden by engine scroll restoration after popstate.

- Reserve the measured context and procedure controls before jumping. Keep the specific offset stronger than generic section margins. Schedule one restoration from the new hash after the native history events rather than jumping twice to a stale offset.
- Assert the selected section's heading and available space below the stack, forwards/backwards controls and browser Back at 320, 375 and 1280 CSS px. WebKit example after correction: heading y ≈288 below controls y 249. This is not just a no-overflow check.
- Local UI 0e38a9a63b5f. Visual check of the 320px WebKit state, plus passing automated checks in Chromium 158, Firefox 135, WebKit 18.4 (Linux): 33 search cases, 14 widths, 12 regions, 10 gallery states, 8 transport conditions, three procedure widths and five axe contexts per engine. All 242 menus and 948 cards rendered in Chromium, 18 menus and 68 cards per other engine with the full structural inventory retained.
- 2,021 routes, 96,384 references, 8,049 anchors, 20,232 image elements. Packed index 956,711 bytes; 78 full comparisons. Original public data unmodified; no private clinical additions or deployment. Physical devices and independent clinical and rights checks not established. Pending: this revision’s Actions and a wider sweep of deep-link scroll targets.

## Keep the browser matrix independent of unrelated APT repositories

[Run 50044857389](https://github.com/famous37/ao-pediatric-reader/actions/runs/50044857389) passed the Chromium checks, 242 rendered menus, generation, static and original regression suite. Both Firefox and WebKit steps failed before launching a browser: APT returned 403 Forbidden for the preconfigured packages.microsoft.com Ubuntu 24.04 index. No Microsoft package is required by the test.

The branch job now resolves the pinned Playwright package list without evaluating its command line. Local validation extracted 74 Ubuntu package names and rejected four malformed or incomplete inputs. Only Ubuntu archives are selected per APT command; signature checks remain enabled and global source files are not changed. The same two browser engines and test assertions are still required. This job is not a deployment. The next reader change will address incorrect active sections on externally opened step links.


## Branch QA · preserve direct links to individual clinical steps

A deep link selected the previous step instead of the addressed one across twelve anatomical regions. In a short landscape viewport the expanded context row could conceal the heading; in a late-loading figure case the removal of a duplicate caption above the target could shift it. The navigation now measures its actual scroll inset, leaves room for the heading on entry and compensates for that one layout change only while the reader is still at the requested anchor. Ordinary scrolling remains independent.

Offline public-source regeneration and Linux browser tests: 13 independently identified routes × 4 viewports (320×568, 568×320, 844×390, 1366×768) × 3 engines = 156 direct loads. Each requires matching URL/selection, the entire heading visible between the toolbar and viewport bottom, and no horizontal document overflow. All passed on Chromium 158, Firefox 135 and WebKit 18.4. The pre-fix comparison failed 52/52 per engine. This does not establish physical-device Safari, Chrome or Firefox results. No clinical source changes or deployment.

### Citation wrapping in substantive article notes

At 320 CSS px a long citation in a visible article note could widen the entire document or paint past the note's right edge. A plain text reference on one generated page took the document from 320 to 383 px. The fix wraps long tokens within notes, retaining the entire visible reference and its original value. It does not hide overflow or truncate text.

`scripts/test_reference_wrapping.py`, included in the existing Chromium/Firefox/WebKit workflow, derives its routes from generated pairs containing actually cited notes. Nine current Ukrainian routes were tested at 320×720, 375×780, 640×360 and 1366×768: 108 Linux browser/viewport/route cases. Before: 12 failures in Chromium, two in Firefox and ten in WebKit. After: **108/108 contained**, all nine notes visible (no archived exceptions in this baseline). Real Linux engines, not physical-device verification. No clinical source, illustrations or deployment settings changed on the public branch.
