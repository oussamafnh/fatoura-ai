# File tree

```
fatoura-ai/
  CLAUDE.md                 Project instructions and rules
  FILE_TREE.md              This file: what each file does
  README.md                 Short project description and setup
  requirements.txt          Python packages (milestone 1 only for now)
  .gitignore                Keeps data/, .venv, secrets out of Git
  .claude/launch.json       Starts the app in the preview pane
  .streamlit/config.toml    App settings: localhost only, no usage statistics
  .claude/agents/
    data-agent.md           Dataset, labels, exploration, split
    ocr-agent.md            Image cleaning and OCR
    ml-agent.md             Rule baseline, models, evaluation
    app-agent.md            Streamlit app and storage
    reviewer-agent.md       Tests, bug and leakage review (no edits)
    docs-agent.md           Builds the project story page in docs/
  data/                     Not in Git. Not listed file by file:
    raw/sroie_hf/           SROIE download (Hugging Face mp-02/sroie)
    app/                    receipts.db and uploaded files
    raw/moroccan/           Your 31 Moroccan receipts (originals, private)
    processed/sroie_images/ 973 SROIE images as PNG
    labels/sroie_labels.csv One row per SROIE receipt: vendor, date, total, flags
    labels/split.csv        Fixed SROIE split (train / val / test / excluded)
    processed/moroccan/     Renamed copies m001.jpg to m031.jpg of your receipts
    labels/moroccan_map.csv m001..m031 to original file name, plus dev/test split
    labels/moroccan_labels.csv  YOU fill vendor, date, total (21 dev, 10 test)
    labels/LABELING_GUIDE.md    How to fill the labels
    labels/moroccan_details.csv  YOU fill ht, tva_rate, tva, ice, invoice_no, phone (ttc prefilled)
    labels/DETAILS_GUIDE.md     How to fill the details labels
  notebooks/
    01_sroie_exploration.ipynb  Counts, examples, label quality, split checks
  api/                      FastAPI backend (phase 2)
    __init__.py             Makes api a package
    main.py                 Routes, CORS, upload checks
    db.py                   SQLAlchemy models: SQLite by default, PostgreSQL via DATABASE_URL
    jobs.py                 One background OCR worker and scan status
  web/                      Next.js dashboard (node_modules/ and .next/ not listed)
    app/                    Pages: overview, scan, receipts, layout, styles, icon
    components/             Shell, command bar, charts, scan flow, receipts table, buttons
    lib/                    API client, formatting, CSV export, helpers
    package.json            Scripts and packages (plus tsconfig, next and eslint config)
  .env.example              Example DATABASE_URL (placeholders only)
  favicon.png               Project logo
  src/
    __init__.py             Makes src a package
    preprocess.py           Turns PDF pages into images (no image cleaning yet)
    ocr.py                  PaddleOCR: run_ocr(image_path)
    extract.py              Vendor, date, total extraction
    extract_details.py      HT, TVA, TTC, ICE, invoice no., phone, line items + consistency checks
    layout_data.py          Marks each OCR word as vendor, date, total or other (training data)
    layout_model.py         Trains and runs LayoutLMv3 to find vendor, date and total
    validate.py             Checks on extracted fields
    evaluate.py             F1 per field on the test set
    storage.py              SQLite storage
  app/
    streamlit_app.py        Streamlit interface
  tests/
    __init__.py             Makes tests a package
    make_sample.py          Draws a fake receipt image (no real data)
    test_ocr.py             Checks OCR finds the total and date on the fake receipt
    test_extract.py         Rule extractor tests on made-up receipts
    test_extract_details.py  Detail reader tests on made-up receipts
    test_evaluate.py        Scorer tests
    test_storage.py         Database tests
    test_validate.py        Field check tests
    test_layout_data.py     Word-marking tests on made-up receipts
    test_app.py             Streamlit app tests (OCR faked)
    test_api.py             API tests (OCR faked)
  docs/
    fatouraai_story.html    Project story page: steps, ideas, schemas, maths (self-contained)
    API.md                  Contract between api/ and web/
    V2_CHECKLIST.md         Things to do for the next version
    prototypes/style-system.html  Style prototypes to approve before changing the app
  results/
    run_baseline.py         Scores the rule baseline and writes baseline.md
    run_baseline_fast.py    Same scoring with the fast OCR text (writes baseline_fast.md)
    details_dev.py          Counts of details found on the 21 dev receipts (numbers only)
    score_details.py        Scores the detail readers against moroccan_details.csv (test needs --final)
    baseline.md             Baseline F1 per field (numbers only)
    baseline_fast.md        Scores with the fast OCR, including SROIE val and test
    run_layoutlm.py         Trains LayoutLMv3 and scores it against the rules (writes layoutlm.md)
    layoutlm.md             Rules vs LayoutLMv3 scores (numbers only)
    ocr_demo.png            OCR boxes drawn on the fake sample receipt
    data_choice.md          SROIE vs CORD comparison and choice
    data_report.md          SROIE counts, label problems, split recipe
  .venv/                    Virtual environment (not in Git)
```
