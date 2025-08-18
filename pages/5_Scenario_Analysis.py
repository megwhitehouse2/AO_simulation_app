"""
Scenario Analysis runner for the Assertive Outreach service simulation.
This page implements the comprehensive scenario analysis from the original model.
"""

import streamlit as st
import pandas as pd
import numpy as np
import time
import plotly.express as px
import plotly.graph_objects as go

from ao_simulation.aomodel import AOExperiment, multiple_replications
from ao_simulation.ao_output_analysis import create_census_plot, create_los_distribution_plot

# Set page configuration
st.set_page_config(
    page_title="AO Service Scenario Analysis",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Add title and description
st.title("Assertive Outreach Scenario Analysis")

st.markdown("""
This page allows you to run comprehensive scenario analyses for the Assertive Outreach service.
The analyses are based on the original simulation model and include:

1. **Service Inclusion Scenarios** - Test ED-only or Non-ED-only service models
2. **Referral Volume Scenarios** - Explore changes in overall referral volumes
3. **Differential Volume Scenarios** - Model changes in ED or Non-ED volumes independently
""")

# Sidebar for scenario selection and parameters
with st.sidebar:
    st.header("Scenario Configuration")
    
    scenario_type = st.selectbox(
        "Scenario Type",
        ["Service Inclusion", "Referral Volume", "Differential Volume"]
    )
    
    # Common simulation settings
    st.subheader("Simulation Settings")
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
    
    n_reps = st.number_input("Number of replications", 3, 50, 5, step=1)
    
    # Parameters specific to each scenario type
    if scenario_type == "Service Inclusion":
        service_type = st.radio(
            "Service Type",
            ["ED Patients Only", "Non-ED Patients Only", "All Patients (Baseline)"]
        )
    
    elif scenario_type == "Referral Volume":
        # Create percentage labels for min and max
        min_label = "-10%"
        max_label = "+50%"
        
        # Slider for volume change
        volume_change = st.slider(
            "Volume Change",
            min_value=-0.1, 
            max_value=0.5, 
            value=0.0, 
            step=0.05,
            format=None,  # Don't use built-in formatting
            help="Change in overall referral volume (-10% to +50%)",
            label_visibility="visible"
        )
        
        # Display formatted percentage below slider
        st.write(f"**Selected volume change: {int(volume_change * 100):+d}%**")
    
    elif scenario_type == "Differential Volume":
        target_group = st.radio(
            "Target Group",
            ["ED Patients", "Non-ED Patients"]
        )
        
        # Create percentage labels for min and max
        min_label = "-10%"
        max_label = "+50%"
        
        # Slider for differential volume change
        diff_volume_change = st.slider(
            f"{target_group} Volume Change",
            min_value=-0.1, 
            max_value=0.5, 
            value=0.0, 
            step=0.05,
            format=None,  # Don't use built-in formatting
            help=f"Change in {target_group} referral volume (-10% to +50%)",
            label_visibility="visible"
        )
        
        # Display formatted percentage below slider
        st.write(f"**Selected {target_group} volume change: {int(diff_volume_change * 100):+d}%**")

# Function to run baseline simulation
def run_baseline_simulation():
    """Run the baseline simulation with all patients"""
    with st.spinner("Running baseline simulation..."):
        start_time = time.time()
        
        try:
            # Create baseline experiment
            baseline_experiment = AOExperiment(
                separate_patient_groups=True,
                ed_probability=0.5
            )
            
            # Run the simulation
            results = multiple_replications(
                experiment=baseline_experiment,
                wu_period=warm_up_period,
                rc_period=results_collection_period,
                n_reps=n_reps
            )
            
            duration = time.time() - start_time
            st.success(f"Baseline simulation complete in {duration:.1f} seconds")
            
            return baseline_experiment.auditor, results
        except Exception as e:
            st.error(f"Error during baseline simulation: {type(e).__name__}: {e}")
            import traceback
            st.code(traceback.format_exc())
            return None, None

# Function to run exclusive service scenario
def run_exclusive_scenario(service_type):
    """Run scenario with only ED or Non-ED patients"""
    patient_group = 'ed_patients' if service_type == "ED Patients Only" else 'non_ed_patients'
    other_group = 'non_ed_patients' if patient_group == 'ed_patients' else 'ed_patients'
    
    with st.spinner(f"Running {service_type} scenario..."):
        start_time = time.time()
        
        try:
            # Create experiment with appropriate ED probability
            ed_prob = 1.0 if service_type == "ED Patients Only" else 0.0
            
            experiment = AOExperiment(
                separate_patient_groups=True,
                ed_probability=ed_prob
            )
            
            # Run the simulation
            results = multiple_replications(
                experiment=experiment,
                wu_period=warm_up_period,
                rc_period=results_collection_period,
                n_reps=n_reps
            )
            
            # Zero out results for the excluded group in the auditor
            if experiment.auditor and experiment.auditor.summary_frame:
                if other_group in experiment.auditor.summary_frame:
                    for metric in experiment.auditor.summary_frame[other_group]:
                        if isinstance(experiment.auditor.summary_frame[other_group][metric], (int, float)):
                            experiment.auditor.summary_frame[other_group][metric] = 0
                        elif isinstance(experiment.auditor.summary_frame[other_group][metric], list):
                            experiment.auditor.summary_frame[other_group][metric] = []
            
            duration = time.time() - start_time
            st.success(f"{service_type} scenario complete in {duration:.1f} seconds")
            
            return experiment.auditor, results
        except Exception as e:
            st.error(f"Error during exclusive scenario: {type(e).__name__}: {e}")
            import traceback
            st.code(traceback.format_exc())
            return None, None

# Function to run volume change scenario
def run_volume_scenario(volume_change):
    """Run scenario with overall volume change"""
    with st.spinner(f"Running {volume_change:+.0f}% volume scenario..."):
        start_time = time.time()
        
        try:
            # Create experiment with adjusted IAT scale
            # For volume increase, we decrease IAT (more frequent arrivals)
            # For volume decrease, we increase IAT (less frequent arrivals)
            volume_multiplier = 1 + volume_change
            
            experiment = AOExperiment(
                separate_patient_groups=True,
                ed_probability=0.5
            )
            
            # Modify the IAT distribution by updating the scale parameter
            # We need to access the underlying arrival_dist directly
            original_scale = experiment.arrival_dist.scale
            new_scale = original_scale / volume_multiplier
            experiment.arrival_dist.scale = new_scale
            
            # Run the simulation
            results = multiple_replications(
                experiment=experiment,
                wu_period=warm_up_period,
                rc_period=results_collection_period,
                n_reps=n_reps
            )
            
            duration = time.time() - start_time
            st.success(f"{volume_change:+.0f}% volume scenario complete in {duration:.1f} seconds")
            
            return experiment.auditor, results
        except Exception as e:
            st.error(f"Error during volume scenario: {type(e).__name__}: {e}")
            import traceback
            st.code(traceback.format_exc())
            return None, None

# Function to run differential volume scenario
def run_differential_scenario(target_group, diff_volume_change):
    """Run scenario with volume change for only ED or Non-ED patients"""
    with st.spinner(f"Running {target_group} {diff_volume_change:+.0f}% scenario..."):
        start_time = time.time()
        
        try:
            # Baseline proportions
            baseline_ed_prop = 0.5
            baseline_non_ed_prop = 0.5
            
            # Calculate new ED probability based on differential volume change
            if target_group == "ED Patients":
                # Increase/decrease ED volume while keeping Non-ED constant
                total_multiplier = 1 + (diff_volume_change * baseline_ed_prop)
                new_ed_probability = ((1 + diff_volume_change) * baseline_ed_prop) / total_multiplier
            else:
                # Increase/decrease Non-ED volume while keeping ED constant
                total_multiplier = 1 + (diff_volume_change * baseline_non_ed_prop)
                new_ed_probability = baseline_ed_prop / total_multiplier
            
            # Create experiment with adjusted IAT scale and ED probability
            experiment = AOExperiment(
                separate_patient_groups=True,
                ed_probability=new_ed_probability
            )
            
            # Modify the IAT distribution scale to reflect total arrival rate change
            original_scale = experiment.arrival_dist.scale
            new_scale = original_scale / total_multiplier
            experiment.arrival_dist.scale = new_scale
            
            # Run the simulation
            results = multiple_replications(
                experiment=experiment,
                wu_period=warm_up_period,
                rc_period=results_collection_period,
                n_reps=n_reps
            )
            
            duration = time.time() - start_time
            st.success(f"{target_group} {diff_volume_change:+.0f}% scenario complete in {duration:.1f} seconds")
            
            return experiment.auditor, results, new_ed_probability, total_multiplier
        except Exception as e:
            st.error(f"Error during differential scenario: {type(e).__name__}: {e}")
            import traceback
            st.code(traceback.format_exc())
            return None, None, None, None

# Function to display results
def display_results(baseline_results, scenario_results, scenario_type, **kwargs):
    """Display comparison of baseline and scenario results"""
    baseline_auditor = baseline_results[0]
    scenario_auditor = scenario_results[0]
    
    if baseline_auditor is None or scenario_auditor is None:
        st.error("Unable to display results due to simulation errors.")
        return
    
    # Create tabs for different views
    tab1, tab2, tab3 = st.tabs(["Census Comparison", "Length of Stay", "Summary Statistics"])
    
    with tab1:
        st.subheader("Patient Census Comparison")
        
        # Create columns for baseline and scenario
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("**Baseline Census**")
            if baseline_auditor:
                try:
                    fig = create_census_plot(baseline_auditor, group='all_patients')
                    fig.update_layout(title="Baseline: All Patients Census")
                    st.plotly_chart(fig, use_container_width=True)
                    
                    if baseline_auditor.experiment.separate_patient_groups:
                        col1a, col1b = st.columns(2)
                        with col1a:
                            fig_ed = create_census_plot(baseline_auditor, group='ed_patients')
                            fig_ed.update_layout(title="Baseline: ED Patients")
                            st.plotly_chart(fig_ed, use_container_width=True)
                        with col1b:
                            fig_non_ed = create_census_plot(baseline_auditor, group='non_ed_patients')
                            fig_non_ed.update_layout(title="Baseline: Non-ED Patients")
                            st.plotly_chart(fig_non_ed, use_container_width=True)
                except Exception as e:
                    st.error(f"Error displaying baseline census: {e}")
        
        with col2:
            st.markdown(f"**{scenario_type} Scenario Census**")
            if scenario_auditor:
                try:
                    fig = create_census_plot(scenario_auditor, group='all_patients')
                    fig.update_layout(title=f"{scenario_type}: All Patients Census")
                    st.plotly_chart(fig, use_container_width=True)
                    
                    if scenario_auditor.experiment.separate_patient_groups:
                        col2a, col2b = st.columns(2)
                        with col2a:
                            fig_ed = create_census_plot(scenario_auditor, group='ed_patients')
                            fig_ed.update_layout(title=f"{scenario_type}: ED Patients")
                            st.plotly_chart(fig_ed, use_container_width=True)
                        with col2b:
                            fig_non_ed = create_census_plot(scenario_auditor, group='non_ed_patients')
                            fig_non_ed.update_layout(title=f"{scenario_type}: Non-ED Patients")
                            st.plotly_chart(fig_non_ed, use_container_width=True)
                except Exception as e:
                    st.error(f"Error displaying scenario census: {e}")
    
    with tab2:
        st.subheader("Length of Stay Comparison")
        
        # Create columns for baseline and scenario
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("**Baseline LOS**")
            if baseline_auditor:
                try:
                    fig = create_los_distribution_plot(baseline_auditor, group=None)
                    fig.update_layout(title="Baseline: LOS Distribution")
                    st.plotly_chart(fig, use_container_width=True)
                except Exception as e:
                    st.error(f"Error displaying baseline LOS: {e}")
        
        with col2:
            st.markdown(f"**{scenario_type} Scenario LOS**")
            if scenario_auditor:
                try:
                    fig = create_los_distribution_plot(scenario_auditor, group=None)
                    fig.update_layout(title=f"{scenario_type}: LOS Distribution")
                    st.plotly_chart(fig, use_container_width=True)
                except Exception as e:
                    st.error(f"Error displaying scenario LOS: {e}")
    
    with tab3:
        st.subheader("Summary Statistics")
        
        try:
            # Create table comparing key metrics
            metrics = []
            
            # Add all_patients metrics
            metrics.append({
                "Group": "All Patients",
                "Metric": "Median Census",
                "Baseline": baseline_auditor.summary_frame['all_patients'].get('median_patients', 0),
                "Scenario": scenario_auditor.summary_frame['all_patients'].get('median_patients', 0),
                "Difference": scenario_auditor.summary_frame['all_patients'].get('median_patients', 0) - 
                             baseline_auditor.summary_frame['all_patients'].get('median_patients', 0),
                "% Change": ((scenario_auditor.summary_frame['all_patients'].get('median_patients', 0) / 
                            max(baseline_auditor.summary_frame['all_patients'].get('median_patients', 1), 1)) - 1) * 100
            })
            
            metrics.append({
                "Group": "All Patients",
                "Metric": "Median LOS",
                "Baseline": baseline_auditor.summary_frame['all_patients'].get('median_los', 0),
                "Scenario": scenario_auditor.summary_frame['all_patients'].get('median_los', 0),
                "Difference": scenario_auditor.summary_frame['all_patients'].get('median_los', 0) - 
                             baseline_auditor.summary_frame['all_patients'].get('median_los', 0),
                "% Change": ((scenario_auditor.summary_frame['all_patients'].get('median_los', 0) / 
                            max(baseline_auditor.summary_frame['all_patients'].get('median_los', 1), 1)) - 1) * 100
            })
            
            metrics.append({
                "Group": "All Patients",
                "Metric": "Yearly Admissions",
                "Baseline": baseline_auditor.summary_frame['all_patients'].get('avg_yearly_admissions', 0),
                "Scenario": scenario_auditor.summary_frame['all_patients'].get('avg_yearly_admissions', 0),
                "Difference": scenario_auditor.summary_frame['all_patients'].get('avg_yearly_admissions', 0) - 
                             baseline_auditor.summary_frame['all_patients'].get('avg_yearly_admissions', 0),
                "% Change": ((scenario_auditor.summary_frame['all_patients'].get('avg_yearly_admissions', 0) / 
                            max(baseline_auditor.summary_frame['all_patients'].get('avg_yearly_admissions', 1), 1)) - 1) * 100
            })
            
            # Add ED patients metrics if available
            if baseline_auditor.experiment.separate_patient_groups and 'ed_patients' in baseline_auditor.summary_frame:
                metrics.append({
                    "Group": "ED Patients",
                    "Metric": "Median Census",
                    "Baseline": baseline_auditor.summary_frame['ed_patients'].get('median_patients', 0),
                    "Scenario": scenario_auditor.summary_frame['ed_patients'].get('median_patients', 0),
                    "Difference": scenario_auditor.summary_frame['ed_patients'].get('median_patients', 0) - 
                                 baseline_auditor.summary_frame['ed_patients'].get('median_patients', 0),
                    "% Change": ((scenario_auditor.summary_frame['ed_patients'].get('median_patients', 0) / 
                                max(baseline_auditor.summary_frame['ed_patients'].get('median_patients', 1), 1)) - 1) * 100
                })
                
                metrics.append({
                    "Group": "ED Patients",
                    "Metric": "Yearly Admissions",
                    "Baseline": baseline_auditor.summary_frame['ed_patients'].get('avg_yearly_admissions', 0),
                    "Scenario": scenario_auditor.summary_frame['ed_patients'].get('avg_yearly_admissions', 0),
                    "Difference": scenario_auditor.summary_frame['ed_patients'].get('avg_yearly_admissions', 0) - 
                                 baseline_auditor.summary_frame['ed_patients'].get('avg_yearly_admissions', 0),
                    "% Change": ((scenario_auditor.summary_frame['ed_patients'].get('avg_yearly_admissions', 0) / 
                                max(baseline_auditor.summary_frame['ed_patients'].get('avg_yearly_admissions', 1), 1)) - 1) * 100
                })
                
            # Add Non-ED patients metrics if available
            if baseline_auditor.experiment.separate_patient_groups and 'non_ed_patients' in baseline_auditor.summary_frame:
                metrics.append({
                    "Group": "Non-ED Patients",
                    "Metric": "Median Census",
                    "Baseline": baseline_auditor.summary_frame['non_ed_patients'].get('median_patients', 0),
                    "Scenario": scenario_auditor.summary_frame['non_ed_patients'].get('median_patients', 0),
                    "Difference": scenario_auditor.summary_frame['non_ed_patients'].get('median_patients', 0) - 
                                 baseline_auditor.summary_frame['non_ed_patients'].get('median_patients', 0),
                    "% Change": ((scenario_auditor.summary_frame['non_ed_patients'].get('median_patients', 0) / 
                                max(baseline_auditor.summary_frame['non_ed_patients'].get('median_patients', 1), 1)) - 1) * 100
                })
                
                metrics.append({
                    "Group": "Non-ED Patients",
                    "Metric": "Yearly Admissions",
                    "Baseline": baseline_auditor.summary_frame['non_ed_patients'].get('avg_yearly_admissions', 0),
                    "Scenario": scenario_auditor.summary_frame['non_ed_patients'].get('avg_yearly_admissions', 0),
                    "Difference": scenario_auditor.summary_frame['non_ed_patients'].get('avg_yearly_admissions', 0) - 
                                 baseline_auditor.summary_frame['non_ed_patients'].get('avg_yearly_admissions', 0),
                    "% Change": ((scenario_auditor.summary_frame['non_ed_patients'].get('avg_yearly_admissions', 0) / 
                                max(baseline_auditor.summary_frame['non_ed_patients'].get('avg_yearly_admissions', 1), 1)) - 1) * 100
                })
            
            # Create DataFrame and display
            df_metrics = pd.DataFrame(metrics)
            st.dataframe(
                df_metrics.style.format({
                    "Baseline": "{:.1f}",
                    "Scenario": "{:.1f}",
                    "Difference": "{:.1f}",
                    "% Change": "{:+.1f}%"
                }),
                use_container_width=True
            )
            
            # Add additional scenario-specific info
            if scenario_type == "Differential Volume" and kwargs:
                st.subheader("Scenario Parameters")
                st.write(f"New ED Probability: {kwargs.get('new_ed_probability', 0):.3f}")
                st.write(f"Total Arrival Rate Multiplier: {kwargs.get('total_multiplier', 0):.3f}")
        except Exception as e:
            st.error(f"Error displaying statistics: {e}")

# Main execution logic
if st.button("Run Scenario Analysis"):
    # First run baseline simulation
    baseline_results = run_baseline_simulation()
    
    if baseline_results[0] is not None:
        # Then run the selected scenario
        if scenario_type == "Service Inclusion":
            if service_type == "All Patients (Baseline)":
                st.info("Using baseline scenario as both baseline and scenario for comparison")
                scenario_results = baseline_results
            else:
                scenario_results = run_exclusive_scenario(service_type)
            
            # Display results
            display_results(baseline_results, scenario_results, service_type)
        
        elif scenario_type == "Referral Volume":
            scenario_results = run_volume_scenario(volume_change)
            
            # Display results
            display_results(baseline_results, scenario_results, f"{volume_change:+.0f}% Volume")
        
        elif scenario_type == "Differential Volume":
            results = run_differential_scenario(target_group, diff_volume_change)
            if results[0] is not None:
                scenario_results = (results[0], results[1])
                new_ed_probability = results[2]
                total_multiplier = results[3]
                
                # Display results with additional parameters
                display_results(
                    baseline_results, 
                    scenario_results, 
                    f"{target_group} {diff_volume_change:+.0f}%", 
                    new_ed_probability=new_ed_probability,
                    total_multiplier=total_multiplier
                )
else:
    st.info("Select scenario parameters in the sidebar and click 'Run Scenario Analysis' to begin.")