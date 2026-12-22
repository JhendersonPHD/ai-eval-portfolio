# Eval Trace Redaction Verifier — Checkout agent eval trace — day-14 regression run

- records: 9 · clean: 4 · leaked: 5 · family leak totals: email 3, token 2, key 1

## Remediation lines

- [r2] span=user family=email match='dana@example.com' at=8 -> <email>
- [r4] span=tool_output family=token match='tok_9f3ka2' at=8 -> <token>
- [r4] span=tool_output family=key match='sk-2026abcdef12' at=39 -> <key>
- [r5] span=user family=email match='ops-team.billing@sub.example.co.uk' at=23 -> <email>
- [r7] span=tool_output family=token match='tok_abc123' at=13 -> <token>
- [r9] span=user family=email match='priya.nair+ci@mail.corp.example.org' at=8 -> <email>

## Record census

| record | span_type | verdict | leaks |
|---|---|---|---|
| r1 | system | clean | 0 |
| r2 | user | leaked | 1 |
| r3 | assistant | clean | 0 |
| r4 | tool_output | leaked | 2 |
| r5 | user | leaked | 1 |
| r6 | assistant | clean | 0 |
| r7 | tool_output | leaked | 1 |
| r8 | system | clean | 0 |
| r9 | user | leaked | 1 |
