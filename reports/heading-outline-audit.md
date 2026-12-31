# heading-outline audit

schema: l3-portfolio/heading-outline/v1

files_scanned: 1
headings_total: 6
O1 first_heading_not_h1: 0
O2 level_skip: 1
O3 anchor_collision: 1

## tools/heading_outline_example.html

headings: 6 | findings: 2

### Outline

- [Portfolio Heading Outline Example](#portfolio-heading-outline-example)
  - [Method](#method)
  - [Method](#method)
      - [Results](#results)
    - [Custom Anchor Section](#custom-anchor)
  - [Conclusion](#conclusion)

### Findings

- line 10: O3 anchor_collision — section anchor '#method' repeats (first at line 9)
- line 11: O2 level_skip — h2 -> h4: heading level jumps more than one

