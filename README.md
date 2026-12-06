# Electricity Hub

A Streamlit dashboard for recording monthly electricity units and bill amounts, calculating per-person figures, and comparing trends across years.

## Run locally

```powershell
cd D:\elec-sri
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Streamlit will print a local URL, normally `http://localhost:8501`.

## Add a monthly bill

1. Open **Add & manage data**.
2. Select the year and month.
3. Enter total units, total amount, and the number of people.
4. Select **Save monthly bill**.

Saving an existing year/month updates that record; it does not create a duplicate. The app also keeps a change history for new updates.

## Data safety

The main data file is `electricity_bills.db`. Use **Download database backup** in the sidebar after important updates.

SQLite changes on Streamlit Community Cloud can be lost when an app restarts or redeploys. For durable multi-user hosting, connect the app to a persistent service such as Supabase/PostgreSQL. Until that is configured, keep downloaded backups and commit intentional database updates to the private repository.
