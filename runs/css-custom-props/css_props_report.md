# CSS Custom-Property Audit — 6 file(s)

- files: 6
- css fence lines: 50
- custom-property definitions: 0
- var() references: 6
- unused (defined, never referenced): 0
- undefined (referenced, never defined): 6

## Per file

### state/reports/VEXPIVOT-UX-FIXES-2026-12-07.md

- definitions: 0, references: 1, unused: 0, undefined: 1
- unused: none
- undefined:
  - line 171 -> --border

### state/reports/qa/qa-report-vexpivot-2026-12-06.md

- definitions: 0, references: 0, unused: 0, undefined: 0
- unused: none
- undefined: none

### state/reports/design/design-audit-vexpivot-2026-12-06.md

- definitions: 0, references: 0, unused: 0, undefined: 0
- unused: none
- undefined: none

### state/reports/CONTINUOUS-STRATEGY-PLAYBOOKS.md

- definitions: 0, references: 0, unused: 0, undefined: 0
- unused: none
- undefined: none

### state/reports/VEXPIVOT-CARD-RECIPE-F12-2026-12-07.md

- definitions: 0, references: 5, unused: 0, undefined: 5
- unused: none
- undefined:
  - line 68 -> --card-surface
  - line 69 -> --card-border
  - line 70 -> --card-radius
  - line 71 -> --card-surface-2
  - line 72 -> --card-radius-sm

### .agents/skills/worldclass-web-design/SKILL.md

- definitions: 0, references: 0, unused: 0, undefined: 0
- unused: none
- undefined: none

## Verdict

FINDINGS — 0 unused + 6 undefined custom-property token(s).

schema: l3-portfolio/check-css-custom-props/v1

{
  "files": [
    {
      "css_lines": 32,
      "definitions": 0,
      "file": "state/reports/VEXPIVOT-UX-FIXES-2026-12-07.md",
      "references": 1,
      "undefined": [
        {
          "line": 171,
          "token": "--border"
        }
      ],
      "unused": []
    },
    {
      "css_lines": 1,
      "definitions": 0,
      "file": "state/reports/qa/qa-report-vexpivot-2026-12-06.md",
      "references": 0,
      "undefined": [],
      "unused": []
    },
    {
      "css_lines": 1,
      "definitions": 0,
      "file": "state/reports/design/design-audit-vexpivot-2026-12-06.md",
      "references": 0,
      "undefined": [],
      "unused": []
    },
    {
      "css_lines": 2,
      "definitions": 0,
      "file": "state/reports/CONTINUOUS-STRATEGY-PLAYBOOKS.md",
      "references": 0,
      "undefined": [],
      "unused": []
    },
    {
      "css_lines": 5,
      "definitions": 0,
      "file": "state/reports/VEXPIVOT-CARD-RECIPE-F12-2026-12-07.md",
      "references": 5,
      "undefined": [
        {
          "line": 68,
          "token": "--card-surface"
        },
        {
          "line": 69,
          "token": "--card-border"
        },
        {
          "line": 70,
          "token": "--card-radius"
        },
        {
          "line": 71,
          "token": "--card-surface-2"
        },
        {
          "line": 72,
          "token": "--card-radius-sm"
        }
      ],
      "unused": []
    },
    {
      "css_lines": 9,
      "definitions": 0,
      "file": ".agents/skills/worldclass-web-design/SKILL.md",
      "references": 0,
      "undefined": [],
      "unused": []
    }
  ],
  "schema": "l3-portfolio/check-css-custom-props/v1",
  "totals": {
    "definitions": 0,
    "files": 6,
    "references": 6,
    "undefined": 6,
    "unused": 0
  }
}