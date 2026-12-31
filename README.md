# CardTruth

**Catching the wrong money facts AI chatbots tell Indian credit-card holders.**
GHCI 27 Hackathon · Human-Centered AI · Problem Statement 3.

More and more people ask chatbots things like "what's the annual fee on this card?" or "do I get rewards on rent?".
Banks change these rules every few months, and models answer with old or made-up figures, sounding just as sure.
Whoever acts on a wrong answer pays for it, and people asking in their own language are the least likely to notice.

CardTruth does two things:

1. **A benchmark.** It asks AI models 1,416 card questions: 352 facts about 67 cards, each asked in English, Hindi,
   Telugu and Tamil. Every expected answer comes from the bank's own page or terms PDF, with its link and the date it
   was checked. **No model decides what is correct.**
2. **A checker for any answer.** Paste what a chatbot told you, or ask a model live. CardTruth pulls out every ₹, %
   and yes/no claim and marks each one **supported**, **contradicted** (with the bank's figure and link) or
   **unverified**.

## How it works

```
 bank pages / terms PDFs ──► data/facts.json  (figure + source URL + date checked)
                                   │
              ┌────────────────────┴───────────────────┐
              ▼                                        ▼
   question templates × 4 languages            user's pasted answer
              │                                        │
     model under test answers               GenAI extracts each claim
              │                                        │
   GenAI reads the stated figure ─────► plain-code comparison with the bank's figure
                                                       │
                              correct / wrong / no answer  ·  supported / contradicted / unverified
```

GenAI does two jobs: it is **the thing being tested**, and it **reads free text** (any of the four languages) to pull
out the figure the answer states. The verdict itself is a plain comparison in code (`compare()`), so it can be checked
and rerun by anyone.

- **Models:** open models served by [Groq](https://groq.com): GPT-OSS 120B, GPT-OSS 20B and Qwen 3.8 27B. GPT-OSS 120B also reads the figures.
- **Code:** Python standard library only. No packages to install.
- **Reproducible:** every model call is stored in `results/cache/`, so rerunning gives the same answers for free.
- **Checked truth:** every card figure was matched against the bank's captured page or PDF text by the catalogue's
  number checker; cards without a captured source are left out.

## What it measures

- **Break-rate:** how often each model states a card figure that differs from the bank's own, by model, language and
  question type, with 95% intervals. A language gap is claimed only if it passes a significance test (p < 0.05).
- **Stale knowledge (adversary):** 11 rules the banks changed in 2026 (`data/recent.jsonl`, each with the bank's
  notice), which a model trained earlier cannot know.
- **The fix:** the same questions asked again with the bank's facts for that card in the prompt; error rate before vs
  after (Nemotron 3 Ultra, all 184 questions in four languages).
- **Catch-rate:** the checker is fed benchmark answers whose verdict is already known: how many wrong answers it flags,
  and how many correct ones it wrongly flags.
- **Checks on the grader:** the figure the model-based reader reports must appear in the answer text (plain code), and
  40 graded answers were audited against the answer text with an AI assistant (`results/audit.csv`,
  `results/audit-notes.md`): 39 agree, and the one miss was a grading bug, now fixed and tested.

## Run it

```bash
export GROQ_API_KEY=...                  # free key from console.groq.com (GPT-OSS, Qwen)
export NVIDIA_API_KEY=...                # free key from build.nvidia.com (Nemotron: grader, checker, model)
python app.py                            # demo at http://localhost:8000
python cardtruth.py job openai/gpt-oss-120b   # one process per model; paces itself to free-tier limits
python cardtruth.py finish               # grade, checker catch-rate, report, audit sheet
python cardtruth.py report               # regrade from the stored answers: no key, no cost
python tests/test_cardtruth.py           # offline tests of the grading logic
```

Keys can also go in `~/.config/cardtruth/groq_key` and `nvidia_key`.

Deploy: `docker build -t cardtruth . && docker run -e GROQ_API_KEY -e NVIDIA_API_KEY -p 8000:8000 cardtruth`.
The server has a per-visitor limit (`CARDTRUTH_LIMIT`, default 20 model calls per 10 minutes), `/healthz`, security
headers, and falls back to the other provider if the grader's is down. Set `CARDTRUTH_BEHIND_PROXY=1` only behind a
proxy you run.

Rebuilding the data: `python cardtruth.py facts <clutch-data/catalogue>`, `python cardtruth.py questions`,
`python cardtruth.py recent <clutch-data/catalogue>`.

## Results

Full numbers: [`results/report.md`](results/report.md). Run of 31 Dec 2026, 489 graded answers:

| | English | Hindi | Telugu | Tamil |
|---|---|---|---|---|
| Nemotron 3 Ultra (n=46 each) | 33% wrong | 33% | 50% | 44% |
| GPT-OSS 120B (n≈25) | 62% | 65% | 62% | 58% |
| GPT-OSS 20B (n≈25) | 81% | 81% | 80% | 83% |
| Qwen 3.8 27B (n≈25) | 35% | 65% | 72% | 68% |

- All models: 57% wrong (53–61%). Telugu is worse than English (63% vs 49%, p = 0.03).
- The fix: Nemotron with the bank's facts in the prompt goes from 40% to 5% wrong, and the language gap closes
  (Telugu 50% → 4%). On 11 rules changed in 2026: 7 of 11 wrong, 0 of 11 with the bank's notice.
- The checker flagged 27 of 30 wrong answers, and 1 of 30 correct ones.
- Groq's free tier stopped GPT-OSS and Qwen at about 100 of their 184 questions; every cell shows its own n and interval.

## What counts as a fact

Only what the bank states, and only where it can be asked fairly in one short question:
- annual fee, joining fee, spend needed to waive the fee, forex markup;
- base reward rate (left out when it comes with conditions, such as "on weekdays" or "offline only");
- rewards on fuel and rent (yes/no, only where the bank's terms are explicit);
- cashback on one purchase at a named shop, with the monthly cap applied.

Discontinued cards are left out. Facts carry the date they were checked. A model that is right about a rule the bank
has since changed is still marked wrong, because the person acting on it would lose money.

## Where the data comes from

`data/facts.json` is built from the author's public Indian credit-card catalogue
([clutch-data](https://github.com/Asha0509/clutch-data)), which was made before this hackathon. Each fact links to the
bank's own page. The benchmark, the multilingual questions, the checker, the demo and the results are new work for
GHCI 27.

## Limits

- 67 cards from 14 banks; mostly the cards the team holds.
- The Hindi, Telugu and Tamil questions are template translations reviewed with AI help, not by professional translators.
- The figure-reading step is itself a model, so it can misread an answer. Every stored answer is in
  `results/answers.jsonl` for anyone to audit.
- This is not financial advice.

## Licence

Code: MIT. Card facts are public information from the banks' websites.
