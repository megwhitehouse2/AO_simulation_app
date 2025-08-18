'''
Output analysis for Assertive Outreach simulation model

This includes:

- `create_ao_histogram` to create a plotly histogram of simulation results
- `create_census_plot` to visualize patient census over time
- `experiment_summary_frame` for generating summary metrics across experiments
'''

import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px

def create_ao_histogram(
    results, exclude_columns=None, name_mappings=None, include_instruct=True
):
    """
    Create a plotly histogram that includes a drop down list that allows a user
    to select which KPI is displayed as a histogram

    Params:
    -------
    results: pd.DataFrame
        rows = replications, cols = KPIs
    exclude_columns: list, optional
        List of column numbers to exclude from the dropdown list
    name_mappings: dict, optional
        Nested dictionary mapping column names to friendly names and units
        Format: {column_name: {'friendly_name': str, 'units': str}}#
    include_instruct: bool, optional
        Including the instruction "Select KPI from drop down list" above
        plot. Useful for interactive applications.

    Returns:
    -------
    plotly.figure
    """

    # create a figure
    fig = go.Figure()

    # Filter out excluded columns
    if exclude_columns is None:
        exclude_columns = []
    included_columns = [
        col
        for i, col in enumerate(results.columns)
        if i not in exclude_columns
    ]

    if len(included_columns) == 0:
        # No columns to plot
        return go.Figure()

    # If name mappings are provided, create an array of labels with
    # friendlyname + units
    if name_mappings is None:
        button_text = included_columns.copy()
    else:
        button_text = []
        for c in included_columns:
            if c in name_mappings:
                name = name_mappings[c].get("friendly_name", c)
                units = name_mappings[c].get("units", "")
                if len(units) > 0:
                    button_text.append(f"{name} ({units})")
                else:
                    button_text.append(name)
            else:
                button_text.append(c)

    # Create options for the dropdown list
    button_data = []
    for idx, c in enumerate(included_columns):
        # Create histogram options
        # visibility turns one on and all others off
        visibility = [False] * len(included_columns)
        visibility[idx] = True

        button_data.append(
            dict(
                label=button_text[idx],
                method="update",
                args=[{"visible": visibility}],
            )
        )

    # Add a drop down to choose which histogram to display
    fig.update_layout(
        updatemenus=[
            dict(
                buttons=button_data,
                direction="down",
                pad={"r": 10, "t": 10},
                showactive=True,
                x=0.1,
                xanchor="center",
                y=1.1,
                yanchor="middle",
            ),
        ]
    )

    # Add the histograms to the figure
    for idx, c in enumerate(included_columns):
        if c in name_mappings:
            name = name_mappings[c]["friendly_name"]
        else:
            name = c
        # only the first one is visible the rest are not
        show = idx == 0
        fig.add_trace(
            go.Histogram(
                x=results[c],
                name=name,
                visible=show,
                histnorm="probability",
                xbins=dict(size=0.2),
            )
        )

    # include instructional text if required.
    instruct = ""
    if include_instruct:
        instruct = "Select KPI from drop down list."

    # update layout to make it pretty
    fig.update_layout(
        title=dict(text=instruct, font=dict(size=16)),
        xaxis=dict(title="Value", zeroline=True, zerolinewidth=1, zerolinecolor="grey"),
        yaxis=dict(
            title="Proportion",
            zeroline=True,
            zerolinewidth=1,
            zerolinecolor="grey",
        ),
        showlegend=False,
    )

    # return the completed figure
    return fig


