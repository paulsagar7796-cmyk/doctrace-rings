# DocTrace Rings

**Catch the edited bank statement, then the forgery kit and the agent behind it.**

Open-source document forensics for Indian lenders. Built for NovaStark Hacks 2026, FinTech & Secure Banking track.

> **Status: working prototype (7 December 2026).**
> - All three layers, the reviewer app, the benchmark and the tests run end to end, offline.
> - Every number below names the data it was measured on. Simulated results are labelled.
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

- **Structure:** editing tools named in the file's details, modified-after-created dates, a font loaded twice on one page, text hidden under a white box with new text on top, amounts in a different font or size from the rest of the column, amounts written into the page out of order (added later), and the switch partway down a page where every row from one line on was written after the rest of the table (the trace of a careful edit that retypes the changed amount and every balance below it).
- **Revision recovery:** when an editor saves incrementally, the earlier version stays inside the file. DocTrace rebuilds it and shows the original value beside the edited one.
- **Arithmetic:** the running balance is recomputed line by line, plus the closing balance. Changing one credit breaks the balance unless the forger fixes every later line. The table reader handles headers split over several lines, a single Amount column with a Dr/Cr marker, tables whose header can't be read (columns are inferred from where amounts sit), newest-first order and overdrawn balances, without any bank-specific positions.
- **Indian formats:**
  - UPI and IMPS references (12 digits) and NEFT UTRs (16 or 22 characters).
  - IFSC code format.
  - Dates in order and inside the statement period.
  - One consistent digit grouping (Indian ₹1,23,456.00 or plain).
- **Payslips:**
  - Gross pay minus deductions equals net pay.
  - Statutory deductions are plausible: PF is 12% of basic pay or the usual ₹1,800 cap, and professional tax is at most ₹300 a month.
  - Net pay matches the salary credit in the statement.
- **Harmless re-saves:** merging or compressing a genuine PDF changes the file without changing what it says. DocTrace scores these lower than edits to the text, so genuine borrowers aren't flagged for how an agent handled their file.

### 2. Provenance: did the claimed bank produce this file?

Each bank's statement software leaves a consistent structural fingerprint: the tools named in the file, PDF version, protection, page size, font set, internal layout, and how each page's drawing instructions are put together. DocTrace learns one profile per bank from genuine statements only (a one-class model), using structure and never the text. A statement rebuilt from scratch can have perfect arithmetic and still fail this check.

Two lessons from real statements are built in: some banks write a scrambled value in the "producer" field, and banks update their software between months, so tool versions are ignored.

### 3. Rings: has this forgery been seen before?

DocTrace extracts each document's "forgery DNA": only what differs from a genuine file, such as the editing tool, fonts the bank never uses, the size of retyped text, how the pages were rebuilt, and how the edit was made. Genuine documents have empty DNA, so they are never linked by it. DNA is compared with MinHash.

A graph links applications that share a device, a forgery kit (the same editing tool, or two other specific traces) or a little-known employer. Groups are ranked by coordination (shared kit, devices, little-known employers, one loan agent), scaled by how many of their documents carry warnings. This reveals:

- **forgery kits** reused across applications;
- **shell employers** named by several applicants who arrive through one agent;
- **clean-looking applications** that belong to a ring, which single-document checks can't catch.

A loan agent alone is not a link, because one agent serves many honest customers. Unrelated forgers who use the same popular tool share nothing else, so they stay below the line, and so does a family sharing one phone.

### Suggested actions

DocTrace never rejects a borrower by itself. It suggests the next step for a reviewer:

| Finding | Suggested action |
|---|---|
| Clean | Continue |
| Weak or harmless anomalies | Ask the borrower to share the statement through Account Aggregator |
| Strong evidence of editing | Manual review with the evidence card |
| Part of a ring | Hold the cluster and review the agent's other files |

Account Aggregator becomes the step-up for suspicious files, so honest borrowers don't face extra steps.

