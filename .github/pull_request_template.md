## What and why


## How it was tested
- [ ] `make check` passes

## Data rules (tick each that holds, and say why for any that does not)
- [ ] Raw pulls stay as received, and nothing is overwritten
- [ ] New rows carry `fetched_at`, and new numbers carry `public_at`
- [ ] Features use only what was public on their decision date
- [ ] Trading days only, with no weekend or holiday filled in
- [ ] No `.env`, data, keys or passwords in the diff
