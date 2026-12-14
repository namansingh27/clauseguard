# ClauseGuard: An AI Agent for First-Pass Contract Review

**BIA 667A Course Project · Naman Singh · Stevens Institute of Technology**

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
2. **Classify** each paragraph (five interchangeable engines, compared in Section 4)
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
| **Cascade** | Legal-BERT scores all paragraphs. Per clause, with that clause's tuned threshold t: score ≥ max(0.9, t) is kept, score < 0.5·t is dropped, and anything in between sends the paragraph to Claude, which decides those labels | Agent workflow / model routing |

**Threshold tuning.** For the local models, one threshold per clause type is tuned on the validation set to maximize **F2**, which weights recall twice as much as precision. This reflects the business cost: a missed uncapped liability clause can cost a client millions, while a false alarm costs a lawyer seconds.

### 3.2 Why rules decide risk, not the LLM

The LLM only finds clauses and extracts facts. Risk levels come from plain rules in `config/playbook.yaml` (for example, "liability cap below 3 months of fees → red"). This makes results consistent and auditable: the same contract always gets the same rating, and each rating traces back to a rule a lawyer wrote.

## 4. Results

### 4.1 Engine comparison

Paragraph-level metrics are macro-averaged over the 13 clause types. Contract-level recall asks whether the engine found the clause anywhere in a contract that has it, which is what matters to a reviewer.

The Claude engines cost money per call, so they ran on 10 test contracts drawn at random (seed 7, 568 paragraphs), and every engine was also scored on that same sample. **Compare engines only within one table, never across the two:** the sample turned out easier than the full test set (baseline F1 0.703 on the sample vs 0.591 on all 102 contracts; Legal-BERT 0.851 vs 0.665). Times are on a laptop CPU; Legal-BERT has no GPU there, which is why it takes seconds per contract.

**Full test set (102 contracts)**

| Engine | Precision | Recall | F1 | F2 | Contract-level recall | Sec / contract | Cost / contract |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 0.520 | 0.723 | 0.591 | 0.658 | 0.871 | 0.04 | $0 |
| Legal-BERT | 0.608 | 0.783 | 0.665 | 0.724 | 0.902 | 10.48 | $0 |

**LLM sample (10 test contracts, all engines on the same contracts)**

| Engine | Precision | Recall | F1 | F2 | Contract-level recall | Grounded share | Sec / contract | Cost / contract | Routed to Claude |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 0.620 | 0.918 | 0.703 | 0.799 | 0.962 | 100% | 0.04 | $0 | – |
| Legal-BERT | 0.822 | 0.939 | 0.851 | 0.892 | 0.987 | 100% | 8.19 | $0 | – |
| Claude zero-shot | 0.770 | 0.806 | 0.765 | 0.782 | 0.897 | 100% | 15.22 | $0.059 | 100% |
| Claude few-shot | **0.870** | 0.934 | **0.893** | **0.915** | **1.000** | 100% | 14.45 | $0.094 | 100% |
| Cascade | 0.880 | 0.921 | 0.883 | 0.900 | **1.000** | 100% | 10.43 | $0.013 | 6.0% |

Claude runs used `claude-sonnet-5-5` at low effort ($2 / $10 per million input / output tokens). The cascade's precision (0.880) is slightly above few-shot Claude's (0.870); few-shot leads on recall, F1 and F2.

**Findings**
* **Legal-BERT beats the baseline** on the full test set on every macro metric (F1 0.665 vs 0.591, F2 0.724 vs 0.658, contract-level recall 0.902 vs 0.871) and has the higher F1 on 10 of the 13 clause types (Section 4.2), with no per-use cost.
* **Retrieved examples matter.** Zero-shot Claude (F1 0.765) lost to Legal-BERT (0.851); the same model with similar labeled examples retrieved from the training set (few-shot) scored 0.893, the best of all engines, and found every clause type in every sampled contract that had it (contract-level recall 1.000).
* **The cascade gets close to few-shot Claude for a fraction of the cost:** F1 0.883 vs 0.893, at $0.013 vs $0.094 per contract, sending 6.0% of paragraphs (34 of 568) to Claude.
* **No engine produced an unverifiable finding:** the grounded share was 1.0 and 0 findings were dropped for every engine.

### 4.2 Baseline and Legal-BERT by clause type (full test set)

Sorted by baseline F1.

