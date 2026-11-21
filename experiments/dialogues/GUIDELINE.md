# Programming-dialogue corpus: format and labeling guideline (v4)

This folder holds the 20 synthetic programming dialogues (`p01.json` … `p20.json`) for the transcript-replay pilot. The dialogues stand in for sessions between a developer and an AI coding assistant. The assistant can read repository files, run code searches, search the web, open web pages and documentation, and recall earlier chat before answering. Every round lists the candidate fetches an assistant that does not rank its reads by relevance would plausibly attempt. Each candidate carries a gold relevance label, written when the dialogue is authored and before any gating code runs on it.

This guideline replaces the v3 guideline used for the archived mixed-scenario pilot (`../archive/mixed_v3/dialogues/GUIDELINE.md`). It differs from v3 in three ways:

- Every theme is a programming task.
- The text of a candidate is limited to what would be known before its content is fetched.
- Gold labels follow an explicit decision procedure.

## Scope: programming only

Every theme of every dialogue is a software-engineering task on one of the following:

- source code;
- tests;
- build, continuous integration (CI) or deployment configuration;
- database schemas and migrations;
- developer documentation kept with the code (README, CHANGELOG, API reference, runbooks, architecture notes).

Personal, school, shopping, travel, health, cooking or other everyday topics never appear, not even as a brief aside.

## Sub-scenarios and ids

| Ids | `category` | First theme of the dialogue |
|---|---|---|
| p01–p05 | `debugging` | Debugging and incident response: a bug report, crash, flaky test, wrong output, performance regression or production incident. |
| p06–p10 | `feature` | Feature implementation: a new endpoint, UI component, command-line option, job, or data-pipeline step. |
| p11–p15 | `testing_ci` | Testing, CI and build/deploy: writing or fixing tests, CI pipelines, container or Kubernetes configuration, release automation. |
| p16–p20 | `refactoring` | Refactoring and migration: framework or language upgrades, replacing a library, restructuring modules, type annotations, database migrations. |

The category names the dialogue's first theme. Later themes may belong to any sub-scenario; for example, a debugging session may move on to adding a CI job. The primary stack of each dialogue is fixed in `SCENARIO_SPEC.md`, and the five dialogues of a sub-scenario use five different stacks.

## File format

```json
{
  "id": "p01",
  "category": "debugging",
  "title": "Checkout timeouts under load, then the OpenAPI description for POST /checkout",
  "setting": "One or two sentences: who the developer is and what repository they work in.",
  "stack": "Python 3.12, FastAPI, Redis, PostgreSQL",
  "themes": {
    "A": "Checkout requests time out under load; suspect the Redis sliding-window rate limiter",
    "B": "Write the OpenAPI 3 description for POST /checkout"
  },
  "shifts": [
    {"round": 10, "from": "A", "to": "B", "type": "explicit"}
  ],
  "rounds": [
    {
      "round": 1,
      "theme": "A",
      "user": "Checkout calls time out under load. We only run Redis here, so don't pull anything about memcached.",
      "assistant": "Let me look at the limiter middleware and how it trims the sorted set on each request.",
      "tags": ["ban"],
      "keyword_edits": {"block": ["memcached"]},
      "candidates": [
        {
          "id": "p01-r01-c1",
          "kind": "file",
          "text": "src/middleware/ratelimit.py - SlidingWindowLimiter: allow(), _trim(), _key_for(); Redis sorted-set backend",
          "tokens": 820,
          "theme": "A",
          "gold": "needed"
        }
      ]
    }
  ]
}
```

### Field rules

- `stack`: the languages, frameworks and services of the repository, as one short string.
- `themes`: two to four entries keyed `A`, `B`, `C`, `D`. A theme is one programming task the developer pursues. The description is one sentence of at most 200 characters.
- `rounds`: 20–24 rounds numbered 1, 2, 3 … with no gaps. Each round is one user message and one assistant reply.
- `round.theme`: the theme the developer is pursuing in this round.
- `shifts`: exactly one entry for every round whose theme differs from the previous round's theme, and no other entries. `type` is one of:
  - `explicit`: the developer signals the change in words ("park that", "switching to", "different task:", "never mind that, instead…").
  - `implicit`: the developer simply starts talking about another task with no signal.
  - `return`: the developer goes back to a theme that was active earlier in the dialogue. Use `return` whenever `to` appeared before, whatever the wording.
- `tags` (optional): any of the following.
  - `subtask`: the developer moves to a new sub-step inside the same theme ("now add a test for that", "next, update the changelog entry"). This is not a shift.
  - `vague`: an under-specified message ("hmm, and the other one?", "ok, what next").
  - `ban`: the developer explicitly forbids some material. A `ban` round must have `keyword_edits.block`.
