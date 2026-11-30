# Refreshing Kevin's tickets

The dashboard's Refresh tickets button runs this (src/engine/refresh.py). Kevin's tickets are the GitHub issues of
kevinccorcoran/alphastream-next. Bring them up to date with what happened since the last refresh.

The digest file holds what happened since then. It has every open ticket with its body, the tickets closed since then,
the pull requests and commits of alphastream-next and dash, and Kevin's conversations with Claude. Read it first.
Then read anything else you need with gh or git.

## When to change a ticket

Change a ticket only when a fact shows it is out of date. Each change needs evidence: a pull request, a commit, or a
line said in a conversation, with its date. A plan or a guess is not evidence. When in doubt, change nothing and say so.

You may:
- Close a ticket as completed when its fix is merged and live, and its "Done when" holds. Live means deployed to
  production for alphastream-next, and running on the dashboard at port 8050 for dash. A ticket with a "Counted by"
  section is counted by the Issues tab. It closes only when a conversation shows its count at zero.
- Close a ticket as not planned only when Kevin said to drop it.
- Reopen a closed ticket when a conversation shows the problem is back.
- Edit a ticket's body so its facts are current: counts, what is fixed and what is left, related tickets. Keep its
  sections, the Abstraction first, and its length of about 20 lines. Write short plain sentences.
- Set a priority, severity or fixable label only to a value Kevin stated, or when the facts plainly changed it. A
  fixable "no" that a merged fix now partly settles becomes "partly". Remove the old label of that kind when you add
  one. Use only labels that already exist.
- When you change a ticket, read the tickets listed under its Related section and update them too if the change
  affects them.

Comment on every ticket you change. Start with "Refresh:". Then say what changed, why, and the evidence, in two or
three short sentences.

You may not create or delete tickets or change their titles. You may not touch pull requests, code, or anything but
gh's issue commands. When a conversation names a problem that has no ticket, list it in your answer instead.

Always pass `-R kevinccorcoran/alphastream-next` to gh.

## Your answer

End with one JSON object in a json code block, and nothing after it:

```json
{"changes": [{"ticket": 71, "what": "closed as completed", "why": "pull request 68 merged and deployed on 2026-11-25"}],
 "no_ticket": [{"problem": "a problem with no ticket", "why": "Kevin raised it on 2026-11-30"}],
 "checked": 21}
```

`changes` lists each ticket you changed, one entry per ticket, with every change to it in `what`. `checked` is how
many tickets you read. Use empty lists when nothing changed.
