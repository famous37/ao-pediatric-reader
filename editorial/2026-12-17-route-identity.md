# Clinical reader polish • Route identity checkpoint

Branch `work/ua-clinical-reader-polish`, public reader baseline `9f6f3bf550a31de2296738ae30e54f3f79a08092`; no publication or clinical source changes.

The ordinary generator checks 29,070 navigational references. A separate scan of all 2,021 generated HTML documents identified another eight legacy targets in the verified treatment directory. Their files existed, but the old URL fragments no longer reached their intended fracture cards. Never infer a replacement by similarity of labels.

- Keep all 121 old catalogue ID → definition ID mappings, scoped by anatomical region; preserve other fragments. Route the directory's eight entries directly to Ukrainian fracture anchors. Require each definition and treatment-choice URL to match its exact AO region, fracture slug and language pair. The treatments page title is derived from the corresponding Ukrainian card.
- Check each of 34 individual treatment links against the linked English and Ukrainian article's primary AO URL. Remove 31 stale local-unavailability notices and three duplicate local actions only when the precise paired article exists. Keep local and source destinations distinct. Abort the build on a divergent origin, duplicate, missing pair or unexpectedly changed directory structure.
- Exercise all eight anchored destinations, all 34 local methods and one old bookmark through Chromium. Check the selected treatment option, HTTP status, locale and source destination, not just the absence of a 404.
- Run `python3 scripts/check_reader_links.py HTML_ROOT` against a clean generated tree. Local result: **2,021 pages, 96,386 internal references including 8,049 fragments, no unresolved file, fragment or duplicate ID**. All 20,232 HTML image placements have an alt attribute. Attribute presence does not certify description quality. This check does not request or certify third-party URLs, nor does link identity count as clinical review.

Unit and click tests cover the presentation layer; public clinical and illustration assets remain unmodified. Source rights, full editorial review and the remaining browser/device checks remain release gates.
