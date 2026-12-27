# Mixed fence doc (w668 fixture)

A labeled exact pair — silent:

```python
def f():
    return 1
```

An unlabeled block — missing_lang_tag on the opener:

```
no language tag here
```

Whitespace-only info — still missing_lang_tag:

```   
code with trailing spaces on the fence line
```

A long closer — fence_length_mismatch on the closer line:

```js
const x = 1;
````

A tilde long closer — fence_length_mismatch:

~~~~
tilde block
~~~~~

An unclosed fence at EOF — unclosed_fence on the opener:

```ruby
puts "never closed"