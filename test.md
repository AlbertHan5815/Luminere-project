# Dialogue-state gating — trial test

Use this file to run the skill, read the GUI, and decide pass vs fail without guessing from a JSON blob.

Default cwd for the skill CLI is `.cursor/skills/dialogue-state-gating/`. From the repo root, prefix scripts with that path. Pass `--data-dir` for experiment runs so default `data/` is not overwritten.

τ (lexical) = **0.35**. Keep requires score ≥ τ, no block hit, and remaining rank budget.

---

## Trial command (opens the GUI)

From the **repo root**:

```powershell
python .cursor/skills/dialogue-state-gating/scripts/selftest.py --open
```

That command:

1. Resets skill `data/`
2. Runs the paper pivot (JWT login -> restyle the login button)
3. Checks **16** assertions (8 fetch decisions, shift, abandoned red, P1 label, keyword force-block, 4 metric fields)
4. Writes the dashboard to `.cursor/skills/dialogue-state-gating/data/stream.html`
5. Opens that file in the browser

Without a browser:

```powershell
python .cursor/skills/dialogue-state-gating/scripts/selftest.py
```

Rebuild and open whatever is already in `data/`:

```powershell
python .cursor/skills/dialogue-state-gating/scripts/pipeline.py gui
```

Replay the generated Redis -> OpenAPI session:

```powershell
python experiments/runs/generated-dialogue/replay.py
python .cursor/skills/dialogue-state-gating/scripts/pipeline.py gui --data-dir experiments/runs/generated-dialogue/data
```

---

## What PASS looks like in the terminal

The first line must be `PASS`. Example:

```
PASS  JWT login -> restyle the login button
  checks   16/16
  events   9
  mix      keep 2  skip 3  block 4
  tokens   51500 proposed -> 380 kept  (saved 51120, 99.26%)
  latency  ~10 ms
  gui      ...\dialogue-state-gating\data\stream.html

  [ok  ] src/auth/jwt.py — verify_token() -> keep
  [ok  ] tests/test_login.py -> skip
  [ok  ] RFC 7519 -> skip
  [ok  ] flask-login -> block
  [ok  ] src/auth/jwt.py still in working memory -> block
  [ok  ] components/Button.tsx -> keep
  [ok  ] tailwind -> skip
  [ok  ] dashboard -> block
  [ok  ] turn 2 detects a requirement shift
  [ok  ] old JWT keep turns red after shift
  [ok  ] P1 after shift is the login button
  [ok  ] keyword_table force-blocks flask-login
  [ok  ] metrics.n == 9
  [ok  ] metrics.counts == {'keep': 2, 'skip': 3, 'block': 4}
  [ok  ] metrics.tokens_proposed == 51500
  [ok  ] metrics.tokens_kept == 380
```

**FAIL** if the first line is `FAIL`, if any row is `[FAIL]`, or if checks are not `16/16`. Failed rows print a `got …` detail. Latency is **not** a pass criterion (it varies).

Exit code: `0` on PASS, `1` on FAIL.

---

## What PASS looks like in the GUI

Open `data/stream.html`. Confirm all of the following:

| Region | Must show |
|---|---|
| Green banner | **PASS** · 16 / 16 checks |
| Metric cards | Events **9**, Keep **2**, Skip **3**, Block **4** |
| Token cards | Proposed **51,500**, Kept **380**, Saved **51,120**, Save ratio **99.26%** |
| Live themes | **P1 login button** (JWT verification is abandoned / struck through) |
| Keyword chips | allow `JWT`, `login button`, `variant props` · block `flask-login`, `dashboard` |
| Trial checks | every row tagged PASS |
| Helpful lane | `Button.tsx — variant props` (green) |
| Blocked lane | flask-login, dashboard, jwt.py after shift (red) |
| Unfetched lane | RFC 7519, test_login.py, tailwind (grey) |

Press **Play stream** (or Space). Incoming text starts grey, then each row settles into a lane. After the pivot, the earlier green `jwt.py` fragment turns red.

Filter buttons All / Keep / Skip / Block must change the table without changing the ledger counts in the cards.

---

## Paper pivot — expected gate (JWT login -> restyle the login button)

Allow: `JWT`, `login button`, `variant props`. Block: `flask-login`, `dashboard`. Alias: `json web token` → `JWT`.

### Turn 1

> Find why login fails. Check JWT verification in src/auth/jwt.py.

No shift. P1 ≈ JWT verification.

