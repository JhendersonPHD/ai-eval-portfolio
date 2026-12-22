# Selector Repair Diff — Checkout suite locator repair batch — 2026-12-21 drift run

- repairs: 8 · adopted: 4 · review: 2 · rejected: 1 · unchanged: 1 · tier upgrades: 5

## Repair proposals

### s1 — Checkout submit button (`/checkout`)

- before: `div.cta-btn > span:nth-child(2)` (css, rank 5)
- after: `page.getByRole('button', { name: 'Complete order' })` (role, rank 1)
- tier Δ: +4 (upgrade)
- confidence: 93.0%
- verdict: **adopt**

### s2 — Add-to-cart button (`/product`)

- before: `button#atc-7731` (css, rank 5)
- after: `page.getByTestId('add-to-cart')` (testid, rank 4)
- tier Δ: +1 (upgrade)
- confidence: 88.0%
- verdict: **adopt**

### s3 — Email field (`/signup`)

- before: `input[name='email']` (css, rank 5)
- after: `page.getByLabel('Email address')` (label, rank 2)
- tier Δ: +3 (upgrade)
- confidence: 85.0%
- verdict: **adopt**

### s4 — Search icon (`/`)

- before: `span.icon.search` (css, rank 5)
- after: `page.getByRole('img', { name: 'Search' })` (role, rank 1)
- tier Δ: +4 (upgrade)
- confidence: 72.0%
- verdict: **review**

### s5 — Cookie banner close (`/`)

- before: `xpath=//div[@id='cb']//button` (xpath, rank 6)
- after: `xpath=//div[@class='cb']//button[text()='Accept']` (xpath, rank 6)
- tier Δ: +0 (same tier)
- confidence: 65.0%
- verdict: **review**

### s6 — Profile menu link (`/account`)

- before: `div.menu >> text=Profile` (text, rank 3)
- after: `css=.profile-link` (css, rank 5)
- tier Δ: -2 (downgrade)
- confidence: 59.9%
- verdict: **reject**

### s7 — Cart badge (`/`)

- before: `page.getByTestId('cart-count')` (testid, rank 4)
- after: `page.getByTestId('cart-count')` (testid, rank 4)
- tier Δ: +0 (same tier)
- confidence: 100.0%
- verdict: **unchanged**

### s8 — Newsletter submit (`/footer`)

- before: `form button.btn-primary` (css, rank 5)
- after: `page.getByRole('button', { name: 'Subscribe' })` (role, rank 1)
- tier Δ: +4 (upgrade)
- confidence: 99.0%
- verdict: **adopt**

## Census table

| repair | element | page | before | after | tier Δ | confidence | verdict |
|---|---|---|---|---|---|---|---|
| s1 | Checkout submit button | /checkout | css(5) | role(1) | +4 | 93.0% | adopt |
| s2 | Add-to-cart button | /product | css(5) | testid(4) | +1 | 88.0% | adopt |
| s3 | Email field | /signup | css(5) | label(2) | +3 | 85.0% | adopt |
| s4 | Search icon | / | css(5) | role(1) | +4 | 72.0% | review |
| s5 | Cookie banner close | / | xpath(6) | xpath(6) | +0 | 65.0% | review |
| s6 | Profile menu link | /account | text(3) | css(5) | -2 | 59.9% | reject |
| s7 | Cart badge | / | testid(4) | testid(4) | +0 | 100.0% | unchanged |
| s8 | Newsletter submit | /footer | css(5) | role(1) | +4 | 99.0% | adopt |
