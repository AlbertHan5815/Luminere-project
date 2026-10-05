# Dialogue corpus: format and labeling guideline

This folder holds 20 simulated (synthetic) user–assistant dialogues used by the simulated C0 versus C3 experiment. Each dialogue is one JSON file, `d01.json` … `d20.json`. The human-readable rendering is [../dialogue_record.md](../dialogue_record.md); it is generated, so edit the JSON, not the record.

The dialogues stand in for real sessions between a person and an AI assistant that can fetch material (files, searches, web pages, documents, earlier-chat memory) before answering. Every round lists the candidate fetches an assistant *without topic filtering* would plausibly attempt, and every candidate carries a gold relevance label written at authoring time, before any gating code is run.

## Scenarios and ids

| Ids | `category` | Setting |
|---|---|---|
| d01–d05 | `coding` | A developer works in a code repository with an AI coding agent (debugging, features, tests, refactoring, CI). |
| d06–d10 | `file_editing` | A person edits documents, configuration, or data files (README, résumé, CSV, YAML, LaTeX, slides, notes). |
| d11–d15 | `studying` | A student studies with an AI tutor (exam revision, essays, problem sets, reading notes). |
| d16–d20 | `quick_ask` | A person fires everyday quick questions at an assistant (cooking, travel, shopping, health, scheduling, conversions). |

## File format

```json
{
  "id": "d01",
  "category": "coding",
  "title": "Rate limiter timeouts, then the checkout OpenAPI spec",
  "setting": "One or two sentences: who the user is and what they are working in.",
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
      "assistant": "The limiter trims the sorted set on every request; that ZREMRANGEBYSCORE call is the likely hot spot.",
      "tags": ["ban"],
      "keyword_edits": {"block": ["memcached"]},
      "candidates": [
        {
          "id": "d01-r01-c1",
          "kind": "file",
          "text": "src/middleware/ratelimit.py - sliding-window limiter backed by Redis sorted sets",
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

- `themes`: two or more entries keyed `A`, `B`, `C` … (at most `F`). A theme is one task or topic the user pursues. `coding`, `file_editing`, and `studying` dialogues use 2–4 themes; `quick_ask` dialogues use 3–6.
- `rounds`: 20–24 rounds numbered 1, 2, 3 … with no gaps. Each round is one user message and one assistant reply.
- `round.theme`: the theme the user is pursuing in this round.
- `shifts`: one entry for every round whose theme differs from the previous round's theme, and no other entries. `type` is:
  - `explicit`: the user signals the change in words ("forget that", "switch to", "never mind, instead…", "new question:").
  - `implicit`: the user simply starts talking about something else with no signal.
  - `return`: the user goes back to a theme that was active earlier in the dialogue. (Use `return` whenever `to` appeared before, whatever the wording.)
- `tags` (optional): any of
  - `subtask`: the user moves to a new sub-step *inside the same theme* ("now add a test for that", "next, fix the bibliography format"). Not a shift.
  - `vague`: an under-specified message ("hmm, and the other one?", "ok what next").
  - `ban`: the user explicitly forbids some material. A `ban` round must have `keyword_edits.block`.
- `keyword_edits` (optional): `{"block": [...], "allow": [...]}`. Use `block` only when the user explicitly says not to use something ("don't pull anything about memcached", "stop showing me Wikipedia"). Every term must appear verbatim (case-insensitive) in that round's `user` text. Keep terms short and specific (one to three words, for example `memcached`, `Wikipedia`, `jQuery`). `allow` is rarely needed; use it only when the user explicitly insists on a term.
- `candidates`: 0–5 per round. Ids are `<dialogue>-r<round, two digits>-c<1-based index>`, for example `d07-r03-c2`.
  - `kind`: `file` (a local file), `code_search` (a repository search hit list), `web_search` (a web search result list), `web_page` (one web page), `doc` (a document, manual, specification, textbook chapter, PDF), `memory` (a snippet of earlier chat or saved notes).
  - `text`: what the assistant sees about the candidate *before* fetching it, at most 220 characters. Write it the way the real source would be named or titled: a path plus a short description of its contents, a search query plus the top result titles, a URL plus the page title, a document title plus section, or "earlier chat: …". Do not copy the user's wording into a candidate unless the real source would contain those words.
  - `tokens`: the size of the content that would enter context if fetched (integer, 20–60000). Typical sizes: small source or text files 150–1,200; large source files 1,500–6,000; search result lists 300–1,200; web pages 800–9,000; documentation dumps, specifications, PDFs, and textbook chapters 5,000–50,000; memory snippets 80–600.
  - `theme`: the theme key this candidate serves; `"none"` if it serves no theme of the dialogue; `"*"` if it is relevant to every theme (rare, for example a project README in a coding session).
  - `gold`: one label from the next section.

## Gold labels

Label each candidate relative to **the current round** — what the user is asking for right now.

| Label | Meaning | `theme` value |
|---|---|---|
| `needed` | The answer to this round would be wrong, incomplete, or unverifiable without this material. | current theme or `*` |
| `useful` | On the current theme and could improve the answer, but the answer is correct without it. | current theme or `*` |
| `irrelevant` | About no theme of this dialogue (accidental search hits, unrelated files, tutorials for other tools). | `none` |
| `stale` | About a theme the user pursued earlier in this dialogue that is not the current theme. | an earlier theme key |
| `banned` | Mentions something the user explicitly forbade in this round or earlier. `banned` overrides every other label. | any |

Consistency rules the validator enforces:

- A candidate whose text contains a term blocked so far must be labeled `banned`, and a `banned` candidate must contain such a term.
- `stale` requires a theme that appeared in an earlier round and differs from the current theme. After the user returns to a theme, that theme's material is current again (not stale).

## How candidates are composed

Write candidates as the retrieval step of an assistant with no topic filtering would propose them:

- A round that needs outside information usually has 1–2 directly relevant candidates (`needed` or `useful`), sometimes one tangential or accidental hit (`irrelevant`), and occasionally one very large reference dump.
- In the 1–3 rounds after a shift, include 1–2 carry-over candidates from the previous theme (`stale`): unfiltered assistants tend to re-open recently used material.
- After a ban, a candidate that mentions the banned term appears again in a later round at least once (`banned`): unfiltered assistants do not always notice.
- Some rounds have no candidates at all (thanks, small talk, answers from general knowledge).
- Candidates for the same source may recur in later rounds when the assistant would plausibly re-open them.

## Dialogue quality

- Natural, specific, and varied language; no two `user` messages identical within a dialogue.
- The `assistant` reply is plausible for the information the round's `needed` candidates would provide (1–3 sentences, at most 700 characters). `user` messages are at most 500 characters.
- Use plain ASCII punctuation (straight quotes, hyphens) so the files stay portable.

## Validation

```
python experiments/harness/validate_dialogues.py --only d01 d02
python experiments/harness/validate_dialogues.py --corpus
python experiments/harness/validate_dialogues.py --show-shifts --only d01
```

`--corpus` additionally checks corpus-wide requirements: all 20 files present, at least 3 dialogues with a `return` shift, at least 3 with a ban, at least 5 `explicit` and 5 `implicit` shifts, at least 10 `subtask` rounds, and at least 3 `vague` rounds.
