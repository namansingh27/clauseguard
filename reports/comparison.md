# Evaluation results

Paragraph level metrics on CUAD test contracts (contracts never seen in training).
Contract level = did the engine find the clause anywhere in the contract.

| engine   | set       |   contracts |   macro_precision |   macro_recall |   macro_f1 |   macro_f2 |   contract_level_recall |   contract_level_precision |   grounded_share |   unverified_dropped |   sec_per_contract |   cost_per_contract_usd | routed_to_llm   |
|:---------|:----------|------------:|------------------:|---------------:|-----------:|-----------:|------------------------:|---------------------------:|-----------------:|---------------------:|-------------------:|------------------------:|:----------------|
| baseline | full_test |         102 |             0.539 |           0.71 |      0.601 |      0.658 |                   0.851 |                      0.741 |                1 |                    0 |              0.014 |                       0 |                 |

## baseline (full_test)

| engine   | clause                      |   support |   precision |   recall |    f1 |    f2 |
|:---------|:----------------------------|----------:|------------:|---------:|------:|------:|
| baseline | Cap on Liability            |       105 |       0.637 |    0.686 | 0.661 | 0.675 |
| baseline | Uncapped Liability          |        14 |       0.391 |    0.643 | 0.486 | 0.57  |
| baseline | Termination for Convenience |        41 |       0.435 |    0.659 | 0.524 | 0.597 |
| baseline | Renewal Term                |        29 |       0.542 |    0.897 | 0.675 | 0.793 |
| baseline | Notice to Terminate Renewal |        18 |       0.524 |    0.611 | 0.564 | 0.591 |
| baseline | Change of Control           |        54 |       0.452 |    0.352 | 0.396 | 0.368 |
| baseline | Anti-Assignment             |       113 |       0.759 |    0.726 | 0.742 | 0.732 |
| baseline | Non-Compete                 |        55 |       0.398 |    0.855 | 0.543 | 0.695 |
| baseline | Exclusivity                 |        73 |       0.506 |    0.589 | 0.544 | 0.57  |
| baseline | IP Ownership Assignment     |        56 |       0.448 |    0.464 | 0.456 | 0.461 |
| baseline | Governing Law               |        90 |       0.822 |    0.978 | 0.893 | 0.942 |
| baseline | Audit Rights                |        78 |       0.634 |    0.821 | 0.715 | 0.775 |
| baseline | Insurance                   |        66 |       0.457 |    0.955 | 0.618 | 0.784 |
