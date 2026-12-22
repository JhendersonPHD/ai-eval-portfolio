# Bad CSS custom-property doc

```css
:root {
  --brand: #0a5;
  --unused-one: 1px;
  /* --unused-comment: 2px; */
}
.card {
  padding: var(--pad);
  color: var(--brand);
  margin: var(--missing-fallback, 4px);
}
```

```js
const css = "var(--js-ignored)";
```
