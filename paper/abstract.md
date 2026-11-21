# Abstract

*Draft for the Lumiere Research Scholar Program. One paragraph for the empty Abstract tab. It reports the C0 versus C3 pilot. It does not claim that the gate already preserves task success. APA 7th edition: about 150–250 words, no citations.*

---

Coding agents that keep fetching files after a user's goal has changed can fill the working context with stale material. This paper names that failure as context pollution under intent drift and evaluates dialogue-state gating, a Python filter placed before each file read. The filter keeps a ranked list of themes, a keyword allow and block table, and returns keep, skip, or block. Those decisions are logged and can be replayed as a green, grey, and red stream. A simulated pilot compared a no-gate baseline (C0) with the full system (C3) on 20 frozen multi-theme dialogues containing 1,049 candidate fetches. Gate decisions were measured from the skill. Billed tokens and response time were modeled. No host coding agent was run, so task success was a gold-label proxy. Under C3 the gate kept zero tokens on every dialogue. Tool calls fell from 52.5 to 0 per dialogue, and needed-evidence recall fell from 1.00 to 0.00. Stale and banned fetches also fell, but the shift detector recorded 360 false positives and then blocked later on-theme files as abandoned. All 30 banned candidates were blocked by the keyword table. Ranked-theme budget allocation and live user correction were not tested. On this lexical configuration, dialogue-state gating can refuse a fetch and make that refusal inspectable. It is not yet a filter that a coding session can survive.

*Keywords:* context pollution, dialogue-state gating, coding agents, retrieval, intent drift
