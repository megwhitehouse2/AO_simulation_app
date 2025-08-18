import streamlit as st

#  update to wide page settings to help display results side by side
st.set_page_config(
    page_title="Assertive Outreach SimPy App",
    layout="wide",
    initial_sidebar_state="expanded",
)

# File paths
PROCESS_IMG = "resources/assertive_outreach_process.png"

# Text to display
INFO_1 = "**A discrete-event simulation model of an Assertive Outreach mental health service.**"
INFO_2 = """The Assertive Outreach (AO) service provides specialized care for patients 
requiring intensive mental health support. Patients arrive through either **urgent** 
or **routine** referral pathways. The model tracks different patient classifications, 
including **Eating Disorder (ED)** and **Non-ED** patients, which have different 
treatment needs and length of stay characteristics.
"""

st.title("A Discrete-Event Simulation of an Assertive Outreach Service")
st.markdown(INFO_1)
st.markdown(INFO_2)

# Create two columns for the layout
col1, col2 = st.columns([2, 1])

# Display process diagram in left column
with col1:
    st.subheader("The Assertive Outreach Patient Process")
    
    # Display the patient process diagram from image file
    st.image(PROCESS_IMG, caption="Assertive Outreach Patient Process Flow", use_column_width=True)
    
    # Add credit line for the diagram
    st.caption("Process map showing patient flow through the Assertive Outreach service")

# Display key simulation features in right column
with col2:
    st.subheader("Key Model Features")
    st.markdown("""
    - **Patient Types:** ED and Non-ED patients
    - **Referral Types:** 
        - Urgent (reviewed within 24h)
        - Routine (response within 5 days)
    - **Key Metrics:**
        - Patient census
        - Length of stay (LOS)
        - Yearly admissions
        - Referral proportions
    - **Simulation Parameters:**
        - ED probability
        - Referral urgency
        - Service duration
    """)

# Additional information
st.subheader("About the Simulation")
st.markdown("""
This simulation model helps healthcare planners understand the dynamics of the Assertive 
Outreach service and test different scenarios to improve service delivery. The model uses 
fitted distributions based on historical data to generate realistic patient arrivals and 
service times.

Use the interactive simulation page to explore different parameter settings, the batch 
experiment runner to compare multiple scenarios, or the scenario analysis page to run 
comprehensive scenario tests.
""")