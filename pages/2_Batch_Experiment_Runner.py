"""
The batch experiment runner for Assertive Outreach service simulation.
This allows uploading CSV files to run multiple simulation configurations.
"""

import streamlit as st
import pandas as pd
import plotly.express as px

from ao_simulation.aomodel import create_experiments, run_all_experiments
from ao_simulation.ao_output_analysis import (
    create_example_csv,
    experiment_summary_frame,
)

from app_utility.file_io import read_file_contents


INFO_1 = "**Execute multiple Assertive Outreach service experiments in a batch**"
INFO_2 = "### Upload a CSV containing input parameters."

# Set page configuration
st.set_page_config(
    page_title="Assertive Outreach Batch Runner",
    layout="wide",
    initial_sidebar_state="expanded",
)

# We add in a title for our web app's page
st.title("Assertive Outreach Service - Batch Experiments")

# show the introductory markdown
st.markdown(INFO_1)

# Template information
with st.expander("Template to use for experiments"):
    st.markdown(read_file_contents("resources/batch_upload_txt.md"))
    template = create_example_csv()
    st.dataframe(template, hide_index=True)
    
    # Add download button for the template
    csv = template.to_csv(index=False)
    st.download_button(
        label="Download Template CSV",
        data=csv,
        file_name="ao_experiments_template.csv",
        mime="text/csv"
    )

st.markdown(INFO_2)
uploaded_file = st.file_uploader("Choose a file")
df_results = pd.DataFrame()

if uploaded_file is not None:
    # assumes CSV
    try:
        df_experiments = pd.read_csv(uploaded_file)
        st.write("**Loaded Experiments**")
        st.table(df_experiments)
        
        # Validate the required columns
        required_columns = [
            'experiment', 'separate_patient_groups', 'ed_probability',
            'urgent_referral_probability', 'routine_referral_delay', 'urgent_referral_delay'
        ]
        
        missing_columns = [col for col in required_columns if col not in df_experiments.columns]
        
        if missing_columns:
            st.error(f"Missing required columns: {', '.join(missing_columns)}")
        else:
            # Run experiments if all columns are present
            
            # Get simulation settings from sidebar
            with st.sidebar:
                st.header("Simulation Settings")
                n_reps = st.slider("Replications", 3, 30, 5, step=1)
                
                # warm-up and data collection parameters
                warm_up_period = st.number_input(
                    "Warm-up period (days)", 
                    0, 
                    1000, 
                    365, 
                    step=30
                )

                results_collection_period = st.number_input(
                    "Data collection period (days)", 
                    365, 
                    3650, 
                    1460, 
                    step=365
                )
            
            if st.button("Execute Experiments"):
                try:
                    # create the batch of experiments based on upload
                    experiments = create_experiments(df_experiments)
                    
                    with st.spinner("Running all experiments"):
                        results = run_all_experiments(
                            experiments, warm_up_period, results_collection_period, n_reps
                        )
                        st.success("Done!")

                        # combine results into a single summary table.
                        df_results = experiment_summary_frame(results)
                        
                        # Display in the app via table and visualization
                        st.header("Results Summary")
                        st.dataframe(df_results.round(2))
                        
                        # Create visualization tabs
                        tab1, tab2, tab3 = st.tabs(["Patient Census", "Length of Stay", "Admissions"])
                        
                        with tab1:
                            # Create a bar chart comparing median patients across experiments
                            cols_to_plot = [col for col in df_results.index if 'median_patients' in col]
                            
                            if cols_to_plot:
                                df_plot = df_results.loc[cols_to_plot].T.reset_index()
                                df_plot = df_plot.rename(columns={'index': 'Experiment'})
                                
                                # Reshape for plotting
                                df_melt = pd.melt(
                                    df_plot, 
                                    id_vars=['Experiment'], 
                                    var_name='Metric', 
                                    value_name='Value'
                                )
                                
                                # Create bar chart
                                fig = px.bar(
                                    df_melt, 
                                    x='Experiment', 
                                    y='Value', 
                                    color='Metric', 
                                    title='Median Patient Census Comparison',
                                    labels={'Value': 'Number of Patients', 'Experiment': 'Scenario'},
                                    barmode='group'
                                )
                                
                                st.plotly_chart(fig, use_container_width=True)
                        
                        with tab2:
                            # Create a bar chart comparing median LOS across experiments
                            cols_to_plot = [col for col in df_results.index if 'median_los' in col]
                            
                            if cols_to_plot:
                                df_plot = df_results.loc[cols_to_plot].T.reset_index()
                                df_plot = df_plot.rename(columns={'index': 'Experiment'})
                                
                                # Reshape for plotting
                                df_melt = pd.melt(
                                    df_plot, 
                                    id_vars=['Experiment'], 
                                    var_name='Metric', 
                                    value_name='Value'
                                )
                                
                                # Create bar chart
                                fig = px.bar(
                                    df_melt, 
                                    x='Experiment', 
                                    y='Value', 
                                    color='Metric', 
                                    title='Median Length of Stay Comparison',
                                    labels={'Value': 'Days', 'Experiment': 'Scenario'},
                                    barmode='group'
                                )
                                
                                st.plotly_chart(fig, use_container_width=True)
                                
                        with tab3:
                            # Create a bar chart comparing yearly admissions
                            cols_to_plot = [col for col in df_results.index if 'yearly_admissions' in col]
                            
                            if cols_to_plot:
                                df_plot = df_results.loc[cols_to_plot].T.reset_index()
                                df_plot = df_plot.rename(columns={'index': 'Experiment'})
                                
                                # Reshape for plotting
                                df_melt = pd.melt(
                                    df_plot, 
                                    id_vars=['Experiment'], 
                                    var_name='Metric', 
                                    value_name='Value'
                                )
                                
                                # Create bar chart
                                fig = px.bar(
                                    df_melt, 
                                    x='Experiment', 
                                    y='Value', 
                                    color='Metric', 
                                    title='Yearly Admissions Comparison',
                                    labels={'Value': 'Patients per Year', 'Experiment': 'Scenario'},
                                    barmode='group'
                                )
                                
                                st.plotly_chart(fig, use_container_width=True)
                                
                                # Add download button for results
                                csv = df_results.to_csv()
                                st.download_button(
                                    label="Download Results CSV",
                                    data=csv,
                                    file_name="ao_simulation_results.csv",
                                    mime="text/csv"
                                )
                except Exception as e:
                    st.error(f"Error running experiments: {type(e).__name__}: {e}")
                    import traceback
                    st.code(traceback.format_exc())
    except Exception as e:
        st.error(f"Error loading CSV file: {type(e).__name__}: {e}")
        import traceback
        st.code(traceback.format_exc())