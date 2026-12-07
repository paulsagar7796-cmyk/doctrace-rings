# Held-out editor test: instructions for the editor

Thank you for helping. All statements here are fictional; no real person or bank.

For each editor below, take **three** different files from `originals/` (any three)
and in each one change **one amount**, exactly as listed in the table: find the line
by page, line number and date, and replace the old amount with the new one. Make it
look as real as you can. Don't fix any other number.

Save each result as `edited/<editor folder>/<same file name>`.
Then take **one more** original, open it in the same editor, change nothing, and
save it as `resaved/<editor folder>/<same file name>`. This tests false alarms.

| Editor | Folder name | Notes |
|---|---|---|
| iLovePDF (online) | `ilovepdf-online` | Use the online 'Edit PDF' tool; fictional files only. |
| Icecream PDF Editor | `icecream-pdf-editor` |  |
| Microsoft Print to PDF | `microsoft-print-to-pdf` | Not an editor: edit a copy in any other tool first, then print it with Microsoft Print to PDF. A forger does this to wipe editing traces. |
| Apple Preview | `apple-preview` |  |
| LibreOffice Draw | `libreoffice-draw` |  |
| Inkscape | `inkscape` |  |

## What to change

| File | Page | Line | Date | Old amount | New amount |
|---|---|---|---|---|---|
| H01-knb.pdf | 1 | 19 | 25-07-2026 | 4,088.00 | 10,200.00 |
| H02-knb.pdf | 2 | 5 | 19-08-2026 | 4,182.00 | 8,400.00 |
| H03-knb.pdf | 2 | 11 | 03-09-2026 | 32,150.00 | 96,400.00 |
| H04-shb.pdf | 2 | 28 | 22-09-2026 | 1,057.00 | 3,200.00 |
| H05-shb.pdf | 1 | 5 | 09-07-2026 | 4,587.00 | 13,800.00 |
| H06-shb.pdf | 2 | 30 | 27-09-2026 | 4,396.00 | 8,800.00 |
| H07-nfb.pdf | 2 | 17 | 26-08-2026 | 4897.00 | 12200.00 |
| H08-nfb.pdf | 1 | 2 | 02-07-2026 | 60665.00 | 121300.00 |
| H09-nfb.pdf | 1 | 20 | 05-08-2026 | 4297.00 | 8600.00 |

If an editor can't open a file or can't change the amount, skip it and write a line in `notes.txt` saying which and why.
