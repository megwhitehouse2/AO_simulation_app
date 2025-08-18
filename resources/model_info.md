# Assertive Outreach Service Simulation

This simulation models the patient flow through an Assertive Outreach mental health service.

## Model Description

The model simulates:

1. **Patient Arrivals**: Inter-arrival times follow an Erlang distribution
2. **Referral Processing**: Urgent referrals (1 day) or routine referrals (5 days)
3. **Patient Classification**: Eating Disorder (ED) or Non-ED patients
4. **Length of Stay**: Different lognormal distributions for ED and Non-ED patients

## Key Parameters

Use the sidebar controls to change:
- Random seed propogation for the simulation
- Run length
- Number of replications
- Warm-up period

## Key Metrics

The simulation measures:
- Patient census (median, min, max)
- Length of stay (median, percentiles)
- Yearly admissions
- Referral proportions

## How to Use

1. Adjust the parameters in the sidebar
2. Click "Run simulation"
3. Explore the results using the tables and interactive charts