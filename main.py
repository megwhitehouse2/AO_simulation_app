import streamlit as st
import random
import plotly.graph_objects as go
import pandas as pd
from ao_simulation.aomodel import (
    AOExperiment,
    multiple_replications
)
from ao_simulation.ao_output_analysis import create_ao_histogram, get_ao_kpi_name_mappings

# Initialise session state variables if they don't exist
if 'simulation_run' not in st.session_state:
    st.session_state.simulation_run = False
    
if 'results' not in st.session_state:
    st.session_state.results = None
    
if 'experiment' not in st.session_state:
    st.session_state.experiment = None
    
if 'separate_groups_in_simulation' not in st.session_state:
    st.session_state.separate_groups_in_simulation = False

from ao_simulation.ao_output_analysis import (
    create_ao_histogram,
    create_census_plot,
    create_los_distribution_plot,
    get_ao_kpi_name_mappings
)


st.set_page_config(
    page_title="AO Simulation",
    layout="wide",
    initial_sidebar_state="expanded"
)

def create_single_census_plot(auditor):
    """
    Create a time series plot showing only the all patients census over time.
    
    Parameters:
    -----------
    auditor : Auditor object
        The auditor from a completed simulation run with time series data
        
    Returns:
    --------
    plotly.graph_objects.Figure
        Figure object containing the time series plot
    """
    # Get census data
    census_data = auditor.patients_count.get('all_patients', [])
    
    # Create x-axis time points (assuming 30-day intervals)
    if auditor.first_observation is not None:
        times = [auditor.first_observation + i * auditor.interval for i in range(len(census_data))]
    else:
        times = [i * auditor.interval for i in range(len(census_data))]
    
    # Convert to years for readability
    years = [t / 365 for t in times]
    
    # Create the figure
    fig = go.Figure()
    
    # Add all patients trace
    fig.add_trace(go.Scatter(
        x=years,
        y=census_data,
        mode='lines',
        name='All Patients',
        line=dict(color='#3366CC', width=2)
    ))
    
    # Update layout
    fig.update_layout(
        title='Patient Census Over Time (All Patients)',
        xaxis_title='Simulation Time (Years)',
        yaxis_title='Number of Patients',
        margin=dict(l=20, r=20, t=50, b=20),
        hovermode='x unified'
    )
    
    # Add horizontal line for median value
    median = auditor.summary_frame['all_patients'].get('median_patients', 0)
    fig.add_shape(type="line", line=dict(dash="dot", color="#3366CC"),
        y0=median, y1=median, x0=0, x1=max(years))
    
    return fig


def create_combined_census_plot(auditor):
    """
    Create a time series plot showing both ED and non-ED patient census over time.
    
    Parameters:
    -----------
    auditor : Auditor object
        The auditor from a completed simulation run with time series data
        
    Returns:
    --------
    plotly.graph_objects.Figure
        Figure object containing the combined time series plot
    """
    # Get census data for both groups
    ed_census = auditor.patients_count.get('ed_patients', [])
    non_ed_census = auditor.patients_count.get('non_ed_patients', [])
    
    # Create x-axis time points (assuming 30-day intervals)
    if auditor.first_observation is not None:
        times = [auditor.first_observation + i * auditor.interval for i in range(len(ed_census))]
    else:
        times = [i * auditor.interval for i in range(len(ed_census))]
    
    # Convert to years for readability
    years = [t / 365 for t in times]
    
    # Create the figure
    fig = go.Figure()
    
    # Add ED patients trace
    fig.add_trace(go.Scatter(
        x=years,
        y=ed_census,
        mode='lines',
        name='ED Patients',
        line=dict(color='#FF6B6B', width=2)
    ))
    
    # Add non-ED patients trace
    fig.add_trace(go.Scatter(
        x=years,
        y=non_ed_census,
        mode='lines',
        name='Non-ED Patients',
        line=dict(color='#4ECDC4', width=2)
    ))
    
    # Add total patients trace
    total_census = [ed + non for ed, non in zip(ed_census, non_ed_census)]
    fig.add_trace(go.Scatter(
        x=years,
        y=total_census,
        mode='lines',
        name='Total Patients',
        line=dict(color='#FFD166', width=2, dash='dash')
    ))
    
    # Update layout
    fig.update_layout(
        title='Patient Census Over Time',
        xaxis_title='Simulation Time (Years)',
        yaxis_title='Number of Patients',
        legend=dict(x=0.01, y=0.99, orientation='h'),
        margin=dict(l=20, r=20, t=50, b=20),
        hovermode='x unified'
    )
    
    # Add horizontal lines for median values
    ed_median = auditor.summary_frame['ed_patients'].get('median_patients', 0)
    non_ed_median = auditor.summary_frame['non_ed_patients'].get('median_patients', 0)
    total_median = ed_median + non_ed_median
    
    fig.add_shape(type="line", line=dict(dash="dot", color="#FF6B6B"),
        y0=ed_median, y1=ed_median, x0=0, x1=max(years))
    fig.add_shape(type="line", line=dict(dash="dot", color="#4ECDC4"),
        y0=non_ed_median, y1=non_ed_median, x0=0, x1=max(years))
    fig.add_shape(type="line", line=dict(dash="dot", color="#FFD166"),
        y0=total_median, y1=total_median, x0=0, x1=max(years))
    
    return fig

