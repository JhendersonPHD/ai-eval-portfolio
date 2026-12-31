# Mixed TODO/FIXME doc (w669 fixture)

Bare tag — fires missing_owner AND missing_date (independent rows):

TODO: rewrite the onboarding copy

FIXME: the pricing table numbers are stale

Annotated tag — silent (owner + ISO date):

TODO(@jonathon, due 2027-01-15): re-cut the launch video

Owner-form tag — silent:

FIXME(owner: l7-strategy, 2027-03-01): refresh the scorecard

Missing date only — fires missing_date:

TODO(@vp-ops): audit the fleet-map routing

Missing owner only — fires missing_owner:

FIXME(by 2026-12-31): prune the stale report census
