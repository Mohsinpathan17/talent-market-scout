# Talent Market Scout: Write-up

## Architecture

The agent is a LangGraph `StateGraph` with seven nodes and two routing decisions made in the graph:
`intake → (clarify) → plan → fetch ⇄ broaden → analyse → write_brief`.

**State** is a `TypedDict`. Each field has one owner node. The only reducer is `notes`
(`operator.add`), an append-only run log that becomes the brief's run notes. Pydantic models
are converted with `model_dump()` before they enter state, so the checkpointer only persists plain JSON.

**Why the numbers are computed in code.** The brief could be written entirely by an LLM, but then
it could not be checked. Counts, quartiles and skill frequencies are computed deterministically from the
postings. The LLM receives those computed figures and writes the prose. After generation, any figure of
10 or more in the brief that is not in the computed stats is flagged for a human to verify.

**Why deduplication keys on content, not id.** Publishers syndicate the same job with different ids.
Keying on normalised title, company and location catches those duplicates.

## Human-in-the-loop

The pause sits in `clarify_node`, and only when `intake` finds the request unclear. That check uses the
LLM's judgement on whether a search would change materially, for example "Engineer" or "Texas".

`interrupt()` stores the questions in the checkpoint and returns control to the caller. The CLI
collects the answer and calls `invoke(Command(resume=answer), config)` with the same `thread_id`.
LangGraph then re-runs `clarify_node` from its first line, and `interrupt()` returns the answer. Because
nothing before the `interrupt()` call has side effects, the re-run is safe. The answer is written to
state, and the graph continues to `plan`. A clear request skips the pause entirely.

## Failure modes (honest assessment)

- **Skill recall is limited to the curated list.** A skill outside the list is simply not counted. The
  brief does not say so, which is a real gap.
- **The LLM can misread the request.** A clarifying question is only asked when the LLM marks the request
  as unclear. A confidently wrong parse is not caught.
- **Thin markets.** For niche roles, the confidence tags will mostly be Low. The outlook call then rests
  on weak evidence, and the default "Competitive" is a placeholder, not a finding.
- **Pay coverage is low.** Only publisher-stated salaries count, so the pay statistics come from a
  minority of postings. A salary band can look more precise than it is. The disclosed share is reported
  next to every band for this reason.
- **Posting recency.** Adzuna's `max_days_old` filter is applied at query time. A brief can still
  contain stale postings that were not removed on the publisher side.
- **Traceability check is a heuristic.** It catches numbers that do not appear in the stats, but not a
  wrong claim that uses a correct number.
- **Live API behaviour is not covered by the tests.** The tests cover the deterministic core. Rate limits
  and malformed API responses are handled defensively but were not exercised against the live service.

## What's next

- Add a second pause that shows the search plan and lets the user approve or edit titles before fetching.
- Replace the regex skill list with a skill taxonomy, and let the LLM propose unseen skills for review.
- Persist checkpoints with `SqliteSaver` so paused runs survive a restart.
- Add a LangGraph `Store` for cross-run preferences such as currency and default location.
- Use `Send` to analyse batches in parallel once the postings volume justifies it.
- Add a small web UI that renders the pause as a form.
