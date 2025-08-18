import numpy as np
import pandas as pd
import simpy
import itertools
import streamlit as st
from scipy.stats import erlang
from scipy import stats

"""
An Assertive Outreach (AO) service simulation model built in simpy

This code simulates an Assertive Outreach service with patient flow
including referrals (urgent and routine), service duration tracking,
and different patient classifications.

Author: Based on original AO simulation model

To use the model a script must import `AOExperiment` and
the functions `single_run()` and/or `multiple_replications()`
"""

# CONSTANTS AND MODULE LEVEL VARIABLES #####################################

# Historical data: referral types
ROUTINE_REFERRAL_PROBABILITY = 64 / (64 + 42)
URGENT_REFERRAL_PROBABILITY = 42 / (64 + 42)

# ED/non-ED classification probability
ED_PROBABILITY = 0.5

# Delay constants
URGENT_REFERRAL_DELAY = 1  # 1 day (24h is AO's actual)
ROUTINE_REFERRAL_DELAY = 5  # 5 days processing time

# Constants for LOS sampling
LOWER_LOS_BOUND = 30  # Days
UPPER_LOS_BOUND = 750  # Days

# Constants for IAT sampling (upper and lower bound of erlang distribution)
LOWER_IAT_BOUND = 0.01  # Days
UPPER_IAT_BOUND = 40.0  # Days

# Calibration factors for IAT parameter tuning
CALIBRATION_FACTOR = 0.841

# Simulation constants
DEFAULT_RNG_SET = 42  # Base experimental seed
N_STREAMS = 6  # Number of RNG streams

# Default run variables
WARM_UP_PERIOD = 365
RESULTS_COLLECTION_PERIOD = 1460

# Boolean switch to simulation results as the model runs
TRACE = False

# Fitted distribution parameters from original model
FITTED_DISTRIBUTION_PARAMETERS = {
    'length_of_stay': {
        'all_patients': {
            'shape': 0.8797,     # All patients sigma
            'location': 0.000000,  # Lognormal location parameter
            'scale': 129.5057    # Full lognormal scale
        },
        'ed_patients': {
            'shape': 0.8796,     # ED patients full shape
            'location': 0.000000,
            'scale': 145.0058  # ED patients full scale
        },
        'non_ed_patients': {
            'shape': 0.8611,     # Non-ED patients full shape
            'location': 0.000000,
            'scale': 113.3911  # Non-ED patients full scale
        }
    },
    'inter_arrival_times': {
        'all_patients': {
            'shape': 0.93,  # Gamma shape parameter: rounded to 1 in ErlangWrapper()
            'location': 0.86,      # Erlang location parameter
            'scale': 8.14  # Initial fitted = 5.64
        }
    }
}


def trace(msg):
    """
    Control printing of simulation events for debugging.

    Parameters:
    -----------
    msg : str
        Message string to print to screen when tracing is enabled.
    """
    if TRACE:
        print(msg)


# DISTRIBUTION CLASSES ########################################################


class Lognormal:
    """
    Lognormal distribution generator for length of stay modeling.
    
    Uses bounded sampling with numpy.random.Generator for reproducible
    random number generation and efficient inverse CDF sampling.
    """

    def __init__(
            self,
            shape,
            loc,
            scale,
            lower=LOWER_LOS_BOUND,
            upper=UPPER_LOS_BOUND,
            random_seed=None):
        # Input validation
        if not isinstance(shape, (int, float)) or shape <= 0:
            raise ValueError("Shape parameter must be a positive number")

        if not isinstance(loc, (int, float)):
            raise ValueError("Location parameter must be a number")

        if not isinstance(scale, (int, float)) or scale <= 0:
            raise ValueError("Scale parameter must be a positive number")

        if not isinstance(
                lower, (int, float)) or not isinstance(
                upper, (int, float)):
            raise ValueError("Bounds must be numbers")

        if lower >= upper:
            raise ValueError("Lower bound must be less than upper bound")

        if random_seed is not None and not isinstance(
                random_seed, (int, np.random.SeedSequence)):
            raise TypeError("Random seed must be an integer or SeedSequence")

        self.shape = shape
        self.loc = loc
        self.scale = scale
        self.lower = lower
        self.upper = upper

        if random_seed is not None:
            self.rng = np.random.default_rng(random_seed)
        else:
            self.rng = np.random.default_rng()

        # Pre-calculate CDF bounds for computational efficiency
        self.lower_cdf = stats.lognorm.cdf(
            self.lower, s=self.shape, loc=self.loc, scale=self.scale
        )
        self.upper_cdf = stats.lognorm.cdf(
            self.upper, s=self.shape, loc=self.loc, scale=self.scale
        )

    def sample(self, size=None):
        """
        Generate bounded lognormal random variates using inverse CDF method.

        Parameters:
        -----------
        size : int, optional
            Number of random variates to generate (default: 1)

        Returns:
        --------
        float or np.ndarray
            Random variate(s) from bounded lognormal distribution
        """
        # Generate uniform random variables within CDF bounds
        u = self.rng.uniform(self.lower_cdf, self.upper_cdf, size=size)

        # Use inverse CDF (PPF) to generate bounded lognormal samples
        samples = stats.lognorm.ppf(
            u, s=self.shape, loc=self.loc, scale=self.scale)

        # Handle both scalar and array returns
        if size is None or size == 1:
            return float(samples) if np.isscalar(samples) else float(samples[0])
        else:
            return samples


