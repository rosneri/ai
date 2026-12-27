# Values, and small cases

## Choose the values

1. Read the code. Take each value that it compares with.
2. For each limit, take the value below it, on it and above it.
3. Add empty, missing and malformed values.
4. Import each enum from the code. Use all its values.
5. For a value from a data file, read the data for each value that the rules compare with.
6. Write `why` for each value. The page shows it.
7. Give each dimension a `plain` value: the index of the most ordinary one. The default is the first.

A list that you must type (for example a list of regions) is an assumption. Say so in `why`.

## Too many combinations

- First remove a dimension that the logic does not read.
- Then split the rule into two rules with fewer dimensions.
- Then use `limit` and `seed`. The verdict then says "sample".

## Small cases

`cases.mjs` does this:

1. It takes the first failing case of each cause.
2. It changes one value at a time to the plain value, and keeps the change if the case still fails.
3. It finds the nearest passing case: the one with the fewest different values.

## Causes

`cause` groups the failures. 720 failures with one cause are one finding.

- Use a short key that names what is different, for example the answer and the input type that made it.
- If two failures need two different repairs, they need two keys.
- A key from a test of the data (for example "a text in place of a list") is a probable cause. Say so.