**Why a rule score, not a trained model:** we have no real fraud labels, and a reviewer needs to see exactly why a file was flagged. Each check has a weight; findings combine with a noisy-OR, so several weak signals add up but the score never passes 1. The reasons shown are each finding's exact share of the score. A trained combiner (such as CatBoost with SHAP) can replace it once labelled data exists.

## How it works

```mermaid
flowchart LR
    U["Uploaded PDF<br/>statement or payslip"] --> P["Parser<br/>PyMuPDF, pikepdf"]
    P --> I["Integrity checks<br/>structure, revisions, arithmetic,<br/>Indian formats, payslip rules"]
    P --> V["Provenance<br/>bank generator fingerprint"]
    P --> D["Forgery DNA<br/>editing tool, fonts,<br/>retyped text, page build"]
    I --> S["Risk combiner<br/>transparent rule score,<br/>exact reasons"]
    V --> S
    D --> G["Ring graph<br/>applications, agents,<br/>employers, devices"]
    S --> R["Action router"]
    G --> R
    R --> A["Reviewer app<br/>findings on the page,<br/>ring view, queue"]
```

| Part | Built with |
|---|---|
| PDF parsing and revision recovery | PyMuPDF |
| Integrity checks | Python |
| Provenance fingerprints | one-class profile per bank, learned from genuine files |
| Risk combiner and reasons | noisy-OR rule score; every point of risk traces to a finding |
| Forgery DNA and ring graph | MinHash, NetworkX |
| Reviewer app | Streamlit, Plotly |
| Packaging | Docker |

## Demo

The 5-minute live demo:

1. A judge names an amount and a PDF editor, and we change that amount on a sample statement.
2. DocTrace marks the edited line on the page within seconds. If the editor saved incrementally, it also shows the original value.
3. A statement rebuilt from scratch, with perfect arithmetic, fails the provenance check.
4. The ring view shows the same forgery kit in other applications from one agent, including a shell employer, and two ring members whose own documents look clean.
5. The untouched genuine statement passes, and so does a family sharing one phone.

All sample documents use fictional banks.

## Evaluation

**Data**

- **Private set (real documents, kept offline):** 10 genuine e-statements from 3 Indian banks; 4 copies edited by a friend outside the team with 3 PDF tools the developers never used (one copy came back unopenable); 5 statements retyped from scratch by the team in a word processor. Only aggregate results are published.
- **DocTrace-Bench v0.1 (public, fictional banks, seed 7):** 3 fictional banks with different PDF software, 120 genuine statements and 120 payslips (half used only for training the provenance profiles), 60 edited copies made with our own development tamper kits in three styles, 30 statements rebuilt by two fake-statement kits, and 30 edited payslips.
- **Simulated application stream (fictional, seed 7):** 358 applications with agents, employers and devices: 300 genuine (including a family of 3 sharing a phone), 30 unrelated lone forgers, and 4 rings of 7.

**Rules**

- PDF editors used for testing are never used during development (`bench/config.toml`).
- Edits to genuine statements were made by someone outside the development team.
- Every reported number names the data it comes from, and simulated results are labelled.

### Results on real statements (private set)

| Measure | Result | Target |
|---|---|---|
| Genuine statements wrongly flagged | 0 of 10 | at most 1 in 10 |
| Edited copies flagged | 3 of 3 (the 4th, unopenable, goes to step-up) | at least 90% |
| Statements rebuilt from scratch flagged | 5 of 5 | at least 3 of 5 |

Read these with care:
- The set is small. On it, a simple metadata-only check does as well, and every catch came from file structure and provenance.
- The table reader now reads all three real banks' layouts: the running balance was checked on 2,753 rows across the 10 genuine statements with no breaks. It found no breaks in the 3 edited copies either; those were caught by file structure and provenance.
- The first full run wrongly flagged 7 of 10 genuine statements. We fixed four general causes after seeing those results: white table cells mistaken for cover-ups, the word after an "IFSC" label read as a code, other banks' IFSC codes in transfer descriptions used to guess the bank, and a misread table layout reported as broken balances. Two earlier fixes to the first go/no-go script (scrambled producer values; ignoring software versions) were also made after seeing results. All six are logged. A seventh, found later on the same data, made the bank-name fallback match whole words only (a short bank name was found inside another word). The eighth and ninth came with the new table reader: it was developed by looking at the shapes of the real layouts (never their contents), and once it read real rows, one genuine statement was flagged because 22-character NEFT UTRs, which banks do use, were treated as wrong. All are logged; none changes the numbers above.