st.title("Assertive Outreach Service Simulation")
st.markdown("Discrete Event Simulation tool for patient flow exploration")

# Add model description in an expander
with st.expander("Model Description", expanded=False):
    st.markdown("""
    ### The model simulates:
    
    1. **Patient Arrivals**: Inter-arrival times follow an Erlang distribution
    2. **Referral Processing**: Urgent referrals (1 day) or routine referrals (5 days)
    3. **Patient Classification**: Eating Disorder (ED) or Non-ED patients
    4. **Length of Stay**: Different lognormal distributions for ED and Non-ED patients
    """)

# Add a button to reset the simulation
if st.session_state.simulation_run:
    if st.button("Reset Simulation"):
        st.session_state.simulation_run = False
        st.session_state.results = None
        st.session_state.experiment = None
        st.rerun()

# Create two columns for the layout
col1, col2 = st.columns(2)

with col1:
    # Patient classification parameters
    st.subheader("Patient Parameters")
    
    separate_patient_groups = st.checkbox(
        "Separate ED and Non-ED patients", 
        value=True
    )
    
    ed_proportion = st.number_input(
        "ED Proportion (%)", 
        0, 
        100, 
        50, 
        step=1,
        help="Proportion of patients classified as Eating Disorder (ED)"
    )
    ed_probability = ed_proportion / 100.0  # Convert percentage to decimal
    
    # Hidden fixed referral parameters (not shown to user)
    urgent_referral_probability = 0.6  # Fixed at 60%
    routine_referral_delay = 5  # Fixed at 5 days
    urgent_referral_delay = 1   # Fixed at 1 day

with col2:
    # Simulation settings
    st.subheader("Simulation Settings")
    
    # Random seed setting
    random_seed = st.number_input(
        "Random Seed", 
        0, 
        99999, 
        42,
        help="Seed for random number generation (same seed = reproducible results)"
    )
    
    # Option to use a random seed instead
    use_random_seed = st.checkbox(
        "Use random seed", 
        value=False,
        help="Generate a different random seed each time"
    )
    
    if use_random_seed:
        random_seed = random.randint(0, 99999)
        st.info(f"Using random seed: {random_seed}")
    
    # Warm-up period numeric input
    warm_up_period = st.number_input(
        "Warm-up period (days)", 
        0, 
        1000, 
        365, 
        step=1,
        help="Initial warm-up period where results are not collected"
    )

    # Run length in years
    run_length_years = st.number_input(
        "Run Length (years)", 
        1, 
        10, 
        5, 
        step=1,
        help="Simulation run length after warm-up"
    )
    
    # Convert years to days for the simulation
    results_collection_period = run_length_years * 365
    
    # Number of replications numeric input
    n_reps = st.number_input(
        "Number of Replications", 
        1, 
        100, 
        5, 
        step=1,
        help="Number of independent simulation runs"
    )

