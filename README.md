# DocTrace Rings

### Document Forensics and Fraud-Ring Discovery for Indian Lending

DocTrace Rings is an open-source prototype designed to help lending institutions identify suspicious modifications in financial documents and discover potential coordination patterns across multiple loan applications.

It combines PDF integrity analysis, bank-document provenance checks, document-level evidence scoring, and cross-application similarity analysis into one reviewer-oriented workflow.

> **Disclaimer:** DocTrace Rings is a decision-support prototype. It does not establish fraud, determine borrower intent, or automatically make lending decisions.

---

## Table of Contents

- [Overview](#overview)
- [The Problem](#the-problem)
- [How DocTrace Works](#how-doctrace-works)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Risk Assessment](#risk-assessment)
- [Reviewer Dashboard](#reviewer-dashboard)
- [Technology Stack](#technology-stack)
- [Installation](#installation)
- [Running DocTrace](#running-doctrace)
- [Docker](#docker)
- [Benchmark and Evaluation](#benchmark-and-evaluation)
- [Project Structure](#project-structure)
- [Privacy and Responsible Use](#privacy-and-responsible-use)
- [Limitations](#limitations)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [Team](#team)
- [References](#references)
- [License](#license)

---

## Overview

Financial documents such as bank statements and salary slips are commonly used during loan applications. However, these documents can be modified, reconstructed, or manipulated before submission.

Traditional verification approaches may focus on individual document inconsistencies. They can miss repeated editing patterns or relationships between seemingly unrelated applications.

DocTrace Rings approaches this problem through three complementary layers:

1. **Document Integrity Analysis:** Examines PDF structure, metadata, text, fonts, revisions, transaction balances, and payslip consistency.
2. **Bank Provenance Analysis:** Compares document-generation characteristics against locally available reference profiles.
3. **Fraud-Ring Discovery:** Compares document fingerprints and explores suspicious relationships across multiple applications.

The objective is to provide reviewers with explainable evidence rather than an unexplained fraud prediction.

## The Problem

Loan applications may contain financial documents that have been:

- Edited using PDF editors.
- Reconstructed from screenshots or exported documents.
- Modified through text overlays.
- Manipulated to change transaction amounts or balances.
- Altered to misrepresent salary, employment, or financial activity.
- Reused across multiple applications with similar editing characteristics.

Individual document verification does not necessarily reveal coordinated activity.

For example, several applications may contain different-looking bank statements but share unusual PDF-generation characteristics, repeated editing patterns, or other suspicious similarities.

DocTrace attempts to identify both document-level anomalies and potential cross-application relationships.

---

## How DocTrace Works

### 1. Document Integrity Analysis

The first layer examines the internal characteristics of uploaded financial PDFs.

It looks for signals such as:

- PDF metadata inconsistencies.
- Hidden or overlapping text.
- Unusual font characteristics.
- Text writing-order anomalies.
- Incremental PDF revisions.
- Suspicious document modifications.
- Transaction balance inconsistencies.
- Payslip arithmetic inconsistencies.

For bank statements, the system can examine transaction sequences and running balances.

For payslips, it can examine relationships between salary components, deductions, and net pay.

### 2. Bank Provenance Analysis

Different banks and document-generation systems may produce PDFs with characteristic metadata and structural patterns.

DocTrace compares available document characteristics against locally maintained reference profiles.

The purpose is to identify possible inconsistencies between a document and its claimed source.

This is a reference-based comparison, not cryptographic proof that a document originated from a particular bank.

### 3. Fraud-Ring Discovery

The third layer compares suspicious characteristics across applications.

DocTrace generates a document fingerprint called **Forgery DNA** from selected anomaly and editing characteristics.

It then uses MinHash similarity and graph relationships to explore potentially coordinated applications.

The graph can help identify:

- Repeated document-editing patterns.
- Similar document fingerprints.
- Shared identifiers where available.
- Potentially related applications.
- Groups that require additional investigation.

A relationship is a lead for human review, not proof of fraudulent coordination.

---

## Key Features

### PDF Forensics

- PDF metadata extraction.
- Font and text analysis.
- Hidden-text inspection.
- Writing-order analysis.
- Incremental revision inspection.
- Document structure analysis.

### Financial Consistency Checks

- Bank statement running-balance verification.
- Transaction sequence checks.
- Payslip arithmetic checks.
- Salary component consistency checks.

### Provenance Analysis

- Local bank reference profiles.
- PDF-generation characteristic comparison.
- Potential source inconsistencies.

### Fraud-Ring Analysis

- Forgery DNA generation.
- MinHash signature similarity.
- NetworkX relationship graphs.
- Cross-application pattern discovery.
- Coordination-oriented heuristic analysis.

### Reviewer Interface

- Streamlit-based interface.
- Document-level findings.
- Risk assessment.
- Evidence inspection.
- Application relationship visualization.

---

## System Architecture

DocTrace Rings uses a modular pipeline that separates document-level analysis from cross-application relationship analysis.

### Architecture overview

```text
                    DOCUMENT INPUT
              Bank Statements / Payslips
                           |
                           v
                  PDF PARSING LAYER
              Metadata, Text, Fonts, Pages
                           |
             +-------------+-------------+
             |             |             |
             v             v             v
       INTEGRITY       BANK           FORGERY
       ANALYSIS        PROVENANCE     DNA
             |             |             |
             |             |             v
             |             |       SIGNATURE
             |             |       SIMILARITY
             |             |       (MinHash)
             |             |             |
             v             v             v
        DOCUMENT RISK SCORE       APPLICATION GRAPH
          (Noisy-OR)                (NetworkX)
             |                          |
             |                          |
             +------------+-------------+
                          |
                          v
                    ACTION ROUTER
                          |
                          v
                  REVIEWER DASHBOARD
                 Streamlit / Plotly
```

### Architecture components

| Component | Responsibility |
| --- | --- |
| PDF Parsing Layer | Extracts PDF metadata, text, fonts, page information and document structure using PyMuPDF. |
| Integrity Analysis | Checks document structure, hidden text, writing order, revisions, transaction balances and payslip consistency. |
| Bank Provenance | Compares PDF-generation characteristics against locally available bank reference profiles. |
| Forgery DNA | Builds a signature from selected document anomalies and editing characteristics. |
| Signature Similarity | Uses MinHash similarity to compare document signatures across applications. |
| Application Graph | Uses NetworkX to represent relationships between applications and identify potentially coordinated groups. |
| Risk Combiner | Combines document-level evidence into a heuristic risk score using a Noisy-OR calculation. |
| Action Router | Uses the available document and group-level findings to suggest a review action. |
| Reviewer Dashboard | Presents findings, evidence, document comparisons and application relationships through Streamlit and Plotly. |

### Processing flow

1. **Document submission:** A reviewer uploads a bank statement or payslip.
2. **PDF parsing:** PyMuPDF extracts the document's readable content and structural information.
3. **Parallel document analysis:** Integrity checks and bank-provenance checks examine the parsed document. Forgery DNA is generated from selected findings.
4. **Document risk assessment:** The risk combiner combines applicable document-level evidence.
5. **Cross-application comparison:** Forgery DNA signatures are compared with signatures from other applications. The graph layer represents detected relationships.
6. **Review routing:** The action router considers the available document and group-level findings.
7. **Human review:** The dashboard displays the evidence and suggested next action.

The document risk score and application graph serve different purposes. The document score evaluates evidence within an individual application, while the graph explores possible relationships across applications. A graph connection does not, by itself, establish that an applicant has committed fraud.

### Repository-level structure

The codebase is separated into the following areas:

- `app/` — Streamlit reviewer interface.
- `src/doctrace/parse/` — PDF parsing and document extraction.
- `src/doctrace/checks/` — Integrity and financial consistency checks.
- `src/doctrace/provenance/` — Bank reference-profile comparison.
- `src/doctrace/rings/` — Forgery DNA and application graph analysis.
- `src/doctrace/score/` — Document risk-score calculation.
- `bench/` — Synthetic data generation and evaluation.
- `tests/` — Automated tests.
- `LICENSE` — MIT licence governing the project's distribution.

---

## Risk Assessment

DocTrace uses a rule-based evidence-scoring system. It does not currently use a fraud classifier trained on a large, independently labelled real-world dataset.

The document risk combiner uses a Noisy-OR calculation to combine evidence strengths.

Let:

- `p_i` represent the configured evidence strength of finding `i`.
- `n` represent the number of applicable findings.
- `R` represent the combined document risk score.

Each evidence strength is represented by a value between 0 and 1.

The calculation is:

```text
R = 1 - (1 - p_1) × (1 - p_2) × ... × (1 - p_n)
```

Equivalently:

```text
R = 1 - ∏(1 - p_i), for i = 1 to n
```

The implementation derives each finding's contribution from its severity and configured rule weight before combining the evidence.

### Example

Suppose a document has two findings:

```text
Finding 1 evidence strength: 0.40
Finding 2 evidence strength: 0.50
```

The combined score is:

```text
R = 1 - (1 - 0.40) × (1 - 0.50)

R = 1 - (0.60 × 0.50)

R = 0.70
```

The combined score is therefore `0.70`.

This calculation increases the combined score when additional evidence is present while keeping the result within the range from 0 to 1.

**Important interpretation:** Noisy-OR is a scoring combination method. It does not prove that the findings are statistically independent, and the resulting score is not a calibrated probability that an applicant has committed fraud.

### Suggested actions

| Action | Meaning |
| --- | --- |
| Continue | The current checks did not identify significant warning signals. |
| Account Aggregator Step-up | Obtain bank-sourced verification where available. |
| Manual Review | A reviewer should investigate the supporting findings. |
| Hold for Investigation | Pause the workflow while strong document or group-level concerns are investigated. |

DocTrace does not automatically reject borrowers or make credit decisions.

Account Aggregator integration is not currently implemented. The prototype only recommends it as a possible verification step.

---

## Reviewer Dashboard

The reviewer interface is built using Streamlit.

It is intended to provide a single place to:

- Upload financial documents.
- Inspect document analysis results.
- Review integrity findings.
- Examine financial consistency checks.
- View risk assessment results.
- Explore relationships between applications.
- Investigate supporting evidence.

The dashboard is designed to support human investigation rather than replace it.

---

## Technology Stack

| Technology | Purpose |
| --- | --- |
| Python | Core implementation |
| PyMuPDF | PDF parsing and structural inspection |
| Streamlit | Reviewer interface |
| Plotly | Interactive visualizations |
| NetworkX | Application relationship graphs |
| MinHash | Document signature similarity |
| pytest | Automated testing |
| Ruff | Code quality and linting |
| Docker | Containerized execution |

---

## Installation

### Requirements

- Python 3.11 or newer.
- Git.
- pip.
- Docker (optional).

### Clone the repository

```bash
git clone https://github.com/paulsagar7796-cmyk/doctrace-rings.git
cd doctrace-rings
```

### Create a virtual environment

Linux/macOS:

```bash
python -m venv .venv
source .venv/bin/activate
```

Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

### Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

---

## Running DocTrace

### Start the reviewer dashboard

```bash
streamlit run app/streamlit_app.py
```

Streamlit will provide a local URL in the terminal. Open it in your browser.

### Run the tests

```bash
pytest
```

### Run lint checks

```bash
ruff check .
```

### Generate benchmark data

```bash
python -m bench.generate --seed 7
```

### Evaluate the benchmark

```bash
python -m bench.evaluate
```

### Held-out evaluation workflow

Prepare the held-out evaluation:

```bash
python -m bench.heldout prepare
```

Run the scoring step:

```bash
python -m bench.heldout score
```

Refer to `bench/config.toml` and the `bench/heldout_test/` directory for the corresponding configuration and evaluation data.

---

## Docker

Build the image:

```bash
docker build -t doctrace-rings .
```

Run the application:

```bash
docker run --rm -p 8501:8501 doctrace-rings
```

Open:

```text
http://localhost:8501
```

---

## Benchmark and Evaluation

DocTrace includes a synthetic benchmark generator and evaluation workflow.

The benchmark is intended to test document integrity detection and cross-application relationship analysis under controlled conditions.

### Synthetic benchmark composition

The reported benchmark includes:

| Document category | Count |
| --- | ---: |
| Genuine bank statements | 120 |
| Genuine payslips | 120 |
| Edited statement copies | 60 |
| Reconstructed statements | 30 |
| Edited payslips | 30 |

### Bank statement evaluation

Reported results:

| Method | Edited statements detected | Reconstructed statements detected | Genuine statements falsely flagged |
| --- | ---: | ---: | ---: |
| DocTrace | 60/60 | 30/30 | 0/60 |
| Metadata-only baseline | 40/60 | 30/30 | 0/60 |
| Balance-only baseline | 40/60 | 0/30 | 0/60 |

### Edited-line localization

| Editing method | Flagged | Correctly localized |
| --- | ---: | ---: |
| Overlay/retyping | 20/20 | 20/20 |
| Removal/retyping | 20/20 | 19/20 |
| Careful editing with later balances corrected | 20/20 | 17/20 |

### Payslip evaluation

| Metric | Reported result |
| --- | ---: |
| Edited payslips detected | 30/30 |
| Genuine payslips falsely flagged | 0/60 |

### Processing performance

| Metric | Reported result |
| --- | ---: |
| Median processing time | 0.18 seconds |
| Slowest processing time | 0.39 seconds |

These figures were reported for a particular laptop-based benchmark environment and should not be interpreted as universal processing performance.

### Fraud-ring evaluation

The reported synthetic ring evaluation includes:

| Metric | Reported result |
| --- | ---: |
| Simulated rings detected | 4/4 |
| Ring applications detected | 28/28 |
| Clean-looking ring members detected | 8/8 |
| Genuine applications in flagged groups | 0/300 |
| Family members sharing a phone flagged as a ring | No |

These results are based on simulated groups and do not demonstrate equivalent performance on real-world fraud networks.

### Private document evaluation

The reported private evaluation included:

- 10 genuine bank statements from 3 Indian banks.
- 4 externally edited statements, of which 1 was unreadable.
- 3 readable edited statements flagged.
- 5 reconstructed statements flagged.
- 2,753 genuine transaction rows.
- 0 false balance breaks.

This is a small preliminary evaluation and should not be treated as evidence of generalizable real-world detection accuracy.

### Evaluation limitations

The benchmark results are controlled experimental results. They do not establish:

- Real-world fraud detection rates.
- Generalization across every Indian bank.
- Generalization across all PDF editors.
- Production-level false-positive rates.
- Calibrated fraud probabilities.

Further testing on independently labelled, representative datasets is necessary.

---

## Project Structure

```text
doctrace-rings/
│
├── app/
│   └── streamlit_app.py
│
├── src/
│   └── doctrace/
│       ├── parse/
│       ├── checks/
│       ├── provenance/
│       ├── rings/
│       └── score/
│
├── bench/
│   ├── generate.py
│   ├── evaluate.py
│   ├── config.toml
│   └── heldout_test/
│
├── tests/
│
├── config/
│
├── requirements.txt
├── Dockerfile
├── README.md
└── LICENSE
```

The tree above is a high-level representation of the repository. Refer to the actual repository for the complete file list.

---

## Privacy and Responsible Use

Financial documents contain sensitive personal and financial information.

Anyone deploying or evaluating DocTrace should:

- Use synthetic or appropriately authorized documents during development.
- Restrict access to uploaded documents.
- Avoid exposing personal information in logs.
- Apply appropriate retention and deletion policies.
- Secure document storage and processing environments.
- Obtain appropriate authorization before processing real borrower documents.
- Ensure that human reviewers examine the evidence before taking action.

Local processing does not automatically establish compliance with applicable data-protection laws.

Organizations deploying the system must independently assess their legal, security, and operational obligations.

---

## Limitations

DocTrace Rings is an experimental prototype. Its current limitations include:

1. **PDF dependence:** The current workflow is designed around readable PDF documents. Scanned documents may not be supported by all analysis paths.
2. **Reference coverage:** Bank provenance analysis depends on the availability and quality of local bank reference profiles.
3. **Heuristic scoring:** The risk score is not a calibrated probability of fraud.
4. **Graph interpretation:** Graph relationships can produce misleading connections, particularly when identifiers are missing, shared, or common.
5. **Human verification:** Similarity and graph connections require investigation before conclusions are drawn.
6. **Dataset size:** The real-document evaluation is small and cannot establish broad generalization.
7. **External verification:** Account Aggregator integration is not currently implemented.
8. **Production readiness:** The prototype requires further security, performance, and operational validation before production deployment.

---

## Roadmap

Potential future development areas include:

- Improved multi-document and multi-applicant handling.
- Stronger graph relationship validation.
- Better handling of missing identifiers.
- More robust PDF revision and editing analysis.
- Expanded bank reference profiles.
- Scanned-document and OCR support.
- Larger independently labelled evaluation datasets.
- Better false-positive analysis.
- Secure document handling and audit trails.
- External verification integrations.
- More detailed reviewer explanations.

The roadmap is subject to evaluation results and implementation priorities.

---

## Contributing

Contributions are welcome.

To contribute:

1. Fork the repository.
2. Create a feature branch.
3. Make a focused change.
4. Add or update tests.
5. Run the test suite.
6. Run lint checks.
7. Submit a pull request describing the change.

Before submitting a major feature, open an issue to discuss the proposed implementation.

Please avoid submitting real borrower documents, personal financial information, or confidential banking data.

---

## Team

**DocTrace Rings Contributors**

- Kankan Kalita
- Sagar Paul
- Additional contributors: see the repository history.

---

## References

The project uses established open-source technologies and document-analysis techniques.

- [PyMuPDF Documentation](https://pymupdf.readthedocs.io/)
- [Streamlit Documentation](https://docs.streamlit.io/)
- [NetworkX Documentation](https://networkx.org/documentation/stable/)
- [Plotly Documentation](https://plotly.com/python/)
- [pytest Documentation](https://docs.pytest.org/)
- [Ruff Documentation](https://docs.astral.sh/ruff/)

---

## License

This project is licensed under the MIT License.

See the [LICENSE](LICENSE) file for the full license text.

```text
MIT License

Copyright (c) 2026 DocTrace Rings contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