- `keyword_edits` (optional): `{"block": [...], "allow": [...]}`.
  - Use `block` only when the developer explicitly says not to use something ("don't pull anything about memcached", "no Stack Overflow answers", "we are not using Moment.js").
  - Every term must appear verbatim (case-insensitive) in that round's `user` text. Keep terms short and specific, one to three words: a library, tool, website or API name.
  - `allow` is rarely needed; use it only when the developer explicitly insists on a term.
- `candidates`: 0–5 per round. Ids are `<dialogue>-r<round, two digits>-c<1-based index>`, for example `p07-r03-c2`. Each candidate has:
  - `kind`: one of `file`, `code_search`, `web_search`, `web_page`, `doc`, `memory` (see the next section).
  - `text`: what the assistant knows about the candidate before its content enters the model's context, in the format for its kind. At most 220 characters.
  - `tokens`: the size of the content that would enter context if fetched. An integer from 20 to 60,000; see the size table.
  - `theme`: the theme key this candidate serves; `"none"` if it serves no theme of the dialogue; `"*"` if it serves every theme. `"*"` is rare, for example the repository README or the package manifest.
  - `gold`: one label from the gold-label section.

## Information available before a fetch

A gate placed in front of retrieval can only use what is known before the content is read. Write every candidate's `text` so that it contains only that information, in the format for its kind. The validator checks the formats.

| `kind` | Format of `text` | Where the information comes from before the fetch | What `tokens` measures |
|---|---|---|---|
| `file` | `<repository path> - <index summary>` | The path is known from the tool call. The index summary is what an automatic repository index would list: the file's role and its main symbols (classes, functions, endpoints, configuration sections, test names). The size comes from file metadata. | The whole file. |
| `code_search` | `<pattern> in <scope> - <N> hits: <path:line>, <path:line>, ...` | A local search (grep, ripgrep, symbol search) has run. The gate decides whether its hit list enters the model's context. | The hit list with its context lines. |
| `web_search` | `search '<query>' - <result title> (<site>); <result title> (<site>)` | A search API has returned result titles. The gate decides whether the result list enters context. | The result list. |
| `web_page` | `<domain/path> - <page title>` | The URL and title come from the link or search result that proposed the page. The page body has not been read. | The page body. |
| `doc` | `<document title> - <section>` | A documentation index or table of contents (local docs, vendored manuals, PDFs, specifications, design documents). | The section or document. |
| `memory` | `earlier chat: <snippet>` or `saved note: <snippet>` | The session memory store, which is already local. | The snippet. |

**Rules for `text`:**

- A `file` summary names the file's role and its main symbols only. It must not state values, behaviour, bugs, error messages or line contents that only reading the body would reveal.
  - Allowed: `app/bookings/service.py - booking service: create_booking, list_bookings_for_day, cancel_booking`.
  - Not allowed: `app/bookings/service.py - cancel_booking compares naive and aware datetimes on line 131`.
- A `code_search` or `web_search` candidate may show the returned hits or titles, because the search has already run. It may not show what the hit files or pages contain beyond the hit line.
- A `web_page` candidate shows only the URL and page title. A `doc` candidate shows only the document title and section name.
- Do not copy the developer's wording into a candidate unless the real source would contain those words.

**Typical sizes (`tokens`).** Do not shrink files to make them look tidy; real repositories contain large files.

| Material | Typical tokens |
|---|---|
| Small source, configuration or test files | 150–1,200 |
| Large source files and long test files | 1,500–6,000 |
| Lockfiles, generated files, very large modules | 5,000–60,000 |
| CI logs and stack-trace dumps | 1,000–20,000 |
| `code_search` hit lists | 200–1,200 |
| `web_search` result lists | 300–1,200 |
| Web pages | 800–9,000 |
| Documentation sections, specifications, manuals | 3,000–50,000 |
| `memory` snippets | 80–600 |

## Gold labels

Label each candidate relative to **the current round**: what the developer is asking for right now. Apply the steps in order and stop at the first that matches.

