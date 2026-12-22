# Good CSS custom-property doc

Prose mentions --brand-inline but lives outside any css fence (ignored).

```css
:root {
  --brand: #0a5;
  --pad: 8px;
  --alias: var(--brand);
  /* --ghost: 1px; */
}
.card {
  padding: var(--pad);
  color: var(--brand, blue);
  border-color: var(--alias);
  /* color: var(--ghost2); */
}
```

Bare ``` fences are css candidates (the token-sheet law, w343-2):

```
--bare-token: 4px;
.bare { margin: var(--bare-token); }
```

```text
--notcss: 1px;
var(--alsotext);
```

~~~css
  --tildefence: 1px;
~~~
