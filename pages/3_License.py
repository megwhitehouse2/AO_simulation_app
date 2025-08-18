"""
License information for the Assertive Outreach SimPy Simulation App.
"""

import streamlit as st
from app_utility.file_io import read_file_contents

# update to wide page settings to help display results side by side
st.set_page_config(
    page_title="License | Assertive Outreach SimPy App",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("License")

# show the introductory markdown
st.markdown(read_file_contents("resources/license.md"))

st.markdown("""
## Assertive Outreach Model Extension

The Assertive Outreach service simulation model is an extension built on the
original SimPy template. This extension follows the same license terms as above.

The extension includes:
- Assertive Outreach specific patient flow logic
- ED and non-ED patient classification
- Urgent and routine referral pathways
- Custom visualization components for patient census and length of stay

When using or citing this extension, please reference both the original template
and the Assertive Outreach extension.
""")