class ErlangWrapper:
    """
    Wrapper for Erlang distribution to generate inter-arrival times.
    """
    def __init__(self, shape, loc, scale, random_seed=None):
        # Input validation
        if not isinstance(shape, (int, float)) or shape <= 0:
            raise ValueError("Shape parameter must be a positive number")

        if not isinstance(loc, (int, float)):
            raise ValueError("Location parameter must be a number")

        if not isinstance(scale, (int, float)) or scale <= 0:
            raise ValueError("Scale parameter must be a positive number")

        if random_seed is not None and not isinstance(
                random_seed, (int, np.random.SeedSequence)):
            raise TypeError("Random seed must be an integer or SeedSequence")

        self.shape = round(shape) if shape > 0 else 1
        self.loc = loc
        self.scale = scale

        if random_seed is not None:
            self.rng = np.random.default_rng(random_seed)
        else:
            self.rng = np.random.default_rng()

        # Upper and lower bound for generation
        self.lower_bound = LOWER_IAT_BOUND
        self.upper_bound = UPPER_IAT_BOUND
        
     
        self.lower_cdf = erlang.cdf(
            self.lower_bound,
            a=self.shape,
            loc=self.loc,
            scale=self.scale)
        self.upper_cdf = erlang.cdf(
            self.upper_bound,
            a=self.shape,
            loc=self.loc,
            scale=self.scale)

    def sample(self, size=None):
        """
        Generate bounded erlang random variates using inverse CDF method.

        Parameters:
        -----------
        size : int, optional
            Number of random variates to generate (default: 1)

        Returns:
        --------
        float or np.ndarray
            Random variate(s) from bounded erlang distribution
        """
        u = self.rng.uniform(self.lower_cdf, self.upper_cdf, size=size)
        samples = erlang.ppf(u, a=self.shape, loc=self.loc, scale=self.scale)
        # Handle both scalar and array returns from erlang.ppf
        if size is None or size == 1:
            return float(samples) if np.isscalar(samples) else float(samples[0])
        else:
            return samples


# SIMPY SUBCLASSES #########################################


class MonitoredResource(simpy.Resource):
    """
    Subclass of simpy.Resource.

    Based on method described in Law. Simulation Modeling and Analysis 4th Ed.
    Pages 14 - 17

    Calculates both resource utilisation and number in queue.
    """

    def __init__(self, *args, **kwargs):
        # super() is the super class i.e. simpy.Resource
        super().__init__(*args, **kwargs)
        # the time of the last request or release
        self.init_results()

    def init_results(self):
        self.time_last_event = self._env.now

        # the running total of the area under the no. in queue function.
        self.area_n_in_queue = 0.0

        # the running total of the area under the server busy func.
        self.area_resource_busy = 0.0

    def request(self, *args, **kwargs):
        # update time weighted stats BEFORE requesting resource.
        self.update_time_weighted_stats()
        return super().request(*args, **kwargs)

    def release(self, *args, **kwargs):
        # update time weighted stats BEFORE releasing resource.
        self.update_time_weighted_stats()
        return super().release(*args, **kwargs)

    def update_time_weighted_stats(self):
        # time since the last release/request
        time_since_last_event = self._env.now - self.time_last_event

        # update last event time
        self.time_last_event = self._env.now

        # update the area under the no. in queue function.
        # len(self.queue) is the number of requests queued.
        self.area_n_in_queue += len(self.queue) * time_since_last_event

        # update the area under the resource busy function.
        # self.count is the number of resources in use.
        self.area_resource_busy += self.count * time_since_last_event

    def end_of_run_cleanup(self, run_length):
        yield self._env.timeout(run_length)

        # update time weighted stats - adds in uncounted resource usage.
        # from last event time until end of simulation run.
        self.update_time_weighted_stats()