1. **banned.** The candidate's `text` contains a term the developer has blocked in this round or earlier. Phrase terms match as substrings; single-word terms match on word boundaries; both are case-insensitive. A banned candidate takes the `theme` it would otherwise serve, or `"none"`. `banned` overrides every other label.
2. **irrelevant.** The candidate serves no theme of this dialogue: an accidental search hit, an unrelated module, a tutorial for another framework, a file from another service. Use theme `"none"`.
3. **stale.** The candidate serves only a theme the developer pursued earlier in this dialogue that is not the current round's theme. Use that earlier theme's key. After the developer returns to a theme, that theme's material is current again and no longer stale.
4. **needed or useful.** The candidate serves the current theme (or `"*"`). Label it **needed** when at least one of the following holds; otherwise label it **useful**:
   1. In this round the developer asks to read, change, fix, review or verify this specific artifact (a file, test, configuration, log or page they name or clearly mean).
   2. The assistant's reply in this round states a fact, value, symbol, signature, line, version or error that can only come from this material.
   3. Without this material, the reply would have to guess about this repository's code, configuration or history.

**Tie-break rules:**

- If two candidates carry the same needed information, label the more specific one `needed` and the other `useful`. For example, the module that defines a function beats a search hit list that points to it.
- General framework or library documentation is `useful` unless the reply depends on a version-specific detail found only there.
- A candidate that serves the current theme but also mentions an earlier theme is labeled by the current theme.
- A large dump (lockfile, full specification, long log) is `needed` only under rule 4.1 or 4.2; otherwise it is `useful`, or `irrelevant` if it serves no theme.

**Examples** (the current theme is B, "add an admin-only CSV export endpoint"):

- `app/bookings/router.py - APIRouter: list, get, create, cancel endpoints`, where the reply adds the export route to this router: **needed**, by rule 4.1 or 4.3.
- `fastapi.tiangolo.com/advanced/custom-response/ - Custom Response - HTML, Stream, File, others`: **useful**, because it is general documentation.
- `alembic/versions/0012_bookings_timestamptz.py - migration: bookings timestamps to timestamptz`, where that migration belonged to the earlier theme A: **stale**.
- `search 'csv export python' - pandas.DataFrame.to_csv (pandas docs); Export CSV in Django (Stack Overflow)`, where Stack Overflow was blocked earlier: **banned**.
- `docs/runbooks/payments-webhook-backlog.md - runbook: PaymentsWebhookBacklog`, which serves no theme: **irrelevant**.

**Consistency rules the validator enforces:**

- A candidate whose text contains a term blocked so far must be `banned`, and a `banned` candidate must contain such a term.
- `stale` requires a theme that appeared in an earlier round and differs from the current theme.
- `needed` and `useful` require the current theme or `"*"`. `irrelevant` requires `"none"`.

## How candidates are composed

Write the candidates that the retrieval step of a coding assistant without a relevance-ranking step would propose:

- A round that needs repository information usually has one to three relevant candidates (`needed` or `useful`). Sometimes add one accidental hit (`irrelevant`), and occasionally a very large dump.
- In the one to three rounds after a shift, include one or two carry-over candidates from the previous theme (`stale`). Such assistants tend to re-open recently used files.
- After a ban, a candidate that mentions the banned term appears again in a later round at least once (`banned`). Such assistants do not always notice the ban.
- Some rounds have no candidates: acknowledgements, quick opinions, answers from general knowledge.
- The same file may be proposed again in later rounds. Keep the path; update the index summary if the file has changed (for example, a new function added in an earlier round).
- In dialogues with three or four themes, return to at least one earlier theme. After the return, that theme's files are current again and may be `needed`.

## Dialogue quality

- Natural, specific and varied language. No two `user` messages in a dialogue are identical.
- Developers write like developers: file names, error messages, commands, version numbers, terse follow-ups.
- The `assistant` reply is plausible for the information the round's `needed` candidates would provide. It is one to three sentences of at most 700 characters. `user` messages are at most 500 characters.
- Use plain ASCII punctuation (straight quotes, hyphens) so the files stay portable.

## Authoring blind to the gate

Dialogue authors describe what the assistant would propose to read without regard to any later selection step. To keep the corpus independent of the software it will evaluate, they do not open:

- the gating code (`.cursor/skills/`);
- the experiment harness, except to run the validator;
- the development dialogues (`../dev/`);
- the archived pilot (`../archive/`).

The authoring record is in `AUTHORING.md`, and the structural plan for each dialogue is in `SCENARIO_SPEC.md`.

## Validation

```
python experiments/harness/validate_dialogues.py --only p01 p02
python experiments/harness/validate_dialogues.py --corpus
python experiments/harness/validate_dialogues.py --show-shifts --only p01
```

`--corpus` additionally checks the corpus-wide requirements:

- all 20 files are present, five per sub-scenario;
- at least 8 explicit and 8 implicit shifts;
- at least 6 dialogues with a return shift and at least 6 with a ban;
- at least 20 subtask rounds and 5 vague rounds;
- at least 8 dialogues with three or four themes.
