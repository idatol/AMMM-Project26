# Generates the instances used in the experiments (always the same files,
# because the seed is fixed). 
# Run from the project root:
#   bash code/make_instances.sh
set -e
mkdir -p instances

# (c)(iii) + (d): increasing size, same parameters.
# 40k-200k: CPLEX solves them to optimality in 1-30 min (about 1-4 min here).
# 250k-400k: CPLEX hits the 30 min time limit (tilim = 1800) without proving
#            optimality, they show where CPLEX stops scaling.
# (20k, 30k and 50k were dropped: CPLEX solved them in under 1 min.)
for N in 40000 60000 80000 100000 200000 250000 300000 400000; do
  python3 code/random_plan.py instances/big_$N.dat --n $N --l 10 --u 40 \
    --t-frac 0.5 --e-min 100 --e-max 200 --spread 30 --seed 1
done

# (c)(ii): instances for tuning alpha (different seeds, same size)
for S in 1 2 3 4 5; do
  python3 code/random_plan.py instances/tune_$S.dat --n 10000 --l 10 --u 40 \
    --t-frac 0.5 --e-min 100 --e-max 200 --spread 30 --seed $((100 + S))
done