# EXPERIMENT CLASS ############################################################


class AOExperiment:
    """
    Encapsulates the concept of an experiment 🧪 with the Assertive Outreach
    service simulation model.

    An Experiment:
    1. Contains a list of parameters that can be left as defaults or varied
    2. Provides a place for the experimentor to record results of a run
    3. Controls the set & streams of psuedo random numbers used in a run.
    """

    def __init__(
        self,
        random_number_set=DEFAULT_RNG_SET,
        n_streams=N_STREAMS,
        separate_patient_groups=False,
        ed_probability=ED_PROBABILITY,
        urgent_referral_probability=URGENT_REFERRAL_PROBABILITY,
        routine_referral_delay=ROUTINE_REFERRAL_DELAY,
        urgent_referral_delay=URGENT_REFERRAL_DELAY,
        iat_calibration_factor=CALIBRATION_FACTOR
    ):
        """
        The init method sets up our defaults.
        """
        # sampling
        self.random_number_set = random_number_set
        self.n_streams = n_streams

        # Scenario parameters
        self.separate_patient_groups = separate_patient_groups
        self.ed_probability = ed_probability
        self.urgent_referral_probability = urgent_referral_probability
        self.routine_referral_delay = routine_referral_delay
        self.urgent_referral_delay = urgent_referral_delay
        self.iat_calibration_factor = iat_calibration_factor

        # Create the fitted distribution parameters
        self.fitted_patient_types = self.create_distributions()

        # Initialize auditor placeholders
        self.auditor = None

        # initialise results to zero
        self.init_results_variables()

        # initialise sampling objects
        self.init_sampling()

    def create_distributions(self):
        """
        Create statistical distributions for both LOS and IAT parameters.

        Uses Full lognormal parameters by default, with optional calibration
        for inter-arrival times to adjust simulation arrival rates.

        Returns:
        --------
        pd.DataFrame
            Indexed DataFrame containing distribution parameters for simulation.
        """
        # Calibration factors for fine-tuning arrival rates
        calibration_factors = {
            # Use the instance's calibration factor to allow parameter variation
            'all_patients': self.iat_calibration_factor
        }

        parameter_data = []

        # Create LOS distribution parameters
        for patient_type in ['all_patients', 'ed_patients', 'non_ed_patients']:
            los_params = FITTED_DISTRIBUTION_PARAMETERS[
                'length_of_stay'][patient_type]

            parameter_data.append({
                'index': f'{patient_type}_los',
                'Shape': los_params['shape'],
                'Location': los_params['location'],
                'Scale': los_params['scale']
            })

        # Create IAT distribution parameters with calibration
        iat_params = FITTED_DISTRIBUTION_PARAMETERS[
            'inter_arrival_times']['all_patients']

        scale = iat_params['scale'] * calibration_factors['all_patients']

        parameter_data.append({
            'index': 'all_patients_iat',
            'Shape': iat_params['shape'],
            'Location': iat_params['location'],
            'Scale': scale
        })

        # Convert to DataFrame with index
        fitted_df = pd.DataFrame(parameter_data)
        fitted_df.set_index('index', inplace=True)

        return fitted_df

    def set_random_no_set(self, random_number_set):
        """
        Controls the random sampling
        Parameters:
        ----------
        random_number_set: int
            Used to control the set of pseudo random numbers used by
            the distributions in the simulation.
        """
        self.random_number_set = random_number_set
        self.init_sampling()

    def init_sampling(self):
        """
        Create the distributions used by the model and initialise
        the random seeds of each.
        """
        # produce n non-overlapping streams
        seed_sequence = np.random.SeedSequence(self.random_number_set)
        self.seeds = seed_sequence.spawn(self.n_streams)

        # create distributions

        # inter-arrival times (Erlang)
        self.arrival_dist = self.get_iat_distribution(random_seed=self.seeds[0])

        # duration of service (Lognormal)
        self.los_dist_all = self.get_los_distribution('all_patients', random_seed=self.seeds[1])
        self.los_dist_ed = self.get_los_distribution('ed_patients', random_seed=self.seeds[2])
        self.los_dist_non_ed = self.get_los_distribution('non_ed_patients', random_seed=self.seeds[3])

        # create classification RNGs
        self.referral_rng = np.random.default_rng(self.seeds[4])
        self.ed_classification_rng = np.random.default_rng(self.seeds[5])

    def get_iat_distribution(self, random_seed=None):
        """Get inter-arrival time distribution"""
        params = self.fitted_patient_types.loc['all_patients_iat']
        
        return ErlangWrapper(
            shape=params['Shape'],
            loc=params['Location'],
            scale=params['Scale'],
            random_seed=random_seed
        )
        
    def get_los_distribution(self, patient_type, random_seed=None):
        """Get length of stay distribution for specified patient type"""
        params = self.fitted_patient_types.loc[f'{patient_type}_los']
        
        return Lognormal(
            shape=params['Shape'],
            loc=params['Location'],
            scale=params['Scale'],
            random_seed=random_seed
        )

    def init_results_variables(self):
        """
        Initialise all of the experiment variables used in results
        collection. This method is called at the start of each run
        of the model
        """
        # results storage
        self.results = {}
        self.results['admissions_data'] = []
        self.results['los_values'] = []
        self.results['census'] = []
        self.results['yearly_admissions'] = []
        
        # counters for urgent and routine referrals
        self.results['urgent_count'] = 0
        self.results['routine_count'] = 0
        
        # patient specific statistics
        if self.separate_patient_groups:
            self.results['ed_los_values'] = []
            self.results['non_ed_los_values'] = []
            self.results['ed_census'] = []
            self.results['non_ed_census'] = []
            self.results['ed_yearly_admissions'] = []
            self.results['non_ed_yearly_admissions'] = []


