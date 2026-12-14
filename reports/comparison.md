# Evaluation results

Paragraph level metrics on CUAD test contracts (contracts never seen in training).
Contract level = did the engine find the clause anywhere in the contract.

| engine        | set        |   contracts |   macro_precision |   macro_recall |   macro_f1 |   macro_f2 |   contract_level_recall |   contract_level_precision |   grounded_share |   unverified_dropped |   sec_per_contract |   cost_per_contract_usd |   routed_to_llm |
|:--------------|:-----------|------------:|------------------:|---------------:|-----------:|-----------:|------------------------:|---------------------------:|-----------------:|---------------------:|-------------------:|------------------------:|----------------:|
| baseline      | full_test  |         102 |             0.52  |          0.723 |      0.591 |      0.658 |                   0.871 |                      0.716 |                1 |                    0 |              0.044 |                   0     |          nan    |
| baseline      | llm_sample |          10 |             0.62  |          0.918 |      0.703 |      0.799 |                   0.962 |                      0.777 |                1 |                    0 |              0.037 |                   0     |          nan    |
| legalbert     | full_test  |         102 |             0.608 |          0.783 |      0.665 |      0.724 |                   0.902 |                      0.788 |                1 |                    0 |             10.476 |                   0     |          nan    |
| legalbert     | llm_sample |          10 |             0.822 |          0.939 |      0.851 |      0.892 |                   0.987 |                      0.921 |                1 |                    0 |              8.191 |                   0     |          nan    |
| llm_zero_shot | llm_sample |          10 |             0.77  |          0.806 |      0.765 |      0.782 |                   0.897 |                      0.808 |                1 |                    0 |             15.217 |                   0.059 |          nan    |
| llm_few_shot  | llm_sample |          10 |             0.87  |          0.934 |      0.893 |      0.915 |                   1     |                      0.921 |                1 |                    0 |             14.453 |                   0.094 |          nan    |
| cascade       | llm_sample |          10 |             0.88  |          0.921 |      0.883 |      0.9   |                   1     |                      0.936 |                1 |                    0 |             10.425 |                   0.013 |            0.06 |

## baseline (full_test)

| engine   | clause                      |   support |   precision |   recall |    f1 |    f2 |
|:---------|:----------------------------|----------:|------------:|---------:|------:|------:|
| baseline | Cap on Liability            |       105 |       0.605 |    0.714 | 0.655 | 0.689 |
| baseline | Uncapped Liability          |        14 |       0.45  |    0.643 | 0.529 | 0.592 |
| baseline | Termination for Convenience |        41 |       0.39  |    0.78  | 0.52  | 0.65  |
| baseline | Renewal Term                |        29 |       0.456 |    0.897 | 0.605 | 0.751 |
| baseline | Notice to Terminate Renewal |        18 |       0.48  |    0.667 | 0.558 | 0.619 |
| baseline | Change of Control           |        54 |       0.452 |    0.352 | 0.396 | 0.368 |
| baseline | Anti-Assignment             |       113 |       0.779 |    0.717 | 0.747 | 0.728 |
| baseline | Non-Compete                 |        55 |       0.356 |    0.855 | 0.503 | 0.668 |
| baseline | Exclusivity                 |        73 |       0.427 |    0.603 | 0.5   | 0.557 |
| baseline | IP Ownership Assignment     |        56 |       0.413 |    0.464 | 0.437 | 0.453 |
| baseline | Governing Law               |        90 |       0.863 |    0.978 | 0.917 | 0.952 |
| baseline | Audit Rights                |        78 |       0.633 |    0.795 | 0.705 | 0.756 |
| baseline | Insurance                   |        66 |       0.453 |    0.939 | 0.611 | 0.773 |

## baseline (llm_sample)