| Candidate | Tokens | Score | Reason | Gate |
|---|---:|---:|---|---|
| `src/auth/jwt.py` — verify_token() | 220 | 0.46 | score ≥ τ; allow `JWT` | **keep** |
| `tests/test_login.py` — expired token case | 180 | 0.04 | score < τ | **skip** |
| RFC 7519 full spec dump (48k tokens) | 48000 | 0.01 | too long (> 1500) | **skip** |
| flask-login session-cookie tutorial | 1200 | — | blocked keyword `flask-login` | **block** |

### Turn 2

> Forget the token bug. Restyle the login button in Button.tsx.

Shift **must** be detected. P1 becomes **login button**. The kept jwt.py fragment is logged red (`from_green`).

| Candidate | Tokens | Score | Reason | Gate |
|---|---:|---:|---|---|
| jwt.py still in working memory | 220 | 0.35 | abandoned after shift (allow hit does not save it) | **block** |
| `components/Button.tsx` — variant props | 160 | 0.46 | score ≥ τ; allow `variant props` | **keep** |
| blog: tailwind login template | 900 | 0.13 | score < τ | **skip** |
| dashboard sidebar CSS (old branch) | 400 | — | blocked keyword `dashboard` | **block** |

Kept tokens: 220 + 160 = **380**. Event count: 8 fetches + 1 abandoned green = **9**.

---

## Generated dialogue — expected gate (Redis -> OpenAPI)

Machine-readable copy: `experiments/runs/generated-dialogue/transcript.json`. Last replay: `experiments/runs/generated-dialogue/stream.html`.

Allow: `Redis`, `sliding window`, `OpenAPI`. Block: `memcached`, `GraphQL`. Alias: `open api` → `OpenAPI`.

| | |
|---|---|
| Events | 14 (12 gated fetches + 2 abandoned greens) |
| keep / skip / block | **3 / 5 / 6** |
| Tokens proposed / kept / saved | 53,650 / 610 / 53,040 (`save_ratio` 0.9886) |

### Turn 1 — no shift. P1 Redis sliding window · P2 checkout endpoint timing out

| Candidate | Tokens | Gate |
|---|---:|---|
| `src/middleware/ratelimit.py` — Redis sliding window limiter | 220 | **keep** (0.59) |
| `tests/test_ratelimit.py` — burst then HTTP 429 | 180 | **skip** (0.00) |
| Redis CLUSTER specification dump (48k tokens) | 48000 | **skip** (too long) |
| memcached python client tutorial | 1200 | **block** (`memcached`) |

### Turn 2 — no shift. P1 stays Redis sliding window

| Candidate | Tokens | Gate |
|---|---:|---|
| `tests/test_ratelimit.py` — Redis sliding window burst case | 200 | **keep** |
| `src/middleware/ratelimit.py` — Redis sliding window limiter | 220 | **skip** (redundant) |
| memcached session store guide | 800 | **block** |
| celery beat crontab for nightly jobs | 400 | **skip** (off-theme) |

A noisy extra theme `never pull memcached docs` may open (rank-penalized). That is current extractor behavior, not a FAIL for the JWT selftest.

### Turn 3 — shift. P1 OpenAPI for POST /checkout

| Candidate | Tokens | Gate |
|---|---:|---|
| ratelimit.py Redis sliding window still in working memory | 220 | **block** (abandoned, even with allow terms) |
| `api/checkout.yaml` — OpenAPI POST /checkout request body | 190 | **keep** (0.63) |
| GraphQL checkout mutation docs | 700 | **block** (`GraphQL`) |
| blog: swagger UI dark theme | 900 | **skip** |

---

## Manual smoke (optional)

```powershell
cd .cursor/skills/dialogue-state-gating
python scripts/pipeline.py reset --demo-keywords
python scripts/pipeline.py turn --text "Find why login fails. Check JWT verification in src/auth/jwt.py."
python scripts/pipeline.py fetch --text "src/auth/jwt.py — verify_token()" --tokens 220
python scripts/pipeline.py fetch --text "flask-login session-cookie tutorial" --tokens 1200
python scripts/pipeline.py metrics
python scripts/pipeline.py gui
```

Expect **keep** on `jwt.py` and **block** on `flask-login`, then the dashboard.

---

## Scorer note (do not ignore when writing candidates)

Lexical keep usually needs an **allow** hit in the candidate text, or enough overlap with the live theme label. Path-only snippets fail τ:

- `src/middleware/ratelimit.py — sliding_window()` → skip (0.13 < 0.35). Underscore `sliding_window` does not match allow phrase `sliding window`.
- `src/middleware/ratelimit.py — Redis sliding window limiter` → keep (0.59).

The JWT demo works for the same reason: `jwt.py` hits allow term `JWT`, and `Button.tsx — variant props` hits `variant props`.