# SIMPY MODEL LOGIC #########################################################

class Patient:
    """
    Simulates the patient journey through the AO service
    """
    def __init__(self, patient_id, env, auditor, experiment):
        self.patient_id = patient_id
        self.env = env
        self.auditor = auditor
        self.experiment = experiment
        
        # Determine patient group (ED or non-ED)
        if experiment.separate_patient_groups:
            if experiment.ed_classification_rng.random() < experiment.ed_probability:
                self.patient_group = 'ed_patients'
            else:
                self.patient_group = 'non_ed_patients'
        else:
            self.patient_group = 'all_patients'
        
        # Determine referral type
        if experiment.referral_rng.random() < experiment.urgent_referral_probability:
            self.referral_type = 'urgent'
            self.referral_delay = experiment.urgent_referral_delay
        else:
            self.referral_type = 'routine'
            self.referral_delay = experiment.routine_referral_delay
        
        # Sample length of stay based on patient group
        if self.patient_group == 'ed_patients':
            self.los = experiment.los_dist_ed.sample()
        elif self.patient_group == 'non_ed_patients':
            self.los = experiment.los_dist_non_ed.sample()
        else:
            self.los = experiment.los_dist_all.sample()
        
        # Start the patient process
        self.env.process(self.lifecycle())

    def lifecycle(self):
        # Add delay before admission based on referral type
        yield self.env.timeout(self.referral_delay)
        
        # Patient enters the service
        self.auditor.patient_entered(self.referral_type, self.los, self.patient_group)
        
        # Patient remains in service for their LOS
        yield self.env.timeout(self.los)
        
        # Patient leaves the service
        self.auditor.patient_left(self.referral_type, self.patient_group)


class PatientGenerator:
    """
    Generates patients according to arrival patterns
    """
    def __init__(self, env, experiment, auditor):
        self.env = env
        self.experiment = experiment
        self.auditor = auditor
        self.patient_id = 0
        
        # Start the generation process
        self.env.process(self.generate_patients())

    def generate_patients(self):
        while True:
            # Generate interarrival time
            iat = self.experiment.arrival_dist.sample()
            
            # Wait for the next arrival
            yield self.env.timeout(iat)
            
            # Create a new patient
            self.patient_id += 1
            Patient(self.patient_id, self.env, self.auditor, self.experiment)


