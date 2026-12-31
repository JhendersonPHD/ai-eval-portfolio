# Image hints audit

- Source: tools/check_image_hints_example.html
- Schema: l3-portfolio/image-hints/v1
- Census: images_seen=4, fold_images=3, decoding_async_declared=2, fetchpriority_high_declared=1

## Findings (laws)

- fold_image_missing_decoding_async @ L16: <img src="/img/card-b.webp"> is below the fold and has no decoding="async"; decode work can block the main thread while scrolling
- hero_fetchpriority_missing @ L13: <img src="/img/hero-observatory.webp"> is the hero (first <img> in document order) but has no fetchpriority="high"; browsers default every image to Low priority, so the LCP image starts late
- hero_lazy_loaded @ L13: <img src="/img/hero-observatory.webp"> is the hero (first <img> in document order) but declares loading="lazy"; never lazy-load the LCP image

## Advisories (rc-neutral)

- lazy_with_fetchpriority_high @ L17: <img src="/img/card-c.webp"> declares both loading="lazy" and fetchpriority="high"; contradictory signal - keep fetchpriority="high" on at most 1-2 critical (hero) images

Verdict: 3 finding(s), 1 advisory(ies) - rc 1
