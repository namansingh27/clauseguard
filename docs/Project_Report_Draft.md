# ClauseGuard: An AI Agent for First-Pass Contract Review

**BIA 667A Course Project · Naman Singh · Stevens Institute of Technology**

> Draft. Sections marked **[TO FILL]** need numbers from the Legal-BERT (Colab) and Claude runs: `python scripts/evaluate.py --engines baseline legalbert llm_zero_shot llm_few_shot cascade --llm_contracts 10`

---

## 1. Problem

Before a company signs a commercial contract, a lawyer reads it clause by clause, looking for terms that create risk: a low liability cap, an automatic renewal with a long opt-out window, a one-sided termination right, a broad non-compete. A 30-page agreement takes an associate one to two hours, and important clauses are easy to miss when the reviewer is tired or rushed.

**Goal:** build an AI system that does the first read. It should find the high-risk clauses, check them against the firm's standards, and give the lawyer a short, verifiable risk report, so the lawyer spends time on judgment instead of searching.

**Success criteria**
* High **recall** on high-risk clauses (missing one is the costly error)
* **Zero unverifiable findings**: every finding must quote the contract
* Review in seconds, at a cost far below an hour of associate time

## 2. Data

**CUAD v1** (Hendrycks et al., 2021): 510 commercial contracts from SEC EDGAR, annotated by lawyers across 41 clause categories (13,000+ annotations). License CC BY 4.0.

**Scope.** 13 categories were selected on two tests: (1) the clause creates material money, lock-in, business or deal risk, and (2) CUAD has enough examples to learn from (111 to 437 contracts each).

| Group | Clause types |
|---|---|
| Money | Cap on Liability, Uncapped Liability, Insurance |
| Lock-in | Renewal Term, Notice to Terminate Renewal, Termination for Convenience |
| Business limits | Non-Compete, Exclusivity, IP Ownership Assignment, Audit Rights |
| Deal blockers | Change of Control, Anti-Assignment |
| Disputes | Governing Law |

**Preparation.** Each contract is split into paragraphs (150 to 1,500 characters) that keep their character offsets. A paragraph is labeled with a clause type if any lawyer-marked span overlaps it, giving a **multi-label** dataset. Splits are made **by contract** so no contract appears in both training and test.

| Split | Contracts | Paragraphs |
|---|---:|---:|
| Train | 347 | 32,338 |
| Validation | 61 | 6,182 |
| Test (CUAD official test set) | 102 | 7,827 |

Only **8.4%** of paragraphs contain any of the 13 clauses, and some clause types are rare (Uncapped Liability appears in 14 test paragraphs). This class imbalance shapes every modeling choice below.

## 3. Methods

ClauseGuard is an **agent workflow** with five stages:

1. **Segment** the document into paragraphs with page and character positions
2. **Classify** each paragraph (four interchangeable engines, compared in Section 4)
3. **Ground**: verify that every evidence quote exists in the source paragraph (fuzzy match ≥ 92%); otherwise drop the finding
4. **Extract** facts (cap in months or dollars, notice days, jurisdiction, non-compete duration) with rules, optionally with an LLM
5. **Assess** with a deterministic playbook (red / amber / green), flag missing clauses, and produce a memo for human review

### 3.1 Classification engines

| Engine | Technique | Course topic |
|---|---|---|
| **Baseline** | TF-IDF (1-2 grams) + one logistic regression per clause, class-balanced | Classical benchmark |
| **Legal-BERT** | `nlpaueb/legal-bert-base-uncased` fine-tuned for multi-label classification; BCE loss with positive-class weights; 3 epochs | Deep learning classification |
| **Claude zero-shot** | Clause definitions in the system prompt; JSON output with a verbatim quote per clause | LLM prompt-based classification |
| **Claude few-shot** | Zero-shot plus the most similar labeled training paragraphs retrieved per batch (TF-IDF or Voyage `voyage-law-2` embeddings) | Prompting + retrieval |
| **Cascade** | Local model scores all paragraphs; confident ones are decided locally, uncertain ones (score 0.25 to 0.9) go to Claude | Agent workflow / model routing |

**Threshold tuning.** For the local models, one threshold per clause type is tuned on the validation set to maximize **F2**, which weights recall twice as much as precision. This reflects the business cost: a missed uncapped liability clause can cost a client millions, while a false alarm costs a lawyer seconds.

### 3.2 Why rules decide risk, not the LLM