| Clause | Test paragraphs | Baseline precision | Baseline recall | Baseline F1 | Legal-BERT precision | Legal-BERT recall | Legal-BERT F1 |
|:--|--:|--:|--:|--:|--:|--:|--:|
| Governing Law | 90 | 0.86 | 0.98 | 0.92 | 0.89 | 0.97 | 0.93 |
| Anti-Assignment | 113 | 0.78 | 0.72 | 0.75 | 0.64 | 0.87 | 0.73 |
| Audit Rights | 78 | 0.63 | 0.79 | 0.70 | 0.63 | 0.88 | 0.73 |
| Cap on Liability | 105 | 0.60 | 0.71 | 0.66 | 0.92 | 0.67 | 0.77 |
| Insurance | 66 | 0.45 | 0.94 | 0.61 | 0.57 | 0.97 | 0.72 |
| Renewal Term | 29 | 0.46 | 0.90 | 0.60 | 0.67 | 0.97 | 0.79 |
| Notice to Terminate Renewal | 18 | 0.48 | 0.67 | 0.56 | 0.38 | 0.83 | 0.53 |
| Uncapped Liability | 14 | 0.45 | 0.64 | 0.53 | 0.67 | 0.57 | 0.62 |
| Termination for Convenience | 41 | 0.39 | 0.78 | 0.52 | 0.57 | 0.78 | 0.66 |
| Non-Compete | 55 | 0.36 | 0.85 | 0.50 | 0.32 | 0.89 | 0.47 |
| Exclusivity | 73 | 0.43 | 0.60 | 0.50 | 0.54 | 0.71 | 0.61 |
| IP Ownership Assignment | 56 | 0.41 | 0.46 | 0.44 | 0.55 | 0.59 | 0.57 |
| Change of Control | 54 | 0.45 | 0.35 | 0.40 | 0.57 | 0.48 | 0.52 |

![Recall by clause](../reports/recall_by_clause.png)

**What the baseline shows.** Clauses with fixed wording ("governed by the laws of the State of...") are easy: Governing Law reaches 0.98 recall. Clauses that depend on meaning rather than keywords are hard: Change of Control (0.35 recall) is often written without the words "change of control" (for example, "if a third party acquires more than 50% of the voting stock"). IP Ownership Assignment is confused with ordinary license grants. These are exactly the cases where a model that understands language should help, and Legal-BERT does: Change of Control recall rises from 0.35 to 0.48 (F1 0.40 to 0.52) and IP Ownership Assignment from 0.46 to 0.59 (F1 0.44 to 0.57). They are still its two weakest clause types. Legal-BERT is not better everywhere: its F1 is lower on Anti-Assignment (0.73 vs 0.75), Notice to Terminate Renewal (0.53 vs 0.56) and Non-Compete (0.47 vs 0.50), where it trades precision for recall.

### 4.3 Error analysis

**Method.** For Change of Control and IP Ownership Assignment, the two weakest clause types, 5 false negatives and 5 false positives per engine were drawn at random (fixed seed) from the full test split and read by hand: 40 paragraphs in all. This covers the baseline and Legal-BERT, which ran on the whole test split. The Claude engines ran only on the 10-contract sample, where these clause types have 1 and 5 examples; their errors there are counted from the per-clause results below.

| Full test split | Change of Control (54 paragraphs) | IP Ownership Assignment (56 paragraphs) |
|---|---|---|
| Baseline | 19 found, 35 missed, 23 false alarms | 26 found, 30 missed, 37 false alarms |
| Legal-BERT | 26 found, 28 missed, 20 false alarms | 33 found, 23 missed, 27 false alarms |

**Causes in the 40 sampled errors**

| Cause | CoC missed (10) | CoC false alarms (10) | IP missed (10) | IP false alarms (10) |
|---|--:|--:|--:|--:|
| Unusual wording | 4 | | 5 | |
| Clause split across paragraphs, or a paragraph holding only the lead-in or tail of a labeled span | 6 | | 3 | |
| Clause buried in a long paragraph about something else | | | 2 | |
| Similar wording from a related clause type | | 7 | | 8 |
| Likely CUAD label noise | | 3 | | 2 |
| Wrong party | 0 | 0 | 0 | 0 |

