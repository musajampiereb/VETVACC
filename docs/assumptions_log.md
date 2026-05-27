# Assumptions Log

| Assumption | Default | Sensitivity hook |
|---|---:|---|
| Farm cluster is the primary decision unit | district × remoteness × dominant species | Can shift to sector/cell/cooperative |
| Vaccine storage range | +2°C to +8°C | Product-specific |
| Arrhenius reference temperature | 5°C | `vaccine_stability_parameters.csv` |
| Demand | synthetic by product/cluster | Replace with campaign and stock data |
| Disruption probability | 15% | `config/model_policy.yaml` |
| CCH/UAV costs | synthetic defaults | Replace with official costs |
