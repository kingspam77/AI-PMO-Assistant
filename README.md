# Apex Financial Group | AI PMO Assistant

A Streamlit portfolio dashboard, CRAAID register and grounded AI PMO copilot.

## Free online demo setup

1. Push this project to a GitHub repository. Do not include `.venv`, `database/pmo_pre_craaid_backup.db`, or private project data.
2. Deploy the repository through [Streamlit Community Cloud](https://share.streamlit.io/), choosing `app.py` as the entry point.
3. Create a free GroqCloud account and an API key. Keep the account on its Free tier; do not add billing details or upgrade.
4. In the Streamlit app settings, add this secret:

   ```toml
   GROQ_API_KEY = "your-key"
   ```

Streamlit hosts the dashboard. Groq provides AI responses through its hosted model (`openai/gpt-oss-20b`) under the free-tier rate limits, so no prepaid AI credits are needed. Free inference availability and limits can change.

The copilot sends the selected demo records and question to Groq for each answer. The bundled Apex data is fictional. Do not use this public demo with confidential or real project records.

The app reads `database/pmo.db`. Hosted SQLite changes are temporary and may reset when the app is redeployed or restarted.