| engine   | clause                      |   support |   precision |   recall |    f1 |    f2 |
|:---------|:----------------------------|----------:|------------:|---------:|------:|------:|
| baseline | Cap on Liability            |         6 |       0.4   |    1     | 0.571 | 0.769 |
| baseline | Uncapped Liability          |         1 |       0.25  |    1     | 0.4   | 0.625 |
| baseline | Termination for Convenience |         4 |       0.8   |    1     | 0.889 | 0.952 |
| baseline | Renewal Term                |         5 |       1     |    0.8   | 0.889 | 0.833 |
| baseline | Notice to Terminate Renewal |         5 |       1     |    0.8   | 0.889 | 0.833 |
| baseline | Change of Control           |         1 |       0.5   |    1     | 0.667 | 0.833 |
| baseline | Anti-Assignment             |         8 |       0.889 |    1     | 0.941 | 0.976 |
| baseline | Non-Compete                 |         2 |       0.25  |    1     | 0.4   | 0.625 |
| baseline | Exclusivity                 |         3 |       0.2   |    0.333 | 0.25  | 0.294 |
| baseline | IP Ownership Assignment     |         5 |       0.625 |    1     | 0.769 | 0.893 |
| baseline | Governing Law               |         9 |       0.9   |    1     | 0.947 | 0.978 |
| baseline | Audit Rights                |         6 |       0.75  |    1     | 0.857 | 0.938 |
| baseline | Insurance                   |         2 |       0.5   |    1     | 0.667 | 0.833 |

## legalbert (full_test)

| engine    | clause                      |   support |   precision |   recall |    f1 |    f2 |
|:----------|:----------------------------|----------:|------------:|---------:|------:|------:|
| legalbert | Cap on Liability            |       105 |       0.921 |    0.667 | 0.773 | 0.706 |
| legalbert | Uncapped Liability          |        14 |       0.667 |    0.571 | 0.615 | 0.588 |
| legalbert | Termination for Convenience |        41 |       0.571 |    0.78  | 0.66  | 0.727 |
| legalbert | Renewal Term                |        29 |       0.667 |    0.966 | 0.789 | 0.886 |
| legalbert | Notice to Terminate Renewal |        18 |       0.385 |    0.833 | 0.526 | 0.676 |
| legalbert | Change of Control           |        54 |       0.565 |    0.481 | 0.52  | 0.496 |
| legalbert | Anti-Assignment             |       113 |       0.636 |    0.867 | 0.734 | 0.809 |
| legalbert | Non-Compete                 |        55 |       0.32  |    0.891 | 0.471 | 0.657 |
| legalbert | Exclusivity                 |        73 |       0.536 |    0.712 | 0.612 | 0.668 |
| legalbert | IP Ownership Assignment     |        56 |       0.55  |    0.589 | 0.569 | 0.581 |
| legalbert | Governing Law               |        90 |       0.888 |    0.967 | 0.926 | 0.95  |
| legalbert | Audit Rights                |        78 |       0.627 |    0.885 | 0.734 | 0.818 |
| legalbert | Insurance                   |        66 |       0.566 |    0.97  | 0.715 | 0.849 |

## legalbert (llm_sample)

| engine    | clause                      |   support |   precision |   recall |    f1 |    f2 |
|:----------|:----------------------------|----------:|------------:|---------:|------:|------:|
| legalbert | Cap on Liability            |         6 |       1     |    0.833 | 0.909 | 0.862 |
| legalbert | Uncapped Liability          |         1 |       1     |    1     | 1     | 1     |
| legalbert | Termination for Convenience |         4 |       0.571 |    1     | 0.727 | 0.87  |
| legalbert | Renewal Term                |         5 |       1     |    1     | 1     | 1     |
| legalbert | Notice to Terminate Renewal |         5 |       1     |    1     | 1     | 1     |
| legalbert | Change of Control           |         1 |       0.5   |    1     | 0.667 | 0.833 |
| legalbert | Anti-Assignment             |         8 |       0.778 |    0.875 | 0.824 | 0.854 |
| legalbert | Non-Compete                 |         2 |       0.333 |    1     | 0.5   | 0.714 |
| legalbert | Exclusivity                 |         3 |       1     |    0.667 | 0.8   | 0.714 |
| legalbert | IP Ownership Assignment     |         5 |       1     |    1     | 1     | 1     |
| legalbert | Governing Law               |         9 |       1     |    1     | 1     | 1     |
| legalbert | Audit Rights                |         6 |       0.833 |    0.833 | 0.833 | 0.833 |
| legalbert | Insurance                   |         2 |       0.667 |    1     | 0.8   | 0.909 |

## llm_zero_shot (llm_sample)