# Button to run simulation (outside the columns)
if st.button("Run Simulation") or st.session_state.simulation_run:
    if not st.session_state.simulation_run:
        with st.spinner(f"Running {n_reps} simulation replications..."):
            try:
                # Create the experiment with user parameters
                user_experiment = AOExperiment(
                    random_number_set=random_seed,
                    separate_patient_groups=separate_patient_groups,
                    ed_probability=ed_probability,
                    urgent_referral_probability=urgent_referral_probability,
                    routine_referral_delay=routine_referral_delay,
                    urgent_referral_delay=urgent_referral_delay
                )
                
                # Run the experiment
                results = multiple_replications(
                    experiment=user_experiment,
                    wu_period=warm_up_period,
                    rc_period=results_collection_period,
                    n_reps=n_reps
                )

                # Store results and parameters in session state
                st.session_state.results = results
                st.session_state.experiment = user_experiment
                st.session_state.simulation_run = True
                st.session_state.separate_groups_in_simulation = separate_patient_groups
                
                # Display success message
                st.success(f"Simulation completed successfully! {n_reps} replications with {results_collection_period/365:.1f} years of data collection.")
                
                st.success(f"Simulation completed successfully with random seed: {random_seed}")
            except Exception as e:
                st.error(f"Error during simulation: {type(e).__name__}: {e}")
                import traceback
                st.code(traceback.format_exc())
                st.stop()
    else:
        # Use stored results from previous run
        results = st.session_state.results
        user_experiment = st.session_state.experiment
        
        # Show a message that we're using stored results
        st.info("Using results from previous simulation run. Click 'Run Simulation' to run again with new parameters.")
    
    # Display results using columns and expanders
    st.subheader("Statistical Summary")
    
    # Create two columns for results display
    col1, col2 = st.columns(2)
    
    # Left column: Tabular results
    with col1.expander("Tabular results", expanded=True):
        st.dataframe(results.describe().round(2).T)
    
    # Right column: Histogram
    with col2.expander("Histogram", expanded=True):
        fig = create_ao_histogram(results, name_mappings=get_ao_kpi_name_mappings())
        st.plotly_chart(fig, use_container_width=True)
    
    # Access additional detailed statistics from the auditor
    if user_experiment.auditor:
                st.subheader("Detailed Metrics")
                
                if separate_patient_groups:
                    tabs = st.tabs(["ED Patients", "Non-ED Patients"])
                    
                    # ED Patients Tab
                    with tabs[0]:
                        ed_stats = user_experiment.auditor.summary_frame['ed_patients']
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            st.subheader("Census Statistics")
                            st.metric("Minimum Patients", f"{ed_stats.get('min_patients', 0):.1f}")
                            st.metric("Maximum Patients", f"{ed_stats.get('max_patients', 0):.1f}")
                            st.metric("Median Patients", f"{ed_stats.get('median_patients', 0):.1f}")
                            st.metric("Std Dev Patients", f"{ed_stats.get('sd_patients', 0):.2f}")
                        
                        with col2:
                            st.subheader("Length of Stay (Days)")
                            st.metric("10th Percentile", f"{ed_stats.get('p10_los', 0):.1f}")
                            st.metric("25th Percentile", f"{ed_stats.get('p25_los', 0):.1f}")
                            st.metric("Median (50th)", f"{ed_stats.get('median_los', 0):.1f}")
                            st.metric("75th Percentile", f"{ed_stats.get('p75_los', 0):.1f}")
                            st.metric("90th Percentile", f"{ed_stats.get('p90_los', 0):.1f}")
                            st.metric("99th Percentile", f"{ed_stats.get('p99_los', 0):.1f}")
                            st.metric("IQR", f"{ed_stats.get('iqr_los', 0):.1f}")
                            st.metric("Std Dev", f"{ed_stats.get('sd_los', 0):.2f}")
                        
                        st.metric("Yearly Admissions", f"{ed_stats.get('avg_yearly_admissions', 0):.1f}")
                    
                    # Non-ED Patients Tab
                    with tabs[1]:
                        non_ed_stats = user_experiment.auditor.summary_frame['non_ed_patients']
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            st.subheader("Census Statistics")
                            st.metric("Minimum Patients", f"{non_ed_stats.get('min_patients', 0):.1f}")
                            st.metric("Maximum Patients", f"{non_ed_stats.get('max_patients', 0):.1f}")
                            st.metric("Median Patients", f"{non_ed_stats.get('median_patients', 0):.1f}")
                            st.metric("Std Dev Patients", f"{non_ed_stats.get('sd_patients', 0):.2f}")
                        
                        with col2:
                            st.subheader("Length of Stay (Days)")
                            st.metric("10th Percentile", f"{non_ed_stats.get('p10_los', 0):.1f}")
                            st.metric("25th Percentile", f"{non_ed_stats.get('p25_los', 0):.1f}")
                            st.metric("Median (50th)", f"{non_ed_stats.get('median_los', 0):.1f}")
                            st.metric("75th Percentile", f"{non_ed_stats.get('p75_los', 0):.1f}")
                            st.metric("90th Percentile", f"{non_ed_stats.get('p90_los', 0):.1f}")
                            st.metric("99th Percentile", f"{non_ed_stats.get('p99_los', 0):.1f}")
                            st.metric("IQR", f"{non_ed_stats.get('iqr_los', 0):.1f}")
                            st.metric("Std Dev", f"{non_ed_stats.get('sd_los', 0):.2f}")
                        
                        st.metric("Yearly Admissions", f"{non_ed_stats.get('avg_yearly_admissions', 0):.1f}")
                else:
                    # All patients (not separated)
                    all_stats = user_experiment.auditor.summary_frame['all_patients']
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.subheader("Census Statistics")
                        st.metric("Minimum Patients", f"{all_stats.get('min_patients', 0):.1f}")
                        st.metric("Maximum Patients", f"{all_stats.get('max_patients', 0):.1f}")
                        st.metric("Median Patients", f"{all_stats.get('median_patients', 0):.1f}")
                        st.metric("Std Dev Patients", f"{all_stats.get('sd_patients', 0):.2f}")
                    
                    with col2:
                        st.subheader("Length of Stay (Days)")
                        st.metric("10th Percentile", f"{all_stats.get('p10_los', 0):.1f}")
                        st.metric("25th Percentile", f"{all_stats.get('p25_los', 0):.1f}")
                        st.metric("Median (50th)", f"{all_stats.get('median_los', 0):.1f}")
                        st.metric("75th Percentile", f"{all_stats.get('p75_los', 0):.1f}")
                        st.metric("90th Percentile", f"{all_stats.get('p90_los', 0):.1f}")
                        st.metric("99th Percentile", f"{all_stats.get('p99_los', 0):.1f}")
                        st.metric("IQR", f"{all_stats.get('iqr_los', 0):.1f}")
                        st.metric("Std Dev", f"{all_stats.get('sd_los', 0):.2f}")
                    
                    st.metric("Yearly Admissions", f"{all_stats.get('avg_yearly_admissions', 0):.1f}")
    
    # Add the patient census plot showing all relevant groups
    if user_experiment.auditor:
        st.subheader("Patient Census Over Time")
        # Use the stored simulation settings for the plot
        if st.session_state.separate_groups_in_simulation:
            # Show separate lines for ED and non-ED patients
            fig = create_combined_census_plot(user_experiment.auditor)
            st.plotly_chart(fig, use_container_width=True)
        else:
            # Show only the all patients line
            fig = create_single_census_plot(user_experiment.auditor)
            st.plotly_chart(fig, use_container_width=True)
        
 
        
     