class Auditor:
    """
    Results collection and monitoring system for the simulation
    """
    def __init__(self, env, run_length, experiment, first_obs=None, interval=30):
        self.env = env
        self.run_length = run_length
        self.experiment = experiment
        self.first_observation = first_obs
        self.interval = interval
        
        # Set the experiment's auditor to self
        experiment.auditor = self

        # Initialize patient tracking
        self.current_patients = {
            'all_patients': 0,
            'ed_patients': 0,
            'non_ed_patients': 0
        }
        
        self.patients_count = {
            'all_patients': [],
            'ed_patients': [],
            'non_ed_patients': []
        }
        
        # Initialize referral tracking
        self.referral_counts = {'urgent': 0, 'routine': 0}
        
        # Initialize yearly tracking
        self.current_year_admissions = {
            'all_patients': 0,
            'ed_patients': 0,
            'non_ed_patients': 0
        }
        
        self.yearly_admissions = {
            'all_patients': [],
            'ed_patients': [],
            'non_ed_patients': []
        }
        
        self.total_admissions = {
            'all_patients': 0,
            'ed_patients': 0,
            'non_ed_patients': 0
        }
        
        # Initialize LOS data collection
        self.los_data = pd.DataFrame({
            'referral_type': pd.Series(dtype='object'),
            'los_days': pd.Series(dtype='float'),
            'patient_group': pd.Series(dtype='object')
        })
        
        # Initialize year tracking
        self.last_recorded_year = 0
        
        # Start observation process if needed
        if first_obs is not None:
            self.env.process(self.scheduled_observation())
        
        # End-of-run process
        self.env.process(self.process_end_of_run())

    def scheduled_observation(self):
        yield self.env.timeout(self.first_observation)

        while True:
            for group in self.patients_count:
                if self.experiment.separate_patient_groups or group == 'all_patients':
                    self.patients_count[group].append(self.current_patients[group])
            
            yield self.env.timeout(self.interval)

    def patient_entered(self, referral_type, los, patient_group):
        current_time = float(self.env.now)

        # Update current patients count
        self.current_patients[patient_group] += 1
        
        # Update all_patients count if in separate groups scenario
        if self.experiment.separate_patient_groups and patient_group in ['ed_patients', 'non_ed_patients']:
            self.current_patients['all_patients'] = (
                self.current_patients['ed_patients'] + 
                self.current_patients['non_ed_patients']
            )

        # Track referrals
        self.referral_counts[referral_type] += 1

        # Year tracking and admission counting logic
        if self.first_observation is not None and current_time >= self.first_observation:
            collection_time = current_time - self.first_observation
            
            # Calculate year based on collection period
            intended_collection_days = self.run_length - self.first_observation
            intended_years = int(intended_collection_days / 365)
            current_year = min(int(collection_time / 365) + 1, intended_years)
            
            # Handle year transitions - record completed years
            if current_year > self.last_recorded_year:
                if self.last_recorded_year > 0:
                    # Record previous year's admissions for all relevant groups
                    self._record_yearly_admissions()
                
                self.last_recorded_year = current_year
            
            # Count admission for the specific patient group
            self.current_year_admissions[patient_group] += 1
            self.total_admissions[patient_group] += 1

        # LOS data collection
        new_data = pd.DataFrame({
            'referral_type': [referral_type],
            'los_days': [los],
            'patient_group': [patient_group]
        })
        self.los_data = pd.concat([self.los_data, new_data], ignore_index=True)

    def _record_yearly_admissions(self):
        """Record yearly admissions for completed years"""
        for group in self.yearly_admissions:
            self.yearly_admissions[group].append(self.current_year_admissions[group])
            self.current_year_admissions[group] = 0

    def patient_left(self, referral_type, patient_group):
        # Update current patients count
        self.current_patients[patient_group] -= 1
        
        # Recalculate all patients total for separate groups
        if self.experiment.separate_patient_groups and patient_group in ['ed_patients', 'non_ed_patients']:
            self.current_patients['all_patients'] = (
                self.current_patients['ed_patients'] +
                self.current_patients['non_ed_patients']
            )

    def process_end_of_run(self):
        yield self.env.timeout(self.run_length - 1)

        # Record the final year's admissions
        self._record_yearly_admissions()
        
        # Process results for all relevant groups
        self.summary_frame = self._process_results()
        
    def _process_results(self):
        """Process final simulation results"""
        results = {}
        
        # Calculate referral proportions
        total_referrals = self.referral_counts['urgent'] + self.referral_counts['routine']
        urgent_proportion = (self.referral_counts['urgent'] / total_referrals 
                           if total_referrals > 0 else 0)
        routine_proportion = (self.referral_counts['routine'] / total_referrals 
                            if total_referrals > 0 else 0)
        
        if self.experiment.separate_patient_groups:
            # Process ED and Non-ED groups individually, plus all_patients
            for group in ['ed_patients', 'non_ed_patients', 'all_patients']:
                results[group] = self._process_group_results(group)
        else:
            # Original all patients logic
            group = 'all_patients'
            results[group] = self._process_group_results(group)
            
        # Add additional metrics to each group's results
        for group in results:
            results[group].update({
                'urgent_referral_proportion': urgent_proportion,
                'routine_referral_proportion': routine_proportion,
                'total_referrals': total_referrals
            })
            
        return results
    
    def _process_group_results(self, group):
        """Process results for a single patient group"""
        all_counts = self.patients_count[group]
        
        group_metrics = {
            'min_patients': min(all_counts) if all_counts else 0,
            'max_patients': max(all_counts) if all_counts else 0,
            'median_patients': np.median(all_counts) if all_counts else 0,
            'sd_patients': np.std(all_counts) if all_counts else 0,
            'total_admissions': self.total_admissions[group],
            'avg_yearly_admissions': (np.mean(self.yearly_admissions[group]) 
                                    if self.yearly_admissions[group] else 0),
            'yearly_admissions': self.yearly_admissions[group]
        }
        
        # Add length-of-stay (LOS) statistics
        group_los_data = self.los_data[self.los_data['patient_group'] == group]
        if len(group_los_data) > 0:
            group_metrics.update({
                'p10_los': np.percentile(group_los_data['los_days'], 10),
                'p25_los': np.percentile(group_los_data['los_days'], 25),
                'median_los': np.percentile(group_los_data['los_days'], 50),
                'p75_los': np.percentile(group_los_data['los_days'], 75),
                'p90_los': np.percentile(group_los_data['los_days'], 90),
                'p99_los': np.percentile(group_los_data['los_days'], 99),
                'iqr_los': (np.percentile(group_los_data['los_days'], 75) - 
                           np.percentile(group_los_data['los_days'], 25)),
                'sd_los': np.std(group_los_data['los_days'])
            })
        else:
            # No LOS data available
            group_metrics.update({
                'p10_los': 0, 'p25_los': 0, 'median_los': 0, 'p75_los': 0,
                'p90_los': 0, 'p99_los': 0, 'iqr_los': 0, 'sd_los': 0
            })
            
        return group_metrics


