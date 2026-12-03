import streamlit as st

st.set_page_config(page_title="Apex Financial Group | AI PMO", layout="wide")
pages = [
    st.Page("pages/01_Portfolio_Dashboard.py", title="Portfolio Dashboard", icon="🏦", default=True),
    st.Page("pages/02_CRAAID_Register.py", title="CRAAID Register", icon="🧭"),
    st.Page("pages/04_Resources_and_RACI.py", title="Resources & RACI", icon="👥"),
    st.Page("pages/03_AI_Copilot.py", title="AI PMO Copilot", icon="✨"),
]
page = st.navigation(pages)
page.run()