def create_census_plot(auditor, group='all_patients'):
    """
    Create a time series plot of patient census over time.
    
    Parameters:
    -----------
    auditor : Auditor object
        The auditor from a completed simulation run with time series data
    group : str, optional
        Patient group to plot ('all_patients', 'ed_patients', or 'non_ed_patients')
        
    Returns:
    --------
    plotly.graph_objects.Figure
        Figure object containing the time series plot
    """
    # Get census data for the specified group
    census_data = auditor.patients_count.get(group, [])
    
    # Create x-axis time points (assuming 30-day intervals)
    if auditor.first_observation is not None:
        times = [auditor.first_observation + i * auditor.interval for i in range(len(census_data))]
    else:
        times = [i * auditor.interval for i in range(len(census_data))]
    
    # Convert to years for readability
    years = [t / 365 for t in times]
    
    # Create the figure
    fig = go.Figure()
    
    # Add the trace
    fig.add_trace(go.Scatter(
        x=years,
        y=census_data,
        mode='lines',
        name=f'{group.replace("_", " ").title()} Census'
    ))
    
    # Update layout
    title = f'Patient Census Over Time ({group.replace("_", " ").title()})'
    fig.update_layout(
        title=title,
        xaxis_title='Simulation Time (Years)',
        yaxis_title='Number of Patients',
        margin=dict(l=20, r=20, t=50, b=20),
        hovermode='x unified'
    )
    
    # Add horizontal line for median value
    if group in auditor.summary_frame:
        median = auditor.summary_frame[group].get('median_patients', 0)
        fig.add_shape(type="line", line=dict(dash="dot"),
            y0=median, y1=median, x0=0, x1=max(years))
    
    return fig


def create_los_distribution_plot(auditor, group=None):
    """
    Create a box plot comparing length of stay distributions by patient group.
    
    Parameters:
    -----------
    auditor : Auditor object
        The auditor from a completed simulation run with LOS data
    group : str, optional
        Patient group to plot ('all_patients', 'ed_patients', or 'non_ed_patients')
        If None, all groups will be shown for comparison
        
    Returns:
    --------
    plotly.graph_objects.Figure
        Figure object containing the boxplot
    """
    # Check if we have data for separate patient groups
    los_data = auditor.los_data
    
    if len(los_data) == 0:
        # No data available
        return go.Figure()
    
    # Filter data by group if specified
    if group is not None:
        los_data = los_data[los_data['patient_group'] == group]
    
    # Create the figure using plotly express for easier grouping
    fig = px.box(
        los_data, 
        x="patient_group", 
        y="los_days",
        points="outliers",
        title="Length of Stay Distribution" + (f" for {group.replace('_', ' ').title()}" if group else " by Patient Group"),
        labels={
            "los_days": "Length of Stay (Days)",
            "patient_group": "Patient Group"
        }
    )
    
    # Update the layout
    fig.update_layout(
        xaxis_title="Patient Group",
        yaxis_title="Length of Stay (Days)",
        boxmode="group",
        margin=dict(l=20, r=20, t=50, b=20)
    )
    
    # Make the group labels more readable
    fig.update_xaxes(
        ticktext=["All Patients", "ED Patients", "Non-ED Patients"],
        tickvals=["all_patients", "ed_patients", "non_ed_patients"]
    )
    
    return fig


def experiment_summary_frame(experiment_results):
    """Experiment results to summary dataframe"""
    columns = []
    summary = pd.DataFrame()
    for sc_name, replications in experiment_results.items():
        summary = pd.concat([summary, replications.mean()], axis=1)
        columns.append(sc_name)

    summary.columns = columns
    return summary


