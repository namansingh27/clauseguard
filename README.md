# ClauseGuard: AI Contract Review Agent

**BIA 667A course project · Naman Singh · Stevens Institute of Technology**

ClauseGuard reads a commercial contract, finds 13 high-risk clause types, checks each one against a law firm playbook, and produces a red / amber / green risk report and a partner-ready memo. Every finding quotes the contract word for word, and a grounding check rejects any quote that is not actually in the document. A lawyer accepts, edits or rejects each finding.

> AI does the first read. The lawyer makes every call.

---

## What it does

1. **Upload** a contract (PDF, DOCX or TXT)
2. **Find** key clauses: liability caps, auto-renewal, termination rights, non-compete, governing law and more
3. **Verify** every quote against the source text (no hallucinated findings)
4. **Extract** the facts that matter: cap amount, notice days, jurisdiction, duration
5. **Score** each clause with deterministic playbook rules (red / amber / green)
6. **Flag missing** clauses (for example, no liability cap or no insurance requirement)
7. **Review**: the lawyer accepts, edits or rejects each finding (saved to DuckDB)
8. **Export** a Word or Markdown memo, and **ask** grounded questions about the contract

## How it works

```mermaid
flowchart LR
    A[Contract PDF / DOCX / TXT] --> B[Split into paragraphs<br/>with page + char offsets]
    B --> C{Clause engine}
    C -->|offline| C1[Baseline<br/>TF-IDF + LogReg]
    C -->|deep learning| C2[Legal-BERT<br/>fine-tuned]
    C -->|LLM| C3[Claude<br/>zero / few-shot]
    C -->|production| C4[Cascade<br/>local model, Claude when unsure]
    C1 & C2 & C3 & C4 --> D[Grounding check<br/>quote must exist in contract]
    D --> E[Fact extraction<br/>rules + optional LLM]
    E --> F[Playbook rules<br/>red / amber / green]
    F --> G[Dashboard, memo,<br/>human review, Q&A]
```

**Design choices**
* **The LLM finds and extracts; plain rules decide risk.** Same contract, same rating, every time, and every rating can be explained.
* **Grounding check** (`clauseguard/grounding.py`): quotes are matched against the paragraph; anything below a 92% fuzzy match is rejected.
* **Recall first:** thresholds are tuned for F2 because a missed uncapped liability clause costs far more than a false alarm.
* **Cascade routing:** the local model handles confident paragraphs; only uncertain ones go to Claude, which cuts cost sharply.
* **Privacy option:** swap Claude for a local model through Ollama so client contracts never leave the machine.

## Data