The LLM only finds clauses and extracts facts. Risk levels come from plain rules in `config/playbook.yaml` (for example, "liability cap below 3 months of fees → red"). This makes results consistent and auditable: the same contract always gets the same rating, and each rating traces back to a rule a lawyer wrote.

## 4. Results

### 4.1 Engine comparison

Paragraph-level metrics are macro-averaged over the 13 clause types. Contract-level recall asks whether the engine found the clause anywhere in a contract that has it, which is what matters to a reviewer.

**Full test set (102 contracts)**

| Engine | Precision | Recall | F1 | F2 | Contract-level recall | Sec / contract | Cost / contract |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 0.54 | 0.71 | 0.60 | 0.66 | 0.85 | 0.01 | $0 |
| Legal-BERT | **[TO FILL]** | | | | | | $0 |

**LLM sample (10 test contracts, all engines on the same contracts)** **[TO FILL]**

| Engine | Precision | Recall | F1 | Contract-level recall | Grounded share | Sec / contract | Cost / contract | Routed to LLM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline | | | | | 100% | | $0 | |
| Legal-BERT | | | | | 100% | | $0 | |
| Claude zero-shot | | | | | | | | 100% |
| Claude few-shot | | | | | | | | 100% |
| Cascade | | | | | | | | |

### 4.2 Baseline by clause type (full test set)

| Clause | Test paragraphs | Precision | Recall | F1 |
|:--|--:|--:|--:|--:|
| Governing Law | 90 | 0.82 | 0.98 | 0.89 |
| Anti-Assignment | 113 | 0.76 | 0.73 | 0.74 |
| Audit Rights | 78 | 0.63 | 0.82 | 0.72 |
| Renewal Term | 29 | 0.54 | 0.90 | 0.68 |
| Cap on Liability | 105 | 0.64 | 0.69 | 0.66 |
| Insurance | 66 | 0.46 | 0.95 | 0.62 |
| Notice to Terminate Renewal | 18 | 0.52 | 0.61 | 0.56 |
| Non-Compete | 55 | 0.40 | 0.85 | 0.54 |
| Exclusivity | 73 | 0.51 | 0.59 | 0.54 |
| Termination for Convenience | 41 | 0.44 | 0.66 | 0.52 |
| Uncapped Liability | 14 | 0.39 | 0.64 | 0.49 |
| IP Ownership Assignment | 56 | 0.45 | 0.46 | 0.46 |
| Change of Control | 54 | 0.45 | 0.35 | 0.40 |

![Recall by clause](../reports/recall_by_clause.png)

**What the baseline shows.** Clauses with fixed wording ("governed by the laws of the State of...") are easy: Governing Law reaches 0.98 recall. Clauses that depend on meaning rather than keywords are hard: Change of Control (0.35 recall) is often written without the words "change of control" (for example, "if a third party acquires more than 50% of the voting stock"). IP Ownership Assignment is confused with ordinary license grants. These are exactly the cases where a model that understands language (Legal-BERT, Claude) should help, which the next runs test.

### 4.3 Error analysis **[TO FILL after LLM runs]**

Suggested structure: pick 5 false negatives and 5 false positives per engine for Change of Control and IP Ownership Assignment, and classify the cause (unusual wording, clause split across paragraphs, label noise in CUAD, wrong party).

### 4.4 Demo

`sample_contracts/DEMO Acme Cloud MSA.pdf` (a fictional SaaS agreement) is reviewed in 0.02 seconds by the baseline. Overall risk: **High**.
* 🔴 Notice to Terminate Renewal: 90 days' notice required to stop auto-renewal
* 🔴 Termination for Convenience: vendor can terminate on 15 days' notice
* 🟡 Cap on Liability: capped at 3 months of fees (playbook standard is 12)
* 🟡 Uncapped Liability, Audit Rights, Exclusivity, IP Ownership Assignment, Change of Control, Anti-Assignment
* 🟡 Missing: no insurance requirement
* 🟢 Governing Law: Delaware (preferred)

## 5. Discussion

### 5.1 Did we solve the problem?

**Partly, and in the way that matters most for practice.** At the contract level the offline baseline already finds 85% of the clauses lawyers marked, in about a hundredth of a second per contract at zero cost, and every finding is verified against the source text. That is enough to be a useful first pass: it puts the right sections in front of the lawyer and drafts the memo. It is **not** enough to replace review, which is why the workflow keeps a human decision on every finding and flags missing clauses for the lawyer to confirm.

