# STOLAR 2.3.0 · Catalogue review

Extract the ZIP and open **stolar-review.html** in a current browser. The catalogue, evidence, credits and views are inside the HTML file. Search and export work offline. Museum links, source links and the [release guide](https://github.com/lukketsvane/stolar-db/tree/87d89c31b8123d305c14a8ee41f907b02e2fba5a/STOLAR/hub) need an internet connection.

## Start a review

1. Choose a queue. On a phone, tap the queue name to change it or **List** to search the current queue.
2. Search by title, STOLAR ID, institution, accession, maker, material or measurement text. Accents are optional. In **Swedish review**, search for `withheld` to see all 118 excluded candidates. In **All records**, use `metadata only` to find the 2,919 records without a model.
3. Compare the museum wording with the measurements. Open **Why this record is flagged** for the explanation and **All unit checks** to see the other axes. Left and right arrow keys move between records. A slash focuses search on desktop.
4. Write a note or choose **Checked** or **Follow up**. Each review belongs to one STOLAR ID or a separate Swedish candidate key. A review follows the same object across queues.
5. Click **Export CSV**. Choose **Current results** for all matching objects or **All review changes across queues** to save the reviewed subset.

**Export before closing or reloading.** Notes live in this tab. To resume a review, open the page again and choose **Import review CSV** at the bottom of the detail pane. Choose an unmodified export from this version. The importer checks IDs and restores non-empty reviews. If reviews conflict, it leaves the session intact. No review edits the database, contacts a museum or uploads anything.

## What the queues contain

| Queue | Records | Evidence |
|---|---:|---|
| Dimensions | 13 | 18 flagged axes with inch conversions, printed metric values and the values used by the catalogue. The accompanying `dimension-notes.csv` has one row per flagged axis. |
| Title changes | 48 | Titles reclassified from unmarked to member or group since 2.2.0. The museum wording and dimensions are unchanged. |
| Swedish review | 242 | 124 included and 118 withheld candidates. Source labels and earlier dates are kept together. A blank STOLAR ID marks a withheld candidate. |
| Shared accessions | 8 | Four numbers used independently by different institutions. Each record keeps its own STOLAR ID. |
| All records | 7,170 | The complete 2.3.0 object register from 88 institutions. |

Queues overlap. Use `id` for joins to the published register. Use `review_key` to resume work that includes withheld candidates. The export has one row per record. Its `checks` field contains a JSON list of unit comparisons when available. It uses UTF-8 and prefixes possible spreadsheet formulas with an apostrophe. Import ID, accession and date columns as text.

## Rights and accuracy

The 4,251 strips show approximate 3D reconstructions from the front, side and back. Thin parts, hidden details and orientation can be imperfect. The display scale varies by object. Use the catalogue dimensions for measurement. No museum photographs are included. Open **Makers and credits** for source image attribution and terms, and **Rights and credits** for notices and font licences. See `TERMS.md` before reuse.

## Rebuild from the repository

With the repository copy of `katalog/requirements.txt` installed, use a restored 2.3.0 Hub folder. The build checks the source manifest, review sheets, view checksums, object counts and model links. The output path must be new.

```sh
python -m katalog.reviewer /path/to/stolar-hub stolar-review.zip
python -m katalog.reviewer /path/to/stolar-hub stolar-review.html
```

For the browser checks, install Python Playwright and its Firefox browser or supply the path to Chromium.

```sh
python tests/browser_review.py stolar-review.html --firefox
python tests/browser_review.py stolar-review.html --chromium /usr/bin/chromium
```
