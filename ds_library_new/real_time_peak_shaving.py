import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

def run(expected_peak, pcs_size, bess_size, power_data):

    simulation = PeakShavingSimulation(
        power_limit = expected_peak - pcs_size,
        power_pcs_rating = pcs_size,
        capacity_bess = bess_size
    )
    is_peak_shaving_successful = False
    difference_between_actual_and_target = 0
    was_bess_drained = False
    data_needs_higher_resolution = False

    simulation_results = simulation.run_peak_shaving(power_data)
    if max(simulation_results["average_net_power_list"]) <= expected_peak - pcs_size:
        is_peak_shaving_successful = True
    else:
        was_bess_drained = simulation_results["was_bess_drained"]
        difference_between_actual_and_target = max(simulation_results["average_net_power_list"]) - (expected_peak - pcs_size)
        if not was_bess_drained and difference_between_actual_and_target > 0:
            data_needs_higher_resolution = True
    plt.plot(power_data)
    plt.plot(simulation_results["power_net_modified_list"])
    plt.show()
    return {"was_peak_shaving_successful": is_peak_shaving_successful,
            "actual_vs_target_difference": difference_between_actual_and_target,
            "was_bess_drained": was_bess_drained,
            "data_needs_higher_resolution": data_needs_higher_resolution}


