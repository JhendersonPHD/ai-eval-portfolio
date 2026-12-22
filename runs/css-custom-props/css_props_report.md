# CSS Custom-Property Audit — 6 file(s)

- files: 6
- css fence lines: 204
- custom-property definitions: 6
- var() references: 11
- unused (defined, never referenced): 0
- undefined (referenced, never defined): 5

## Per file

### state/reports/VEXPIVOT-UX-FIXES-2026-12-07.md

- definitions: 1, references: 1, unused: 0, undefined: 0
- unused: none
- undefined: none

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

- definitions: 5, references: 10, unused: 0, undefined: 5
- unused: none
- undefined:
  - line 49 -> --bg-elev
  - line 50 -> --bg-soft
  - line 51 -> --border
  - line 52 -> --radius
  - line 53 -> --radius-sm

### .agents/skills/worldclass-web-design/SKILL.md

- definitions: 0, references: 0, unused: 0, undefined: 0
- unused: none
- undefined: none

## Verdict

FINDINGS — 0 unused + 5 undefined custom-property token(s).

schema: l3-portfolio/check-css-custom-props/v1

{
  "files": [
    {
      "css_lines": 40,
      "definitions": 1,
      "file": "state/reports/VEXPIVOT-UX-FIXES-2026-12-07.md",
      "references": 1,
      "undefined": [],
      "unused": []
    },
    {
      "css_lines": 65,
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
      "css_lines": 59,
      "definitions": 0,
      "file": "state/reports/CONTINUOUS-STRATEGY-PLAYBOOKS.md",
      "references": 0,
      "undefined": [],
      "unused": []
    },
    {
      "css_lines": 30,
      "definitions": 5,
      "file": "state/reports/VEXPIVOT-CARD-RECIPE-F12-2026-12-07.md",
      "references": 10,
      "undefined": [
        {
          "line": 49,
          "token": "--bg-elev"
        },
        {
          "line": 50,
          "token": "--bg-soft"
        },
        {
          "line": 51,
          "token": "--border"
        },
        {
          "line": 52,
          "token": "--radius"
        },
        {
          "line": 53,
          "token": "--radius-sm"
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
    "definitions": 6,
    "files": 6,
    "references": 11,
    "undefined": 5,
    "unused": 0
  }
}