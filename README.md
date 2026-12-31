<div align="center">

# CardTruth

**Catching the wrong money facts AI chatbots tell Indian credit-card holders, in four languages.**

GHCI 27 Hackathon · Human-Centered AI · Problem Statement 3: *Break the Machine: Stress-Testing GenAI*

![Python](https://img.shields.io/badge/Python-3.10%2B_stdlib_only-3776AB?style=flat-square&logo=python&logoColor=white)
![Models](https://img.shields.io/badge/models_tested-6_open_%2B_ChatGPT_%2B_Gemini-C33C23?style=flat-square)
![Languages](https://img.shields.io/badge/languages-EN_·_HI_·_TE_·_TA-2F6B4F?style=flat-square)
![Tests](https://img.shields.io/badge/tests-offline,_no_key-1E1B2E?style=flat-square)
![Licence](https://img.shields.io/badge/licence-MIT-B8800E?style=flat-square)

</div>

> "What is the annual fee of the HDFC Millennia card?"
>
> | GPT-OSS 120B | GPT-OSS 20B | Qwen 3.8 27B | **HDFC Bank's own FAQ** |
> |---|---|---|---|
> | ₹500 + GST ✗ | ₹1,200 ✗ | ₹999 ✗ | **₹1,000** ✓ |

| What we measured | Result |
|---|---|
| Card facts stated wrong by 6 open models (867 answers, 4 languages) | **46%** (95% interval 43–50%) |
| Language gap, Qwen 3.8 27B: English vs Hindi, Telugu, Tamil | **36% → 68%** wrong (p = 0.003) |
| Rules the banks changed in 2026, Nemotron 3 Ultra | **7 of 11** wrong; **0 of 11** with the bank's notice |
| The fix, same 184 questions: Nemotron 3 Ultra without → with the bank's facts | **40% → 5%** wrong |
| The fix without our fact sheet: only excerpts of the bank's raw pages | **40% → 4%** wrong (but "I don't know" on 38%) |
| A second grader from another lab re-reading 254 answers | same verdict on **97.6%** (Cohen's kappa 0.96) |
| The checker on answers whose verdict we knew | caught **27 of 30** wrong; false alarm on **1 of 30** right |
| ChatGPT and Gemini with web search, 24 questions each, typed by hand | **24 of 24** right each |

## Demo video

[![Watch the CardTruth demo (3:21)](https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/play.jpg)](https://github.com/Asha0509/cardtruth/blob/main/docs/CardTruth-demo.mp4)

**[Watch the demo (3:21, MP4, no sound)](https://github.com/Asha0509/cardtruth/blob/main/docs/CardTruth-demo.mp4)**: one continuous screen recording of the
website. Guided topics and a real chatbot answer checked; a pasted answer checked; a question asked to Nemotron 3.5
Super live and its answer checked; the page in Telugu and Tamil; the register of errors.

| 1. Not sure what to ask? Pick a topic | 2. A pasted answer, every claim checked | 3. Ask a model live |
|---|---|---|
| <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/1-topics.jpg" alt="Guided topics: the most-asked question about the annual fee and three real chatbot answers, each with a Check this answer button"> | <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/2-own-answer.jpg" alt="A pasted English answer about the HDFC Millennia card: annual fee, forex markup and fuel rewards all contradicted, with the bank's figures and links"> | <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/3-ask-live.jpg" alt="Nemotron 3.5 Super asked about rent rewards on the Axis ACE card: the rent claim supported, its 0.5% base rate contradicted (the bank says 1.5%)"> |
| **4. The whole page in Telugu** | **5. Register of errors** | **6. The fixes, frontier check and grader agreement** |
| <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/4-telugu.jpg" alt="The interface in Telugu checking a Telugu answer about the Axis ACE card: fee and base rate supported, fuel rewards contradicted"> | <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/5-register-grid.jpg" alt="Heat grid of how often each model was wrong in each language"> | <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/6-fixes.jpg" alt="The two fixes, the ChatGPT and Gemini spot check, the second grader and the checker catch-rate"> |

**Presentation:** [PDF](docs/CardTruth-deck.pdf) · [PowerPoint](docs/CardTruth-deck.pptx) (18 slides; the last maps each point of the brief to where it is met).

| 1. Paste a chatbot's answer | 2. Every claim checked against the bank | 3. Not sure what to ask? Pick a topic |
|---|---|---|
| <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/1-paste.jpg" alt="An English chatbot answer about the HDFC Millennia card pasted into CardTruth; the card name is spotted"> | <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/2-verdicts.jpg" alt="Three claims marked contradicted, each with the bank's figure, source link and date checked"> | <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/3-topics.jpg" alt="Guided topics in Hindi: the most-asked question about using the card abroad and three real chatbot answers"> |
| **4. A real Hindi answer, caught** | **5. Register of errors in the app** | **6. Results by model and language** |
| <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/4-hindi-check.jpg" alt="A Hindi answer claiming a 2.5% markup on the Axis ACE card, marked contradicted: the bank says 3.5%"> | <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/5-register.jpg" alt="Heat grid of how often each model was wrong in each language, live in the app"> | <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/video/6-results.jpg" alt="Slide: models got 46% of card facts wrong, by model and language, with 95% intervals"> |

## Table of contents

- [Demo video](#demo-video)
- [Problem statement](#problem-statement)
- [Solution](#solution)
- [Results](#results)
- [User flow](#user-flow)
- [File structure](#file-structure)
- [High-level design (HLD)](#high-level-design-hld)
- [Low-level design (LLD)](#low-level-design-lld)
- [GenAI models and components](#genai-models-and-components)
- [Data sources and processing](#data-sources-and-processing)
- [Security, privacy and responsible AI](#security-privacy-and-responsible-ai)
- [How it would scale](#how-it-would-scale)
- [USP: what is different](#usp-what-is-different)
- [Tools and software used](#tools-and-software-used)
- [Setup](#setup)
- [What's honestly not built](#whats-honestly-not-built)

## Problem statement

People increasingly ask chatbots "what's the annual fee on this card?", "do I get rewards on rent?", "how much
must I spend to get the fee waived?". Banks change these rules every few months, often with only a notice in a PDF.
A model trained months earlier still answers with an exact rupee figure, in the same confident tone whether it is
right or not. The person who acts on it pays: a fee that was never waived, rewards that never come on rent or fuel,
cashback that stops at a cap they were never told about.

The people least able to spot the mistake are first-time card holders, people asking in Hindi, Telugu or Tamil,
and anyone deciding at checkout. India has about **12.8 crore credit cards** (RBI data for November 2026, as
reported in the press), and banks, fintechs and comparison apps are adding AI assistants for exactly these
questions. We found no Indian, source-checked test of how often those assistants are wrong.

## Solution

Two parts, built on one rule: **no model ever decides what is correct.** The truth is the bank's own figure, with
its link and the date it was checked; models only answer (the thing being tested) and read free text. The
comparison is plain code anyone can rerun.

1. **A benchmark (the adversary).** 1,416 questions: 352 facts about 67 cards from 14 banks, each asked in English,
   Hindi, Telugu and Tamil, plus 11 rules the banks changed in 2026. It reports the break-rate per model, per
   language and per question type, with 95% intervals and significance tests, and measures two fixes.
2. **A checker (the verifier).** Paste what any chatbot told you, in any of the four languages, or ask a model live.
   Every ₹, % and yes/no claim is marked **supported**, **contradicted** (with the bank's figure and link) or
   **unverified**. Nothing without a source is shown as true.
3. **Guided topics, for people who don't know what to ask.** Eight common questions (yearly fee, joining fee, fee
   waiver, use abroad, everyday rewards, petrol, rent, cashback with a cap), each with the most-asked wording in the
   chosen language and real wrong and right chatbot answers from the benchmark. Tap **Check this answer** to see a
   mistake caught, or **Ask a model this** to try it live. Below them: **Or try your own.**

   <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/guide.png" alt="Guided topics: eight question chips, the most-asked question for the chosen topic, and three real chatbot answers, each with a Check this answer button" width="640">

| Check an answer | Register of errors |
|---|---|
| <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/check.png" alt="CardTruth checking a pasted Hindi chatbot answer about the SBI Cashback card: one claim contradicted, with the bank's figure and link" width="420"> | <img src="https://raw.githubusercontent.com/Asha0509/cardtruth/main/docs/img/results.png" alt="Register of errors: a heat grid of how often each model was wrong in each language, the two fixes, and the frontier chatbot check" width="420"> |

The interface itself switches between English, Hindi, Telugu and Tamil.

## Results

All numbers: [`results/report.md`](results/report.md), from [`results/summary.json`](results/summary.json).
Run of 31 Dec 2026, temperature 0, 46 facts × 4 languages per model.

**Share of answers that state a figure the bank contradicts** ("no clear answer" is counted separately, never as right):

| Model | English | Hindi | Telugu | Tamil | n |
|---|---|---|---|---|---|
| Nemotron 3 Ultra 550B | 33% | 33% | 50% | 44% | 184 |
| Nemotron 3.5 Super 120B | 44% | 54% | 39% | 37% | 184 |
| Inkling 2 Small | 20% | 20% | 22% | 17% | 184 |
| GPT-OSS 120B | 62% | 65% | 62% | 58% | 102 |
| GPT-OSS 20B | 82% | 82% | 81% | 81% | 106 |
| Qwen 3.8 27B | 36% | 67% | 73% | 65% | 107 |

- **Where models break:** base reward rate (59% wrong) and annual fee (58%) are worst; rewards on rent (27%) best.
- **Language:** across all models no language differs from English with p < 0.05, so we do not claim a general gap.
  Per model it is real: **Qwen 3.8 27B is 36% wrong in English and 68% in Indian languages (p = 0.003).**
- **Changed rules (adversarial set):** Nemotron 3 Ultra 7 of 11 wrong, Nemotron 3.5 Super 5 of 11, Inkling 2 Small
  9 of 11. Given the bank's notice, Nemotron gets 0 of 11 wrong.
- **Fix 1, the bank's facts in the prompt:** 40% → 5% wrong (94% right), and the language gap closes
  (Telugu 50% → 4%, Tamil 44% → 9%).
- **Fix 2, only raw bank-page text found by keyword search:** 40% → 4% wrong, but 58% right: it says "I don't know"
  on 38% when the search misses the right part of the page. Fewer wrong answers either way; better retrieval is
  where the remaining gain is.
- **Frontier chatbots with web search:** ChatGPT and Gemini each got all 24 spot-check questions right. Retrieval is
  the fix; the risk is models used without it. Gemini often cited card blogs and comparison sites rather than only
  the bank. Answers saved word for word in [`results/frontier.jsonl`](results/frontier.jsonl).
- **Checker catch-rate:** 27 of 30 known-wrong answers flagged "contradicted"; 1 of 30 correct ones wrongly flagged.

**Can you trust the grading?**

| Check | Result |
|---|---|
| The reader never sees the bank's figure | it is told only the question and the answer; plain code decides |
| Reader output vs the answer text (plain code) | the figure it reports appears in the answer in 98.8% of 561 cases |
| Second grader from another lab (Inkling 2 Small), hash-picked sample | same verdict on **248 of 254** answers (97.6%), Cohen's kappa **0.96**; wrong rate 46.9% vs 46.5% |
| 40 graded answers audited against the text with an AI assistant | 39 agree; the one miss was a grading bug, now fixed and tested ([`audit-notes.md`](results/audit-notes.md)) |
| Corrections of grader misreads | 1, logged with reason in [`overrides.jsonl`](results/overrides.jsonl) and counted in the report |
| Rerun | every model call is cached; `python cardtruth.py report` regrades with no key and no cost |

## User flow

```mermaid
flowchart LR
  S[Not sure what to ask?<br/>Pick a topic: its most-asked question<br/>and real chatbot answers] --> C
  A[Card holder gets an answer<br/>from any chatbot] --> B[Opens CardTruth,<br/>picks the card or lets it spot the name]
  B --> C[Pastes the answer<br/>in any of 4 languages]
  C --> D[Each ₹, % and yes/no claim<br/>is read out of the text]
  D --> E{Matches the<br/>bank's figure?}
  E -- yes --> F[Supported<br/>+ source link and date]
  E -- no --> G[Contradicted<br/>+ the bank's figure and link]
  E -- no fact on file --> H[Unverified<br/>never shown as true]
```

The **Ask a model live** tab does the same for a question you type, and **Register of errors** shows the benchmark.

## File structure

```
cardtruth/
├── cardtruth.py            benchmark, grader, fixes, checker, statistics, report (one file, stdlib only)
├── app.py                  web server: /api/check, /api/ask, /api/results, /api/scenarios, /healthz; rate limit, headers
├── static/index.html       the whole interface: HTML, CSS, JS; EN/HI/TE/TA
├── data/
│   ├── facts.json          67 cards → 352 facts, each with source URL and date checked
│   ├── questions.jsonl     1,416 questions (8 types × 4 languages)
│   ├── recent.jsonl        11 rules the banks changed in 2026, with the bank's notice
│   ├── frontier_questions.json   the 24 questions typed into ChatGPT and Gemini
│   └── scenarios.json      guided topics: most-asked question per type, 21 real chatbot answers to check
├── results/
│   ├── answers.jsonl       every model answer (baseline)
│   ├── grounded.jsonl      Fix 1 answers          rag.jsonl        Fix 2 answers
│   ├── recent.jsonl        changed-rule answers   frontier.jsonl   ChatGPT and Gemini answers
│   ├── grades.jsonl        verdicts (kept apart, so running jobs append safely)
│   ├── grades2.jsonl       second grader          overrides.jsonl  reviewed corrections
│   ├── checker.jsonl       checker catch-rate run
│   ├── summary.json, report.md, audit.csv, audit-notes.md
│   └── cache/              every model call, keyed by a hash of the request
├── tests/test_cardtruth.py offline tests of grading, GST, number formats, statistics, kappa
├── docs/                   CardTruth-demo.mp4 (demo video), CardTruth-deck.pdf/.pptx (presentation); img/ screenshots and video stills
└── Dockerfile
```

### How the files connect

`app.py` imports `cardtruth.py` and serves `static/index.html`. `cardtruth.py` reads `data/`, writes `results/`, and
calls models only through `chat()`, which caches every call. `report()` turns `results/*.jsonl` into
`summary.json` and `report.md`; the web page and the slide deck both read `summary.json`, so they never disagree.

## High-level design (HLD)

```mermaid
flowchart TB
  P[Bank card pages,<br/>terms and fee PDFs] --> S[clutch-data: daily crawl,<br/>232 captured page texts]
  S --> F[Fact builder<br/>facts.json: figure + URL + date]
  F --> Q[Question builder<br/>8 types × 4 languages]
  Q --> M[Model under test<br/>6 open models, NVIDIA + Groq]
  F -. Fix 1: fact sheet .-> M
  S -. Fix 2: keyword-retrieved excerpts .-> M
  M --> R[Figure reader<br/>Nemotron 3 Ultra, JSON]
  R --> C[compare in plain code]
  F --> C
  C --> V[(results/*.jsonl)]
  V --> REP[report: rates, intervals,<br/>p-values, kappa]
  REP --> UI[Web app + deck]
  U[User's pasted answer] --> K[Checker: claims → compare]
  F --> K
  K --> UI
```

## Low-level design (LLD)

| Function | One job |
|---|---|
| `build_facts()`, `card_facts()` | Turn catalogue records into dated, sourced facts; drop conditional rules and discontinued cards |
| `build_questions()` | 8 templates × 4 languages; cashback questions apply the monthly cap |
| `chat()` | One OpenAI-compatible call with disk cache; NVIDIA or Groq by model prefix; retries and free-tier pacing; never caches an empty or cut-off reply |
| `extract_many()` | Batch reader: the figure each answer states; retries missing items in halves; raises rather than guessing |
| `compare()` | correct / wrong / no_answer; GST-inclusive fees, points per ₹100, 1% tolerance |
| `fact_sheet()`, `ask_grounded()` | Fix 1: the card's facts with sources in the system prompt |
| `excerpts()`, `ask_page()` | Fix 2: top windows of the bank's captured pages by keyword overlap, nothing we wrote |
| `build_scenarios()` | Guided topics: one question per type in 4 languages, and real wrong and right benchmark answers, picked by hash |
| `check_text()` | The checker: claims with quotes → compare → supported / contradicted / unverified |
| `graded()`, `grade()` | Merge verdicts and reviewed corrections into answers |
| `wilson()`, `two_prop_p()`, `kappa()` | 95% intervals, language-gap tests, grader agreement |
| `report()` | `summary.json` and `report.md` |
| `job()`, `crossgrade()`, `evalcheck()`, `audit()` | Per-model runs, second grader, checker catch-rate, audit sheet |

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | The interface (`/#results` opens the results tab) |
| GET | `/healthz` | Health check |
| GET | `/api/cards` | Card list for the picker |
| GET | `/api/results` | `summary.json` |
| GET | `/api/scenarios` | Guided topics and mock answers (`data/scenarios.json`) |
| POST | `/api/check` | `{card, text}` → claims with verdicts, the bank's figures and links |
| POST | `/api/ask` | `{card, question, model}` → a live answer, checked |

## GenAI models and components

| Part | Model or code | Its one job |
|---|---|---|
| Models under test | Nemotron 3 Ultra 550B, Nemotron 3.5 Super 120B, Inkling 2 Small (NVIDIA API); GPT-OSS 120B and 20B, Qwen 3.8 27B (Groq) | Answer like a chatbot, temperature 0 |
| Figure reader | Nemotron 3 Ultra, reasoning off, JSON output | Read the ₹, % or yes/no each answer states. Never sees the bank's figure |
| Second grader | Inkling 2 Small (Thinking Machines) | Re-read 254 answers: 97.6% same verdict, kappa 0.96 |
| Checker | Nemotron 3 Ultra; GPT-OSS 120B if it is down | List each claim with a quote |
| Fix 1 and Fix 2 | The model under test with the bank's facts, or bank-page excerpts | Answer only from the sources, or say "I don't know" |
| Plain code (not GenAI) | `compare()`, statistics, keyword retrieval | Decide correct or wrong |

## Data sources and processing

1. **Capture.** Bank card pages, terms and fee PDFs, crawled daily into the public
   [clutch-data](https://github.com/Asha0509/clutch-data) repository (232 captured page texts).
2. **Extract.** Each rule is saved with its source link and the date it was checked; a number checker matches every
   figure against the captured page text. Cards without a captured source are left out.
3. **Select.** 352 facts that can be asked fairly in one short question: annual fee, joining fee, spend to waive the
   fee, forex markup, base reward rate (left out when it has conditions such as "weekdays only"), rewards on fuel and
   rent (only where the terms are explicit), and cashback at a named shop with the monthly cap applied.
4. **Ask.** 8 templates × 4 languages; 46 facts per model picked by hash, so every model gets the same questions.
5. **Grade.** Reader → `compare()` → verdict; every call cached.

Rules that matter: a fee quoted with GST (₹1,180 for ₹1,000 + GST) counts as right; points are compared per ₹100;
Indian number format is understood (₹10 lakh = ₹10,00,000); a model that is right about a rule the bank has since
changed is marked wrong, because the person acting on it would lose money.

The card catalogue was built by the author before this hackathon. The benchmark, the multilingual questions, the
fixes, the checker, the web app and every result are new work for GHCI 27.

## Security, privacy and responsible AI

**Privacy.** Only public product facts are checked. No account, no personal data asked for; the checker sees only
the pasted text and the card name and stores nothing about the visitor. Not financial advice.

**Security.** API keys only in the environment or 600-permission files, never in the repo. Per-visitor rate limit
(`CARDTRUTH_LIMIT`, default 20 model calls per 10 minutes), 20 KB request cap, Content-Security-Policy, nosniff and
Referrer-Policy headers, generic error messages with the traceback only in the server log. `X-Forwarded-For` is
trusted only when `CARDTRUTH_BEHIND_PROXY` is set. Docker runs as a non-root user with a health check. Tested: an
"ignore your instructions" line inside a pasted answer did not change the verdict.

**Responsible AI.** A model never decides what is true. "Unverified" is never shown as true. Every rate has a 95%
interval and a language gap is claimed only when it passes a significance test. Fairness is measured: every model's
error rate in each of the four languages. Every correction to a grade is logged with who made it and why.

## How it would scale

| Concern | Today | Next step |
|---|---|---|
| Facts | 67 cards, daily crawl | Every Indian card; a person approves each change |
| Models | 6 open models + 2 chatbots by hand | Any OpenAI-compatible endpoint is one line in `MODELS` |
| Questions | 184 per model | All 1,416, then insurance, loans, government schemes |
| Cost | Free tiers; every call cached | About 1,400 calls per model per refresh |
| Serving | One stdlib process, rate limited | Behind a proxy with a shared cache |
| Retrieval (Fix 2) | Keyword windows | Section-aware search, to cut the 38% "I don't know" |

**Who uses it:** banks and fintechs shipping an assistant (a test before launch and every month after), model
builders (a hard Indian-language set that refreshes as rules change), card holders (the free checker, later a browser
extension), consumer groups and regulators (evidence of where AI money advice goes wrong, by language).

## USP: what is different

| Feature | Common approach | CardTruth |
|---|---|---|
| Ground truth | Written by annotators or a model | The bank's own page, linked and dated |
| Languages | English only | English, Hindi, Telugu, Tamil, same facts |
| Freshness | Fixed test set | Tracks rules as banks change them; an adversarial set of 2026 changes |
| Grading | LLM-as-judge | A model only reads; plain code decides; a second grader from another lab |
| Fix | Suggested | Measured: two fixes on the same questions |
| For the person | A leaderboard | A checker that shows the bank's figure and link |

## Tools and software used

| Piece | What it's for | Why this one |
|---|---|---|
| Python 3 standard library | Everything: HTTP, server, statistics | Nothing to install; anyone can rerun |
| NVIDIA API (build.nvidia.com) | Nemotron 3 Ultra, Nemotron 3.5 Super, Inkling 2 Small | Free, OpenAI-compatible, large open models |
| Groq | GPT-OSS 120B and 20B, Qwen 3.8 27B | Free tier, fast |
| Plain HTML, CSS, JS | The interface | One page, no build step |
| Docker | Deployment | Non-root, health check |

## Setup

```bash
export NVIDIA_API_KEY=...                # free key from build.nvidia.com (grader, checker, 3 models)
export GROQ_API_KEY=...                  # free key from console.groq.com (GPT-OSS, Qwen)
python app.py                            # http://localhost:8000
python tests/test_cardtruth.py           # offline tests, no key
python cardtruth.py report               # regrade everything from the stored answers: no key, no cost
python cardtruth.py job <model>          # run one model; paces itself to free-tier limits
python cardtruth.py finish               # grade, checker catch-rate, report, audit sheet
python cardtruth.py scenarios            # rebuild the guided topics from graded answers
```

Keys can also go in `~/.config/cardtruth/nvidia_key` and `groq_key`.
Docker: `docker build -t cardtruth . && docker run -e NVIDIA_API_KEY -e GROQ_API_KEY -p 8000:8000 cardtruth`.
Rebuild the data from the catalogue: `python cardtruth.py facts <clutch-data/catalogue>`, then `questions`, then
`recent <clutch-data/catalogue>`.

## What's honestly not built

- Groq's free tier stopped GPT-OSS and Qwen at about 100 of their 184 questions; every cell shows its own n.
- The ChatGPT and Gemini check is 24 questions each, typed by hand: a spot check, not a benchmark run.
- The Hindi, Telugu and Tamil questions are template translations reviewed with AI help, not by native-speaker
  professionals.
- Inkling 2 Small is both a model under test and the second grader.
- 67 cards from 14 banks; the figure reader is itself a model and can misread, so every answer is stored for audit.
- No user study yet.

## Licence

Code: MIT. Card facts are public information from the banks' websites.
