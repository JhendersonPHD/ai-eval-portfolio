# check-img-alt.md

schema: l3-portfolio/check-img-alt/v1

files_scanned: 102
images_total: 18
missing_alt: 1
empty_alt: 5
filename_only_alt: 2
decorative_ok: 3

## Findings

- `fixtures/md-image-alt/doc-a-mixed.md:3` **empty-alt**: alt="" src=`real-img.png`
- `fixtures/md-image-alt/doc-a-mixed.md:7` **empty-alt**: alt="" src=`ghost-img.png`
- `ops/qa/img_alt_fixture/bad.md:5` **missing-alt**: (no alt attribute) src=`photos/team.png`
- `ops/qa/img_alt_fixture/bad.md:9` **empty-alt**: alt="" src=`charts/q4.png`
- `ops/qa/img_alt_fixture/bad.md:13` **filename-only-alt**: alt="logo.svg" src=`logo.svg`
- `ops/qa/img_alt_fixture/bad.md:17` **filename-only-alt**: alt="screenshot" src=`shots/shot-01.png`
- `ops/qa/img_alt_fixture/bad.md:21` **empty-alt**: alt="   " src=`hero.webp`
- `ops/qa/img_alt_fixture/bad.md:25` **empty-alt**: alt="" src=`assets/empty.png`

## Per-file totals

- `fixtures/md-image-alt/doc-a-mixed.md`: images=3 missing=0 empty=2 filename_only=0 decorative_ok=0
- `fixtures/md-image-alt/doc-b-clean.md`: images=2 missing=0 empty=0 filename_only=0 decorative_ok=0
- `ops/qa/img_alt_fixture/bad.md`: images=7 missing=1 empty=3 filename_only=2 decorative_ok=1
- `ops/qa/img_alt_fixture/good.md`: images=6 missing=0 empty=0 filename_only=0 decorative_ok=2
