import math
import numpy as np


def product_distribution(probabilities, domain=None):
    n = len(probabilities)
    p = np.array([math.prod(v if (a >> j) & 1 else 1-v
                            for j, v in enumerate(probabilities))
                  for a in range(1 << n)], dtype=float)
    if domain is not None:
        p = p[list(domain)]
    return p / p.sum()


def error_metrics(values, domain, weights=None, full_scale=7):
    domain = np.asarray(domain, dtype=int)
    reference = np.array([math.isqrt(int(a)) for a in domain])
    values = np.asarray(values, dtype=float)
    # Each row can also be a probability distribution over output integers.
    if values.ndim == 1:
        outcomes = values[:, None]
        probabilities = np.ones_like(outcomes)
    else:
        outcomes = np.tile(np.arange(values.shape[1]), (len(domain),1))
        probabilities = values
    weights = np.ones(len(domain))/len(domain) if weights is None else np.asarray(weights)
    weights = weights / weights.sum()
    error = outcomes - reference[:,None]
    abs_error = abs(error)
    mass = probabilities * weights[:,None]
    med = float((mass*abs_error).sum())
    valid = reference > 0
    rel = abs_error[valid] / reference[valid,None]
    rel_mass = mass[valid] / weights[valid].sum()
    supported = probabilities > 0
    return {
        "inputs": len(domain),
        "exact_rate": float((mass*(error==0)).sum()),
        "MAE": med, "MED": med, "NMED": med / full_scale,
        "normalization_MAX": full_scale,
        "max_abs_error": float(abs_error[supported].max()),
        "bias": float((mass*error).sum()),
        "over_rate": float((mass*(error>0)).sum()),
        "under_rate": float((mass*(error<0)).sum()),
        "RMSE": float(np.sqrt((mass*error**2).sum())),
        "mean_relative_error_nonzero_root": float((rel_mass*rel).sum()),
        "max_relative_error_nonzero_root": float(rel[probabilities[valid]>0].max()),
        "relative_error_excluded_inputs": domain[~valid].tolist(),
        "absolute_error_at_zero_root": float((probabilities[~valid]*abs_error[~valid]).sum()),
    }


def nondominated(rows, objectives):
    costs = np.array([[row[k] for k in objectives] for row in rows])
    keep = np.ones(len(rows),dtype=bool)
    for i, c in enumerate(costs):
        keep[i] = not np.any(np.all(costs <= c + 1e-12,axis=1)
                             & np.any(costs < c - 1e-12,axis=1))
    return keep


def wilson(successes, shots, z=1.959963984540054):
    p = successes/shots
    middle = (p+z*z/(2*shots))/(1+z*z/shots)
    width = z*math.sqrt(p*(1-p)/shots+z*z/(4*shots*shots))/(1+z*z/shots)
    return [max(0.,middle-width),min(1.,middle+width)]

