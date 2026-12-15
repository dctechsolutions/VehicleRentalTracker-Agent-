"""V-TRAMS entry point. Run with: streamlit run app.py"""
import streamlit as st

st.set_page_config(page_title="V-TRAMS", page_icon="🚗", layout="wide")

# Bigger, clearer buttons and links on every page
st.markdown("""
<style>
div.stButton > button,
div.stFormSubmitButton > button,
a[data-testid="stPageLink-NavLink"] {
    min-height: 3.2rem;
    font-size: 1.05rem;
    font-weight: 600;
    border-radius: 12px;
    padding: 0.6rem 1.5rem;
    transition: transform 0.12s ease, box-shadow 0.12s ease;
}
div.stButton > button[kind="primary"],
div.stFormSubmitButton > button[kind="primary"] {
    box-shadow: 0 4px 14px rgba(99, 102, 241, 0.35);
}
div.stButton > button:hover,
div.stFormSubmitButton > button:hover,
a[data-testid="stPageLink-NavLink"]:hover {
    transform: translateY(-2px);
}
a[data-testid="stPageLink-NavLink"] {
    justify-content: center;
    border: 2px solid #6366F1;
    color: #4F46E5;
}
div[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 16px;
}
</style>
""", unsafe_allow_html=True)

pages = [
    st.Page("views/rent.py", title="Rent", icon="🔑", default=True),
    st.Page("views/track.py", title="Track", icon="📍"),
    st.Page("views/reports.py", title="Reports", icon="📊"),
]

nav = st.navigation(pages, position="top")
nav.run()
