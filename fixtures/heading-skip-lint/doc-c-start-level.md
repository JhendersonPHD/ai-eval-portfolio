### Starts at H3

The start_level law fires here: the first heading of a document at
level >= 3 is "H3 doc start". An H1 or H2 opener is silent.

#### Deeper

H3 -> H4 is a legal increment.

## Back up to H2

A decrease never fires.

# Late H1

Still a decrease; a single H1 keeps multiple_h1 silent.
