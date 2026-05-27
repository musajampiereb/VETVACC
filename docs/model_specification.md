# VetVacc Monitoring Model Specification

The VetVacc model monitors and guides veterinary vaccine movement from central store to farms.

## Decision unit

The primary decision unit is the farm cluster, initially defined as district × remoteness class × dominant livestock species.

## Intervention options

- Baseline/current delivery
- Community Cooling Hub (CCH)
- UAV/drone-supported delivery
- Combined CCH + UAV

## Five model engines

1. Logistics/intervention engine
2. Temperature-potency engine
3. GIS access and equity engine
4. Real-world uncertainty engine
5. Cost-effectiveness engine

## Potency model

The potency engine uses an Arrhenius relationship:

```text
k(T) = k_ref × exp[-Ea/R × (1/T - 1/Tref)]
potency retained = exp[-k(T) × exposure time]
```

with explicit freeze and heat penalties.

## Main outcome

```text
effective doses = delivered doses × potency retained × timely arrival probability × administration success probability
```