[CUAD v1](https://github.com/TheAtticusProject/cuad) (Contract Understanding Atticus Dataset, CC BY 4.0): 510 commercial contracts from SEC EDGAR with 13,000+ clause annotations by lawyers across 41 categories. ClauseGuard uses 13 high-risk categories (see `config/clauses.yaml`).

Contracts are split into paragraphs and labeled multi-label (a paragraph gets a label when a lawyer-marked span overlaps it). **Splits are by contract**, so no contract appears in both training and test.

| Split | Contracts | Paragraphs |
|---|---:|---:|
| Train | 347 | 32,338 |
| Validation | 61 | 6,182 |
| Test (CUAD official) | 102 | 7,827 |

Only 8.4% of paragraphs contain one of the 13 clauses, so class imbalance is handled with class weights and tuned thresholds.

## Results (CUAD test set)

Macro-averaged over the 13 clause types. Contract-level recall = the engine found the clause somewhere in a contract that has it.

**Full test set (102 contracts)**

| Engine | Macro precision | Macro recall | Macro F1 | Macro F2 | Contract-level recall | Sec / contract | Cost / contract |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline (TF-IDF + LogReg) | 0.520 | 0.723 | 0.591 | 0.658 | 0.871 | 0.04 | $0 |
| Legal-BERT (fine-tuned) | 0.608 | 0.783 | 0.665 | 0.724 | 0.902 | 10.48 (CPU) | $0 |

**10-contract sample (all five engines on the same contracts)**

| Engine | Macro precision | Macro recall | Macro F1 | Macro F2 | Contract-level recall | Cost / contract | Sent to Claude |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 0.620 | 0.918 | 0.703 | 0.799 | 0.962 | $0 | – |
| Legal-BERT | 0.822 | 0.939 | 0.851 | 0.892 | 0.987 | $0 | – |
| Claude zero-shot | 0.770 | 0.806 | 0.765 | 0.782 | 0.897 | $0.059 | 100% |
| Claude few-shot | 0.870 | 0.934 | **0.893** | **0.915** | **1.000** | $0.094 | 100% |
| Cascade (Legal-BERT, Claude when unsure) | 0.880 | 0.921 | 0.883 | 0.900 | **1.000** | $0.013 | 6.0% |

Every engine had a grounded share of 1.0 (no finding dropped by the quote check). Claude: `claude-sonnet-5-5`, low effort. Compare engines only within a table: the sample was easier than the full test set, and with 1 to 9 examples per clause type, differences of a few points may not hold on more data.

Per-clause results: `reports/comparison.md`. Chart: `reports/recall_by_clause.png`.

---

## Quick start (laptop, no API key needed)

Works with Python 3.9 or newer (3.11 or 3.12 recommended). If your scikit-learn version differs from the one the included model was saved with, the baseline retrains itself once on first run (about 15 seconds, needs ClauseGuard_data.zip unzipped into the project).

```bash
cd ClauseGuard
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt

uvicorn app.api:app --reload        # then open http://localhost:8000
```

Click **Acme Cloud MSA** under "Or try a sample". The trained baseline model and the built interface are included, so nothing else is needed.

**The review workspace** (React, in `frontend/`):
* Contract on the left, shown as a page with highlighted clauses and margin flags
* Findings on the right: risk summary, filters, and for each finding the verified quote, extracted facts, "Ask for" advice, and Accept / Change level / Reject with notes
* Click a finding or a highlight and the other side scrolls to it
* **Ask the contract** tab: grounded Q&A that jumps to the source paragraph
* **Memo** tab: live preview that reflects your decisions, with Word and Markdown download
* **Connect Claude**: add an API key or switch to a local Ollama model

To rebuild data and the model from scratch:
```bash
python scripts/build_dataset.py      # downloads CUAD from GitHub, builds paragraphs.csv
python scripts/train_baseline.py     # ~15 seconds
```

**Editing the interface:** the built files in `frontend/dist` are served by FastAPI. To change the UI, install Node 18+, then:
```bash
cd frontend && npm install && npm run dev     # live reload at http://localhost:5173 (keep uvicorn running)
npm run build                                 # rebuild frontend/dist
```

**Quick analyst view:** `streamlit run app/streamlit_app.py` runs a simpler Streamlit version of the same pipeline.

### Turn on Claude

```bash
cp .env.example .env      # then paste your ANTHROPIC_API_KEY
```
Or paste the key in the app sidebar. The Claude, few-shot and cascade engines and "Ask this contract" unlock automatically. Set `ANTHROPIC_MODEL` in `.env` to the model you want to use.

### Train Legal-BERT (free GPU)

Open `notebooks/finetune_legalbert_colab.ipynb` in Google Colab, set the runtime to T4 GPU, upload `ClauseGuard_code.zip`, and run all cells (about 30 minutes). Unzip the downloaded `legalbert_model.zip` into `models/` so you have `models/legalbert/config.json`.

### Run the full comparison for the report

```bash
python scripts/evaluate.py --engines baseline legalbert llm_zero_shot llm_few_shot cascade --llm_contracts 10
```
LLM engines run on 10 random test contracts to control cost (about 75 paragraphs each). All engines are also scored on that same sample, so the comparison is fair. Results go to `reports/`.

### Other ways to use it

```bash
python scripts/review.py "sample_contracts/DEMO Acme Cloud MSA.pdf" --out memo.docx   # CLI
# REST API docs: http://localhost:8000/docs while uvicorn is running
python -m pytest -q                                                                  # tests
```

## Project structure

```
ClauseGuard/
├── frontend/                 # React review workspace (Vite); built copy in frontend/dist
│   └── src/                  # App, Intake, DocumentPane, ReviewPane, SettingsDialog, styles.css
├── app/
│   ├── api.py                # FastAPI: /api/review, /api/memo, /api/ask, /api/feedback + serves the UI
│   └── streamlit_app.py      # simpler Streamlit view of the same pipeline
├── clauseguard/
│   ├── segment.py            # PDF/DOCX/TXT loading, paragraph splitting with offsets + pages
│   ├── data_prep.py          # CUAD -> multi-label paragraph dataset, contract-level split
│   ├── engines/
│   │   ├── baseline.py       # TF-IDF + logistic regression, F2-tuned thresholds
│   │   ├── legalbert.py      # fine-tuned Legal-BERT inference
│   │   ├── llm.py            # Claude zero-shot / few-shot classification with verbatim quotes
│   │   ├── retriever.py      # few-shot example retrieval (TF-IDF or Voyage voyage-law-2)
│   │   └── cascade.py        # local model first, LLM when unsure
│   ├── grounding.py          # quote verification (anti-hallucination)
│   ├── extract.py            # fact extraction: rules + optional LLM
│   ├── playbook.py           # deterministic red/amber/green rules + missing clause checks
│   ├── pipeline.py           # end-to-end review
│   ├── memo.py               # Markdown / Word memo
│   ├── qa.py                 # grounded "ask this contract"
│   ├── feedback.py           # lawyer decisions -> DuckDB
│   └── llm_client.py         # Anthropic or Ollama, token + cost tracking
├── config/
│   ├── clauses.yaml          # the 13 clause types, definitions, why they matter
│   └── playbook.yaml         # sample firm playbook (editable)
├── scripts/                  # build_dataset, train_baseline, train_legalbert, evaluate, review, make_demo_pdf
├── notebooks/finetune_legalbert_colab.ipynb
├── models/baseline_tfidf.npz/.json  # portable arrays, load on any scikit-learn version
├── reports/                  # evaluation outputs
├── sample_contracts/         # 5 CUAD test contracts + 1 fictional demo PDF
├── docs/Project_Report_Draft.md
└── tests/test_core.py
```

## Limitations

* CUAD contracts come from public company SEC filings (mostly partnership, licensing, distribution and supply deals). There are no NDAs, employment agreements or consumer contracts.
* The playbook is a **sample** for demonstration. A real firm's lawyers would write and approve it.
* Rule-based fact extraction handles common wording only; the LLM extractor covers unusual phrasing.
* Rules do not yet know which party a clause binds (client or counterparty); the lawyer confirms this during review.
* This is a research prototype, **not legal advice**.

## References

* Hendrycks, D., Burns, C., Chen, A., & Ball, S. (2021). *CUAD: An Expert-Annotated NLP Dataset for Legal Contract Review.* NeurIPS Datasets and Benchmarks.
* Chalkidis, I., et al. (2020). *LEGAL-BERT: The Muppets straight out of Law School.* Findings of EMNLP.
* American Bar Association (2024). *Formal Opinion 512: Generative Artificial Intelligence Tools.*
* *Mata v. Avianca, Inc.*, No. 22-cv-1461 (S.D.N.Y. 2023).
