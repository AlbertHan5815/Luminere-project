# Conclusion

*Draft for the Lumiere Research Scholar Program. This section answers the research question against the simulated C0 versus C3 pilot. It does not retune frozen gate parameters or report new runs. APA entries live in [references.md](references.md).*

---

The introduction asked whether a user-steerable dialogue state—a priority series of big themes, plus keyword allow and block lists—can reduce irrelevant tool calls and token use in an LLM coding agent without lowering task success, and whether a color-coded fetch stream can make those decisions inspectable. The present pilot tested that question under C0 (no gate) versus C3 (full system) on twenty frozen multi-theme transcripts. Conditions C1, C2, and C4 were not run.

Efficiency without a collapse in utility is not shown. As reported in Section 4, C3 kept zero tokens on every dialogue, so tokens and tool calls fell (Hypothesis No. 1, narrowly supported) while *needed-evidence recall* fell from 1.00 to 0.00 (Hypothesis No. 2, not supported). The research question required both results together. A gate that refuses every fetch is not a win on that question.

The empty *keep* class is a mechanism result, not a ranking result. Length skip at 1,500 tokens, lexical τ at 0.35, and false-positive shift detection emptied the *keep* class; ranked-theme allocation of a surviving fetch budget never occurred. Keyword blocking did what the introduction specified: all thirty banned candidates were blocked. Hypothesis No. 3 is not supported as stated. Stale and banned fetches fell, but 360 false-positive shifts archived live themes and then blocked on-theme files as abandoned. The inspectable ledger logged *keep*, *skip*, and *block* and can replay them as a green, grey, and red stream, so the failure is visible rather than guessed (Chang et al., 2025; Yu et al., 2026; Liu et al., 2026; Xia et al., 2026).

Table 9. Hypothesis verdicts in this pilot.

| Hypothesis | Verdict in this pilot |
|---|---|
| H1 efficiency | Narrowly supported (tokens and fetches fell) and scientifically unsuccessful, because the gate fetched nothing. |
| H2 utility | Not supported. Needed-evidence recall was 0. |
| H3 shift | Not supported as stated. Stale and banned fetches fell, but 360 false-positive shifts abandoned live themes. |
| H4 long dialogue | Not tested. C1 versus C3 (single label versus P1–P3) was not run. |
| H5 inspectability | Not tested. C4 (live stream and user correction) was not run. |

The three contributions named in the introduction therefore split. (1) A dialogue-state gate for coding-agent retrieval exists: themes, keywords, shift handling, and *keep* / *skip* / *block* before fetch. The method stands; empirical survivability in a coding session does not. (2) The evaluation design reports tokens and task success together on matched transcripts. That design is the scientific contribution of this pilot, because Hypothesis No. 2 failed in public rather than remaining hidden behind a token count. (3) An inspectable fetch stream exists as a ledger and replay. Live user correction of false red and false green decisions was not tested.

Limits of the evidence sit before any next claim. The corpus is synthetic. Utility is a gold-label proxy, not compiled tests on a live agent. The lexical scorer, 1,500-token skip, and shift rule are working defaults, not values fit on a labeled validation set. False-positive shift detection dominated the *block* class; that is a property of the current `detect_shift` rule on these transcripts, not a proof that topic shift is undetectable. Billed tokens and response times in the experiment section are modeled; gate decisions and in-process gate times are measured.

Those limits set the next work. Frozen constants on this test corpus stay frozen. A labeled validation set that includes source files larger than 1,500 tokens should freeze τ, the length skip, and the shift rule, and should stop pinning a new theme on every lexical drop so that subtask turns do not archive P1. C1 and C2 belong on this corpus before any claim about Hypothesis No. 4. A coding subset should replace the gold-label proxy with compiled tests. C4 should run only after the *keep* rate on needed files exceeds a pre-registered floor.

On this frozen lexical configuration, dialogue-state gating is an inspectable retrieval filter that can refuse work. It is not yet a filter that a coding session can survive.
