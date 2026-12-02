# Daily Brief

A personal news brief that a Claude agent researches every morning and publishes as one interactive page. It is not a text newsletter.

Each issue:
- ranks 10 to 14 fresh, sourced stories by relevance to you, plotted on a single scale
- gives every story a "why it matters to you" line, a key number, a next step, and an optional mini diagram
- shows trend charts for the numbers behind the news
- asks recall questions about earlier issues on a spaced schedule (1, 3, 7, 21 and 60 days)
- has feedback buttons (useful / not for me, more / less like this) and a weekly focus box, which tune the next issue
- has an Ask Claude button on each story

## How it works

```
engine repo (this one, public)          data repo (yours, private)
  template/index.html   page template      profile.json     lanes, topics, weights
  scripts/tune.py       apply feedback     issues/          one JSON per day
  scripts/build.py      render the page    quiz-bank.json   spaced-repetition queue
  PROMPT.md             agent instructions seen.json        URLs already covered
  schema/               issue format       state/           per-run state
```

A daily scheduled Claude Code task clones both repos and follows [PROMPT.md](PROMPT.md):
1. It exports your feedback from the page and runs `tune.py`.
2. It researches the web and writes `issues/<date>.json`.
3. It runs `build.py`, republishes the page and commits to the data repo.
4. It emails you a three-line summary with the link.

The page is a Claude Artifact. It keeps your votes, ticks and quiz answers in its own per-user storage, which is private to you.

## Set up your own
1. Create a private data repo containing a `profile.json`. Start from [profile.example.json](profile.example.json); lanes and topics are free-form.
2. Write a first issue by hand or with Claude, then build it:
   `python scripts/build.py 2026-01-01 --data ../my-brief-data`.
3. Publish `out/index.html` as an Artifact with the `db`, `user` and `sample` capabilities.
4. Create a cloud scheduled task with both repos as sources. Its prompt should say to follow PROMPT.md, and give it `ARTIFACT_URL` and `RECIPIENT`.

The scripts use only the Python standard library. Set the data folder with `--data DIR` or the `DAILY_BRIEF_DATA` environment variable. It defaults to `../daily-brief-data`.

## License
MIT