* **Unusual wording (misses).** Change of control is often written without those words: one supply agreement uses a defined term, "Change in Circumstances" (transfer of 25% of the equity, or a merger), and a restaurant development agreement treats "a sale of stock ... or a merger" as an assignment that needs consent. IP ownership transfers appear as "any such concept, process or improvement shall become our property", "appointed the Customer the copyright holder", "work made for hire" or jointly owned data, with no "assign".
* **Split clauses (misses).** Paragraphs are cut at 1,500 characters, and CUAD labels the whole span. A paragraph holding only "Either Party shall be entitled forthwith to terminate this Agreement by notice to the other if:", or the tail of a clause that started in the previous paragraph, is labeled but contains no signal. This is a limit of paragraph-level labels, not of the models.
* **Related clauses (false alarms).** Anti-assignment clauses that allow assignment "to a successor, whether in a merger, sale of stock" look like Change of Control, as do insolvency, transfer-on-death and default provisions. For IP, the models fire on statements that someone owns or keeps IP (trademark reservations, definitions of licensed IP) and on transfers of things that are not IP ("assigns ... all right, title and interest" in equipment, supplier rebates or a lease).
* **Likely label noise.** 5 of the 20 false alarms read as real clauses that CUAD did not mark, for example "If ... the Customer experiences a Change in Control (as hereinafter defined), the following provisions shall apply" and "any and all copyright in and to advertising ... developed by or on behalf of you will be our sole property". Measured precision for these clause types is therefore somewhat understated.
* **Wrong party.** No sampled error came from the wrong party. Detection does not depend on which side a clause binds; that matters for the risk rating (Section 5.3, point 7).

**Claude engines on the sample.** None of the three Claude-based engines missed a Change of Control or IP Ownership Assignment paragraph on the 10-contract sample (recall 1.00 for both clause types). Their false alarms: zero-shot 1 on Change of Control; few-shot 1 on IP Ownership Assignment; cascade 1 on Change of Control. With 1 and 5 examples, this is too little data to rank them on these clause types.

**Demo contract.** On `DEMO Acme Cloud MSA.pdf` the baseline tagged the Exclusivity clause (Section 8, "shall use the Services as its exclusive inventory management platform and shall not license or use any competing inventory management software") as Non-Compete as well, the related-clause confusion above. Claude few-shot and the cascade labeled it Exclusivity only.

### 4.4 The cascade: diagnosis and fix

The first cascade used fixed cutoffs: a paragraph went to Claude if any clause score was between 0.25 and 0.9, and Claude's labels were added. On the 10-contract sample its recall was **0.860, below Legal-BERT alone (0.939)**, even though Legal-BERT was its first stage.

**Diagnosis.** Of Legal-BERT's 53 true positives on the sample, the cascade lost 3. None was lost to the 0.25 cutoff; all 3 were paragraphs sent to Claude where Claude dropped a label Legal-BERT had right (Notice to Terminate Renewal and Renewal Term in two adjacent paragraphs of one contract, and Uncapped Liability in another contract). Uncapped Liability has a single example in the sample, so losing that one paragraph alone cut macro recall by about 0.077 (one clause type out of 13).

**Fix.** Fixed cutoffs ignored that the tuned thresholds differ widely between clause types (0.125 to 0.9 for Legal-BERT). Routing now uses each clause's own threshold t: a score of at least max(0.9, t) is kept without Claude, a score below 0.5·t is a confident negative, and Claude decides only the labels in between. The cascade rose to **F1 0.883** (recall 0.921, precision 0.880) at **$0.013 per contract**, sending **6.0%** of paragraphs to Claude. Renewal Term and Notice to Terminate Renewal each still miss one paragraph (recall 0.80 for both, vs 1.00 for Legal-BERT), because Claude still decides labels in that score range; Uncapped Liability recall is back to 1.00, a single borderline paragraph that can change between runs.

**Reporting bug.** The routed share was reset on every call, and the evaluation ran one call per contract, so the reported share was the last contract's value (0.04) rather than the share over all 568 paragraphs. It is now counted across contracts, covered by a regression test, and the table above shows the corrected 6.0% (34 of 568).

### 4.5 Demo

`sample_contracts/DEMO Acme Cloud MSA.pdf` (a fictional SaaS agreement) is reviewed by the baseline in under a second. Overall risk: **High**.
* 🔴 Notice to Terminate Renewal: 90 days' notice required to stop auto-renewal
* 🔴 Termination for Convenience: vendor can terminate on 15 days' notice
* 🟡 Cap on Liability: capped at 3 months of fees (playbook standard is 12)
* 🟡 Uncapped Liability, Audit Rights, Exclusivity, Non-Compete, IP Ownership Assignment, Change of Control, Anti-Assignment, Renewal Term
* 🟡 Missing: no insurance requirement
* 🟢 Governing Law: Delaware (preferred)

Claude few-shot and the cascade give the same overall rating and the same findings, except that they do not flag Non-Compete (Section 4.3).

## 5. Discussion

### 5.1 Did we solve the problem?

