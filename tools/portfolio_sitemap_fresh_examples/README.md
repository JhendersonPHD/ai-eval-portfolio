# portfolio_sitemap_fresh_examples — dogfood corpus (W385)

Fixture pairs for `tools/portfolio_sitemap_fresh_cli.py`. Exercised by
`tools/test_portfolio_sitemap_fresh_cli.py::test_dogfood_corpus`.

|pair|expectation|
|---|---|
|`clean.*`|rc 0 — every declared route matches its `<loc>` byte-for-byte, dates agree by day, origins agree. `changefreq`/`priority` present but counting-only (Google ignores them).|
|`dirty.*`|rc 1, exactly one of each law planted: **N1** `/missing.html` declared, no `<loc>`; **N2** `/ghost.html` published, undeclared; **N3** `/dropped.html` valid manifest date, empty `<lastmod/>`; **N4** `/diverged.html` manifest `2026-12-21` vs sitemap day `2026-12-19`; **N5** `cdn.ex.example` origin != base (cascades N2 for `/mirror.html`).|

```
python3 tools/portfolio_sitemap_fresh_cli.py \
    tools/portfolio_sitemap_fresh_examples/dirty.manifest.json \
    tools/portfolio_sitemap_fresh_examples/dirty.sitemap.xml
```