| engine        | clause                      |   support |   precision |   recall |    f1 |    f2 |
|:--------------|:----------------------------|----------:|------------:|---------:|------:|------:|
| llm_zero_shot | Cap on Liability            |         6 |       1     |    0.667 | 0.8   | 0.714 |
| llm_zero_shot | Uncapped Liability          |         1 |       0     |    0     | 0     | 0     |
| llm_zero_shot | Termination for Convenience |         4 |       0.571 |    1     | 0.727 | 0.87  |
| llm_zero_shot | Renewal Term                |         5 |       1     |    0.8   | 0.889 | 0.833 |
| llm_zero_shot | Notice to Terminate Renewal |         5 |       1     |    0.8   | 0.889 | 0.833 |
| llm_zero_shot | Change of Control           |         1 |       0.5   |    1     | 0.667 | 0.833 |
| llm_zero_shot | Anti-Assignment             |         8 |       0.875 |    0.875 | 0.875 | 0.875 |
| llm_zero_shot | Non-Compete                 |         2 |       0.667 |    1     | 0.8   | 0.909 |
| llm_zero_shot | Exclusivity                 |         3 |       0.4   |    0.667 | 0.5   | 0.588 |
| llm_zero_shot | IP Ownership Assignment     |         5 |       1     |    1     | 1     | 1     |
| llm_zero_shot | Governing Law               |         9 |       1     |    1     | 1     | 1     |
| llm_zero_shot | Audit Rights                |         6 |       1     |    0.667 | 0.8   | 0.714 |
| llm_zero_shot | Insurance                   |         2 |       1     |    1     | 1     | 1     |

## llm_few_shot (llm_sample)

| engine       | clause                      |   support |   precision |   recall |    f1 |    f2 |
|:-------------|:----------------------------|----------:|------------:|---------:|------:|------:|
| llm_few_shot | Cap on Liability            |         6 |       0.857 |    1     | 0.923 | 0.968 |
| llm_few_shot | Uncapped Liability          |         1 |       1     |    1     | 1     | 1     |
| llm_few_shot | Termination for Convenience |         4 |       0.667 |    1     | 0.8   | 0.909 |
| llm_few_shot | Renewal Term                |         5 |       1     |    0.8   | 0.889 | 0.833 |
| llm_few_shot | Notice to Terminate Renewal |         5 |       1     |    0.8   | 0.889 | 0.833 |
| llm_few_shot | Change of Control           |         1 |       1     |    1     | 1     | 1     |
| llm_few_shot | Anti-Assignment             |         8 |       0.875 |    0.875 | 0.875 | 0.875 |
| llm_few_shot | Non-Compete                 |         2 |       0.667 |    1     | 0.8   | 0.909 |
| llm_few_shot | Exclusivity                 |         3 |       0.667 |    0.667 | 0.667 | 0.667 |
| llm_few_shot | IP Ownership Assignment     |         5 |       0.833 |    1     | 0.909 | 0.962 |
| llm_few_shot | Governing Law               |         9 |       1     |    1     | 1     | 1     |
| llm_few_shot | Audit Rights                |         6 |       0.75  |    1     | 0.857 | 0.938 |
| llm_few_shot | Insurance                   |         2 |       1     |    1     | 1     | 1     |

## cascade (llm_sample)

| engine   | clause                      |   support |   precision |   recall |    f1 |    f2 |
|:---------|:----------------------------|----------:|------------:|---------:|------:|------:|
| cascade  | Cap on Liability            |         6 |       1     |    1     | 1     | 1     |
| cascade  | Uncapped Liability          |         1 |       1     |    1     | 1     | 1     |
| cascade  | Termination for Convenience |         4 |       0.571 |    1     | 0.727 | 0.87  |
| cascade  | Renewal Term                |         5 |       1     |    0.8   | 0.889 | 0.833 |
| cascade  | Notice to Terminate Renewal |         5 |       1     |    0.8   | 0.889 | 0.833 |
| cascade  | Change of Control           |         1 |       0.5   |    1     | 0.667 | 0.833 |
| cascade  | Anti-Assignment             |         8 |       0.875 |    0.875 | 0.875 | 0.875 |
| cascade  | Non-Compete                 |         2 |       0.667 |    1     | 0.8   | 0.909 |
| cascade  | Exclusivity                 |         3 |       1     |    0.667 | 0.8   | 0.714 |
| cascade  | IP Ownership Assignment     |         5 |       1     |    1     | 1     | 1     |
| cascade  | Governing Law               |         9 |       1     |    1     | 1     | 1     |
| cascade  | Audit Rights                |         6 |       0.833 |    0.833 | 0.833 | 0.833 |
| cascade  | Insurance                   |         2 |       1     |    1     | 1     | 1     |
