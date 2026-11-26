# DocTrace Rings

**Catch the edited bank statement, then the forgery kit and the agent behind it.**

Open-source document forensics for Indian lenders. Built for NovaStark Hacks 2026, FinTech & Secure Banking track.

> **Status: in development.**
> - The design and evaluation plan are set.
> - Numbers marked "target" haven't been measured yet.
> - "DocTrace Rings" is a working name.

## The problem

Indian digital lenders and NBFCs lend to first-time and thin-file borrowers based on documents the borrower uploads: PDF bank statements and salary slips. Changing a ₹38,000 salary credit to ₹83,000 takes a minute in any PDF editor.

Templates for fake statements are sold online ([Resistant AI](https://resistant.ai/blog/template-farms-and-serial-document-fraud)), so one forgery can turn up in many applications. Many applications also reach lenders through loan agents (DSAs), who handle the borrower's documents on the way.

**Why it matters**

- **Loans are India's largest fraud category by value.** In 2025-26, banks and financial institutions reported 8,640 fraud cases worth ₹40,774 crore in the advances category, about 85% of the ₹48,021 crore total.
  - These figures cover frauds of ₹1 lakh and above.
  - The year's total includes ₹30,199 crore from 314 older cases reported again after re-examination ([RBI data reported by PTI](https://www.outlookbusiness.com/news/financial-institutions-report-over-10000-cases-of-fraud-involving-48000-cr-in-fy26-rbi-data)).
- **Vendor data shows forged financial documents are common.** These are the vendors' own figures, from outside India:
  - Inscribe's 2025 report (US data): fake bank statements were 59% of the fraudulent documents it detected, and the use of fraudulent templates rose 49.8% from 2023 to 2024 ([report](https://www.inscribe.ai/reports/2025-document-fraud-report)).
  - Resistant AI: across more than 50 million documents, 2% of loan-underwriting and business-verification files involved serial fraud, meaning documents or templates reused across submissions ([source](https://resistant.ai/blog/template-farms-and-serial-document-fraud)).

**Why it's still hard**

- **Account Aggregator (AA) doesn't cover every case.** AA lets a lender fetch a statement straight from the bank, but it needs the borrower's consent and their bank on the network. Salary slips come from employers, so AA doesn't cover them. Lenders still receive uploaded PDFs.
- **Single-document checks miss the pattern.** A forgery kit or a fake employer only shows up when you compare applications.
- **Existing tools are closed** (see [Prior art](#prior-art)). A lender or auditor can't inspect how a flag was reached, and we found no public benchmark for this task that others can rerun.

## What it does

Every statement or payslip goes through three layers. Each finding points to a page and a line, with a reason a credit officer can check.

### 1. Integrity: does the document agree with itself?

- **Structure:** incremental saves, producer and creator metadata, fonts added after the file was created, and text drawn over hidden text.
- **Revision recovery:** when an editor saves incrementally, the earlier version stays inside the file. DocTrace rebuilds it and shows the original value beside the edited one.
- **Arithmetic:** the running balance is recomputed line by line. Changing one credit breaks every balance after it unless the forger fixes them all.
- **Indian formats:**
  - UPI, NEFT and IMPS narration patterns.
  - IFSC codes checked against the published list.
  - Indian digit grouping (₹1,23,456.00).
- **Payslips:**
  - Gross pay minus deductions equals net pay.
  - Statutory deductions (PF, professional tax, TDS) are plausible.
  - Net pay matches the salary credit in the statement.
- **Harmless re-saves:** merging or compressing a genuine PDF changes the file without changing what it says. DocTrace scores these lower than edits to the text, so genuine borrowers aren't flagged for how an agent handled their file.

### 2. Provenance: did the claimed bank produce this file?

Each bank's statement software leaves a consistent structural fingerprint: PDF version, object layout, font set, and the way text is drawn. DocTrace learns these fingerprints from genuine statements, using structure only and never the text. A statement rebuilt from scratch can have perfect arithmetic and still fail this check.

### 3. Rings: has this forgery been seen before?

DocTrace extracts each document's "forgery DNA":
- template layout
- editor traces
- fonts introduced by edits
- logo image hashes

A graph links applications that share DNA, together with the loan agents, employers and devices behind them. Clusters reveal:

- **forgery kits** reused across applications;
- **shell employers**, whose payslips share one template and whose "employees" arrive through one agent;
- **agents** whose files keep carrying the same edits.

### Suggested actions

DocTrace never rejects a borrower by itself. It suggests the next step for a reviewer:

| Finding | Suggested action |
|---|---|
| Clean | Continue |
| Weak or harmless anomalies | Ask the borrower to share the statement through Account Aggregator |
| Strong evidence of editing | Manual review with the evidence card |
| Part of a ring | Hold the cluster and review the agent's other files |

Account Aggregator becomes the step-up for suspicious files, so honest borrowers don't face extra steps.

## How it works

```mermaid
flowchart LR
    U["Uploaded PDF<br/>statement or payslip"] --> P["Parser<br/>PyMuPDF, pikepdf"]
    P --> I["Integrity checks<br/>structure, revisions, arithmetic,<br/>Indian formats, payslip rules"]
    P --> V["Provenance<br/>bank generator fingerprint"]
    P --> D["Forgery DNA<br/>template, editor traces,<br/>fonts, logo hash"]
    I --> S["Risk combiner<br/>rules and CatBoost,<br/>SHAP reasons"]
    V --> S
    D --> G["Ring graph<br/>applications, agents,<br/>employers, devices"]
    S --> R["Action router"]
    G --> R
    R --> A["Reviewer app<br/>findings on the page,<br/>ring view, queue"]
```

| Part | Built with |
|---|---|
| PDF parsing and revision recovery | PyMuPDF, pikepdf |
| Integrity checks | Python, pandas, Razorpay's open IFSC dataset |
| Provenance fingerprints | scikit-learn one-class models |
| Risk combiner and reasons | CatBoost, SHAP |
| Forgery DNA and ring graph | NetworkX, MinHash (datasketch) |
| Reviewer app | Streamlit, Plotly |
| Packaging | Docker |

## Demo

The 5-minute live demo:

1. A judge names an amount and a PDF editor, and we change that amount on a sample statement.
2. DocTrace marks the edited line on the page within seconds. If the editor saved incrementally, it also shows the original value.
3. A statement rebuilt from scratch, with perfect arithmetic, fails the provenance check.
4. The ring view shows the same forgery kit in other applications from one agent, including a shell employer.
5. The untouched genuine statement passes.

All sample documents use fictional banks.

## Evaluation

**Data**

- **DocTrace-Bench (public):** statements and payslips from fictional banks, edited by several people using several PDF editors, plus statements rebuilt from scratch. Every edit is logged, so the changed region is known exactly.
- **Genuine set (private):** the team's own e-statements from several Indian banks, kept offline. Only aggregate results are published.
- **Simulated application streams:** applications, agents and employers generated around benchmark documents, used to test the ring layer.

**Rules**

- PDF editors used for testing are never used during development.
- Edits to genuine statements are made by someone outside the development team.
- Every reported number names the data it comes from, and simulated results are labelled.

**Metrics**

| Metric | Target | Measured |
|---|---|---|
| Edited documents flagged | ≥ 90% | not yet |
| Genuine statements wrongly flagged | ≤ 10% | not yet |
| Rebuilt fakes caught by provenance | ≥ 60% | not yet |
| Edited region located (IoU ≥ 0.5) | ≥ 80% | not yet |
| Forgery kits recovered in simulated streams (cluster purity) | ≥ 0.9 | not yet |
| Time per document on a laptop | under 5 s | not yet |

We compare against three baselines:
- a metadata-only check
- the running-balance check alone
- single-document scoring without the ring layer

## Prior art

| Area | Existing work | What DocTrace Rings adds |
|---|---|---|
| Tamper checks on single documents | Perfios, FinBox and IDfy in India; Inscribe and Ocrolus abroad | Open and auditable: each flag shows the check, the location and, where possible, the original value |
| Reuse across applications | Resistant AI detects serial document fraud and repeated templates; Inscribe's 2025 report describes document fingerprints that reveal template reuse | A ring view built around Indian lending: loan agents, employers and devices |
| Bank-sourced data | Account Aggregator framework | Used as the step-up for suspicious files only |
| Evaluation | No public benchmark found for this task | An open benchmark with held-out editors and rebuilt fakes |

## Getting started

> These commands are planned. They'll work once the first version lands (target: 7 December 2026).

```bash
git clone <repository-url>
cd <repository-folder>
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

With Docker:

```bash
docker build -t doctrace .
docker run -p 8501:8501 doctrace
```

Benchmark:

```bash
python -m bench.generate --seed 7
python -m bench.evaluate
```

## Repository layout (planned)

```text
src/doctrace/
  parse/        PDF parsing and revision recovery
  checks/       structure, arithmetic, Indian formats, payslip rules
  provenance/   bank generator fingerprints
  rings/        forgery DNA, graph and clustering
  score/        risk combiner and SHAP reasons
  router.py     suggested actions
app/            Streamlit reviewer app
bench/          fictional-bank generator, tamper logs, evaluation
data/private/   genuine documents (git-ignored, never committed)
tests/
docs/
```

## Data, privacy and safety

- Real statements and payslips never enter this repository. `data/private/` is git-ignored, and only aggregate results leave the machine.
- The public generator makes fictional banks only. We don't publish templates or fingerprints of real banks, because they would help forgers.
- DocTrace suggests actions for a human reviewer and never rejects a borrower by itself.
- Personal data is kept to a minimum and processed locally, in line with India's Digital Personal Data Protection Act, 2023.

## Limitations

- A forger who copies a bank's PDF software exactly can pass the provenance check.
- Fingerprints drift when a bank changes its statement software, so they need refreshing.
- Scanned and photographed documents are out of scope for the first version.
- Revision recovery only works when the editor saved incrementally.
- The ring layer is tested on simulated application streams, because we don't have access to a lender's real pipeline.

## Roadmap

| When | Milestone |
|---|---|
| 30 Nov 2026 | First measurement on genuine statements with blind edits |
| 7 Dec 2026 | Integrity checks, provenance, ring graph and reviewer app working end to end |
| 9 Dec 2026 | Benchmark results, walkthrough video, Round 1 submission |
| 14 Dec 2026 | Top 75 announced |
| 20 Dec 2026 | Finale demo |

Later:
- forensics for scanned documents (error level analysis, copy-move detection)
- Form 16, 26AS and AIS cross-checks
- case notes in which every sentence cites a finding
- an API for lenders

## Team

- _Name_, _role_
- _Name_, _role_

## References

- [RBI fraud data for 2025-26, reported by PTI (Outlook Business)](https://www.outlookbusiness.com/news/financial-institutions-report-over-10000-cases-of-fraud-involving-48000-cr-in-fy26-rbi-data)
- [Inscribe: 2025 Document Fraud Report](https://www.inscribe.ai/reports/2025-document-fraud-report)
- [Resistant AI: template farms and serial document fraud](https://resistant.ai/blog/template-farms-and-serial-document-fraud)
- [Resistant AI: Serial Fraud report](https://resistant.ai/hubfs/2-pagers/Resistant-SerialFraud.pdf)
- [Ocrolus Detect (Finovate)](https://finovate.com/ocrolus-adds-document-fraud-detection-to-mortgage-workflows/)
- [Perfios: document tamper check](https://perfios.ai/sg/products/document-tamper-and-behavioural-check)
- [FinBox: bank statement fraud checks](https://www.finbox.in/lp/bankstatementanalyser/fraud)
- [IDfy: spotting fake bank statements](https://idfy.com/blog/dont-bank-on-fakes-spotting-fake-bank-statements)
- [Razorpay IFSC dataset](https://github.com/razorpay/ifsc): MIT-licensed code, public-domain data, built mainly from RBI's NEFT and RTGS lists

## License

MIT (proposed; confirm before submission).