**[TO FILL]**: state whether Legal-BERT / Claude / cascade close the gap on the hard clauses, and the cost of doing so.

### 5.2 Pros and cons of the approaches

| | Strengths | Weaknesses |
|---|---|---|
| **Baseline (TF-IDF)** | Free, instant, fully offline, transparent, easy to retrain | Keyword-bound; misses clauses written in unusual language; low precision on meaning-based clauses |
| **Legal-BERT** | Understands context; runs locally (private); no per-use cost; legal-domain pretraining | Needs labeled data and a GPU to train; 512-token limit; fixed to the 13 trained labels; harder to explain |
| **Claude (prompting)** | No training; handles new clause types by editing a definition; reads unusual wording; returns quotes | Per-use cost and latency; output can vary; client data leaves the firm unless an approved enterprise setup or local model is used |
| **Cascade** | Most of the LLM's accuracy at a fraction of its cost (in a mock test only about 5% of paragraphs needed the LLM) | Two systems to maintain; quality depends on calibration of the local model |
| **Rules for risk scoring** | Consistent, auditable, lawyers can edit them | Only as good as the extracted facts; does not yet know which party a clause binds |

### 5.3 Issues with AI in legal work

1. **Hallucination.** In *Mata v. Avianca* (S.D.N.Y. 2023) lawyers were sanctioned for filing case citations that ChatGPT invented. ClauseGuard requires a verbatim quote for every finding and rejects any quote that does not match the contract. The share of LLM findings rejected is reported as a metric. **[TO FILL: grounded share for Claude]**
2. **Confidentiality.** Client contracts are privileged and confidential. Sending them to a third-party API may breach client agreements or firm policy. ClauseGuard supports a local model through Ollama and a fully offline baseline. ABA Formal Opinion 512 (2024) requires lawyers to understand the confidentiality risks of the AI tools they use.
3. **Supervision and over-reliance.** Opinion 512 also requires lawyers to supervise AI output. A risk is that junior lawyers trust a green rating and stop reading. The design counters this: findings are suggestions, every one needs a decision, and the memo states it is an AI-assisted first pass.
4. **Missing a clause vs. raising a false alarm.** The two errors have very different costs, so the system is tuned for recall (F2) and reports recall first.
5. **Dataset bias.** CUAD contracts come from large public companies' SEC filings and many date from the late 1990s to 2010s. Performance on NDAs, employment, consumer or small-business contracts, or contracts from other legal systems, is unknown.
6. **Label noise.** CUAD annotations are expert-made but not perfect; some "false positives" are in fact real clauses the annotators did not mark. Error analysis should check this before blaming the model.
7. **Perspective.** Whether a clause is good or bad depends on which side the client is on. The playbook is written from the customer's side, and the lawyer confirms which party each clause binds.

## 6. Limitations and next steps

* Measure fact extraction accuracy by hand on 30 test contracts (cap amounts, notice days, jurisdiction).
* Add a party-detection step so rules know whether a clause binds the client or the counterparty.
* Expand to more CUAD categories and to other contract types (NDAs, employment).
* Use the feedback log (accept / edit / reject) as new training data and as a live accuracy report.
* Calibrate the cascade thresholds on validation data to target a fixed LLM budget.

## 7. Conclusion

ClauseGuard shows that a practical legal AI system is less about the single best model and more about the workflow around it: grounding every finding in the source text, keeping risk decisions in auditable rules, routing between cheap and expensive models, and keeping a lawyer in charge. **[TO FILL: one sentence on which engine wins and at what cost.]**

## References

* Hendrycks, D., Burns, C., Chen, A., & Ball, S. (2021). CUAD: An Expert-Annotated NLP Dataset for Legal Contract Review. *NeurIPS Datasets and Benchmarks Track.*
* Chalkidis, I., Fergadiotis, M., Malakasiotis, P., Aletras, N., & Androutsopoulos, I. (2020). LEGAL-BERT: The Muppets straight out of Law School. *Findings of EMNLP.*
* American Bar Association Standing Committee on Ethics and Professional Responsibility (2024). *Formal Opinion 512: Generative Artificial Intelligence Tools.*
* *Mata v. Avianca, Inc.*, No. 22-cv-1461 (PKC) (S.D.N.Y. June 22, 2023).
* The Atticus Project. CUAD dataset. https://github.com/TheAtticusProject/cuad
