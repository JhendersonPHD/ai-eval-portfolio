# Bad Fixture

Three exact findings: one duplicate heading, two broken anchors. The code fence
and the empty top link must NOT produce findings.

## Overview

[link to overview](#overview)

## Overview

duplicate of the line 3 heading — its base slug "overview" repeats.

[broken](#ghost)

[case mismatch](#Overview)

## Real Section

[valid](#real-section)

```
## Fake Heading In Fence
[fence link](#ghost2)
```

[empty top](#)