#  MODEL WRAPPER FUNCTIONS ##################################################


def single_run(
    experiment,
    rep=0,
    wu_period=WARM_UP_PERIOD,
    rc_period=RESULTS_COLLECTION_PERIOD,
):
    """
    Perform a single run of the model and return the results

    Parameters:
    -----------
    experiment: AOExperiment
        The experiment/parameters to use with model

    rep: int
        The replication number.

    wu_period: float, optional (default=WARM_UP_PERIOD)
        The initial transient period of the simulation
        Results from this period are removed from final computations.

    rc_period: float, optional (default=RESULTS_COLLECTION_PERIOD)
        The run length of the model following warm up where results are
        collected.
    """
    # Reset all results variables to zero and empty
    experiment.init_results_variables()

    # Set random number set to the replication no.
    experiment.set_random_no_set(experiment.random_number_set + rep)

    # Environment is created inside single run
    env = simpy.Environment()

    # Total run length includes warmup and results collection
    total_run_length = wu_period + rc_period

    # Create the auditor for monitoring
    auditor = Auditor(
        env, 
        run_length=total_run_length,
        experiment=experiment,
        first_obs=wu_period,
        interval=30
    )

    # Create the patient generator
    PatientGenerator(env, experiment, auditor)

    # Run for warm-up + results collection period
    env.run(until=total_run_length)

    # Extract key metrics from the summary frame for the results
    run_results = {}
    
    if experiment.separate_patient_groups:
        # Results for separate groups model
        
        # ED patient metrics
        run_results["01_ed_min_patients"] = auditor.summary_frame['ed_patients']['min_patients']
        run_results["02_ed_max_patients"] = auditor.summary_frame['ed_patients']['max_patients']
        run_results["03_ed_median_patients"] = auditor.summary_frame['ed_patients']['median_patients']
        run_results["04_ed_sd_patients"] = auditor.summary_frame['ed_patients']['sd_patients']
        run_results["05_ed_median_los"] = auditor.summary_frame['ed_patients']['median_los']
        run_results["06_ed_yearly_admissions"] = auditor.summary_frame['ed_patients']['avg_yearly_admissions']
        
        # Non-ED patient metrics
        run_results["07_non_ed_min_patients"] = auditor.summary_frame['non_ed_patients']['min_patients']
        run_results["08_non_ed_max_patients"] = auditor.summary_frame['non_ed_patients']['max_patients']
        run_results["09_non_ed_median_patients"] = auditor.summary_frame['non_ed_patients']['median_patients']
        run_results["10_non_ed_sd_patients"] = auditor.summary_frame['non_ed_patients']['sd_patients']
        run_results["11_non_ed_median_los"] = auditor.summary_frame['non_ed_patients']['median_los']
        run_results["12_non_ed_yearly_admissions"] = auditor.summary_frame['non_ed_patients']['avg_yearly_admissions']
    else:
        # Results for all patients model
        run_results["01_min_patients"] = auditor.summary_frame['all_patients']['min_patients']
        run_results["02_max_patients"] = auditor.summary_frame['all_patients']['max_patients']
        run_results["03_median_patients"] = auditor.summary_frame['all_patients']['median_patients']
        run_results["04_sd_patients"] = auditor.summary_frame['all_patients']['sd_patients']
        run_results["05_median_los"] = auditor.summary_frame['all_patients']['median_los']
        run_results["06_yearly_admissions"] = auditor.summary_frame['all_patients']['avg_yearly_admissions']
        run_results["07_urgent_referral_proportion"] = auditor.summary_frame['all_patients']['urgent_referral_proportion']
        run_results["08_routine_referral_proportion"] = auditor.summary_frame['all_patients']['routine_referral_proportion']
        run_results["09_total_referrals"] = auditor.summary_frame['all_patients']['total_referrals']

    # Return the results from the run of the model
    return run_results


