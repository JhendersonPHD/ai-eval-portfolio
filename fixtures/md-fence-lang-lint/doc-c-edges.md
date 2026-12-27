# Edge-law doc (w668 fixture)

Backtick inside the info string — paragraph text, NOT a fence:

```foo`bar
still paragraph

Closer with trailing text — content; the exact fence after it closes:

```py
code
``` x
```

Indented (4-space) closer — content; exact fence closes:

```py
code
    ```
```

Char-mismatch candidate — content; exact fence closes:

~~~~yaml
key: value
```
~~~~

Short closer inside a 4-backtick fence — content; exact closes (silent):

````py
code
```
````

Exact tilde pair — silent:

~~~~json
{"a": 1}
~~~~

Last fence stays open at EOF — the file's ONLY unclosed_fence:

```py
never closed