# Batch Experiment Runner for Assertive Outreach Service

Use this page to run multiple experiments in a batch by uploading a CSV file. The CSV file should contain the parameters for each experiment.

## CSV Format

Your CSV file should include the following columns:

1. `id` - Unique identifier for the experiment
2. `name` - Descriptive name of the experiment (e.g., "Base", "High ED")
3. `separate_patient_groups` - Boolean (TRUE/FALSE) indicating whether to separate ED and non-ED patients
4. `ed_probability` - Proportion of patients classified as ED (0-1)
5. `urgent_referral_probability` - Proportion of referrals that are urgent (0-1)
6. `routine_referral_delay` - Processing time for routine referrals in days
7. `urgent_referral_delay` - Processing time for urgent referrals in days
8. `iat_calibration_factor` - Calibration factor for inter-arrival times (default: 0.841, lower values = more arrivals)
9. `random_number_set` - Base seed for random number generation

## Example Experiments

Below is an example template you can use. Download this template, modify it as needed, and upload it back to run your experiments.

## Simulation Settings

When running batch experiments, the following settings will apply to all experiments:
- Warm-up period: 365 days
- Results collection period: 1460 days (4 years)
- Number of replications per experiment: 5

You can adjust these settings in the sidebar.