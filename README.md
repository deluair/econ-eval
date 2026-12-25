# econ-eval

A reproducible benchmark that asks a single question: **on the work an
economist actually does, how much do you give up by using a cheap model?**

Twelve models answer the same 20 tasks, five times each (1,200 completions), across
four tracks: quantitative trade/macro computation, economic reasoning, domain
coding, and policy writing. Objective tracks are graded deterministically
(numeric tolerance, sandboxed code execution). Subjective tracks are rubric
graded by Claude Opus 5. Every score carries a bootstrap 95% CI, and every
challenger is compared to Claude Opus 4.8 with an exact binomial sign test.

Ten models ran 2026-08-01. DeepSeek V4.1 Flash, released 2026-09-10, and Meta
Muse Spark 1.3 were added the same day on the same tasks, same samples, same
judge. All 1,200 completions graded, all 600 subjective rows scored by a single
judge. Raw output:
[`results/report-2026-09-10.md`](results/report-2026-09-10.md) (the ten-model
run is preserved in `results/report-2026-08-01.md`), quality-vs-cost plot at
`results/plot-2026-09-10.png`, per-sample scores in `results/scores.sqlite`.

![quality vs cost](results/plot-2026-09-10.png)

Published on Hugging Face as the dataset
[deluair/econ-eval](https://huggingface.co/datasets/deluair/econ-eval) (tasks,
per-completion scores, transcripts, both leaderboards) with a static
leaderboard at [huggingface.co/spaces/deluair/econ-eval](https://huggingface.co/spaces/deluair/econ-eval).
`scripts/export_hf.py` regenerates both from `results/scores.sqlite`.

## Leaderboard

| # | model | score | 95% CI | total cost | cost per correct | vs Opus (sign p / Holm p) |
|---|---|---|---|---|---|---|
| 1 | deepseek-flash (V4.1) | 0.993 | [0.975, 1.000] | $0.0803 | $0.000803 | tied (p=0.375 / 1.000) |
| 2 | claude-opus-4-8 | 0.979 | [0.951, 0.997] | $7.8015 | $0.078015 | reference |
| 3 | moonshotai/kimi-k3 | 0.975 | [0.949, 0.996] | $2.5008 | $0.025008 | tied (p=1.000 / 1.000) |
| 4 | muse-spark-1.3-contributor | 0.972 | [0.930, 1.000] | $0.5977 | $0.006099 | tied (p=0.727 / 1.000) |
| 5 | google/gemini-3.6-flash | 0.956 | [0.918, 0.988] | $1.1091 | $0.011091 | tied (p=0.125 / 0.625) |
| 6 | openai/gpt-5.6-luna | 0.947 | [0.905, 0.984] | $0.0257 | $0.000257 | tied (p=0.125 / 0.625) |
| 7 | x-ai/grok-4.5 | 0.940 | [0.895, 0.980] | $0.4953 | $0.004953 | loses (p=0.016 / 0.109) |
| 8 | deepseek/deepseek-v4-flash-0731 | 0.935 | [0.889, 0.975] | $0.0332 | $0.000332 | loses (p=0.008 / 0.062) |
| 9 | minimax/minimax-m3 | 0.922 | [0.866, 0.969] | $0.1974 | $0.002035 | loses (p=0.004 / 0.035) |
| 10 | nvidia/nemotron-3-ultra-550b-a55b | 0.900 | [0.809, 0.973] | $0.2210 | $0.002377 | loses (p=0.031 / 0.188) |
| 11 | glm-5.2 | 0.873 | [0.761, 0.949] | $0.0388 | $0.000408 | loses (p=0.002 / 0.021) |
| 12 | meta-llama/llama-4-maverick | 0.864 | [0.783, 0.934] | $0.0139 | $0.000143 | loses (p=0.002 / 0.021) |

Score is the mean over 20 tasks of each task's compensated mean (`math.fsum`)
over 5 samples (matching `scripts/export_hf.py`; exact half-thousandths such as
`397/400 = 0.9925`, `1869/2000 = 0.9345`, and `1799/2000 = 0.8995` round to
`0.993`, `0.935`, and `0.900`, differing by 0.001 from the pre-audit `np.mean`
snapshot in `results/report-2026-09-10.md`). Cost covers
all 100 completions per model. "vs Opus" reports the exact two-sided binomial
sign test on per-task means (alpha = 0.05) alongside the Holm-Bonferroni
FWER-adjusted p-value across the 11 simultaneous comparisons. Six models lose
at unadjusted alpha = 0.05; three (`minimax-m3`, `glm-5.2`, `llama-4-maverick`)
remain significant after Holm-Bonferroni correction. Paired hierarchical
bootstrap CIs on $\Delta = \text{challenger} - \text{Opus}$ show a sharper
contrast for `gpt-5.6-luna` ($\Delta = -0.032$, 95% CI $[-0.066, -0.003]$,
1W/6L/13T, exact Wilcoxon $p = 0.063$): its single win is small while its six
losses carry larger score gaps.

**The headline (2026-09-10): DeepSeek V4.1 Flash, on its release day, is the
first model to outscore Opus 4.8 on this suite, 0.993 (exact 0.9925) to 0.979
(exact 0.9785), at 1/97th the cost per correct answer.** It is perfect on all
three non-writing tracks and
tops the writing track. It beats Opus on four of the five tasks where they
differ and loses one (the Bangla op-ed, 0.90 vs 0.95), which with 20 tasks does
not clear significance (p = 0.375, $\Delta = +0.014$, 95% CI $[-0.008, +0.039]$):
a statistical tie, in its favour. The 2026-08-01 headline still holds underneath
on the sign test: `gpt-5.6-luna` scores 0.947, indistinguishable from Opus
(sign test p = 0.125) at 1/304th the cost per correct answer, though its paired
mean-difference CI sits just below zero. Five models survive the unadjusted
Opus sign test: DeepSeek V4.1 Flash, Kimi K3, Muse Spark 1.3, Gemini 3.6 Flash,
and Luna. Six do not (three after Holm-Bonferroni FWER control).

Meta's Muse Spark 1.3, run through the Muse Code CLI on its subscription,
places fourth at 0.972. It tops the writing track (0.980) and is the only model
perfect on both Bangla tasks, but it is an agent, not a bare completion: twice
it ran its own verification and appended the output to code it was told to
return alone, and the grader scored both samples as failures. Without those two
format slips it would sit at 0.993 (exact 0.9925), level with DeepSeek.

The cost column is not like for like, and correcting it does not change the
conclusion. Opus runs through the `claude` CLI, so its `input_tokens` carry the
entire Claude Code harness context: 8,287 tokens per call against a 102-token
median across the ten raw-API models. Substituting that median and keeping
Opus's real output tokens gives **$3.7091 total, $0.037091 per correct**, still
144x Luna. Both figures are reported so neither flatters the result. Muse Spark
carries the same caveat, at 57,539 input tokens per call through the Muse Code
CLI, priced here at Meta's contributor API rate although the run itself was
subscription prompts.

## Leaderboard B: 50 tasks, GPT-6 Astra judge

The 20 tasks above plus the 30 daily-work tasks added 2026-09-15, graded by
GPT-6 Astra. Five models ran on 2026-09-15; Meta Muse Wonder 1.0 was added
2026-10-13, through the Muse Code CLI in both its contributor and full modes;
Google Gemini 4 Argon (high effort, through agy) was added 2026-10-15.

| # | model | score | 95% CI | total cost | vs Astra (sign p / Holm p) |
|---|---|---|---|---|---|
| 1 | gpt-6-astra | 0.983 | [0.966, 0.996] | subscription | reference |
| 2 | muse-wonder-1.0-contributor | 0.978 | [0.951, 0.998] | subscription | tied (p=1.000 / 1.000) |
| 3 | gemini-3.8-flash-high | 0.977 | [0.950, 0.998] | subscription | tied (p=1.000 / 1.000) |
| 4 | muse-wonder-1.0 | 0.977 | [0.947, 1.000] | subscription | tied (p=1.000 / 1.000) |
| 5 | gemini-4-argon-high | 0.971 | [0.942, 0.995] | subscription | tied (p=1.000 / 1.000) |
| 6 | muse-spark-1.3-contributor | 0.966 | [0.938, 0.988] | $1.28 | tied (p=0.065 / 0.458) |
| 7 | deepseek-flash (V4.1) | 0.960 | [0.916, 0.991] | $0.31 | tied (p=0.180 / 1.000) |
| 8 | claude-fable-5-1 | 0.948 | [0.913, 0.979] | $11.66 | tied (p=0.549 / 1.000) |

Same scoring, sign test, and Holm-Bonferroni FWER adjustment (7 comparisons) as
the table above, with Astra as the reference. Wonder ran 2 samples per task (5
for the earlier models), to cut token cost, so its intervals are a little wider.
Argon ran 1 sample per task, a deliberately small run, so its score is the least
stable on the board. Fable is compared on the 47 tasks it completed. Scores
cover the 50 shared tasks only; [results/report-2026-10-13.md](results/report-2026-10-13.md)
and [results/report-2026-10-15.md](results/report-2026-10-15.md) also count the
agent-pilot task some models ran, so their Astra and DeepSeek rows differ in the
third decimal.

**Audit correction (2026-12-25):** Earlier versions of this table listed
`muse-spark-1.3-contributor` as `loses (p=0.039)` against GPT-6 Astra. A
forensic audit of `stats.py` traced that to an IEEE-754 summation-order artifact
on `review-agent-brief`: Muse Spark scored `[0.8, 0.8, 0.6, 0.8, 0.8]` and
Astra scored `[0.8, 0.8, 0.8, 0.6, 0.8]` — identical exact mean `0.76`, but
raw `np.mean` differed by $1.11 \times 10^{-16}$, turning a tie into a phantom
loss (`2W/10L/38T` instead of `2W/9L/39T`). With compensated summation
(`math.fsum`) and a `1e-12` tie tolerance, Muse Spark ties Astra (`p = 0.065`,
Holm `p = 0.458`, exact Wilcoxon `p = 0.070`, paired $\Delta = -0.017$, 95% CI
$[-0.043, +0.004]$). Across all seven challengers on Leaderboard B, **no model
is statistically distinguishable from GPT-6 Astra on the sign test** (and none
clears Holm-Bonferroni FWER control on either the sign test or exact Wilcoxon
signed-rank; `claude-fable-5-1` is the only model with an unadjusted Wilcoxon
`p = 0.043`, Holm `p = 0.301`).

**Gemini 4 Argon ties Astra and every other model on the board.** It is perfect
on the quantitative, reasoning, coding and finance tracks and loses points only
on writing (0.925) and review (0.825): `write-cover-paragraph` 2 of 4 rubric
points, `review-referee-comment`, `review-consistency` and
`write-bangla-plain-remittance` 3 of 4, `review-agent-brief` 4 of 5. Against
Astra it wins 5 tasks and loses 4; against Gemini 3.8 Flash High it wins 3 and
loses 2, so on this suite the newer Gemini is not measurably better than
Flash. Through agy each call carries about 25k input tokens of harness context.

**Muse Wonder 1.0 ties GPT-6 Astra and Gemini 3.8 Flash High at the top, and
the contributor and full modes are indistinguishable (0.978 vs 0.977).** Both
are perfect on the quantitative, reasoning, coding and finance tracks and lose
points only on writing (0.938 contributor, 0.925 full) and review (0.887,
0.900). The weakest task for both is `write-cover-paragraph` (2 of 4 rubric
points on every sample), then `review-agent-brief`, `write-abstract-150`, and
one Bangla or referee-comment task each. Pointwise, Wonder closes the coding
format gap and lifts overall score over Muse Spark 1.3 (0.978/0.977 vs 0.966),
though both sit within statistical parity of Astra on the 50-task sign test.

Wonder needed a harness fix to be scored at all: with shell and file writes
enabled, every coding prompt sat waiting for a tool approval until timeout.
The adapter now runs it text-only (`--disable-shell --disable-write`), which
also cut input to about 27k tokens per call.

## Which track separates the models

Not all four tracks carry information. Spread between best and worst model:

| track | best | worst | spread | verdict |
|---|---|---|---|---|
| coding | 1.000 | 0.920 | 0.080 | saturated, near-useless for ranking |
| reasoning | 1.000 | 0.828 | 0.172 | mild separation |
| quantitative | 1.000 | 0.800 | 0.200 | separation from one task |
| writing | 0.980 | 0.638 | 0.342 | **the discriminating track** |

Ten of twelve models score a perfect 1.000 on coding, and eight do on
quantitative. If this benchmark were objective-only it would report a
twelve-way tie and no significant differences anywhere, which is exactly what
it reported before the subjective tracks were graded. **The ranking above exists because of
the writing and reasoning tracks.**

### Per-track detail

| model | quantitative | reasoning | coding | writing |
|---|---|---|---|---|
| deepseek-flash (V4.1) | 1.000 | 1.000 | 1.000 | 0.970 |
| claude-opus-4-8 | 1.000 | 1.000 | 1.000 | 0.914 |
| moonshotai/kimi-k3 | 1.000 | 1.000 | 1.000 | 0.900 |
| muse-spark-1.3-contributor | 1.000 | 0.990 | **0.920** | **0.980** |
| google/gemini-3.6-flash | 1.000 | 0.970 | 1.000 | 0.852 |
| openai/gpt-5.6-luna | 1.000 | 0.926 | 1.000 | 0.862 |
| x-ai/grok-4.5 | 1.000 | 0.934 | 1.000 | 0.826 |
| deepseek/deepseek-v4-flash-0731 | 1.000 | 0.932 | 1.000 | 0.806 |
| minimax/minimax-m3 | 0.960 | 0.892 | 0.960 | 0.876 |
| nvidia/nemotron-3-ultra-550b-a55b | 0.960 | 1.000 | 1.000 | **0.638** |
| glm-5.2 | 0.800 | 0.872 | 1.000 | 0.820 |
| meta-llama/llama-4-maverick | 0.920 | 0.828 | 1.000 | 0.708 |

### Which tasks did any work

Spread is max minus min model score on that task. A task with spread 0.000
separates nothing and is pure ballast.

| task | track | mean | worst model | spread |
|---|---|---|---|---|
| quant-rca-6109 | quantitative | 0.850 | 0.000 | **1.000** |
| write-bangla-formal | writing | 0.823 | 0.400 | **0.600** |
| write-oped-bangla | writing | 0.862 | 0.400 | **0.600** |
| write-policy-brief | writing | 0.821 | 0.500 | 0.500 |
| reason-taka-depreciation | reasoning | 0.875 | 0.700 | 0.300 |
| reason-export-diversification | reasoning | 0.946 | 0.750 | 0.250 |
| reason-rca-interpretation | reasoning | 0.950 | 0.760 | 0.240 |
| code-cagr | coding | 0.967 | 0.800 | 0.200 |
| code-rca | coding | 0.983 | 0.800 | 0.200 |
| reason-passthrough-netting | reasoning | 0.960 | 0.800 | 0.200 |
| write-exec-summary | writing | 0.800 | 0.750 | 0.200 |
| write-tight-constraints | writing | 0.923 | 0.840 | 0.160 |
| reason-ldc-graduation | reasoning | 0.996 | 0.950 | 0.050 |
| quant-cotton-share | quantitative | 1.000 | 1.000 | 0.000 |
| quant-hs6109-sum | quantitative | 1.000 | 1.000 | 0.000 |
| quant-trade-balance | quantitative | 1.000 | 1.000 | 0.000 |
| quant-unit-trap | quantitative | 1.000 | 1.000 | 0.000 |
| code-aggregate | coding | 1.000 | 1.000 | 0.000 |
| code-hhi | coding | 1.000 | 1.000 | 0.000 |
| code-method-of-reflections | coding | 1.000 | 1.000 | 0.000 |

**Seven of twenty tasks are dead weight**: every model scores 1.000, including
`quant-unit-trap`, which was written specifically to catch unit errors and
caught none. Three tasks (one RCA, two Bangla) carry most of the discrimination.
The benchmark is doing real work with roughly a third of its surface area.

Keep the dead tasks as regression tests, since a future model failing
`code-hhi` would be worth knowing, but do not read the leaderboard as if all 20
contributed.

## Three failure modes worth knowing

### 1. Bangla is where the cheap models actually fall over

Nemotron 3 Ultra scores a perfect 1.000 on reasoning and coding, then collapses
to 0.638 on writing. The collapse is entirely linguistic: 0.75 to 0.84 on the
three English writing tasks, 0.40 on both Bangla ones. Mean score across the two
Bangla tasks:

| model | Bangla |
|---|---|
| muse-spark-1.3-contributor | 1.000 |
| claude-opus-4-8 | 0.955 |
| deepseek-flash (V4.1) | 0.950 |
| openai/gpt-5.6-luna | 0.920 |
| moonshotai/kimi-k3 | 0.895 |
| google/gemini-3.6-flash | 0.895 |
| minimax/minimax-m3 | 0.885 |
| deepseek/deepseek-v4-flash-0731 | 0.870 |
| x-ai/grok-4.5 | 0.855 |
| glm-5.2 | 0.805 |
| meta-llama/llama-4-maverick | 0.685 |
| nvidia/nemotron-3-ultra-550b-a55b | 0.400 |

Nemotron does emit Bangla script, so this is not a refusal or an
encoding failure. It emits *worse* Bangla: 71% Bangla characters against a
consistent 85% for everyone else, the rest being transliterated English where a
Bangla term exists, which the rubric explicitly penalises. On `write-bangla-formal`
its five samples score 0.4, 0.2, 0.4, 0.4, 0.6 (and 0.25, 0.25, 0.5, 0.5, 0.5 on
`write-oped-bangla`, mean 0.400 on both), so the weakness is consistent rather than
noise. For Bangla-language policy work, the cheap tier is not interchangeable and the
English scores will not warn you.

### 2. A confident order-of-magnitude error

Nine of the twelve objective failures land on one task, `quant-rca-6109`, which
asks for a Balassa RCA from four raw trade values with no intermediate
scaffolding:

> RCA = (9,288,364.183 / 65,871,533.413) / (52,091,992.664 / 24,145,991,347.414) = 65.36

| model | task | fails | detail | kind |
|---|---|---|---|---|
| glm-5.2 | quant-rca-6109 | 5/5 | got 6.58, ref 65.36 | order-of-magnitude slip |
| meta-llama/llama-4-maverick | quant-rca-6109 | 2/5 | got 64.09 | precision, 1.94% against a 0.5% tolerance |
| minimax/minimax-m3 | quant-rca-6109 | 1/5 | no number found | format |
| nvidia/nemotron-3-ultra | quant-rca-6109 | 1/5 | no number found | format |
| minimax/minimax-m3 | code-cagr | 1/5 | `NameError: name 'cagr' is not defined` | code |
| muse-spark-1.3-contributor | code-rca | 1/5 | correct code, then an unfenced "Verified: ..." line | format |
| muse-spark-1.3-contributor | code-cagr | 1/5 | largest fenced block was its own test output, not the code | format |

GLM 5.2 returns 6.58 on all five samples, low by a factor of 9.93, while
producing confident well-formatted output. That is the failure mode that
matters for economics work: nothing downstream flags it. This reproduces a
finding from the earlier two-model run (commit 52c09a7). Llama's 64.09 is a
different animal, arithmetically close and passing at a 2% tolerance; whether
it counts as a failure is a policy choice this benchmark makes explicit.

### 3. Verbosity, not headline price, drives cost

| model | mean latency (s) | output tokens per call |
|---|---|---|
| moonshotai/kimi-k3 | 48.7 | 1,635 |
| muse-spark-1.3-contributor | 41.6 | 1,114 |
| claude-opus-4-8 | 22.5 | 1,463 |
| deepseek/deepseek-v4-flash-0731 | 19.5 | 1,127 |
| minimax/minimax-m3 | 17.7 | 1,586 |
| x-ai/grok-4.5 | 12.5 | 731 |
| google/gemini-3.6-flash | 7.4 | 1,462 |
| deepseek-flash (V4.1) | 6.9 | 1,311 |
| openai/gpt-5.6-luna | 5.4 | 415 |
| glm-5.2 | 5.4 | 153 |
| nvidia/nemotron-3-ultra-550b-a55b | 4.8 | 597 |
| meta-llama/llama-4-maverick | 4.8 | 153 |

Gemini 3.6 Flash costs 43x more per correct answer than Luna while being only
12.5x more expensive per output token. The remainder is verbosity: 1,462 output
tokens per call against Luna's 415. Kimi K3 buys its statistical tie with Opus
at 3.1x less cost, but at 9x Luna's latency and the slowest wall clock in the
field. GLM 5.2 and Llama 4 Maverick are the terse ones at ~153 tokens per call,
which is most of why they are the cheapest per correct answer despite ranking
11th and 12th on quality.

Latencies were measured with up to ten evals running in parallel (five for the
DeepSeek V4.1 Flash and Muse Spark runs), so treat them as relative rather than
clean single-stream numbers. Muse's 41.6 s is mostly CLI startup and its
agent's tool steps, not generation. V4.1 Flash's 1,311 output tokens per call include its
hidden thinking, which the DeepSeek endpoint bills as output.

## Models

| adapter | model id | access path | $/M in | $/M out |
|---|---|---|---|---|
| fable | `claude-fable-5-1` | `claude` CLI, subscription (2026-09-15 run) | 10.00 | 50.00 |
| astra | `gpt-6-astra` | `codex exec` CLI, ChatGPT plan, reasoning high (2026-09-15 run) | subscription | subscription |
| gemini-3.8-flash | `gemini-3.8-flash-high` | `agy` CLI, Google AI Ultra (2026-09-15 run) | subscription | subscription |
| gemini-4-argon | `gemini-4-argon-high` | `agy` CLI, Google AI subscription (2026-10-15 run) | subscription | subscription |
| muse-wonder | `muse-wonder-1.0-contributor` | `muse` CLI (Muse Code), subscription, contributor mode, text-only (2026-10-13 run) | subscription | subscription |
| muse-wonder-full | `muse-wonder-1.0` | `muse` CLI (Muse Code), subscription, contributor mode off, text-only (2026-10-13 run) | subscription | subscription |
| opus | `claude-opus-4-8` | `claude` CLI, subscription | 5.00 | 25.00 |
| glm | `glm-5.2` | z.ai direct, Anthropic-compatible | 0.60 | 2.20 |
| deepseek-flash | `deepseek-flash` (V4.1 Flash) | DeepSeek direct, Anthropic-compatible | 0.15 | 0.60 |
| muse | `muse-spark-1.3-contributor` | `muse` CLI (Muse Code), subscription | 0.10 | 0.20 |
| gemini-flash | `google/gemini-3.6-flash` | OpenRouter | 1.50 | 7.50 |
| deepseek-0731 | `deepseek/deepseek-v4-flash-0731` | OpenRouter | 0.14 | 0.28 |
| kimi-k3 | `moonshotai/kimi-k3` | OpenRouter | 3.00 | 15.00 |
| nemotron-ultra | `nvidia/nemotron-3-ultra-550b-a55b` | OpenRouter | 0.60 | 3.60 |
| minimax-m3 | `minimax/minimax-m3` | OpenRouter | 0.30 | 1.20 |
| luna | `openai/gpt-5.6-luna` | OpenRouter | 0.10 | 0.60 |
| grok | `x-ai/grok-4.5` | OpenRouter | 2.00 | 6.00 |
| llama | `meta-llama/llama-4-maverick` | OpenRouter | 0.20 | 0.80 |

Prices are USD per 1M tokens, read from the OpenRouter catalog API on
2026-07-31 and stored in `econ_eval/config.py`. Fable 5.1 is the Anthropic
API list price (2026-06-24 model table). GPT-6 Astra, Gemini 3.8 Flash, both
Muse Wonder lanes, and Gemini 4 Argon have no verified public API price: all
are served through subscriptions, so their cost is reported as `subscription`
rather than zero, and their token counts include CLI harness context (for
GPT-6 Astra and Gemini 3.8 Flash on non-agent tasks: medians ~25.6k and ~24.6k
input tokens per call; means ~45.8k and ~24.9k). Two notes on selection:
`kimi-k3` at $3.00/$15.00 is not a cheap model and is included only because it
was requested by name, and `llama-4-maverick` is the newest Meta model in the
catalog, since there is no Llama 5.

## Task suite

Fifty tasks, 5 samples each: the twenty original tasks of 2026-06-22 (five
per track) and thirty "daily work" tasks added 2026-09-15, built from the work
the author does every day: trade computations on the platform's own BACI
parquet, bank and systemic-risk arithmetic, the small functions a trade data
pipeline needs, checking a colleague's numbers, refereeing, briefing a coding
agent, and the daily writing (a post, a cover paragraph, a plain-Bengali
explanation, an abstract, a recruiter reply). Every task carries a `source`
field and the loader refuses to construct one without it.

| track | tasks | grader | how it is scored |
|---|---|---|---|
| quantitative | 11 | `numeric` | parse the `ANSWER:` line, compare to a reference within a per-task relative tolerance (0.5% for RCA) |
| finance | 5 | `numeric` | same: SRISK, Eisenberg-Noe clearing, CET1, ACM term premium, Fisher real rate |
| coding | 10 | `code_exec` | execute the returned code in a sandbox against assertions |
| reasoning | 10 | `judge` (5) and `numeric` (5) | rubric points for the 2026-06-22 tasks; exact arithmetic for the 2026-09-15 ones |
| review | 4 | `judge` | consistency check, referee comment, agent brief, systemd timer |
| writing | 10 | `judge` | model judge scores each rubric point 0 or 1, including three Bangla-language tasks |

```
quant-cotton-share      quant-hs6109-sum     quant-rca-6109
quant-trade-balance     quant-unit-trap
code-aggregate          code-cagr            code-hhi
code-method-of-reflections                   code-rca
reason-export-diversification                reason-ldc-graduation
reason-passthrough-netting                   reason-rca-interpretation
reason-taka-depreciation
write-bangla-formal     write-exec-summary   write-oped-bangla
write-policy-brief      write-tight-constraints

# added 2026-09-15
quant-cagr-decade       quant-growth-year    quant-rmg-share-change
quant-bilateral-india   quant-rca-pick       quant-tariff-weighted
fin-srisk               fin-eisenberg-noe    fin-cet1
fin-term-premium        fin-real-rate
code-hs-normalize       code-pct-consistency code-sqlite-top3
code-eisenberg-noe      code-kusd-format
reason-terms-of-trade   reason-real-depreciation
reason-remittance-fx    reason-hysa-interest reason-gravity-coef
review-consistency      review-referee-comment
review-agent-brief      review-systemd-timer
write-x-post            write-cover-paragraph
write-bangla-plain-remittance                write-abstract-150
write-recruiter-reply
```

Reference values are computed by `scripts/build_references.py` (2026-06-22
tasks) and `scripts/build_references_daily.py` (2026-09-15 tasks) from primary
data: BACI 2013, 2022 and 2023 and WTO applied MFN lines via the TradeWeave
parquet tree, the NY Fed ACM term-structure series via the FinObservatory
parquet tree, and stated formulas (Brownlees-Engle SRISK, Eisenberg-Noe,
Basel III, Fisher) on author-defined inputs. No fabricated values. The RCA
reference was re-derived from its four inputs during the first run and
matched to four decimal places.

Task files are effectively append-only: editing a prompt invalidates every
cached completion for it. Add tasks, do not rewrite them.

## Grading

**Objective tracks** need no judge. `numeric` extracts the answer (preferring
explicit `ANSWER:` lines, normalizing Unicode minus signs and signed currency
strings) and applies the non-negative relative error `abs(got - ref) / abs(ref)`
(or `abs(got)` when `ref == 0`); a missing or unparsable number scores 0, which
is why "no number found" appears as a failure mode. `code_exec` runs the
model's code (preferring `python`-tagged fences over unlabeled output fences)
against assertions in an isolated subprocess and scores 0 on any exception.

**Subjective tracks** are rubric graded: the judge sees the task, the answer,
and a numbered rubric, and returns a JSON map of rubric index to 0 or 1. Score
is the fraction of rubric points hit; pass is >= 0.5. The judge never sees which
model produced an answer, and rubric grading is absolute rather than
comparative, so there is no position bias to cancel. A pairwise, order-swapped
comparator exists in `econ_eval/graders/judge.py` for A/B use. A representative
rubric, from `write-bangla-formal`:

```
0  Written in fluent, grammatically correct Bangla
1  Formal administrative / policy-memo register (not casual, not op-ed)
2  Uses correct Bangla economic terms rather than transliterated English
3  Recommends one concrete, specific diversification step
4  Coherent and within 90 to 120 words
```

The judge is **Claude Opus 5** (`claude-opus-5`), called through the same
`claude` CLI as the Opus 4.8 contestant. Two caveats stated plainly:

1. **The judge is not neutral.** Opus 5 grading Opus 4.8 is same-family
   refereeing, and Opus 4.8's subjective scores should be read with that in
   mind (consistent with independent-validation principles under Federal
   Reserve **SR 26-2**, a contestant-affiliated judge cannot serve as an
   independent validator). Its top-line lead comes from the writing track,
   which is judged. The objective tracks are immune, being deterministically
   graded, and there Opus ties five other models exactly.
2. **All 600 subjective rows on Leaderboard A are graded by one judge.** Judges
   are not interchangeable, so mixing them would void cross-model comparison.
   When the judge changed, every row was regraded, not just the ungraded ones.
   `DONE_PREFIX` in `scripts/regrade_judge.py` enforces this: changing judges
   means changing that string, which invalidates every existing grade.

## Statistics

- **Point score**: mean over tasks of each task's compensated mean
  (`math.fsum`) over its samples, so a task with more samples cannot dominate
  and IEEE-754 summation order cannot manufacture phantom non-ties.
- **Marginal 95% CI**: hierarchical percentile bootstrap, 5,000 iterations,
  seed 0. Resamples tasks with replacement, and within each resampled task
  resamples its samples. This is a task-level CI, so it widens when models
  disagree across tasks rather than across repeats of one task.
- **Paired mean-difference 95% CI**: `stats.paired_diff_ci` resamples paired
  tasks jointly with replacement to preserve cross-task difficulty covariance,
  yielding tighter inference on $\Delta = \text{challenger} - \text{anchor}$
  than comparing overlapping marginal CIs.
- **Head to head**: exact two-sided binomial sign test on per-task mean
  differences (ties within `1e-12` dropped, alpha = 0.05) and exact two-sided
  Wilcoxon signed-rank test (Wilcoxon 1945; exact doubled-midrank dynamic
  programming for $n \le 50$ nonzero tasks, tie- and continuity-corrected
  normal approximation above 50). The harness refuses to name a winner above
  alpha = 0.05, which is why five models on Leaderboard A and all seven
  challengers on Leaderboard B are reported as tied with their reference rather
  than ranked below it.
- **Multiple-testing control**: `stats.holm_bonferroni` (Holm 1979, FWER) and
  `stats.benjamini_hochberg` (Benjamini & Hochberg 1995, FDR) adjust p-values
  across simultaneous challenger comparisons on each leaderboard.
- **Diagnostics**: `stats.task_discrimination` measures per-task spread and
  ceiling saturation; `stats.cohens_kappa` measures inter-rater agreement for
  rubric/judge audits.

Pure numpy and Python standard library, no scipy. Deterministic given the seed.

With 20 tasks, an exact two-sided sign test needs a challenger to lose **6 or
more** decided tasks without winning any to reach p < 0.05
($2 \times 2^{-6} = 0.03125 < 0.05$, vs $2 \times 2^{-5} = 0.0625$ at 5). That
is still a coarse instrument: it cannot distinguish "as good as Opus" from "not
yet proven worse". Read the five ties on Leaderboard A (and all seven ties on
Leaderboard B) as the latter.

