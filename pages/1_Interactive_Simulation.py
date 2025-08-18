"""
The interactive simulation page for the Assertive Outreach service model.
Users can modify parameters and run simulations to see results.
"""

import streamlit as st

from ao_simulation.aomodel import AOExperiment, multiple_replications
from ao_simulation.ao_output_analysis import create_ao_histogram, create_census_plot, create_los_distribution_plot, get_ao_kpi_name_mappings

from app_utility.file_io import read_file_contents

INTRO_FILE = "./resources/model_info.md"

#  update to wide page settings to help display results side by side
st.set_page_config(
    page_title="Assertive Outreach Sim App",
    layout="wide",
    initial_sidebar_state="expanded",
)

# We add in a title for our web app's page
st.title("Assertive Outreach Service Simulation")

# show the introductory markdown
st.markdown(read_file_contents(INTRO_FILE))

# side bar
with st.sidebar:
    # Patient classification settings
    st.header("Patient Classification")
    separate_patient_groups = st.toggle("Separate ED and Non-ED patients", value=True)
    
    # ED proportion numeric input 
    ed_proportion = st.number_input(
        "ED Proportion (%)", 
        0, 
        100, 
        50, 
        step=1,
        help="Proportion of patients classified as Eating Disorder (ED)"
    )
    ed_probability = ed_proportion / 100.0  # Convert percentage to decimal
    
    # Referral settings
    st.header("Referral Parameters")
    urgent_referral_probability = st.slider(
        "Urgent Referral Probability", 
        0.0, 
        1.0, 
        0.4, 
        step=0.05,
        help="Proportion of referrals that are urgent (vs. routine)"
    )
    
    routine_referral_delay = st.number_input(
        "Routine Referral Delay (days)", 
        1, 
        14, 
        5, 
        step=1,
        help="Processing time for routine referrals"
    )
    
    urgent_referral_delay = st.number_input(
        "Urgent Referral Delay (days)", 
        0, 
        5, 
        1, 
        step=1,
        help="Processing time for urgent referrals"
    )

    # Simulation settings
    st.header("Simulation Settings")
    
    # Random seed setting (already a number_input)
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
        import random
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
    run_length_years = st.slider(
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
    
    # Display current parameter summary
    st.subheader("Parameter Summary")
    st.markdown(f"""
    - ED proportion: **{ed_proportion}%**
    - Random seed: **{random_seed}**
    - Warm-up: **{warm_up_period} days**
    - Run length: **{run_length_years} years** ({results_collection_period} days)
    - Replications: **{n_reps}**
    """)

# Create experiment with user parameters
user_experiment = AOExperiment(
    random_number_set=random_seed,
    separate_patient_groups=separate_patient_groups,
    ed_probability=ed_probability,
    urgent_referral_probability=urgent_referral_probability,
    routine_referral_delay=routine_referral_delay,
    urgent_referral_delay=urgent_referral_delay
)

# Store the auditor for visualization
auditor = None

# A user must press a streamlit button to run the model
if st.button("Run simulation"):

    #  add a spinner and then display success box
    with st.spinner("Simulating the Assertive Outreach service..."):
        try:
            # run multiple replications of experiment
            results = multiple_replications(
                user_experiment, 
                wu_period=warm_up_period, 
                rc_period=results_collection_period, 
                n_reps=n_reps
            )
            
            # Store the last run's auditor for detailed visualization
            auditor = user_experiment.auditor
            
            st.success(f"Simulation completed with random seed: {random_seed}")
            
            # Create tabs for different result views
            tab1, tab2, tab3 = st.tabs(["Summary Results", "Patient Census", "Length of Stay"])
            
            with tab1:
                col1, col2 = st.columns(2)
                
                with col1:
                    st.subheader("Statistical Summary")
                    st.dataframe(results.describe().round(2).T)
                
                with col2:
                    st.subheader("Results Distribution")
                    fig = create_ao_histogram(
                        results, 
                        name_mappings=get_ao_kpi_name_mappings()
                    )
                    st.plotly_chart(fig, use_container_width=True)
            
            with tab2:
                if auditor:
                    st.subheader("Patient Census Over Time")
                    
                    if separate_patient_groups:
                        census_group = st.selectbox(
                            "Select patient group:",
                            ["all_patients", "ed_patients", "non_ed_patients"],
                            format_func=lambda x: x.replace('_', ' ').title()
                        )
                        census_plot = create_census_plot(auditor, group=census_group)
                    else:
                        census_plot = create_census_plot(auditor, group='all_patients')
                        
                    st.plotly_chart(census_plot, use_container_width=True)
                    
                    # Show yearly admissions
                    if separate_patient_groups:
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            st.subheader("ED Yearly Admissions")
                            st.write(auditor.yearly_admissions['ed_patients'])
                        
                        with col2:
                            st.subheader("Non-ED Yearly Admissions")
                            st.write(auditor.yearly_admissions['non_ed_patients'])
                    else:
                        st.subheader("Yearly Admissions")
                        st.write(auditor.yearly_admissions['all_patients'])
                        
            with tab3:
                if auditor:
                    st.subheader("Length of Stay Distribution")
                    
                    if separate_patient_groups:
                        los_group = st.radio(
                            "Select visualization:",
                            ["Compare Groups", "ED Patients Only", "Non-ED Patients Only", "All Patients"]
                        )
                        
                        if los_group == "Compare Groups":
                            los_plot = create_los_distribution_plot(auditor, group=None)
                        elif los_group == "ED Patients Only":
                            los_plot = create_los_distribution_plot(auditor, group='ed_patients')
                        elif los_group == "Non-ED Patients Only":
                            los_plot = create_los_distribution_plot(auditor, group='non_ed_patients')
                        else:
                            los_plot = create_los_distribution_plot(auditor, group='all_patients')
                    else:
                        los_plot = create_los_distribution_plot(auditor, group='all_patients')
                        
                    st.plotly_chart(los_plot, use_container_width=True)
                    
                    # LOS statistics
                    st.subheader("Length of Stay Statistics (days)")
                    
                    if separate_patient_groups:
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            st.markdown("**ED Patients**")
                            st.write(f"Median: {auditor.summary_frame['ed_patients']['median_los']:.1f}")
                            st.write(f"10th percentile: {auditor.summary_frame['ed_patients']['p10_los']:.1f}")
                            st.write(f"90th percentile: {auditor.summary_frame['ed_patients']['p90_los']:.1f}")
                            st.write(f"IQR: {auditor.summary_frame['ed_patients']['iqr_los']:.1f}")
                        
                        with col2:
                            st.markdown("**Non-ED Patients**")
                            st.write(f"Median: {auditor.summary_frame['non_ed_patients']['median_los']:.1f}")
                            st.write(f"10th percentile: {auditor.summary_frame['non_ed_patients']['p10_los']:.1f}")
                            st.write(f"90th percentile: {auditor.summary_frame['non_ed_patients']['p90_los']:.1f}")
                            st.write(f"IQR: {auditor.summary_frame['non_ed_patients']['iqr_los']:.1f}")
                    else:
                        st.markdown("**All Patients**")
                        st.write(f"Median: {auditor.summary_frame['all_patients']['median_los']:.1f}")
                        st.write(f"10th percentile: {auditor.summary_frame['all_patients']['p10_los']:.1f}")
                        st.write(f"90th percentile: {auditor.summary_frame['all_patients']['p90_los']:.1f}")
                        st.write(f"IQR: {auditor.summary_frame['all_patients']['iqr_los']:.1f}")
                        
        except Exception as e:
            st.error(f"Error during simulation: {type(e).__name__}: {e}")
            import traceback
            st.code(traceback.format_exc())
else:
    # Instructions when no simulation has been run
    st.info("Adjust the parameters in the sidebar and click 'Run simulation' to see results.")