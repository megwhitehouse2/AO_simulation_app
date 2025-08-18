"""
Information about the Assertive Outreach SimPy Simulation App.
"""

import streamlit as st

# update to wide page settings to help display results side by side
st.set_page_config(
    page_title="About | Assertive Outreach SimPy App",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("About the Assertive Outreach Simulation App")

st.markdown("""
## Purpose

This application provides a user interface for a discrete-event simulation model
of a community CAMHS mental health service. This allows healthcare planners
to explore different service configurations and understand their impact
on key performance metrics like patient census, length of stay, and yearly admissions.

## Model Description

The simulation model uses SimPy to represent:

* **Patient arrivals** - Following an Erlang distribution calibrated to historical data
* **Patient classification** - ED (Eating Disorder) vs Non-ED patients
* **Referral pathways** - Urgent (1-day) and Routine (5-day) processing times
* **Service duration** - Lognormal distributions fitted to historical length of stay data

## Features

* **Interactive simulation** - Adjust parameters and see immediate results
* **Batch experiment runner** - Compare multiple configurations in one run
* **Visualisations** - Charts for census, LOS distributions, and more
* **Statistical analysis** - Summary statistics across replications

## Implementation

The application is built using:

* **SimPy** - For discrete-event simulation
* **Streamlit** - For the web interface
* **Pandas** - For data manipulation
* **Plotly** - For interactive visualizations

## Model Structure

The Assertive Outreach model consists of:

1. **AOExperiment** class - Manages simulation parameters and configurations
2. **Patient** class - Represents individual patients flowing through the system
3. **PatientGenerator** class - Generates new patient arrivals
4. **Auditor** class - Collects statistics and generates reports

This model structure enables efficient simulation of different scenarios while
maintaining statistical validity through multiple replications.
""")

