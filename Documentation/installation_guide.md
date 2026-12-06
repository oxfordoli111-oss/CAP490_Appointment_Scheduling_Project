# Installation and Running Guide (Visual Studio Code)

## What you need
- Python **3.10–3.13** (`python --version`)
- Visual Studio Code with the **Python** extension (Microsoft)
- About 500 MB of disk space for packages

## 1. Open the project
1. Unzip `Appointment_Scheduling_Project.zip`.
2. In VS Code: **File → Open Folder…** and choose the `Appointment_Scheduling_Project` folder (the one containing `requirements.txt`).

> If you rename or move the project folder after creating `.venv`, the virtual environment stops working (`Fatal error in launcher: Unable to create process`). Delete `.venv` and repeat step 2.

## 2. Create a virtual environment and install packages
Open **Terminal → New Terminal** and run:

Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
If PowerShell blocks the activate script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
Then press **Ctrl+Shift+P → "Python: Select Interpreter"** and pick the `.venv` interpreter.

## 3. (Optional) settings
Copy `.env.example` to `.env`. The defaults work without changes.

## 4. Create the demo database
```bash
cd Source_Code
python -m database.init_db
```
It prints a **demo password** (also saved in `Source_Code/.local/demo_credentials.txt`). To start again from scratch, run `python -m database.init_db --reset`.

## 5. Run the tests
```bash
python -m pytest
```
Expected: **56 passed** on your machine. Here, without FastAPI, the result was 50 passed and 1 skipped; the skipped file `test_api.py` holds 6 API tests.

## 6. Start the API and booking page
```bash
uvicorn backend.main:app --reload
```
- Booking page: http://127.0.0.1:8000 (sign in as `north.reception`)
- API explorer: http://127.0.0.1:8000/docs

## 7. Start the dashboard (second terminal)
Open another terminal, activate `.venv` again, then:
```bash
cd Source_Code
streamlit run dashboard/app.py
```
It opens http://localhost:8501. Sign in as `network.manager`, `north.manager`, `analyst` or `admin`.

**Shortcut:** in VS Code's **Run and Debug** panel, choose **"API + Dashboard"** to start both at once (`.vscode/launch.json`).

## 8. Optional: retrain and re-evaluate
```bash
python -m machine_learning.train_public      # writes machine_learning/reports/model_card.md
python -m forecasting.run_public_forecast    # writes forecasting/reports/forecast_report.json
```
If you retrain, run `python -m database.init_db --reset` afterwards so the stored scores use the new model.

## Troubleshooting

| Message | Fix |
|---|---|
| `database not found; run: python -m database.init_db` | Run step 4 from inside `Source_Code` |
| `ModuleNotFoundError: No module named 'config'` | Run commands from the `Source_Code` folder |
| Dashboard: `Cannot reach the API` | Start step 6 first; check `API_BASE_URL` in `.env` |
| `401 token expired` | Sign in again (tokens last 8 hours) |
| `Fatal error in launcher: Unable to create process` | The project folder was renamed or moved. Delete `.venv` and repeat step 2 |
| No free slots | The demo data cover 3 weeks ahead of the day you created the database; weekends are closed. Recreate the database with `--reset` |
