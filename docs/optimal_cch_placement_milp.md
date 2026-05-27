# VetVacc Optimal CCH Placement Model (MILP)

This version upgrades CCH selection from heuristic ranking to an optimization-based placement model.

## Decision problem
For a set of farm clusters and candidate CCH sites, the model decides:

- which CCH sites to open;
- which farm clusters should be assigned to each selected hub;
- whether the selected hubs satisfy budget, coverage, capacity, and equity constraints.

## Decision variables

- `y_j = 1` if candidate CCH site `j` is opened, otherwise `0`.
- `x_ij = 1` if farm cluster `i` is assigned to open CCH site `j`, otherwise `0`.

## Objective
The model maximizes net system value:

```text
maximise: access benefit + effective-dose gain + equity benefit + potency protection benefit - hub costs - travel penalties
```

## Constraints

The model includes:

1. **Budget constraint**: total selected hub cost must remain below the configured budget.
2. **Maximum hub constraint**: the model cannot open more than the configured maximum number of hubs.
3. **Open-before-assign constraint**: a farm cluster can only be assigned to a hub if that hub is opened.
4. **Coverage constraint**: selected hubs must cover a minimum share of farms.
5. **District equity constraint**: selected hubs must cover a minimum number of districts.
6. **Service radius logic**: assignments within the configured radius are preferred; assignments outside the radius are penalized and flagged for review.

## Why exact enumeration is used in the runnable pilot version

The code includes a Pyomo reference formulation in:

```text
src/optimization/cch_pyomo_formulation_reference.py
```

However, the runnable pilot implementation uses exact binary enumeration for the six-district synthetic dataset. This solves the same binary subset-selection problem without requiring users to install external MILP solvers such as GLPK or CBC on macOS.

For national scale-up, replace enumeration with the included Pyomo formulation and solve using GLPK, CBC, HiGHS, Gurobi, or CPLEX.

## Outputs

The model writes:

```text
data/model_outputs/optimal_cch_sites.csv
data/model_outputs/optimal_cch_cluster_assignments.csv
data/model_outputs/cch_heuristic_vs_milp_comparison.csv
data/model_outputs/cch_assignment_benefit_matrix.csv
data/model_outputs/optimal_cch_metadata.json
```

## Run command

```bash
export PYTHONPATH=$PWD
make live
```

Or run only the CCH optimization after live recommendations:

```bash
PYTHONPATH=. python -m src.live_monitoring.cch_placement_milp
```