def get_ao_kpi_name_mappings():
    """
    Returns a dictionary that maps the performance
    measure variable names in the AO model to 
    1. a user "friendly name"
    2. units of measurement.

    Use to improve readability of results.

    Returns:
    --------
    dict{str:{'friendly_name':str, 'units':str}}
    """
    name_mappings = {
        # All patients metrics
        '01_min_patients': {
            'friendly_name': 'Minimum Patient Census',
            'units': 'patients',
        },
        '02_max_patients': {
            'friendly_name': 'Maximum Patient Census',
            'units': 'patients',
        },
        '03_median_patients': {
            'friendly_name': 'Median Patient Census',
            'units': 'patients',
        },
        '04_sd_patients': {
            'friendly_name': 'Std Dev Patient Census',
            'units': 'patients',
        },
        '05_median_los': {
            'friendly_name': 'Median Length of Stay',
            'units': 'days',
        },
        '06_yearly_admissions': {
            'friendly_name': 'Yearly Admissions',
            'units': 'patients/year',
        },
        '07_urgent_referral_proportion': {
            'friendly_name': 'Urgent Referral Proportion',
            'units': '%',
        },
        '08_routine_referral_proportion': {
            'friendly_name': 'Routine Referral Proportion',
            'units': '%',
        },
        '09_total_referrals': {
            'friendly_name': 'Total Referrals',
            'units': 'referrals',
        },
        
        # ED patients metrics
        '01_ed_min_patients': {
            'friendly_name': 'ED: Minimum Patient Census',
            'units': 'patients',
        },
        '02_ed_max_patients': {
            'friendly_name': 'ED: Maximum Patient Census',
            'units': 'patients',
        },
        '03_ed_median_patients': {
            'friendly_name': 'ED: Median Patient Census',
            'units': 'patients',
        },
        '04_ed_sd_patients': {
            'friendly_name': 'ED: Std Dev Patient Census',
            'units': 'patients',
        },
        '05_ed_median_los': {
            'friendly_name': 'ED: Median Length of Stay',
            'units': 'days',
        },
        '06_ed_yearly_admissions': {
            'friendly_name': 'ED: Yearly Admissions',
            'units': 'patients/year',
        },
        
        # Non-ED patients metrics
        '07_non_ed_min_patients': {
            'friendly_name': 'Non-ED: Minimum Patient Census',
            'units': 'patients',
        },
        '08_non_ed_max_patients': {
            'friendly_name': 'Non-ED: Maximum Patient Census',
            'units': 'patients',
        },
        '09_non_ed_median_patients': {
            'friendly_name': 'Non-ED: Median Patient Census',
            'units': 'patients',
        },
        '10_non_ed_sd_patients': {
            'friendly_name': 'Non-ED: Std Dev Patient Census',
            'units': 'patients',
        },
        '11_non_ed_median_los': {
            'friendly_name': 'Non-ED: Median Length of Stay',
            'units': 'days',
        },
        '12_non_ed_yearly_admissions': {
            'friendly_name': 'Non-ED: Yearly Admissions',
            'units': 'patients/year',
        },
    }
    
    return name_mappings


def create_example_csv():
    """
    Creates an example CSV file for batch experiments with the AO model.
    
    Returns:
    --------
    pandas.DataFrame
        Example experiment configurations
    """
    # Define the column names
    columns = ['id', 'name', 'separate_patient_groups', 'ed_probability', 
              'urgent_referral_probability', 'routine_referral_delay', 'urgent_referral_delay',
              'iat_calibration_factor', 'random_number_set']
    
    # Define the data
    data = [
        ['1', 'Base', True, 0.5, 0.6, 5, 1, 0.841, 42],
        ['2', 'High ED', True, 0.7, 0.6, 5, 1, 0.841, 43],
        ['3', 'Low ED', True, 0.3, 0.6, 5, 1, 0.841, 44],
        ['4', 'Combined Patients', False, 0.5, 0.6, 5, 1, 0.841, 45],
        ['5', 'More Urgent', True, 0.5, 0.8, 5, 1, 0.841, 46],
        ['6', 'Less Urgent', True, 0.5, 0.4, 5, 1, 0.841, 47],
        ['7', 'Fast Arrivals', True, 0.5, 0.6, 5, 1, 0.6, 48],  # Lower calibration = more arrivals
        ['8', 'Slow Arrivals', True, 0.5, 0.6, 5, 1, 1.2, 49],  # Higher calibration = fewer arrivals
    ]
    
    # Create the DataFrame
    return pd.DataFrame(data=data, columns=columns)