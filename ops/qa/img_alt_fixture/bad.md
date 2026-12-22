# Alt audit fixture — BAD (all findings expected)

1. missing alt attribute:

<img src="photos/team.png">

2. empty alt, no decorative marker:

<img src="charts/q4.png" alt="">

3. alt == filename with extension:

<img src="logo.svg" alt="logo.svg">

4. generic alt word:

![screenshot](shots/shot-01.png)

5. whitespace-only alt:

<img src="hero.webp" alt="   ">

6. markdown empty alt:

![](assets/empty.png)

7. decorative-marked empty (NOT a finding):

<img src="divider.svg" alt="" role="presentation">

8. fenced example (NOT audited):

```markdown
![example](docs/example.png)
```

9. inline code example (NOT audited): `![](inline/example.png)`