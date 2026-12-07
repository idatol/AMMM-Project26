import argparse
import csv
import os
import re
import subprocess
import sys
import time

from instance import read_dat
from greedy import energy, write_sol
from construct import construct
from local_search import local_search
from grasp import grasp

# (d) Comparison: run greedy, greedy + local search and GRASP on every
# instance, read the CPLEX result from logs/<name>.cplex.log, check every
# solution with checker.py, and save everything in results/comparison.csv.
#
# Run from the project root (after code/run_cplex.sh):
#   python3 code/compare.py instances/big_*.dat --alpha 0.002 --time 300
# Solutions: solutions/<name>.<method>.sol
#
# gap_pct = 100 * (energy - cplex_energy) / cplex_energy
#   cplex_optimal = True  -> CPLEX proved optimality, gap = gap to the optimum
#   cplex_optimal = False -> CPLEX stopped at the time limit; its solution is
#                            only the best it found, so the gap can be < 0
#                            (the heuristic found a BETTER solution than CPLEX)
#
# cplex_bound = the best lower bound CPLEX proved (no solution can use less
# energy). bound_gap_pct = 100 * (energy - cplex_bound) / cplex_bound is an
# upper bound on the gap to the TRUE optimum, also when CPLEX hit the limit.

CHECKER = os.path.join("project", "checker.py")
CPLEX_TIME_LIMIT = 1800      # cplex.tilim in CourseProject/CourseProject.mod


def check(dat, sol):
    """Run the official checker. Returns True if it says OK and exits with 0."""
    result = subprocess.run([sys.executable, CHECKER, dat, sol],
                            capture_output=True, text=True)
    return result.returncode == 0 and "OK" in result.stdout


def read_sol(path):
    """Read a .sol file as a list of blocks (a, b)."""
    with open(path) as f:
        return [tuple(int(v) for v in line.split()) for line in f if line.strip()]


def cplex_result(name, inst):
    """
    (energy, seconds, ticks, optimal, bound) from the CPLEX log, or Nones if
    missing. The log has no explicit status line, but epgap = 0, so CPLEX only
    stops before the time limit when it has proved optimality.
    """
    path = os.path.join("logs", name + ".cplex.log")
    if not os.path.exists(path):
        return None, None, None, None, None
    text = open(path).read()
    obj = re.search(r"OBJECTIVE: (\S+)", text)
    tot = re.search(r"Total \(root\+branch&cut\) =\s*([\d.]+) sec\. \(([\d.]+) ticks\)",
                    text)
    # OPL prints the objective with only 7 digits (e.g. 1.313537e+7), so the
    # exact energy is computed from the CPLEX solution file when it exists
    sol = os.path.join("solutions", name + ".cplex.sol")
    if os.path.exists(sol):
        e = energy(inst, read_sol(sol))
    else:
        e = int(round(float(obj.group(1)))) if obj else None
    t = float(tot.group(1)) if tot else None
    ticks = float(tot.group(2)) if tot else None
    optimal = None if t is None else t < CPLEX_TIME_LIMIT
    # Lower bound: "Best Bound" column of the last node-log line, e.g.
    #   756   672   1.64181e+07   7   1.73270e+07   1.64181e+07   260989   5.25%
    # (lines with fewer columns are heuristic-solution lines without a bound)
    bound = None
    if optimal:
        bound = e                     # proved optimal: bound = optimum
    else:
        for line in text.splitlines():
            tok = line.split()
            if len(tok) >= 8 and tok[-1].endswith("%"):
                bound = float(tok[-3])
    return e, t, ticks, optimal, bound


def save_and_check(dat, name, method, blocks):
    sol = os.path.join("solutions", f"{name}.{method}.sol")
    write_sol(blocks, sol)
    return check(dat, sol)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compare CPLEX and heuristics")
    parser.add_argument("instances", nargs="+", help=".dat files")
    parser.add_argument("--alpha", type=float, default=0.002,
                        help="the alpha chosen in the tuning")
    parser.add_argument("--time", type=float, default=300,
                        help="GRASP time limit in seconds")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", default="results/comparison.csv")
    args = parser.parse_args()

    os.makedirs("solutions", exist_ok=True)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)

    rows = []
    # Sort by size, so the table is in a sensible order (the shell sorts
    # big_*.dat alphabetically: 100000 before 40000)
    instances = sorted(args.instances, key=lambda d: read_dat(d)["N"])
    for dat in instances:
        inst = read_dat(dat)
        name = os.path.basename(dat).replace(".dat", "")
        cplex_e, cplex_t, cplex_ticks, cplex_opt, cplex_lb = cplex_result(name, inst)
        row = {"instance": name, "N": inst["N"], "cplex_energy": cplex_e,
               "cplex_time_s": cplex_t, "cplex_ticks": cplex_ticks,
               "cplex_optimal": cplex_opt, "cplex_bound": cplex_lb}

        # Greedy
        start = time.time()
        g = construct(inst)
        row["greedy_time_s"] = round(time.time() - start, 2)
        if g is None:
            row["greedy_energy"] = row["ls_energy"] = None   # greedy got stuck
        else:
            row["greedy_energy"] = energy(inst, g)
            row["greedy_ok"] = save_and_check(dat, name, "greedy", g)

            # Greedy + local search (time includes the greedy)
            start = time.time()
            l = local_search(inst, g)
            row["ls_time_s"] = round(row["greedy_time_s"] + time.time() - start, 2)
            row["ls_energy"] = energy(inst, l)
            row["ls_ok"] = save_and_check(dat, name, "ls", l)

        # GRASP
        start = time.time()
        b, e, it = grasp(inst, args.alpha, args.time, 10**9, args.seed)
        row["grasp_time_s"] = round(time.time() - start, 2)
        row["grasp_iterations"] = it
        row["grasp_energy"] = e
        if b is not None:
            row["grasp_ok"] = save_and_check(dat, name, "grasp", b)

        # Gap to the CPLEX solution, in percent (see the top of the file)
        for m in ("greedy", "ls", "grasp"):
            if cplex_e is not None and cplex_e > 0 and row.get(m + "_energy") is not None:
                row[m + "_gap_pct"] = round(
                    100 * (row[m + "_energy"] - cplex_e) / cplex_e, 4)
            if cplex_lb and row.get(m + "_energy") is not None:
                row[m + "_bound_gap_pct"] = round(
                    100 * (row[m + "_energy"] - cplex_lb) / cplex_lb, 4)

        print(row, flush=True)
        rows.append(row)

    columns = ["instance", "N",
               "cplex_energy", "cplex_time_s", "cplex_ticks", "cplex_optimal",
               "cplex_bound",
               "greedy_energy", "greedy_time_s", "greedy_gap_pct",
               "greedy_bound_gap_pct", "greedy_ok",
               "ls_energy", "ls_time_s", "ls_gap_pct", "ls_bound_gap_pct", "ls_ok",
               "grasp_energy", "grasp_time_s", "grasp_iterations",
               "grasp_gap_pct", "grasp_bound_gap_pct", "grasp_ok"]
    with open(args.out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    print("Saved", args.out)
