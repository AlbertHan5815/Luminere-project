# Introduction

*Draft for the Lumiere Research Scholar Program. This section states the problem, the gap, and the research question. It does not report experiment results. Reference window: 2025–2026 (agent-era literature). APA entries live in [references.md](references.md).*

---

When a coding-agent chat changes assignment, the agent can keep fetching files from the abandoned thread. Those extra reads cost tokens and time, and the answer can mix the old goal with the new one. That cost is why the question in this paper matters to anyone who works with a coding agent across a long session.

From 2025 to 2026, artificial intelligence agents have been moving from autocomplete helpers into multifunctional systems. They take over work such as browsing the internet, editing files, checking repositories, and executing tools (Dong et al., 2025; Wang, Li, et al., 2025). Generalist platforms such as OpenHands and its production-oriented SDK make that loop concrete: agents combine code tools with browsing and other actions while solving repository-scale problems (Soni et al., 2026; Wang, Rosenberg, et al., 2026). In real developer scenarios, the assignment rarely stays unchanged. A dialogue for an HTML code trail could switch from work assignments to daily tasks. If the state of the conversation is not precisely instructed, an agent can keep retrieving and replaying material from the earlier goal. Proposing a tool call is cheap. Running it is costly: extra file reads, redundant dumps in context, slower replies, and answers that mix an abandoned thread with a new request.

That failure sits inside a broader context-engineering problem. Recent surveys treat what enters the agent's window—retrieval, compression, memory hierarchies, and tool-integrated reasoning—as a first-class design surface, not a side effect of prompting (Mei et al., 2025). Agents that run for a long time suffer a failure mode known as "context rot." As history and tool feedback accumulate, performance degrades even when the window is not full because irrelevant or stale tokens crowd out the signal that still matters (Xia et al., 2026). For software-engineering agents, a transcript that only grows, together with compression that starts only after the transcript is already long, produces an explosion of text, semantic drift, and weaker reasoning over long trajectories. Making context maintenance an explicit action the agent can call improves long-horizon software-engineering performance under a bounded budget (Liu et al., 2026). This paper names the coding-dialogue form of that problem *context pollution under intent drift*: after the user's requirement changes, stale fetches and fragments continue to occupy working context.

A prompt that says "stay on topic," or a static keyword list alone, does not stop that pollution. A prompt cannot refuse a tool call, and a frozen list cannot follow a theme that changes in the middle of a session. A proper solution therefore needs four features: a live representation of what the dialogue is about; a way for the user to block unrelated material; a gate that refuses or trims low-value fetches before they run; and a visible trace of those decisions so the user can correct them.

A *user-steerable dialogue state* is the live representation those features require. It is a priority series of big themes (P1, P2, P3, and so on), plus keyword allow and block lists that the user can edit. Before a fetch, the filter returns one of three decisions: "keep" (fetch and use), "skip" (do not fetch), or "block" (reject blocked or abandoned material). Those decisions can be shown as a green, grey, and red stream, so a wrong gate can be corrected by hand.

Many agents still add extra files and documents through retrieval-augmented generation. Recent results show that noisy retrieval hurts both accuracy and cost. MAIN-RAG, a multi-agent filter, scores documents and drops irrelevant ones before generating content (Chang et al., 2025). Memory systems learn to judge, on their own, when to search, summarize, or filter short-term and long-term dialogue history (Yu et al., 2026). Selecting the most similar paragraph from the history always returns redundant content rather than the information that matters (Hu et al., 2026). Those methods improve how a passage is matched to a query. They do not provide a live, user-editable filter over a coding chat that holds several themes at once, and they do not show a keep, skip, or block decision before a file is read.

Other software-engineering tools compress the transcript after it has already grown (Liu et al., 2026). Compression shortens text. It does not block an off-theme tool call at the gate. Older dialogue-state trackers from task-oriented chatbots keep slot–value pairs, while a coding session needs ranked themes such as authentication, tests, or user interface that the user can pin, drop, or reorder. Detecting a topic boundary is useful, but a boundary alone cannot block a file read. What is still missing is a filter that a student researcher can rebuild and inspect, scored in Python rather than in the model's hidden reasoning. The user should be able to steer that filter by hand, and the decisions should appear as a color-coded stream.

This paper proposes "dialogue-state gating." It is a Python program, used as a Cursor skill, that sits between each user message and every candidate file read, search, or documentation fetch. The skill keeps the ranked theme list, the keyword allow/block table, and a relevance scorer that compares a lexical baseline with embedding similarity. The same candidates can be scored both ways. That comparison is why the project sits in machine learning as well as in systems work. Keyword matching alone would be ordinary software. The project does not train a new language model and does not replace the host coding agent. Its scope is the Cursor-hosted Python skill, the controlled comparison reported later, and a visible record of gate decisions.

The research question is:

Can a user-steerable dialogue state—a priority series of big themes, plus keyword allow/block lists—reduce irrelevant tool calls and token use in an LLM coding agent without lowering task success, and can a color-coded fetch stream make those decisions inspectable?

That question already covers five themes: efficiency, utility, shift, long dialogue, and inspectability. The experiment reported in Sections 3 and 4 tests five hypotheses:

Hypothesis No. 1. About efficiency: Full gating (themes, keywords and gate) reduces tokens and irrelevant fetches versus a normal agent on the same tasks.

Hypothesis No. 2. About utility: Task success does not fall. The achievement of fetching less will become meaningless if the code execution fails.

Hypothesis No. 3. About shift: After a shift of task theme, the full system drops stale fragments faster than the baseline plan.

Hypothesis No. 4. About long dialogue: A priority series (such as P1–P3) allocates fetch budget better than a single main-theme label.

Hypothesis No. 5. About inspectability: When the live stream is shown, users can correct gate errors manually (unblock a false red, block a false green).

The main contributions of this paper are:

(1) A dialogue-state gate for coding-agent retrieval: themes, keywords, shift handling, and keep, skip, or block before a fetch.

(2) An evaluation design that reports tokens and task success together on matched transcripts, so efficiency is not claimed without utility.

(3) An inspectable fetch stream so gate decisions can be corrected rather than guessed.
