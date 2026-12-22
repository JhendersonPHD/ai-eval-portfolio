# Robots.txt crawlability simulation

robots: 2 file(s) | user-agent: * | URLs: 6 per file

## site/robots.txt

group(s): 9 | sitemap(s): 1 | URLs: 6 (allowed 6 / blocked 0 / fallback 0)

| Verdict | URL | Matched rule | Group | Rule line |
|---|---|---|---|---|
| ALLOWED | https://jonathonhendersonphd.com/ | Allow: / | * | 13 |
| ALLOWED | https://jonathonhendersonphd.com/architecture.html | Allow: / | * | 13 |
| ALLOWED | https://vexpivot.com/ | Allow: / | * | 13 |
| ALLOWED | https://vexpivot.com/admin | Allow: / | * | 13 |
| ALLOWED | https://vexpivot.com/admin/settings | Allow: / | * | 13 |
| ALLOWED | https://vexpivot.com/sitemap.xml | Allow: / | * | 13 |

### Sitemaps declared

- https://jonathonhendersonphd.com/sitemap.xml (line 41)

## runs/site-sitemap-robots/robots.txt

group(s): 1 | sitemap(s): 1 | URLs: 6 (allowed 4 / blocked 2 / fallback 0)

| Verdict | URL | Matched rule | Group | Rule line |
|---|---|---|---|---|
| ALLOWED | https://jonathonhendersonphd.com/ | Allow: / | * | 2 |
| ALLOWED | https://jonathonhendersonphd.com/architecture.html | Allow: / | * | 2 |
| ALLOWED | https://vexpivot.com/ | Allow: / | * | 2 |
| BLOCKED | https://vexpivot.com/admin | Disallow: /admin | * | 3 |
| BLOCKED | https://vexpivot.com/admin/settings | Disallow: /admin | * | 3 |
| ALLOWED | https://vexpivot.com/sitemap.xml | Allow: / | * | 2 |

### Sitemaps declared

- https://vexpivot.com/sitemap.xml (line 5)

robots: 2 file(s); URL evaluations: 12; allowed: 10; blocked: 2; fallback: 0; findings: 0 (P1 0 / P2 0).
{
 "schema": "l3-portfolio/check-robots-sim/v1",
 "tool": "check_robots_sim",
 "rc": 2,
 "user_agent": "*",
 "robots": [
  {
   "file": "site/robots.txt",
   "unreadable": false,
   "empty": false,
   "groups": 9,
   "sitemaps": [
    {
     "url": "https://jonathonhendersonphd.com/sitemap.xml",
     "line": 41
    }
   ],
   "malformed": [],
   "unknown_fields": [],
   "ignored_fields": [],
   "rows": [
    {
     "url": "https://jonathonhendersonphd.com/",
     "verdict": "allowed",
     "rule": "Allow: /",
     "group": "*",
     "rule_line": 13
    },
    {
     "url": "https://jonathonhendersonphd.com/architecture.html",
     "verdict": "allowed",
     "rule": "Allow: /",
     "group": "*",
     "rule_line": 13
    },
    {
     "url": "https://vexpivot.com/",
     "verdict": "allowed",
     "rule": "Allow: /",
     "group": "*",
     "rule_line": 13
    },
    {
     "url": "https://vexpivot.com/admin",
     "verdict": "allowed",
     "rule": "Allow: /",
     "group": "*",
     "rule_line": 13
    },
    {
     "url": "https://vexpivot.com/admin/settings",
     "verdict": "allowed",
     "rule": "Allow: /",
     "group": "*",
     "rule_line": 13
    },
    {
     "url": "https://vexpivot.com/sitemap.xml",
     "verdict": "allowed",
     "rule": "Allow: /",
     "group": "*",
     "rule_line": 13
    }
   ]
  },
  {
   "file": "runs/site-sitemap-robots/robots.txt",
   "unreadable": false,
   "empty": false,
   "groups": 1,
   "sitemaps": [
    {
     "url": "https://vexpivot.com/sitemap.xml",
     "line": 5
    }
   ],
   "malformed": [],
   "unknown_fields": [],
   "ignored_fields": [],
   "rows": [
    {
     "url": "https://jonathonhendersonphd.com/",
     "verdict": "allowed",
     "rule": "Allow: /",
     "group": "*",
     "rule_line": 2
    },
    {
     "url": "https://jonathonhendersonphd.com/architecture.html",
     "verdict": "allowed",
     "rule": "Allow: /",
     "group": "*",
     "rule_line": 2
    },
    {
     "url": "https://vexpivot.com/",
     "verdict": "allowed",
     "rule": "Allow: /",
     "group": "*",
     "rule_line": 2
    },
    {
     "url": "https://vexpivot.com/admin",
     "verdict": "blocked",
     "rule": "Disallow: /admin",
     "group": "*",
     "rule_line": 3
    },
    {
     "url": "https://vexpivot.com/admin/settings",
     "verdict": "blocked",
     "rule": "Disallow: /admin",
     "group": "*",
     "rule_line": 3
    },
    {
     "url": "https://vexpivot.com/sitemap.xml",
     "verdict": "allowed",
     "rule": "Allow: /",
     "group": "*",
     "rule_line": 2
    }
   ]
  }
 ],
 "totals": {
  "robots": 2,
  "urls": 6,
  "allowed": 10,
  "blocked": 2,
  "fallback": 0,
  "findings": 0,
  "findings_by_kind": {},
  "findings_by_priority": {}
 }
}