class PeakShavingSimulation:

    def __init__(
            self,
            power_limit=0,
            power_pcs_rating=0,
            capacity_bess=0
    ):
        # ==============================
        # System Parameters
        # ==============================

        self.delta_t = 15 / 60                # 15 minutes in hours
        self.outer_dt = 5 / 60               # 5-minute resolution

        self.power_limit = power_limit               # kW

        self.energy_limit = self.power_limit * self.delta_t

        self.power_pcs_rating = power_pcs_rating          # kW
        self.capacity_bess = capacity_bess              # kWh

        self.state_of_charge_minimum = 5     # %
        self.state_of_charge_maximum = 95    # %

        self.margin_error = 5                # kW

        self.bess_efficiency = 0.95
        self.pcs_efficiency = 0.98

        # ==============================
        # Initial Conditions
        # ==============================

        # because there is no forecasting, we'll start the SoC at 95 instead.
        self.soc = 95.                # %
        self.power_pcs = 0                   # kW
        self.discharging = False
        self.losses_due_to_discharge = 0
        self.forecasted_peaks = []
        self.discharge_counter = 0

    # ==========================================================
    # C-RATE LIMIT FUNCTION
    # ==========================================================

    def _find_c_rate_power(self, charging: bool):
        c_rate = 0
        if charging:

            if self.soc < 83:
                c_rate = -1

            elif 83 <= self.soc < 93:
                c_rate = -0.5

            elif 93 <= self.soc <= 95:
                c_rate = -0.1

            elif self.soc > 95:
                c_rate = 0
        else:
            if self.soc >= 25:
                c_rate = 1

            elif 10 <= self.soc < 25:
                c_rate = 0.6

            elif 5 <= self.soc < 10:
                c_rate = 0.4

            elif self.soc < 5:
                c_rate = 0
        return c_rate * self.capacity_bess


    def run_peak_shaving(self, power_net_input):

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

        demand_limit_list = []

        average_net_power_list = []

        energy_discharged_daily_list = []


        # ======================================================
        # INITIAL VALUES
        # ======================================================

        energy_meter_modified = 0

        energy_net_modified_list = [energy_meter_modified]

        soc_list = [self.soc]

        was_bess_drained = False

        # ======================================================
        # OUTER LOOP
        # every 5 minutes
        # ======================================================

        for t, power_net_raw in enumerate(power_net_input):

            if t >= 3:
                energy_last_15min  = energy_net_modified_list[t] - energy_net_modified_list[t-3]
                if energy_last_15min /self.delta_t > self.power_limit:
                    self.power_limit = energy_last_15min  / self.delta_t
                    self.energy_limit = energy_last_15min

            window_start = max(0, t-2)
            energy_window =  energy_net_modified_list[t] - energy_net_modified_list[window_start]

            steps_used = t - window_start
            time_remaining = (3 - steps_used) * self.outer_dt

            # Remaining allowable energy
            energy_remaining = self.energy_limit - energy_window

            # Although you can increase the demand limit if within the inner loop, this can be problematic.
            # Do not exceed original limit
            power_limit_interval = min(energy_remaining / time_remaining,self.power_limit)

            demand_limit_list.append(power_limit_interval)

            power_net = (power_net_raw - self.power_pcs)

            # C-rate Power Constraints

            max_discharge_soc = ((self.soc - self.state_of_charge_minimum) / 100) * self.capacity_bess / self.outer_dt

            max_discharge_c_rate = self._find_c_rate_power(False)

            max_charge_soc = ((self.state_of_charge_maximum - self.soc) / 100) * self.capacity_bess / self.outer_dt

            max_charge_c_rate = self._find_c_rate_power(True)

            if power_net > power_limit_interval:

                if self.power_pcs < 0 and power_net_raw < power_limit_interval:
                    self.power_pcs = 0

                else:
                    self.power_pcs += (power_net - power_limit_interval)
                    self.power_pcs = min(self.power_pcs_rating, self.power_pcs, max_discharge_soc, max_discharge_c_rate)
                    if self.soc <= self.state_of_charge_minimum:
                        was_bess_drained = True

                if self.power_pcs > 0:
                    self.discharge_counter = 0

            elif power_net < power_limit_interval:

                if self.discharge_counter >= 12:
                    allow_charge = True
                else:
                    allow_charge = False

                # Case 2: Net power below limit and PCS is charging
                if self.power_pcs < 0:
                    if allow_charge:
                        if power_limit_interval - power_net - self.margin_error > 0:
                            self.power_pcs = - (power_limit_interval - power_net - self.power_pcs - self.margin_error)
                            self.power_pcs = max(-self.power_pcs_rating, self.power_pcs, -max_charge_soc, max_charge_c_rate)
                    else:
                        self.power_pcs = 0

                    self.discharge_counter += 1

                # Case 3: Net power below limit and PCS is idle
                elif self.power_pcs == 0:

                    if allow_charge:
                        if power_limit_interval - power_net > self.margin_error:
                            self.power_pcs = - (power_limit_interval - power_net  - self.margin_error)
                        else:
                            self.power_pcs = 0
                        self.power_pcs = max(-self.power_pcs_rating, self.power_pcs, -max_charge_soc, max_charge_c_rate)
                    else:
                        self.power_pcs = 0

                    self.discharge_counter += 1

            # Case 4: Net power below limit and PCS is discharging
                elif self.power_pcs > 0:

                    if (power_net + self.power_pcs) > power_limit_interval:
                        self.power_pcs = power_net + self.power_pcs - power_limit_interval
                        self.power_pcs = min(self.power_pcs_rating, self.power_pcs, max_discharge_soc, max_discharge_c_rate)
                    else:
                        self.power_pcs = 0
                        self.discharge_counter += 1


            if self.power_pcs < 0:
                power_pcs_bess = self.power_pcs * self.bess_efficiency * self.pcs_efficiency
            elif self.power_pcs > 0:
                power_pcs_bess = self.power_pcs / self.bess_efficiency / self.pcs_efficiency
            else:
                power_pcs_bess = 0


            power_net_modified = (power_net_raw - self.power_pcs)

            energy_meter_modified += (power_net_modified * self.outer_dt)

            energy_net_modified_list.append(energy_meter_modified)

            self.soc = self.soc - (power_pcs_bess * (self.outer_dt / self.capacity_bess) * 100)

            power_pcs_list.append(self.power_pcs)

            power_net_modified_list.append(power_net_modified)

            soc_list.append(self.soc)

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
    df = pd.read_csv("DataQuery/demand_data/54.csv")
    df["Datetime"] = pd.to_datetime(df["Datetime"])
    df["Datetime"] = df["Datetime"].dt.floor("5min")
    df = df.pivot(index='Datetime', columns='meter_id', values='kw_tot').sum(axis=1).loc["2026-6-25":]
    # Second column as values
    power_net = df.tolist()
    time = range(len(power_net))

    peak_demand = 15
    pcs = 10
    bess = 80

    results = run(peak_demand, pcs, bess, power_net)
    print(results)



