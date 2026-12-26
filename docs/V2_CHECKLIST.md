# FatouraAI V2 checklist

V1 is committed and on GitHub. This list is a first draft from what is still open. Edit it, tick items as we finish them, and add your own.

Status of V1: OCR plus rules for vendor, date and total, a Streamlit app, a FastAPI backend and a Next.js dashboard (flat Vercel style).

## 0. Decide first

- [ ] Which comes first for V2: a useful product (fields, speed, categories) or the data science showcase (trained model, results)?
- [ ] Your own list of V2 changes and additions (add them under section 8).

## 1. Data science (the CV part)

- [x] OCR the SROIE test split and score it (results/baseline_fast.md).
- [x] Milestone 5, first run: LayoutLMv3 fine-tuned on SROIE train, scored once on SROIE test (results/layoutlm.md). It beats the rules on SROIE (macro F1 0.76 vs 0.66) but fails on Moroccan receipts. Next: Moroccan training data.
- [ ] Improve vendor detection. Latest scores: vendor F1 0.81 on Moroccan dev, 0.37 on the SROIE validation sample.
- [ ] Label more Moroccan receipts. The locked test set has only 10, so each score moves in steps of 10 points.
- [ ] Error analysis: list the failure types and show examples without private data.
- [ ] Re-score after every change with the same split. Never tune on the test set.
- [ ] README: results table, method, limits, and a short demo.

## 2. Speed

- [x] OCR speed: about 13 s per receipt now (small models). Vendor accuracy on Moroccan dev dropped from 17/21 to 13/21.
- [ ] Ask before installing anything large (a GPU setup is a multi-gigabyte download).

## 3. Product fields

- [ ] HT, TVA and TTC amounts.
- [ ] ICE number.
- [ ] Line items.
- [ ] Expense categories and a spending-by-category chart.
- [ ] French and Arabic receipts (right-to-left text).

## 4. Backend and storage

- [ ] Configure PostgreSQL (the API runs on SQLite today).
- [ ] Docker setup for API, web and database.
- [ ] Decide whether the Streamlit app stays or is retired now that the web app exists.

## 5. Web app polish

- [ ] Re-check the Receipts page, the receipt pop-up, the saved and failed screens, the command menu and the mobile menu after the restyle.
- [ ] Test PDF upload and drag and drop.
- [ ] Test reduced motion and keyboard use.
- [ ] Production build check (`npm run build` and start).

## 6. Legal and privacy

- [ ] Verify the SROIE dataset licence and each model licence, and record them in the README.
- [ ] Keep your own receipts out of Git. Hide names, phone numbers and card digits in anything shown publicly.
- [ ] Do not send receipts to an outside service without asking.

## 7. Housekeeping

- [ ] Update `docs/fatouraai_story.html`, which still shows old results.
- [ ] Keep `FILE_TREE.md` up to date with every added or removed file.
- [ ] Delete the empty `.venv-gpu` folder (needs your permission).
- [ ] Add the Git commit email (`ofannah4@gmail.com`) to your GitHub account, or change the Git email.
- [ ] Decide whether `CLAUDE.md` and `.claude/` stay in the public repository.
- [ ] Keep the repository private until the licences are checked.

## 8. Your V2 requests

- [ ]