def multiple_replications(
    experiment,
    wu_period=WARM_UP_PERIOD,
    rc_period=RESULTS_COLLECTION_PERIOD,
    n_reps=5,
):
    """
    Perform multiple replications of the model.

    Params:
    ------
    experiment: AOExperiment
        The experiment/paramaters to use with model

    wu_period: float, optional (default=WARM_UP_PERIOD)
        The initial transient period of the simulation
        Results from this period are removed from final computations.
        
    rc_period: float, optional (default=RESULTS_COLLECTION_PERIOD)
        results collection period.
        the number of minutes to run the model to collect results

    n_reps: int, optional (default=5)
        Number of independent replications to run.

    Returns:
    --------
    pandas.DataFrame
    """

    # loop over single run to generate results dicts in a python list.
    results = [
        single_run(experiment, rep, wu_period, rc_period)
        for rep in range(n_reps)
    ]

    # format and return results in a dataframe
    df_results = pd.DataFrame(results)
    df_results.index = np.arange(1, len(df_results) + 1)
    df_results.index.name = "rep"

    return df_results


def run_all_experiments(
    experiments,
    wu_period=WARM_UP_PERIOD,
    rc_period=RESULTS_COLLECTION_PERIOD,
    n_reps=5,
):
    """
    Run each of the scenarios for a specified results
    collection period and replications.

    Params:
    ------
    experiments: dict
        dictionary of AOExperiment objects

    rc_period: float
        model run length
    """
    print("Model experiments:")
    print(f"No. experiments to execute = {len(experiments)}\n")

    experiment_results = {}
    for exp_name, experiment in experiments.items():

        print(f"Running {exp_name}", end=" => ")
        results = multiple_replications(
            experiment, wu_period, rc_period, n_reps
        )
        print("done.\n")

        # save the results
        experiment_results[exp_name] = results

    print("All experiments are complete.")

    # format the results
    return experiment_results


def create_experiments(df_experiments):
    '''
    Returns dictionary of AOExperiment objects based on contents of a dataframe

    Params:
    ------
    df_experiments: pandas.DataFrame
        Dataframe of experiments. First two columns are id, name followed by 
        variable names.  No fixed width

    Returns:
    --------
    dict
    '''
    experiments = {}
    
    # experiment input parameter dictionary
    exp_dict = df_experiments[df_experiments.columns[1:]].T.to_dict()
    # names of experiments
    exp_names = df_experiments[df_experiments.columns[0]].T.to_list()
    
    # loop through params and create Experiment objects.
    for name, params in zip(exp_names, exp_dict.values()):
        experiments[name] = AOExperiment(**params)
    
    return experiments