### Results on DocTrace-Bench (fictional banks, test split)

| Measure | Full pipeline | Metadata-only baseline | Running-balance-only baseline |
|---|---|---|---|
| Edited statements flagged | 60/60 (100%) | 40/60 (67%) | 40/60 (67%) |
| Rebuilt fakes flagged | 30/30 (100%) | 30/30 (100%) | 0/30 (0%) |
| Genuine statements wrongly flagged | 0/60 (0%) | 0/60 (0%) | 0/60 (0%) |

| Editing method | Flagged | Hold or manual review | Pointed to the edited amount |
|---|---|---|---|
| White box + retyped, saved on top | 20/20 | 20/20 | 20/20 |
| Removed + retyped, file rewritten | 20/20 | 20/20 | 19/20 |
| Retyped AND every later balance fixed, metadata copied | 20/20 | 20/20 | 17/20 |

- Payslips: 0 of 60 genuine flagged; 30 of 30 edited flagged (net pay raised alone, or basic, gross and net raised together).
- Time per document: median 0.18 s, slowest 0.39 s on one laptop core.
- The careful edits, where the arithmetic is fixed and the metadata copied back, are caught by how the pages were rebuilt. On the edited page, the changed row and every row below it were written after the rest of the table, which points to the changed line in 17 of 20. The other 3 changed a line near the bottom of a page, where this trace is too short to trust.

### Results on rings (simulated stream)

| Measure | With rings | Single-document scoring only |
|---|---|---|
| Rings found | 4 of 4 | not applicable |
| Ring applications flagged | 28/28 | 20/28 |
| Ring members with clean documents flagged | 8/8 | 0/8 |
| Genuine applications inside flagged groups | 0/300 | - |
| Family sharing a phone flagged as a ring | no | - |

We built this simulation ourselves, so it shows the mechanism works, not how often rings appear or how well this would do on a lender's real pipeline.

Reproduce: `python -m bench.generate --seed 7 && python -m bench.evaluate` (writes `bench/out/results.md`).

### Held-out editors (in progress)

`python -m bench.heldout prepare` writes 9 fictional statements and an answer sheet to `bench/heldout_test/`. Someone outside the team edits them in the six reserved editors (`bench/config.toml`), following `INSTRUCTIONS.md`, and re-saves one untouched file per editor as a false-alarm check. `python -m bench.heldout score` then reports, per editor, how many edits were flagged and located. Results will be added here when the edits are done.

## Prior art

| Area | Existing work | What DocTrace Rings adds |
|---|---|---|
| Tamper checks on single documents | Perfios, FinBox and IDfy in India; Inscribe and Ocrolus abroad | Open and auditable: each flag shows the check, the location and, where possible, the original value |
| Reuse across applications | Resistant AI detects serial document fraud and repeated templates; Inscribe's 2025 report describes document fingerprints that reveal template reuse | A ring view built around Indian lending: loan agents, employers and devices |
| Bank-sourced data | Account Aggregator framework | Used as the step-up for suspicious files only |
| Evaluation | No public benchmark found for this task | An open benchmark with held-out editors and rebuilt fakes |

## Getting started

Python 3.11. Everything runs offline.

```bash
git clone <repository-url>
cd <repository-folder>
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .

python -m bench.generate --seed 7     # fictional benchmark and simulated stream (about 80 s)
python -m bench.evaluate              # metrics table, about 15 s
streamlit run app/streamlit_app.py    # reviewer app at http://localhost:8501
pytest                                # unit tests
```

