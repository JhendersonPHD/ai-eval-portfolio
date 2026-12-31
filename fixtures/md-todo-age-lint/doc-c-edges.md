# Edge-law fixture (w669)

Lowercase prose — tag law is CASE-SENSITIVE, silent:

we should todo this later and fixme the typo someday

Tag INSIDE a fence — invisible (fence law):

```text
TODO: this lives inside a fence and must not fire
FIXME(@nobody)
```

Multiple tags on ONE line — ONE row per kind, first tag names detail:

TODO and FIXME: two tags one line

Date-format edge — first ISO match names the detail; string compare
is exact for zero-padded ISO (calendar validity NOT checked):

TODO(@x, by 2026-02-30 and 2027-01-01): two dates, first fires

Owner edge — bare prose 'owner' without @ or colon does NOT count:

TODO: owner of this task is unclear

Overdue edge (needs --today 2026-12-27):

FIXME(@et6, 2026-12-26): yesterday — overdue fires

FIXME(@et6, 2026-12-27): today — equal date NOT overdue