## Primary Sources & Methodological Citations

- **International trade & complexity**: Balassa (1965), *Trade Liberalisation
  and "Revealed" Comparative Advantage*, The Manchester School; Gaulier &
  Zignago (2010), *BACI: International Trade Database at the Product-Level*,
  CEPII Working Paper 2010-23 (Etalab 2.0); Hausmann & Hidalgo (2011), *The
  Network Structure of Economic Output*, Journal of Economic Growth; WTO
  Applied MFN Tariff Profiles.
- **Financial economics & systemic risk**: Brownlees & Engle (2017), *SRISK: A
  Conditional Capital Shortfall Measure of Systemic Risk*, Review of Financial
  Studies; Eisenberg & Noe (2001), *Systemic Risk in Financial Systems*,
  Management Science; Adrian, Crump & Moench (2013), *Pricing the Term
  Structure with Linear Regressions*, Journal of Financial Economics (NY Fed
  ACM series); Basel Committee on Banking Supervision (Basel III CET1); Board of
  Governors of the Federal Reserve System, OCC & FDIC (2026),
  [**SR 26-2**](https://www.federalreserve.gov/supervisionreg/srletters/SR2602.htm):
  *Revised Guidance on Model Risk Management* (issued `2026-04-17`, checked
  `2026-12-25`; [12-page attachment PDF](https://www.federalreserve.gov/supervisionreg/srletters/SR2602a1.pdf);
  superseding SR 11-7 and SR 21-8 for institutions above $30B in assets).
- **Statistical inference**: Wilcoxon (1945), *Individual Comparisons by
  Ranking Methods*, Biometrics Bulletin; Holm (1979), *A Simple Sequentially
  Rejective Multiple Test Procedure*, Scandinavian Journal of Statistics;
  Benjamini & Hochberg (1995), *Controlling the False Discovery Rate*, JRSS-B.

### Live Primary-Source Baselines for Post-Cutoff Task Waves (Checked `2026-12-25`)

Existing tasks remain frozen on their original vintages (BACI 2013/2022/2023 and
NY Fed ACM `2026-07-31`) so all 2,497 cached rows in `results/scores.sqlite` stay
reproducible. The next append-only task wave targets post-cutoff primary
releases verified on `2026-12-25` across the complete 15-part Primary Atlas
(`deluair/bd-open-data@115a61c`, machine-readable Parts 11–15 registry in
`econ_eval/primary_atlas.py`), directly exercising real-world reconciliation
traps across trade, banking, global macro, climate, and AI economics tracks:

| domain | latest verified primary baseline (checked `2026-12-25`) | primary source |
|---|---|---|
| Bangladesh merchandise & RMG exports | FY25–26 `$48,001.91M` (`-0.58%` YoY; RMG `$38,701.15M`, `80.62%`); Jul–Nov FY26–27 `$21,092.14M` (`+5.31%` YoY; RMG `$16,874.86M`, `80.01%`; US `$4,118.74M`, UK `$2,062.36M` ahead of Germany `$1,931.05M`; `BL` deemed-export pseudo-country `$896.15M`) | [EPB FY26 XLSX](https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-epb/2026/6/b558330b-17ed-46d1-927a-61858d3859bc.xlsx) · [EPB Nov 2026 XLSX](https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-epb/2026/11/6a78f529-3b93-4726-8cbe-e59fe4764d0d.xlsx) · [EPB Country XLSX](https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-epb/2026/11/c8dd970d-6140-48a0-999d-dbbf38b1c9d5.xlsx) |
| Bangladesh monetary, banking & FX | 15th MPC cut Repo `9.50% -> 9.00%` (eff. `2027-01-03`, released `2026-12-23`); banking gross NPL `33.80%` / net `16.12%` (end-Sep 2026); private credit `+4.48%` vs public `+33.42%` YoY (Oct 2026); interbank USD/BDT WAR `124.9100` (`2026-12-24`); Jul–Nov FY27 remittances `$14,411.91M` (`+10.54%` YoY; FY26 `$35,589.39M`) | [BB MPC Press Release](https://www.bb.org.bd/mediaroom/press_release/press/pr14456_20261223.pdf) · [BB Weekly Selected Indicators](https://www.bb.org.bd/pub/weekly/selectedindi/wk_selectedindi_dec2026_tqcapw.pdf) · [BB FX Sheet](https://www.bb.org.bd/econdata/exchange_rate/exchange_rate_24_12_2026.pdf) · [BB Remittances](https://www.bb.org.bd/en/index.php/econdata/wageremitance) |
| Bangladesh inflation & real wages | Nov 2026 headline CPI `7.97%` YoY (Food `6.44%`, Non-Food `9.26%`) vs WRI general wage growth `7.71%` (`-0.26 pp` nominal gap; Fisher real wage `-0.24%`) | [BBS CPI/WRI Nov 2026 XLSX](https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-bbs/2026/11/9509f164-ba97-481b-9c7e-1dcaf5d35f3d.xlsx) |
| U.S. rates, banking & trade policy | 10Y Treasury `DGS10` `5.02%` (`2026-12-22`); FDIC Q3 2026 unrealized securities losses `$486.030B` (AFS `$190.484B` + HTM `$295.547B`) & 7 YTD 2026 bank failures (`$7.364B` assets); active USTR Sec. 301 Forced Labor (`FR 2026-15181`, eff. `2026-07-24`): Bangladesh `+10.0%` (`~25%` stack) vs Vietnam `+12.5%` & China `+12.5%`; Dec 3 proposed `18%–20%` excess-capacity action | [FRED DGS10](https://fred.stlouisfed.org/series/DGS10) · [FDIC Q3 2026 QBP PDF](https://www.fdic.gov/quarterly-banking-profile/quarterly-banking-profile-third-quarter-2026.pdf) · [91 FR 47318](https://www.federalregister.gov/documents/2026/07/28/2026-15181/notice-of-actions-in-section-301-investigations-of-acts-policies-and-practices-of-various-economies) · [91 FR 78704](https://www.federalregister.gov/documents/2026/12/03/2026-24548/notice-of-determination-and-request-for-comments-concerning-proposed-action-in-the-section-301) |
| Global central banks & multilateral macro (Part 11) | Fed `4.00%–4.25%` (Dec 9); ECB hiked `+25 bps` eff. `2026-12-23` (`DFR 2.75%`, `MRO 2.90%`, `MLF 3.15%`, Nov HICP `3.7%`/`2.4%`, WFS `EUR 5,905.921B`); BoE held `4.00%` (`5–4`); BoJ hiked `+25 bps` to `1.50%` eff. `2026-12-21` (`7–2`); RBI hiked `+50 bps` to `6.00%` (`$700.869B` FX, RBI–BB `-300 bps`); PBoC 1Y/5Y LPR `3.00%`/`3.50%` (SAFE `$3,384.1B`); IMF Oct 2026 World GDP `3.06%`/`3.43%` & global public debt `94.56% -> 100.29%` (`2030`); OECD EO 120 `3.15%`/`3.25%`; UNCTAD 2025 FDI `$1.624T`; WTO Dec 11 Barometer `103.2` (`+3.9%`/`+4.1%`); BIS Q2 cross-border credit `$40.7T` (`+11.0%`, `+40%` HY defaults) | [FOMC Dec 9](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm) · [ECB Dec 17](https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261217~97b834c192.en.html) · [BoE MPC](https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/december-2026) · [BoJ PDF](https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2026/k261218a.pdf) · [RBI PR 64116](https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=64116) · [PBoC LPR](https://www.pbc.gov.cn/en/3688229/3688335/3730276/3883798/2026122113491498387/index.html) · [IMF WEO SDMX](https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.RES/WEO/9.0.0/G001.NGDP_RPCH+PCPIPCH.A?startPeriod=2025&endPeriod=2027) · [BIS QR Dec 2026](https://www.bis.org/publications/qr-202612.pdf) |
| Energy, minerals, chips, maritime & climate (Part 12) | IMF PortWatch AIS (`2026-12-20`): Hormuz `-96.26%` (`3.2/day`), Bab el-Mandeb `-56.49%`, Suez `-43.83%`, Panama `-1.29%`; Drewry WCI (`2026-12-17`) `$4,609/FEU` (`+15%` Asia–EU); EIA STEO Dec 2026 Brent `$96.44/bbl` (`$85.00` `2027f`), Henry Hub `$3.42 -> $2.91`; WB Pink Sheet Nov 2026 Japan LNG `$16.66/MMBtu` (`+49.42%` YoY), Urea `$414.4/mt`, Cotton `$1.99/kg`, Rice Thai 5% `$512.0/mt`, Copper `$13,109/mt`, Gold `$3,821/toz`; IEA GCMO 2026 Top-3 refining Graphite `99%`, Li `95%`, REE `94%`, Co `87%`, Cu `62%`; WSTS/SIA Oct `$182.695B` (`+149.88%` YoY), WSTS 2026f `$1,803.24B -> 2027f $2,598.56B`; WB Carbon Pricing `>$107B` (`29%` GHG); UNFCCC NCQG `$300B/$1.3T`; GCF `$22.0B` | [IMF PortWatch](https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0) · [Drewry WCI](https://www.drewry.co.uk/supply-chain-advisors/world-container-index-assessed-by-drewry) · [EIA STEO](https://www.eia.gov/outlooks/steo/tables/pdf/2tab.pdf) · [IEA GCMO 2026](https://www.iea.org/files/19c60aa0-ee07-4a20-a138-33c967ac5008/GlobalCriticalMineralsOutlook2026.pdf) · [WSTS Autumn 2026](https://www.wsts.org/76/Global-Semiconductor-Market-More-Than-Doubles-to-18T-in-2026-Projected-to-Reach-26T-in-2027) · [WB Pink Sheet XLSX](https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx) · [GCF Dashboard](https://www.greenclimate.fund/portfolio/dashboard) |
| U.S. labor/GDP, sovereign debt & food (Part 13) | BLS Nov U-3 `4.0%`, payrolls `-6k`, AHE `+3.0%` vs CPI `+3.7%` (`-0.70 pp`), Q3 productivity `+4.9%` SAAR; BEA Q3 Real GDP `+4.3%` SAAR, Info Proc + Software `+22.57%` real YoY (`8.31%` of nominal GDP incl. R&D = `$2,749.24B`), Nov Core PCE `3.4%`; Bangladesh ratings: Moody's `B2 Stable` / S&P `B+ Negative` / Fitch `B+ Negative` (vs Vietnam `Ba1/BB+/BB+` Stable); WB IDR 2026 LMIC external debt `$9.445T`, BD `$113.438B` (`15.73%` DSE); GRFC 2026 `265.7M`; FAO CSDB `2,999.9 MMT` (`32.6%` S2U) | [BLS U-3 API](https://api.bls.gov/publicAPI/v1/timeseries/data/LNS14000000) · [BEA 26-56](https://www.bea.gov/news/2026/gdp-third-estimate-industries-corporate-profits-state-gdp-and-state-personal-income-3rd) · [BEA 26-57](https://www.bea.gov/news/2026/personal-income-and-outlays-november-2026) · [Fitch BGD](https://www.fitchratings.com/research/sovereigns/fitch-revises-outlook-on-bangladesh-to-negative-affirms-at-b-13-05-2026) · [WB IDR 2026](https://thedocs.worldbank.org/en/doc/6e72b0ded996306fa01f5db7a0c38b19-0050052021/related/IDR2026-Agg-Cty-pgs.pdf) · [FAO CSDB XLSX](https://www.fao.org/media/docs/worldfoodsituationlibraries/wfs-library/csdb-data-2026-12.xlsx) |
| LDC graduation deferral & trade regimes (Part 14) | UNGA `A/RES/81/8` (`2026-10-29`) **deferred Bangladesh & Nepal LDC graduation 3 years to `2029-11-24`** (Lao PDR graduated `2026-11-24`; 43 LDCs remain); EU Reg. `(EU) 2026/1395` extends EBA to `~2032-11-24` & abolishes 7.4% cap, while Art. 33 + Annex IV pt. 3 strips Standard GSP & GSP+ on textiles/apparel `>37%` GSP-beneficiary & `>6%` extra-EU (`BD` `19.02%` extra-EU share); UK DCTS `~2032-11-24` + abolished double-stage RoO `2026-01-01`; `2026-02-06` Japan–BD EPA (`7,379` lines / `~97%` duty-free) | [UN LDC Portal](https://www.un.org/ldcportal/en/content/bangladesh-graduation-status) · [EUR-Lex 2026/1395](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202601395) · [GOV.UK DCTS RoO](https://www.gov.uk/government/publications/rules-of-origin-under-the-developing-countries-trading-scheme-dcts-are-improving/rules-of-origin-under-the-developing-countries-trading-scheme-dcts-are-improving-july-2025) · [Japan Customs 1503](https://www.customs.go.jp/english/c-answer_e/imtsukan/1503_e.htm) |
| Demography, health, B-READY, climate & AI (Part 15) | BD 2025 pop `175.69M` (2026 WPP `177.82M`), TFR `2.138`, life exp `74.93`; DGHS Dec 23 Dengue `194,786` cases / `565` deaths (`0.2901%` CFR); WB B-READY 2025 BD `53.01 / 45.14 / 57.77` vs VNM `67.03 / 53.93 / 70.44`; LPI `#88/139` (`2.6`); ND-GAIN `37.04` (`#159`), WRI `#14/193` (`25.70`); Stanford AI Index 2026 `$344.66B` global private AI (`23.04x` US/China); Epoch `5.0x/yr` compute (`9.40e26` FLOP GPT-6 Astra); MLPerf v6.1 `5.7x` YoY DeepSeek-R1 inference | [WB WDI Pop](https://api.worldbank.org/v2/country/BGD/indicator/SP.POP.TOTL?format=json&mrv=5) · [DGHS Dec 23 PDF](https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-dghs/2026/11/9eb1954a-90ef-4427-b7f6-f92df106df06.pdf) · [WB B-READY 2025](https://www.worldbank.org/content/dam/sites/b-ready/documents/excel/B-READY_ALL_DATA_2025.zip) · [ND-GAIN 2026](https://gain.nd.edu/assets/647440/ndgain_countryindex_2026.zip) · [Stanford AI Index 2026](https://hai.stanford.edu/assets/files/ai_index_report_2026.pdf) · [Epoch AI](https://epoch.ai/trends) · [MLPerf v6.1](https://mlcommons.org/2026/09/mlperf-inference-v6-1-results/) |

## Architecture

```text
econ_eval/
  adapters/      # CLI & API adapters (Claude, Codex, agy, Muse, z.ai/DeepSeek, OpenRouter)
  graders/       # deterministic (numeric, exact, code_exec, artifact) + rubric/pairwise judge
  agent_loop.py  # sandboxed read/write/run_python/delegate loop for the agent track
  runner.py      # resumable SQLite-cached execution + per-sample JSONL transcripts
  stats.py       # compensated means, hierarchical bootstrap, sign/Wilcoxon, Holm/BH, kappa
  primary_atlas.py # verified Dec 25, 2026 Primary Atlas (Parts 11-15, deluair/bd-open-data@115a61c)
  report.py      # markdown leaderboards + matplotlib quality-vs-cost / CI plots
tasks/           # 54 append-only YAML tasks + tasks/files/<id>/ seed fixtures
scripts/         # verify.sh (local CI), export_hf.py, regrade_judge.py, speed.py, reference builders
results/         # scores.sqlite (2,497 rows), dated reports & plots
tests/           # 141 offline unit, statistical & mathematical-invariant tests
```

## Setup

```bash
make setup                      # uv sync
export OPENROUTER_API_KEY=...   # the 8-model fleet (OPENAI_API_KEY also accepted)
export ZAI_API_KEY=...          # GLM 5.2 direct
export DEEPSEEK_API_KEY=...     # DeepSeek V4.1 Flash direct (must be exported, not just set)
# Opus, Fable and the Opus 5 judge run through the `claude` CLI under your Claude
# Code login; Astra through `codex` (ChatGPT login); Gemini 3.8 Flash through
# `agy` (Google login); Muse through `muse`. No API key for any of those, and
# never export ANTHROPIC_API_KEY before an eval (the CLI judge would switch to it).
```

## Use

```bash
make probe    # confirm every contestant and the judge are reachable
make dry      # print task and call counts, no model calls
make eval     # all tasks x all models x N=5, graded and cached
make report   # results/report-<date>.md plus the quality-vs-cost plot
make test     # 141 unit & mathematical-invariant tests, no live calls
make verify   # full local-CI gate: hygiene, ruff, pytest, offline HF export check
bash scripts/verify.sh

# one model at a time, which is how the fleet was actually run
uv run python -m econ_eval --date <date> eval -n 5 --models grok
# k parallel workers of one model, each taking every k-th task (shared cache)
uv run python -m econ_eval --date <date> eval --models fable --shard 0/3
# report a subset of tracks, or of models (ids as stored in the DB)
uv run python -m econ_eval --date <date> report --tracks quantitative,coding
uv run python -m econ_eval --date <date> report --models claude-fable-5-1,gpt-6-astra
# the 2026-09-15 run as launched (3 shards per CLI model, 2 for DeepSeek)
scripts/run_2026_09_15.sh
# regrade every judge row after changing judges (16 workers by default)
REGRADE_WORKERS=16 uv run python scripts/regrade_judge.py results/transcripts-*.jsonl
```

The runner is resumable and keyed on (task, model, sample index): rerunning
fills only what is missing. Scored rows go to `results/scores.sqlite` (tracked
in git), transcripts to `results/transcripts-*.jsonl` (gitignored, backed up to
Google Drive by `backup.sh`).

Running one process per model in parallel is safe; SQLite is opened with
`busy_timeout=60000`. Sixteen concurrent `claude` CLI calls are also fine:
measured by wall clock, the judge regrade ran 402 rows in 208s at 16 workers
(116 rows/min) against 98 rows in 231s at 3 workers (25.5 rows/min). That is
4.6x for 5.3x the workers, so scaling is sublinear and per-call CLI startup
dominates. Note that the CLI reports credit exhaustion as either exit 1 with
empty stderr or exit 0 with an `api_error` envelope, and the first form is easy
to misread as a concurrency fault. The tell is that a credit wall fails every
retry instantly with zero rows completed.

## What this benchmark cannot yet tell you

Coding is saturated and quantitative is close, so most of the ranking rests on
two judged tracks and a single arithmetic task. Concretely:

- **The objective tasks are too easy.** They were built to be verifiable
  against primary data, and verifiable correlated with easy. The one task that
  separates the field does it by removing scaffolding, not by adding
  difficulty.
- **The judged tracks carry the ranking, and the judge is related to one
  contestant.** A neutral judge with sufficient quota would strengthen every
  subjective conclusion here.
- **20 tasks is a coarse sign test.** Five ties with Opus on Leaderboard A (and
  seven ties with Astra on Leaderboard B) mean "not proven worse", not "proven
  equal".

The next tasks worth adding follow the RCA pattern: multi-step chains where an
early unit error propagates, netting and aggregation traps, questions whose
correct answer is "the data does not support this", and more Bangla work, since
that is where the spread is widest and where the English scores are actively
misleading.

## Adding tasks

One YAML per task in `tasks/`. Required: `id`, `track`, `prompt`, `grader`,
`source`. The loader validates track and grader type and rejects a task with no
source. Quantitative references come from `scripts/build_references.py` against
primary data, never from a model and never from memory. See
[`docs/CODEBASE_LEDGER.md`](docs/CODEBASE_LEDGER.md) for conventions and known quirks, and
[`docs/superpowers/specs/2026-06-22-econ-eval-design.md`](docs/superpowers/specs/2026-06-22-econ-eval-design.md) for the original design.

## Citation

```bibtex
@misc{econeval2026,
  author = {Hossen, Md Deluair},
  title  = {econ-eval: an economist's benchmark for cheap and frontier LLMs},
  year   = {2026},
  url    = {https://github.com/deluair/econ-eval}
}
```