**Partly, and in the way that matters most for practice.** At the contract level the offline baseline already finds 87% of the clauses lawyers marked (contract-level recall 0.871 on all 102 test contracts), in about 0.04 seconds per contract at zero cost, and every finding is verified against the source text. That is enough to be a useful first pass: it puts the right sections in front of the lawyer and drafts the memo. It is **not** enough to replace review, which is why the workflow keeps a human decision on every finding and flags missing clauses for the lawyer to confirm.

**Legal-BERT and Claude narrow the gap; they do not close it.** On the full test set Legal-BERT raises F1 from 0.591 to 0.665 and contract-level recall from 0.871 to 0.902 at no per-use cost, and it improves the two hardest clause types (Change of Control F1 0.40 to 0.52, IP Ownership Assignment 0.44 to 0.57), though they remain its weakest. On the 10-contract sample, few-shot Claude is the most accurate engine (F1 0.893, contract-level recall 1.000) at $0.094 per contract, and the cascade comes within 0.010 F1 of it (0.883, contract-level recall 1.000) at $0.013 per contract. Every engine costs at most cents per contract, far below an hour of associate time, and no engine produced an unverifiable finding. A lawyer still has to review every finding.

### 5.2 Pros and cons of the approaches

| | Strengths | Weaknesses |
|---|---|---|
| **Baseline (TF-IDF)** | Free, instant, fully offline, transparent, easy to retrain | Keyword-bound; misses clauses written in unusual language; low precision on meaning-based clauses |
| **Legal-BERT** | Understands context; runs locally (private); no per-use cost; legal-domain pretraining | Needs labeled data and a GPU to train; 512-token limit; fixed to the 13 trained labels; harder to explain |
| **Claude (prompting)** | No training; handles new clause types by editing a definition; reads unusual wording; returns quotes | Per-use cost and latency; output can vary; client data leaves the firm unless an approved enterprise setup or local model is used |
| **Cascade** | Most of the LLM's accuracy at a fraction of its cost (on the sample: F1 0.883 vs 0.893 for few-shot Claude, at $0.013 vs $0.094 per contract, with 6.0% of paragraphs sent to Claude) | Two systems to maintain; quality depends on calibration of the local model; the LLM can overrule a correct local label (Section 4.4) |
| **Rules for risk scoring** | Consistent, auditable, lawyers can edit them | Only as good as the extracted facts; does not yet know which party a clause binds |

### 5.3 Issues with AI in legal work

1. **Hallucination.** In *Mata v. Avianca* (S.D.N.Y. 2023) lawyers were sanctioned for filing case citations that ChatGPT invented. ClauseGuard requires a verbatim quote for every finding and rejects any quote that does not match the contract. The share of findings rejected is reported as a metric. In the evaluation the grounded share was **1.0 for every engine**, Claude included: every quote matched the contract and 0 findings were dropped (Section 4.1).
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
* **Small LLM sample.** The Claude engines were compared on only 10 test contracts, with 1 to 9 examples per clause type, so differences of a few points between engines may not hold on more data. A larger sample would give firmer numbers at a few dollars of API cost.
* **Do not tune the cascade further on these 10 contracts:** that would fit the test set. The routing cutoffs and the `keep_local_positives` option (keep a label Legal-BERT is sure of when Claude rejects it, which would recover the losses in Section 4.4) should be chosen on the validation set, for example to target a fixed LLM budget.

## 7. Conclusion

ClauseGuard shows that a practical legal AI system is less about the single best model and more about the workflow around it: grounding every finding in the source text, keeping risk decisions in auditable rules, routing between cheap and expensive models, and keeping a lawyer in charge. On the shared 10-contract sample, few-shot Claude is the most accurate engine (F1 0.893 at $0.094 per contract), the cascade nearly matches it (F1 0.883) at $0.013 per contract, and Legal-BERT reaches F1 0.851 with no API cost, which makes the cascade the practical default when sending contracts to an API is allowed and Legal-BERT the choice when they must stay in-house.

## References

* Hendrycks, D., Burns, C., Chen, A., & Ball, S. (2021). CUAD: An Expert-Annotated NLP Dataset for Legal Contract Review. *NeurIPS Datasets and Benchmarks Track.*
* Chalkidis, I., Fergadiotis, M., Malakasiotis, P., Aletras, N., & Androutsopoulos, I. (2020). LEGAL-BERT: The Muppets straight out of Law School. *Findings of EMNLP.*
* American Bar Association Standing Committee on Ethics and Professional Responsibility (2024). *Formal Opinion 512: Generative Artificial Intelligence Tools.*
* *Mata v. Avianca, Inc.*, No. 22-cv-1461 (PKC) (S.D.N.Y. June 22, 2023).
* The Atticus Project. CUAD dataset. https://github.com/TheAtticusProject/cuad
