# Sample runs

Generate the two required samples with:

```bash
python -m scout.cli "Data Analyst, Bangalore"
python -m scout.cli "Engineer, Texas"
```

Each run writes `brief.json`, `brief.md` and `clarifications.json` to its own folder here.
The "Engineer, Texas" run answers the clarifying questions at the prompt. Its
`clarifications.json` records the questions and the answers given.
