# AMMM Course Project 2026: machine ON/OFF scheduling

Group project for Algorithmic Methods for Mathematical Models (UPC, 2026).

The task: choose the periods in which a machine is ON so that every ON block has
length between L and U, the total profit is at least T, and the total energy is
as small as possible. We solve it with an ILP model in CPLEX and with three
heuristics (greedy, greedy + local search, GRASP), then compare them.

## Requirements

- Python 3.9 or newer (only the standard library, plus `matplotlib` for the plots)
- IBM ILOG CPLEX Optimization Studio 22.2 (`oplrun`) for the ILP model

Run every command below **from the project root**.

## Folder structure

| Path | Contents |
|---|---|
| `CourseProject/CourseProject.mod` | ILP model in OPL (part a). Writes the solution to `output.sol`. |
| `CourseProject/*.dat` | Small data files for the OPL IDE run configurations |
| `code/` | Heuristics, instance generator and experiment scripts (parts b–d) |
| `project/` | Material given by the course: `checker.py`, instances `project.1–6.dat` and their solutions |
| `instances/` | Generated instances: `big_<N>.dat` (comparison), `tune_<k>.dat` (alpha tuning) |
| `solutions/` | All solutions: `<instance>.<method>.sol`, method = `cplex`, `greedy`, `ls`, `grasp` |
| `logs/` | CPLEX logs (`<instance>.cplex.log`) and the comparison log |
| `results/` | CSV tables and plots used in the report |

## The code

| File | What it does |
|---|---|
| `code/instance.py` | Reads a `.dat` file |
| `code/greedy.py` | Greedy constructive algorithm (b.i). `greedy()` is the simple version; the command line uses the faster `construct()` |
| `code/construct.py` | Fast greedy construction with a lazy priority queue; with `alpha` and `rng` it is the GRASP construction (RCL) |
| `code/local_search.py` | Greedy + local search (b.ii), neighbourhoods REMOVE, REPLACE and MERGE, best improvement |
| `code/grasp.py` | GRASP (b.iii): randomized construction + local search, repeated until the time limit |
| `code/random_plan.py` | Instance generator (c.i) |
| `code/generator.py` | Helper for the generator: a random valid ON/OFF plan, used to choose a T that is always reachable |
| `code/make_instances.sh` | Generates all instances in `instances/` (fixed seeds, so always the same files) |
| `code/run_cplex.sh` | Solves instances with CPLEX, saves solution + log, runs the checker |
| `code/tune_alpha.py` | Tunes alpha for GRASP (c.ii) |
| `code/compare.py` | Runs the three heuristics, reads the CPLEX results, checks every solution (d) |
| `code/make_plots.py` | Makes the plots in `results/` from the CSV files |

## Running a single algorithm

Every program reads a `.dat` file and writes a `.sol` file in the format of the
assignment (one line `a b` per ON block).

```bash
python3 code/greedy.py       project/project.1.dat out.sol
python3 code/local_search.py project/project.1.dat out.sol
python3 code/grasp.py        project/project.1.dat out.sol --alpha 0.002 --time 60 --seed 1
python3 project/checker.py   project/project.1.dat out.sol
```

CPLEX, from the command line (or open `CourseProject/` in CPLEX Studio):

```bash
bash code/run_cplex.sh project/project.1.dat     # -> solutions/project.1.cplex.sol
```

`run_cplex.sh` expects `oplrun` at `~/Applications/CPLEX_Studio222/opl/bin/arm64_osx/oplrun`
(macOS). For another installation set the `OPLRUN` variable, for example:

```bash
OPLRUN=/opt/ibm/ILOG/CPLEX_Studio222/opl/bin/x86-64_linux/oplrun bash code/run_cplex.sh project/project.1.dat
```

Generating one random instance:

```bash
python3 code/random_plan.py my.dat --n 50000 --l 10 --u 40 --t-frac 0.5 \
    --e-min 100 --e-max 200 --spread 30 --seed 1
```

`P[i]` is `E[i]` plus a random number in `[-spread, spread]`, and T is
`t-frac` times the profit of a random valid plan, so every instance is feasible.

## Reproducing all results

```bash
# 1. Instances (c.i, c.iii)
bash code/make_instances.sh

# 2. Tuning of alpha (c.ii): 5 instances x 7 alphas x 60 s, about 35 min
python3 code/tune_alpha.py instances/tune_*.dat --time 60          # -> results/tuning.csv

# 3. CPLEX on every instance (up to 30 min each, several hours in total)
bash code/run_cplex.sh instances/big_*.dat project/project.*.dat

# 4. Heuristics + comparison (d), about 1 hour
python3 code/compare.py instances/big_*.dat --alpha 0.002 --time 300   # -> results/comparison.csv
python3 code/compare.py project/project.*.dat --time 2 --out results/project_comparison.csv

# 5. Plots
python3 code/make_plots.py      # -> results/tuning.png, quality.png, time.png
```

Settings used for the results in the report:

- CPLEX: `epgap = 0` and a time limit of 1800 s (30 min), set in the `.mod` file.
  Run on an Apple Silicon Mac with 10 threads. Times depend on the machine.
- GRASP: `alpha = 0.002` (best in the tuning), time limit 300 s, seed 1. The first
  GRASP iteration is the plain greedy, so GRASP is never worse than greedy + local search.
  The time limit is checked between iterations, so a run can go a bit over it.

## Results in short

- **40k–200k:** CPLEX proves optimality in about 1–4 minutes.
- **250k–400k:** CPLEX stops at the 30 min limit without proving optimality;
  the `cplex_optimal` column in `results/comparison.csv` is `False`.
  There, the gap is measured against CPLEX's best solution and can be negative:
  the heuristic found a better solution than CPLEX.
- `cplex_bound` is the lower bound CPLEX proved (read from the last line of
  its log). `*_bound_gap_pct` is the gap to that bound, so the gap to the true
  optimum is at most this value. It is about 0.15 % for every instance, also
  for 250k–400k, where CPLEX itself is 1–5 % worse.
- Every solution in `solutions/` (CPLEX and heuristics) was checked with
  `project/checker.py`; see the `*_ok` columns in the CSV files.