### Checking your own statements in the app

Open the **Upload statements** tab and drop in one or more PDFs: bank statements, payslips, or both.
- Locked e-statements: type the password (several can be separated with commas).
- Choose the bank the applicant says the statement is from, or let the app read it from the document.
- Each file gets a suggested action and the reasons, with red boxes on the page where the evidence is. A payslip is checked against a bank statement uploaded with it.
- Download a CSV summary of all files, or a JSON record of one file's findings for the case file.
- **Compare with earlier applications:** the file's forgery DNA is matched against the earlier applications (the simulated stream), and you can add the application's agent code, employer and device. If it joins a suspicious group, the app shows the group, what links it, and how the suggested action changes.

Files are checked in memory on your computer; nothing is sent over the internet or saved. Out of the box the app knows only the fictional banks, so for a real bank only the integrity checks run. To add your own real banks on your machine, put genuine statements in `data/private/genuine/<bank>/` and run `python -m bench.evaluate_private --save-model`. That writes `data/private/model.json`, which is git-ignored and should never be published.

With Docker (builds the demo data inside the image):

```bash
docker build -t doctrace-rings .
docker run --rm -p 8501:8501 doctrace-rings
```

On your own private documents (prints counts and check names only, never contents):

```bash
python -m bench.evaluate_private      # reads data/private/{genuine,edited,rebuilt}/<bank>/*.pdf
python -m bench.evaluate_private --save-model   # also saves real-bank fingerprints locally
```

## Repository layout

```text
src/doctrace/
  parse/        PDF parsing, revision recovery, statement and payslip tables
  checks/       structure, running balance, Indian formats, payslip rules
  provenance/   bank generator fingerprints
  rings/        forgery DNA (MinHash), application graph, group scoring
  score/        risk combiner with exact reasons
  router.py     suggested actions
  pipeline.py   one call from PDF to findings, risk, action and DNA
app/            Streamlit reviewer app
bench/          fictional banks, tamper kits, generator, evaluation
experiments/    first go/no-go script on the private set
data/private/   genuine documents (git-ignored, never committed)
tests/
```

## Data, privacy and safety

- Real statements and payslips never enter this repository. `data/private/` is git-ignored, and only aggregate results leave the machine.
- The public generator makes fictional banks only. We don't publish templates or fingerprints of real banks, because they would help forgers.
- DocTrace suggests actions for a human reviewer and never rejects a borrower by itself.
- Personal data is kept to a minimum and processed locally, in line with India's Digital Personal Data Protection Act, 2023.

## Limitations

- A forger who copies a bank's PDF software exactly can pass the provenance check.
- Careful edits that fix every balance are detected only through file structure. The edited line is found when the edit leaves at least two rewritten rows on its page; an edit to a page's last line isn't pinpointed.
- The table reader has been tried on three real banks' layouts. Other layouts may not be read; then the running-balance check is skipped, never guessed.
- The real-document set is small (10 genuine, 3 edited, 5 rebuilt). The benchmark and ring results come from data we generated, so they are likely optimistic.
- Fingerprints drift when a bank changes its statement software, so they need refreshing.
- Scanned and photographed documents are out of scope for the first version.
- Revision recovery only works when the editor saved incrementally.
- The ring layer is tested on simulated application streams, because we don't have access to a lender's real pipeline.

## Roadmap

| When | Milestone |
|---|---|
| 30 Nov–7 Dec 2026 | First measurement on genuine statements with blind edits (done) |
| 7 Dec 2026 | Integrity checks, provenance, ring graph and reviewer app working end to end (done) |
| 9 Dec 2026 | Benchmark results, walkthrough video, Round 1 submission |
| 14 Dec 2026 | Top 75 announced |
| 20 Dec 2026 | Finale demo |

Later:
- try the table reader on more banks' layouts
- check IFSC codes against [Razorpay's open IFSC dataset](https://github.com/razorpay/ifsc)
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

## License

MIT (proposed; confirm before submission).
