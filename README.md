🔎 DocTrace Rings

Document forensics and fraud-ring discovery for Indian lending.

Detect document tampering. Verify document provenance. Identify suspicious relationships across loan applications.

DocTrace Rings is an open-source prototype that analyses PDF bank statements and payslips for signs of manipulation, compares statements against known document-generation profiles, and explores links between suspicious applications.

Instead of relying on a single fraud score, DocTrace combines three layers of evidence into an explainable review workflow.

«Project status: Working research and hackathon prototype.
Focus: FinTech · Document Forensics · Fraud Detection · Graph Analysis
Runtime: Local-first processing
Language: Python 3.11+»

---

Table of Contents

- "Overview" (#overview)
- "The Problem" (#the-problem)
- "How DocTrace Works" (#how-doctrace-works)
- "Core Features" (#core-features)
- "System Architecture" (#system-architecture)
- "Risk Assessment" (#risk-assessment)
- "Reviewer Application" (#reviewer-application)
- "Technology Stack" (#technology-stack)
- "Installation" (#installation)
- "Running the Application" (#running-the-application)
- "Benchmark and Evaluation" (#benchmark-and-evaluation)
- "Using Private Bank Documents" (#using-private-bank-documents)
- "Repository Structure" (#repository-structure)
- "Privacy and Responsible Use" (#privacy-and-responsible-use)
- "Known Limitations" (#known-limitations)
- "Roadmap" (#roadmap)
- "Contributing" (#contributing)
- "Team" (#team)
- "References" (#references)
- "License" (#license)

---

Overview

Loan applications increasingly rely on digitally submitted financial documents. However, PDF bank statements and salary slips can be modified before submission.

Traditional arithmetic and metadata checks may fail when a forger carefully changes a transaction, recalculates subsequent balances, or rebuilds a document.

DocTrace approaches this problem through three complementary layers:

Layer| Question| Purpose
Integrity Analysis| Has the document been altered?| Find internal inconsistencies and structural traces of editing.
Bank Provenance| Does the document resemble genuine statements from the claimed bank?| Identify unusual document-generation characteristics.
Fraud-Ring Analysis| Are suspicious applications connected?| Discover recurring editing tools, devices and employer relationships.

The result is an explainable risk assessment with suggested actions for a human reviewer.

Core design principles:

- Evidence before predictions.
- Explainability instead of black-box decisions.
- Local processing instead of external document uploads.
- Cross-application analysis instead of isolated document checks.
- Reproducible benchmarks instead of unsupported performance claims.

---

The Problem

Digital lenders and NBFCs frequently receive bank statements and payslips as PDFs.

These documents can be manipulated through ordinary PDF editing software.

A fraudulent applicant may:

- Increase salary credits.
- Modify transaction amounts.
- Change balances throughout a statement.
- Replace or recreate entire PDF pages.
- Reuse a forgery template across multiple applications.
- Submit documents produced using a common forgery kit.

A document may look convincing while containing traces of manipulation in its structure, metadata, fonts or writing order.

The problem becomes more difficult when several applications are connected through a common forgery kit, device or suspicious employer.

Why single-document analysis is insufficient

A document can have internally consistent arithmetic and still be fabricated.

Similarly, two suspicious applications might have individually plausible documents but share a common editing method.

DocTrace therefore examines both the individual document and its relationships with other applications.

---

How DocTrace Works

1. Integrity Analysis

Does the document agree with itself?

The integrity layer examines PDF structure and financial consistency.

Implemented checks include:

- Metadata analysis: examines document creator, producer and creation/modification information.
- Hidden text detection: identifies text concealed by overlays or other PDF elements.
- Font inconsistency: detects unusual font changes and duplicated font resources.
- Text-writing order: examines unusual writing order and patterns associated with rewritten transaction rows.
- Revision recovery: examines incremental PDF revisions and recovers earlier document content when available.
- Running-balance verification: recalculates transaction balances and checks closing balances.
- Indian banking formats: examines IFSC formats, UPI/IMPS references, NEFT UTRs, dates and digit grouping.
- Statement layout analysis: handles different transaction table arrangements, including split headers and Dr/Cr formats.

Payslip verification

The prototype also performs basic payslip consistency checks:

- Gross earnings versus individual earning components.
- Total deductions versus deduction components.
- Gross pay minus deductions versus net pay.
- Basic provident fund consistency checks.
- Professional-tax plausibility checks.
- Optional net-pay comparison against a supplied bank statement.

These payroll checks are heuristics, not definitive statutory or employment-law verification.

2. Bank Provenance Analysis

Does the claimed bank appear to have produced this PDF?

Different banks and statement-generation systems can leave recurring structural characteristics in their PDFs.

DocTrace builds bank-specific reference profiles from genuine statements supplied locally.

The profiles examine characteristics such as:

- PDF producer and creator.
- PDF version.
- Encryption and document protection.
- Font collections.
- Page dimensions.
- Cross-reference structure.
- Internal page layout.

A submitted statement is compared against the available bank profile.

This can help identify documents that were rebuilt using unrelated software, even when their transaction arithmetic is internally consistent.

Important: Provenance verification requires a reference profile for the relevant bank. The included demonstration profiles use fictional banks. Unknown banks cannot receive a meaningful bank-specific provenance assessment.

3. Fraud-Ring Analysis

Has the same forgery method appeared in other applications?

DocTrace extracts a document signature called Forgery DNA.

It uses selected anomalies that may distinguish manipulated documents, including:

- Unusual editing software.
- Unexpected fonts.
- Retyped text characteristics.
- Document reconstruction patterns.
- Other structural editing traces.

The signatures are compared using MinHash similarity.

A NetworkX graph then represents relationships between loan applications.

Potential links include:

Relationship| Purpose
Shared device| Find applications associated with the same device identifier.
Shared forgery kit| Find documents with similar manipulation signatures.
Shared small employer| Identify uncommon employers appearing across applications.
Loan agent concentration| Use agent concentration as supporting group evidence, not as an independent link.

The system ranks connected groups using a heuristic coordination score and the proportion of their documents carrying warnings.

This layer is experimental. A graph association is not proof of fraud, and all links require human verification.

---

System Architecture

flowchart TD
    A["PDF Upload<br/>Bank Statement / Payslip"]
    B["PDF Parser<br/>PyMuPDF"]
    
    C["Integrity Analysis"]
    D["Bank Provenance"]
    E["Forgery DNA"]
    
    F["Risk Combiner<br/>Noisy-OR"]
    G["Ring Graph<br/>NetworkX + MinHash"]
    
    H["Action Router"]
    I["Reviewer Application<br/>Streamlit + Plotly"]

    A --> B
    B --> C
    B --> D
    B --> E

    C --> F
    D --> F
    E --> G

    F --> H
    G --> H
    H --> I

Processing pipeline

1. A PDF is uploaded.
2. PyMuPDF extracts document structure, metadata, text and page information.
3. Applicable integrity checks are executed.
4. Bank provenance is evaluated when a reference profile is available.
5. Selected findings contribute to a document-specific Forgery DNA signature.
6. The risk combiner calculates a heuristic evidence score.
7. The ring layer compares the application with the available application stream.
8. The action router suggests an appropriate review action.
9. The reviewer application presents the findings and available visual evidence.

---

Core Features

Feature| Description| Status
PDF Structural Analysis| Inspect metadata, fonts and document structure.| Implemented
Incremental Revision Analysis| Recover earlier content when revisions are preserved.| Implemented
Running-Balance Verification| Recalculate readable transaction tables.| Implemented
Indian Banking Checks| Validate selected banking references and formats.| Implemented
Payslip Analysis| Examine arithmetic and selected deduction rules.| Implemented
Bank Provenance| Compare against locally available reference profiles.| Implemented
Forgery DNA| Generate MinHash signatures from selected anomalies.| Implemented
Application Graph| Explore relationships across simulated applications.| Implemented
Explainable Risk Score| Combine weighted findings using Noisy-OR.| Implemented
Reviewer Dashboard| Display document findings, evidence and review queues.| Implemented
CSV/JSON Export| Export findings and case summaries.| Implemented
Scanned Document Forensics| OCR and image-based manipulation analysis.| Not implemented
Account Aggregator Integration| Retrieve statements directly through AA.| Not implemented
Production Lender API| External integration and production deployment.| Planned

---

Risk Assessment

DocTrace uses a transparent rule-based scoring system rather than a model trained on unavailable real-world fraud labels.

The current implementation combines weighted findings using a Noisy-OR calculation.

For finding probabilities or evidence strengths (p_i), the combination is:

[
R = 1-\prod_{i=1}^{n}(1-p_i)
]

The implementation uses the severity of each finding and its configured rule weight to calculate its contribution.

This allows multiple independent warning signals to increase the overall score without allowing the score to exceed 1.

The resulting score is a heuristic evidence score, not a calibrated probability of fraud.

Suggested actions

Action| Meaning
Continue| No significant warning was identified by the current checks.
Account Aggregator Step-up| Obtain bank-sourced verification where available.
Manual Review| A reviewer should investigate the supporting findings.
Hold for Investigation| Pause the workflow while investigating strong document or group-level concerns.

DocTrace does not automatically reject borrowers or make credit decisions.

Account Aggregator integration is not currently implemented; the prototype only recommends it as a possible verification step.

---

Reviewer Application

The Streamlit application provides an interface for inspecting documents and investigating simulated application relationships.

Application capabilities

- Upload PDF bank statements and payslips.
- Enter passwords for supported locked PDF statements.
- View the suggested action and document risk score.
- Inspect individual findings and their available page-level evidence.
- View highlighted PDF regions where supported.
- Compare applications against the simulated application stream.
- Explore suspicious groups and their relationships.
- Inspect the simulated review queue.
- Export CSV summaries and JSON finding records.
- Explore benchmark documents with known synthetic ground truth.

Application tabs

Tab| Purpose
Upload Statements| Analyse submitted PDFs.
Sample Documents| Inspect fictional genuine, edited and reconstructed documents.
Ring View| Visualise application relationships.
Review Queue| Explore suggested actions across the simulated application stream.
Benchmark Results| View generated evaluation results.

---

Technology Stack

Component| Technology
Programming Language| Python 3.11+
PDF Parsing| PyMuPDF
Data Handling| pandas
Graph Analysis| NetworkX
Similarity Estimation| MinHash
Reviewer Interface| Streamlit
Visualisation| Plotly
Testing| pytest
Code Quality| Ruff
Containerisation| Docker

The current architecture deliberately favours deterministic checks and inspectable evidence over a black-box machine-learning model.

---

Installation

Prerequisites

- Python 3.11 or later.
- Git.
- pip.
- Docker (optional).

1. Clone the repository

git clone https://github.com/paulsagar7796-cmyk/doctrace-rings.git

cd doctrace-rings

2. Create a virtual environment

Linux / macOS

python3.11 -m venv .venv

source .venv/bin/activate

Windows PowerShell

py -3.11 -m venv .venv

.venv\Scripts\Activate.ps1

3. Install dependencies

python -m pip install --upgrade pip

pip install -r requirements.txt

pip install -e .

---

Running the Application

Step 1: Generate demonstration data

python -m bench.generate --seed 7

This generates the fictional bank statements, payslips, tampered documents and simulated application stream.

The generated data is stored in:

bench/out/

Step 2: Evaluate the benchmark

python -m bench.evaluate

This executes the document and application-stream evaluation and generates:

bench/out/results.md
bench/out/analysis.json

The benchmark output is generated locally and is not committed by default.

Step 3: Launch the reviewer dashboard

streamlit run app/streamlit_app.py

Open:

http://localhost:8501

The application is designed for local execution.

Step 4: Run the tests

pytest

Step 5: Run code-quality checks

ruff check .

---

Docker Deployment

A Dockerfile is included to package the reviewer application together with the generated fictional demonstration data.

Build the image:

docker build -t doctrace-rings .

Run the application:

docker run --rm -p 8501:8501 doctrace-rings

Open:

http://localhost:8501

The container generates its demonstration benchmark during the image build.

Only use the local Docker deployment with documents you are authorised to process. Do not expose the reviewer application publicly without adding appropriate authentication, access controls and security protections.

---

Benchmark and Evaluation

DocTrace uses two evaluation settings:

1. A private evaluation involving real Indian bank statements.
2. A reproducible public benchmark using fictional banks and generated application streams.

These evaluations serve different purposes and must not be interpreted as equivalent evidence.

1. Private Real-Document Evaluation

The private evaluation uses:

- 10 genuine e-statements from three Indian banks.
- Four edited copies produced outside the development team using three PDF editing tools; one edited copy could not be opened.
- Five statements rebuilt from scratch by the development team.

Only aggregate results are published. The underlying financial documents are not included in the public repository.

Measure| Observed result
Genuine statements incorrectly flagged| 0/10
Readable externally edited statements flagged| 3/3
Unopenable edited copy| Sent for step-up review
Statements rebuilt from scratch flagged| 5/5
Genuine transaction rows rechecked| 2,753
False balance breaks on genuine statements| 0

Interpretation: These are encouraging preliminary observations, not a statistically reliable estimate of real-world fraud detection performance.

The initial evaluation produced false positives. General fixes were made after examining the same small private dataset. The current results therefore should not be described as an independent blind evaluation.

2. DocTrace-Bench v0.1

The public benchmark generates fictional bank statements and payslips using a fixed random seed.

The benchmark includes:

- Three fictional banks.
- 120 genuine bank statements.
- 120 genuine payslips.
- 60 edited statement copies.
- 30 reconstructed statements.
- 30 edited payslips.
- Separate training and test data for provenance profiles.

Statement evaluation

Results on the generated test split:

Measure| DocTrace| Metadata-only| Balance-only
Edited statements detected| 60/60| 40/60| 40/60
Rebuilt fakes detected| 30/30| 30/30| 0/30
Genuine statements incorrectly flagged| 0/60| 0/60| 0/60

Edited-line localisation

Editing method| Flagged| Edited amount located
White-box overlay and retyping| 20/20| 20/20
Removal and retyping| 20/20| 19/20
Careful editing with later balances corrected| 20/20| 17/20

The careful-edit evaluation is particularly interesting because the original arithmetic and metadata can be preserved. In this configuration, the detector uses document-writing structure to identify the edited area.

Payslip evaluation

Measure| Result
Genuine payslips incorrectly flagged| 0/60
Edited payslips detected| 30/30

Processing time

The benchmark recorded a median of approximately 0.18 seconds per document and a slowest observed time of 0.39 seconds on one laptop core.

These measurements belong to the included synthetic benchmark and are not universal performance guarantees.

3. Fraud-Ring Evaluation

The ring layer is evaluated using a generated application stream containing:

- 300 genuine applications.
- 30 unrelated lone forgers.
- Four simulated forgery rings of seven applicants each.
- Fictional agents, employers and devices.

Measure| Observed result
Simulated rings identified| 4/4
Ring applications flagged| 28/28
Clean-looking ring members identified| 8/8
Genuine applications inside flagged groups| 0/300
Family sharing a phone incorrectly flagged as a ring| No

These results demonstrate the implemented mechanism on the generated configuration. They do not establish real-world fraud prevalence, precision or recall.

Reproducing the benchmark

Run:

python -m bench.generate --seed 7

python -m bench.evaluate

The fixed seed makes the fictional benchmark reproducible.

4. Held-Out Editor Evaluation

The repository also includes a separate held-out editor testing workflow.

Prepare the test documents:

python -m bench.heldout prepare

An independent tester should edit the generated statements using the editors listed in:

bench/config.toml

The instructions and answer sheet are stored in:

bench/heldout_test/

After the independent edits are completed, run:

python -m bench.heldout score

This generates results for the held-out editing evaluation.

Results should only be published after the independent edits and scoring have actually been completed.

---

Using Private Bank Documents

The repository supports an optional private evaluation using locally supplied documents.

Expected directory structure:

data/
└── private/
    ├── genuine/
    │   ├── bank_a/
    │   │   ├── statement_01.pdf
    │   │   └── statement_02.pdf
    │   └── bank_b/
    │       └── statement_01.pdf
    │
    ├── edited/
    │   └── bank_a/
    │       └── edited_statement.pdf
    │
    ├── rebuilt/
    │   └── bank_a/
    │       └── rebuilt_statement.pdf
    │
    └── passwords.txt

Place genuine, edited and rebuilt PDFs into their corresponding folders.

For encrypted documents, passwords can optionally be provided in "passwords.txt", with one password per line.

Run the evaluation:

python -m bench.evaluate_private

To create bank-specific reference fingerprints locally:

python -m bench.evaluate_private --save-model

This writes:

data/private/model.json

The generated model is used locally by the reviewer application when available.

Important data-handling rules:

- Use documents you have permission to process.
- Keep real statements outside the public repository.
- Never publish real-bank fingerprint models.
- Do not share personal financial information through public issues or pull requests.
- Verify the generated ".gitignore" protections before committing changes.

---

Repository Structure

doctrace-rings/
│
├── app/
│   └── streamlit_app.py
│
├── bench/
│   ├── banks.py
│   ├── people.py
│   ├── tamper.py
│   ├── generate.py
│   ├── evaluate.py
│   ├── evaluate_private.py
│   ├── heldout.py
│   ├── config.toml
│   └── heldout_test/
│
├── experiments/
│   └── go_nogo.py
│
├── src/
│   └── doctrace/
│       ├── checks/
│       │   ├── balance.py
│       │   ├── formats.py
│       │   ├── payslip.py
│       │   └── structure.py
│       │
│       ├── parse/
│       │   ├── pdf.py
│       │   ├── revisions.py
│       │   ├── statement.py
│       │   └── payslip.py
│       │
│       ├── provenance/
│       │   └── fingerprint.py
│       │
│       ├── rings/
│       │   ├── dna.py
│       │   └── graph.py
│       │
│       ├── score/
│       │   └── combiner.py
│       │
│       ├── finding.py
│       ├── money.py
│       ├── export.py
│       ├── pipeline.py
│       └── router.py
│
├── tests/
│
├── .streamlit/
├── Dockerfile
├── requirements.txt
├── pyproject.toml
├── .gitignore
└── README.md

---

Privacy and Responsible Use

DocTrace is designed around local-first document analysis.

Privacy principles

- Uploaded documents are processed by the local application rather than an external document-analysis API.
- The normal upload workflow does not intentionally persist uploaded files to the repository.
- Private bank statements and payslips remain outside the public benchmark.
- Real-bank fingerprints are generated and stored locally.
- Public benchmark documents use fictional banks and generated financial data.

Local processing is a technical privacy measure, not a certification of compliance with any data-protection law.

Responsible decision-making

DocTrace is intended to assist human reviewers.

It is not intended to:

- Automatically reject loan applicants.
- Treat unusual metadata as conclusive evidence of fraud.
- Treat a shared device or employer as proof of criminal activity.
- Replace direct bank verification.
- Make decisions about a person's creditworthiness.

A suspicious relationship should always be reviewed in context.

An absence of warnings does not establish that a document is genuine.

---

Known Limitations

The current version is a prototype. Some important limitations remain:

1. Limited real-document evaluation: The private evaluation contains only a small number of statements from three banks.

2. Synthetic benchmark: Public benchmark results are generated from fictional banks and should not be interpreted as real-world performance.

3. Limited provenance coverage: Bank provenance requires suitable genuine reference documents. Bank software updates can cause legitimate fingerprint changes.

4. Scanned documents: Image-only PDFs are not currently supported by the text-analysis pipeline. OCR and image-forensics support remain future work.

5. Revision recovery: Earlier document versions can only be recovered when the relevant incremental PDF data remains available.

6. Parsing variability: Additional Indian bank statement layouts require independent validation. Unsupported table layouts should not be treated as successfully verified.

7. Payroll heuristics: PF and professional-tax checks are simplified plausibility rules, not a complete implementation of applicable payroll regulations.

8. Multi-document matching: The current upload interface uses the first readable statement when comparing uploaded payslips. For multi-applicant batches, salary matching must not be assumed to be correctly paired. Test one applicant's documents at a time until applicant-level pairing is implemented.

9. Ring-graph limitations: The current implementation uses connected components and heuristic group scoring. Indirect relationships may propagate across a group. Empty applicant identifiers can also produce artificial relationships because the interface substitutes placeholder values. Every group and direct link requires manual verification.

10. No Account Aggregator integration: The system recommends an AA verification step but does not retrieve bank statements through the AA network.

11. No calibrated fraud probability: The displayed risk score is based on configured rule weights and is not a statistically calibrated probability.

---

Roadmap

Phase 1 — Reliability and Validation

- [ ] Complete held-out PDF editor evaluation.
- [ ] Expand genuine statements across more banks and layouts.
- [ ] Fix applicant-level statement and payslip matching.
- [ ] Handle missing device and employer identifiers safely.
- [ ] Improve graph clustering and reduce indirect false associations.
- [ ] Add comprehensive negative and adversarial tests.
- [ ] Report precision, recall and false-positive rates.

Phase 2 — Document Forensics

- [ ] Improve PDF revision and object-level inspection.
- [ ] Expand provenance fingerprints.
- [ ] Detect more document reconstruction patterns.
- [ ] Validate table parsing against additional bank layouts.
- [ ] Investigate OCR and scanned-document support.
- [ ] Expand payslip verification using configurable payroll rules.

Phase 3 — Fraud Intelligence

- [ ] Improve graph-based application clustering.
- [ ] Introduce confidence-aware relationship evidence.
- [ ] Evaluate temporal patterns across applications.
- [ ] Investigate agent and employer network analysis.
- [ ] Add reviewer feedback and case histories.

Phase 4 — Integration and Deployment

- [ ] Design a lender-facing API.
- [ ] Investigate Account Aggregator integration.
- [ ] Implement authentication and role-based access.
- [ ] Add secure deployment and audit logging.
- [ ] Evaluate the system with a lending or financial institution.

---

Contributing

Contributions are welcome, particularly in PDF forensics, financial document parsing, graph analysis and testing.

Areas where contributions are useful

- PDF manipulation and revision analysis.
- Indian bank statement layout support.
- Payslip extraction and validation.
- Graph-based fraud detection.
- Benchmark design and adversarial testing.
- Security and privacy improvements.
- Reviewer application usability.

Development workflow

1. Fork the repository.
2. Create a feature branch.
3. Make focused changes.
4. Add tests for new functionality.
5. Run the existing test suite.

pytest

ruff check .

6. Submit a pull request describing the change and its test results.

Please do not submit real customer bank statements, payslips, passwords or private bank fingerprints.

---

Team

Add the project contributors and their respective responsibilities here.

- KANKAN — Leader
- SAGAR — Lead Ai dev
- Sakib — Frontend dev
- Parash - PR and marketing 

Built for NovaStark Hacks 2026 — FinTech & Secure Banking.

---

References

- "Reserve Bank of India — Annual Reports and Banking Statistics" (https://www.rbi.org.in/)
- "RBI fraud statistics reported by PTI" (https://www.outlookbusiness.com/news/financial-institutions-report-over-10000-cases-of-fraud-involving-48000-cr-in-fy26-rbi-data)
- "Inscribe — 2025 Document Fraud Report" (https://www.inscribe.ai/reports/2025-document-fraud-report)
- "Resistant AI — Template Farms and Serial Document Fraud" (https://resistant.ai/blog/template-farms-and-serial-document-fraud)
- "Perfios — Document Tamper Check" (https://perfios.ai/sg/products/document-tamper-and-behavioural-check)
- "FinBox — Bank Statement Analysis" (https://www.finbox.in/lp/bankstatementanalyser/fraud)
- "IDfy — Spotting Fake Bank Statements" (https://idfy.com/blog/dont-bank-on-fakes-spotting-fake-bank-statements)
- "PyMuPDF Documentation" (https://pymupdf.readthedocs.io/)
- "NetworkX Documentation" (https://networkx.org/documentation/stable/)
- "Streamlit Documentation" (https://docs.streamlit.io/)

---

License

The project metadata currently declares the MIT License.

Before distributing the repository as MIT-licensed, ensure that a complete "LICENSE" file containing the MIT license text is included in the repository and that the contributors have agreed to the licensing terms.

---

<p align="center">
  <strong>DocTrace Rings</strong><br>
  Inspect the document. Examine its origins. Discover the connections.
</p>
