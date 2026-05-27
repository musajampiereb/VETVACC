# Pyomo MILP formulation for CCH placement
# This file documents the exact mathematical model used conceptually by cch_placement_milp.py.
# The runnable implementation uses exact enumeration on the pilot synthetic dataset so users do not
# need to install GLPK/CBC. For larger national datasets, replace enumeration with this Pyomo model.

import pyomo.environ as pyo

# Sets
# I = farm clusters; J = candidate CCH sites
# Parameters
# benefit[i,j] = net effective-dose/access/equity benefit from assigning cluster i to hub j
# cost[j] = fixed + capacity cost of opening hub j
# within[i,j] = 1 if cluster i is within acceptable service radius of j
# farms[i] = farms represented by cluster i
# district[i] = district of cluster i
# B = budget; H = max hubs; alpha = minimum farm coverage share

model = pyo.ConcreteModel()
model.I = pyo.Set()
model.J = pyo.Set()
model.y = pyo.Var(model.J, domain=pyo.Binary)       # 1 if hub j is opened
model.x = pyo.Var(model.I, model.J, domain=pyo.Binary) # 1 if cluster i assigned to hub j

def obj_rule(m):
    return sum(m.benefit[i,j] * m.x[i,j] for i in m.I for j in m.J) - sum(m.cost[j] * m.y[j] for j in m.J)
model.objective = pyo.Objective(rule=obj_rule, sense=pyo.maximize)

def assign_once_rule(m, i):
    return sum(m.x[i,j] for j in m.J) <= 1
model.assign_once = pyo.Constraint(model.I, rule=assign_once_rule)

def open_before_assign_rule(m, i, j):
    return m.x[i,j] <= m.y[j]
model.open_before_assign = pyo.Constraint(model.I, model.J, rule=open_before_assign_rule)

def service_radius_rule(m, i, j):
    return m.x[i,j] <= m.within[i,j]
model.service_radius = pyo.Constraint(model.I, model.J, rule=service_radius_rule)

model.budget = pyo.Constraint(expr=sum(model.cost[j] * model.y[j] for j in model.J) <= model.B)
model.max_hubs = pyo.Constraint(expr=sum(model.y[j] for j in model.J) <= model.H)
model.min_coverage = pyo.Constraint(expr=sum(model.farms[i] * model.x[i,j] for i in model.I for j in model.J) >= model.alpha * sum(model.farms[i] for i in model.I))
