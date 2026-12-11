import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

def run(expected_peak, pcs_size, bess_size, power_data, energy_data):

    simulation = PeakShavingSimulation()
    simulation.power_limit = expected_peak - pcs_size
    simulation.energy_limit = simulation.power_limit * simulation.delta_t
    simulation.power_pcs_rating = pcs_size
    simulation.capacity_bess = bess_size
    is_peak_shaving_successful = False
    difference_between_actual_and_target = 0
    was_bess_drained = False
    data_needs_higher_resolution = False

    simulation_results = simulation.run_peak_shaving(power_data, energy_data)
    if max(simulation_results["average_net_power_list"]) <= expected_peak - pcs_size:
        is_peak_shaving_successful = True
    else:
        was_bess_drained = simulation_results["was_bess_drained"]
        difference_between_actual_and_target = max(simulation_results["average_net_power_list"]) - (expected_peak - pcs_size)
        if not was_bess_drained and difference_between_actual_and_target > 0:
            data_needs_higher_resolution = True

    return {"was_peak_shaving_successful": is_peak_shaving_successful,
            "actual_vs_target_difference": difference_between_actual_and_target,
            "was_bess_drained": was_bess_drained,
            "data_needs_higher_resolution": data_needs_higher_resolution}


class PeakShavingSimulation:

    def __init__(self):

        # ==============================
        # System Parameters
        # ==============================

        self.power_limit = 0               # kW

        self.delta_t = 0.25                # 15 minutes in hours
        self.energy_limit = self.power_limit * self.delta_t

        self.power_pcs_rating = 0          # kW

        self.state_of_charge_minimum = 5     # %
        self.state_of_charge_maximum = 95    # %

        self.capacity_bess = 0              # kWh

        self.margin_error = 5                # kW

        self.outer_dt = 5 / 60               # 5-minute resolution

        self.bess_efficiency = 0.95
        self.pcs_efficiency = 0.98

        # ==============================
        # Initial Conditions
        # ==============================

        # because there is no forecasting, we'll start the SoC at 95 instead.
        self.initial_soc = 95                # %
        self.power_pcs = 0                   # kW
        self.energy_discharged = 0           # kWh
        self.discharging = False
        self.losses_due_to_discharge = 0
        self.daily_losses = 0
        self.forecasted_peaks = []
        self.discharge_counter = 0

    # ==========================================================
    # C-RATE LIMIT FUNCTION
    # ==========================================================

    def find_c_rate_power(self, state_of_charge, bess_size, charging_or_discharging):

        max_output_power = 0
        # -----------------------------
        # Charging
        # -----------------------------

        if charging_or_discharging == -1:

            if state_of_charge < 83:
                max_output_power = -1 * bess_size

            elif 83 <= state_of_charge < 93:
                max_output_power = -0.5 * bess_size

            elif 93 <= state_of_charge <= 95:
                max_output_power = -0.1 * bess_size

            elif state_of_charge > 95:
                max_output_power = 0

        # -----------------------------
        # Discharging
        # -----------------------------

        elif charging_or_discharging == 1:

            if state_of_charge >= 25:
                max_output_power = bess_size

            elif 10 <= state_of_charge < 25:
                max_output_power = 0.6 * bess_size

            elif 5 <= state_of_charge < 10:
                max_output_power = 0.4 * bess_size

            elif state_of_charge < 5:
                max_output_power = 0

        else:
            raise ValueError( "charging_or_discharging must be -1 or 1")

        return max_output_power

    # ==========================================================
    # MAIN SIMULATION
    # ==========================================================

    def run_peak_shaving(self, power_net_input, energy_net_input):

        """
        power_net_input:
            Instantaneous net power WITHOUT BESS (kW)

        energy_net_input:
            Cumulative net energy WITHOUT BESS (kWh)

        Resolution:
            1 minute
        """

        # ======================================================
        # STORAGE VARIABLES
        # ======================================================

        power_pcs_list = []

        power_net_modified_list = []

        energy_net_modified_list = []

        soc_list = []

        demand_limit_list = []

        average_net_power_list = []

        energy_discharged_daily_list = []

        daily_discharge_losses = []

        # ======================================================
        # INITIAL VALUES
        # ======================================================

        soc = self.initial_soc

        power_pcs = self.power_pcs

        energy_meter_modified = energy_net_input[0]

        energy_net_modified_list.append(energy_meter_modified)

        soc_list.append(soc)

        was_bess_drained = False

        # ======================================================
        # OUTER LOOP
        # every 5 minutes
        # ======================================================

        total_steps = len(power_net_input)

        for t in range(0, total_steps):

            actual_time = t + 1
            if actual_time >= 288 and actual_time % 288 == 0:
                energy_discharged_daily_list.append(self.energy_discharged)
                self.energy_discharged = 0
                self.daily_losses = self.losses_due_to_discharge - self.daily_losses
                daily_discharge_losses.append(self.daily_losses)

            # --------------------------------------------------
            # Determine rolling window
            # --------------------------------------------------

            window_start = max(0, t - 3)

            if t >= 3:
                E_window = (energy_net_modified_list[-1] - energy_net_modified_list[window_start])
                if E_window/self.delta_t > self.power_limit:
                    self.power_limit = E_window / self.delta_t
                    self.energy_limit = E_window
                window_start = max(0, t - 3) + 1
                time_remaining = 5/60
            else:
                elapsed_minutes = min(3, t) * 5
                time_remaining = (15 - elapsed_minutes) / 60

            # Energy consumed within rolling window
            E_window = (energy_net_modified_list[-1] - energy_net_modified_list[window_start])

            # Remaining allowable energy
            energy_remaining = (self.energy_limit - E_window)

            # Equivalent instantaneous limit
            power_limit_interval = (energy_remaining / time_remaining)

            # Although you can increase the demand limit if within the inner loop, this can be problematic.
            # Do not exceed original limit
            power_limit_interval = min(power_limit_interval,self.power_limit)

            demand_limit_list.append(power_limit_interval)

            # ----------------------------------------------
            # Original net power
            # WITHOUT BESS
            # ----------------------------------------------

            power_net_raw = power_net_input[t]

            # ----------------------------------------------
            # Modified net power
            # WITH BESS
            # ----------------------------------------------

            power_net = (power_net_raw - power_pcs)

            # C-rate Power Constraints

            max_discharge_soc = ((soc - self.state_of_charge_minimum) / 100) * self.capacity_bess / self.outer_dt

            max_discharge_crate = (self.find_c_rate_power(soc, self.capacity_bess, 1))

            max_charge_soc = ((self.state_of_charge_maximum - soc) / 100) * self.capacity_bess / self.outer_dt

            max_charge_crate = self.find_c_rate_power(soc, self.capacity_bess, -1)

            # ==================================================
            # CASE 1:
            # Need discharge
            # ==================================================

            if power_net > power_limit_interval:

                if power_pcs < 0 and power_net_raw < power_limit_interval:
                    power_pcs = 0

                else:
                    power_pcs = power_pcs + (power_net - power_limit_interval)
                    power_pcs = min(self.power_pcs_rating, power_pcs, max_discharge_soc, max_discharge_crate)
                    if soc <= self.state_of_charge_minimum:
                        was_bess_drained = True

                if power_pcs > 0:
                    self.discharge_counter = 0

            # ==================================================
            # CASE 2:
            # Charge if below limit
            # ==================================================

            elif power_net < power_limit_interval:

                if self.discharge_counter >= 12:
                    allow_charge = True
                else:
                    allow_charge = False

                # Case 2: Net power below limit and PCS is charging
                if power_pcs < 0:
                    if allow_charge:
                        if power_limit_interval - power_net - self.margin_error > 0:
                            power_pcs = - (power_limit_interval - power_net - power_pcs - self.margin_error)
                            power_pcs = max(-self.power_pcs_rating, power_pcs, -max_charge_soc, max_charge_crate)
                    else:
                        power_pcs = 0

                    self.discharge_counter += 1

                # Case 3: Net power below limit and PCS is idle
                elif power_pcs == 0:

                    if allow_charge:
                        if power_limit_interval - power_net > self.margin_error:
                            power_pcs = - (power_limit_interval - power_net  - self.margin_error)
                        else:
                            power_pcs = 0
                        power_pcs = max(-self.power_pcs_rating, power_pcs, -max_charge_soc, max_charge_crate)
                    else:
                        power_pcs = 0

                    self.discharge_counter += 1

            # Case 4: Net power below limit and PCS is discharging
                elif power_pcs > 0:

                    if (power_net + power_pcs) > power_limit_interval:
                        power_pcs = power_net + power_pcs - power_limit_interval
                        power_pcs = min(self.power_pcs_rating, power_pcs, max_discharge_soc, max_discharge_crate)
                    else:
                        power_pcs = 0
                        self.discharge_counter += 1

            # ==================================================
            #  CONSIDERATION OF LOSSES
            # ==================================================

            if power_pcs < 0:
                power_pcs_actual = power_pcs * self.bess_efficiency * self.pcs_efficiency
            elif power_pcs > 0:
                power_pcs_actual = power_pcs / self.bess_efficiency / self.pcs_efficiency
            else:
                power_pcs_actual = 0

            # ==================================================
            # UPDATE MODIFIED NET POWER
            # ==================================================

            power_net_modified = (power_net_raw - power_pcs)

            # ==================================================
            # UPDATE ENERGY
            # ==================================================

            energy_meter_modified += (power_net_modified* self.outer_dt)

            energy_net_modified_list.append(energy_meter_modified)

            # ==================================================
            # UPDATE SOC
            # ==================================================

            # positive power_pcs = discharge
            # negative power_pcs = charge

            soc = soc - (power_pcs_actual * self.outer_dt / self.capacity_bess* 100)

            # ==================================================
            # UPDATE CHARGE TARGET & AMOUNT OF ENERGY DISCHARGED
            # ==================================================

            if power_pcs > 0:
                self.energy_discharged += (power_pcs_actual* self.outer_dt)

            # ==================================================
            # STORE VARIABLES
            # ==================================================

            power_pcs_list.append(power_pcs)

            power_net_modified_list.append(power_net_modified)

            soc_list.append(soc)

            # ======================================================
            # Compute 15-minute average net power
            # ======================================================
            avg_start = max(0,len(power_net_modified_list) - 3)

            avg_power = np.mean(power_net_modified_list[avg_start:])

            average_net_power_list.append(avg_power)

    # ==========================================================
    # RETURN RESULTS
    # ==========================================================

        return {"power_pcs_list":power_pcs_list, "power_net_modified_list": power_net_modified_list,
            "energy_net_modified_list":energy_net_modified_list, "soc_list": soc_list, "demand_limit_list":
            demand_limit_list, "average_net_power_list": average_net_power_list,
            "was_bess_drained": was_bess_drained}


# ==============================================================
# EXAMPLE USAGE
# ==============================================================

if __name__ == "__main__":

    # Load CSV file that contains 1-minute net power data for 29 days.
    df = pd.read_csv('Day A.csv')
    # Second column as values
    power_net = df.iloc[:, 1].tolist()
    time = range(len(power_net))

    # Determine the default cumulative energy without the BESS & PCS by incorporating the trapezoidal method.
    energy_net = [0]
    for k in range(1, len(power_net)):
        p_prev = power_net[k - 1]
        p_curr = power_net[k] if k < len(power_net) else power_net[-1]
        energy_value = energy_net[k - 1] + 0.5 * (p_prev + p_curr) / 12
        energy_net.append(energy_value)

    peak_demand = 15
    pcs = 10
    bess = 80

    results = run(peak_demand, pcs, bess, power_net, energy_net)
    print(results)



