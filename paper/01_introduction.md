# Introduction

*Draft for the Lumiere Research Scholar Program. This section states the problem, the gap, and the research question. It does not report experiment results. Reference window: 2025–2026 (agent-era literature). APA entries live in [references.md](references.md).*

---

From 2025 to 2026, Artificial Intelligence Agents are converting from autocomplete helpers into multifunctional systems. It takes over works like browsing the internet, editing files, checking repositories and executing tools (Dong et al., 2025; Wang, Li, et al., 2025). Generalist platforms such as OpenHands and its production-oriented SDK make that loop concrete: agents combine code tools with browsing and other actions while solving repository-scale problems (Soni et al., 2026; Wang, Rosenberg, et al., 2026). However, in real developer scenarios, the assignment rarely stays unchanged. A dialogue for an HTML code trail could switch, from work assignments to daily tasks; an AI agent could keep retrieving and replaying material from the earlier goal if the state of conversation is not precisely instructed. This leads to the consequence that tool calls remain cheap to propose and expensive to run—extra file reads, redundant dumps in context, slower replies, and answers that mix an abandoned thread with a new request.

That failure mode sits inside a broader context-engineering problem. Recent surveys treat what enters the agent’s window—retrieval, compression, memory hierarchies, and tool-integrated reasoning—as a first-class design surface, not a side effect of prompting (Mei et al., 2025). Empirically, agents running in long periods suffer “context rot”: as history and tool feedback accumulate, performance degrades even when the window is not full, because irrelevant or stale tokens crowd out the signal that still matters (Xia et al., 2026). Especially for software-engineering agents, append-only context and passively triggered compression produce explosion, semantic drift, and weaker reasoning over long trajectories; elevating context maintenance to an explicit, callable action improves long-horizon SWE performance under a bounded budget (Liu et al., 2026). In this article, the problem in such coding dialogue sessions is named context pollution under intent drift. To be specific, as the user’s requirement changed, stale fetches and fragments continue to occupy working context. Solutions like a prompt that says “stay on topic,” or a static keyword list alone, do not solve it. Therefore, a proper solution should include the following features:

1. a live representation of what the dialogue is about
2. a way for the user to block unrelated material
3. a gate that actually refuses or trims low-value fetches
4. a visible trace of those decisions so the user can correct them

A number of agents still add extra files and documents through retrieval-augmented generation. In the results shown by recent research, noisy retrieval hurts both accuracy and cost. MAIN-RAG scores documents and drops irrelevant ones before generating content (Chang et al., 2025). Moreover, memory systems learn to judge when to execute operations like search, summarize or filter short term and long term history dialogue automatically (Yu et al., 2026). Relevant research shows that simply choosing the most similar text paragraph from history dialogue always returns redundant content rather than the information that really matters (Hu et al., 2026). For the methods above, improvements are made on passage matching query. However, they fail to provide a live, user-editable filter over a coding chat that has several themes at the same time. Plus, they do not show decisions like “keep”, “skip”, or “block” before reading a file.

Other software-engineering tools compress the transcript after the interaction has already grown (Liu et al., 2026). Although compression helps with the length problem of text, it cannot block an off-theme tool call at the gate. Older dialogue-state trackers from task-oriented chatbots keep slot–value pairs, while a coding session needs something different: ranked themes such as authentication, tests, or UI that the user can pin, drop, or re-order. Detecting a topic boundary is useful, but a boundary alone cannot block a file read.

What is still missing is a filter that a student researcher can rebuild and inspect, scored in Python rather than in the model’s hidden reasoning. The user should be able to steer manually, and this can be shown as a color-coded stream.

In this paper, I propose “dialogue-state gating”. This is a Python program, used as a Cursor skill. It sits between each user message and every candidate file read, search, or documentation fetch. The skill keeps a ranked list of big themes (P1, P2, P3…), a keyword allow/block table, and a relevance scorer (a lexical baseline compared with embedding similarity). Before a fetch operation, it returns one of three decisions: “keep” (fetch and use), “skip” (do not fetch), or “block” (reject blocked or abandoned material). Those decisions are written to a table and replayed as a green, grey and red stream. When a requirement shift is detected, fragments from the old main theme are archived instead of being left as active context.

In this project, I do not train a new language model and do not replace the host coding agent. The scope of research is a Cursor-hosted Python skill, a planned controlled comparison, and a visible record of gate decisions. Keyword matching alone would be ordinary software. To sit in machine learning as well as systems work, the same candidates can be scored with embeddings and compared with lexical matching.

In conclusion, the theme of research is:

Can a user-steerable dialogue state—a priority series of big themes, plus keyword allow/block lists—reduce irrelevant tool calls and token use in an LLM coding agent without lowering task success, and can a color-coded fetch stream make those decisions inspectable?

The later experiment is designed to test five hypotheses:

Hypothesis No. 1. About efficiency: Full gating (themes, keywords and gate) reduces tokens and irrelevant fetches versus a normal agent on the same tasks.

Hypothesis No. 2. About utility: Task success does not fall. The achievement of fetching less will become meaningless if the code execution fails.

Hypothesis No. 3. About shift: After a shift of task theme, the full system drops stale fragments faster than the baseline plan.

Hypothesis No. 4. About long dialogue: A priority series (like P1–P3) allocates fetch budget better than a single main-theme label.

Hypothesis No. 5. About inspectability: When the live stream is shown, users can correct gate errors manually (unblock a false red, block a false green).

My main contributions are:

(1) A dialogue-state gate for coding-agent retrieval: themes, keywords, shift handling, and keep / skip / block before fetch.

(2) An evaluation design that reports tokens and task success together on matched transcripts, so efficiency is not claimed without utility.

(3) An inspectable fetch stream so gate decisions can be corrected rather than guessed.

References for this paper are in [references.md](references.md).
