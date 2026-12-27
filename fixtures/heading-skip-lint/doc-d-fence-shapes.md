# Doc D

## H2 section

#### H2 to H4 — real skip fires

```
## fenced — invisible
```

~~~
## tilde-fenced — invisible
~~~

```md`x
## backtick-in-info — NOT a fence opener, counts as a real H2
```

The final bare ``` opens a fence that swallows the rest of the file
(there is none). Headings the iterator sees: H1, H2, H4, H2 — exactly
one skipped_level row (H2->H4) and nothing from any fence.
