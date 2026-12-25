"""Swarms and evolution strategies for continuous problems."""
from __future__ import annotations

import math

from zto.lab.core import Param, method


@method("pso", "Particle swarm", "population", ("landscape", "flight"),
        "A flock looking for food: every bird is pulled to its own best spot and to the flock's.",
        (Param("particles", "Particles", 24, 5, 80, integer=True), Param("inertia", "Inertia", 0.72, 0.2, 0.95)))
def particle_swarm(problem, run, particles=24, inertia=0.72, pull=1.49):
    rng, reach = run.rng, 0.2 * problem.span
    xs = [problem.random(rng) for _ in range(particles)]
    vs = [[rng.uniform(-reach, reach) / 2 for _ in range(problem.dim)] for _ in xs]
    own = [(run.evaluate(x), x) for x in xs]
    while True:
        lead_cost, lead = min(own, key=lambda item: item[0])
        speed = sum(math.hypot(*v) for v in vs) / particles / problem.span
        run.frame(lead, lead_cost, f"average speed {100 * speed:.1f}% of the map per step",
                  p=[problem.sketch(x) for x in xs] if run.due else None)
        for i, x in enumerate(xs):
            vs[i] = [max(-reach, min(reach, inertia * v + pull * rng.random() * (o - a) + pull * rng.random() * (b - a)))
                     for v, a, o, b in zip(vs[i], x, own[i][1], lead)]
            xs[i] = problem.clip(a + v for a, v in zip(x, vs[i]))
            cost = run.evaluate(xs[i])
            if cost < own[i][0]:
                own[i] = (cost, xs[i])


@method("cma_es", "CMA-ES", "population", ("landscape", "flight"),
        "A cloud of samples that stretches along the valley, turns with it and shrinks onto the bottom.",
        (Param("spread", "Starting spread", 0.3, 0.02, 0.6, log=True),
         Param("offspring", "Samples per step", 12, 6, 60, integer=True)))
def cma_es(problem, run, spread=0.3, offspring=12):
    """Hansen's covariance matrix adaptation, sampling through a Cholesky factor instead of an eigendecomposition."""
    n = problem.dim
    lam = max(offspring, 4 + int(3 * math.log(n)))
    while True:
        _one_cloud(problem, run, spread * problem.spread * problem.span, lam)
        lam *= 2  # collapsed: restart elsewhere with twice the samples, which sees past more false valleys


def _one_cloud(problem, run, sigma, lam):
    rng, n = run.rng, problem.dim
    mu = lam // 2
    raw = [math.log(mu + 0.5) - math.log(i + 1) for i in range(mu)]
    weights = [w / sum(raw) for w in raw]
    mu_eff = 1 / sum(w * w for w in weights)
    c_sigma = (mu_eff + 2) / (n + mu_eff + 5)
    d_sigma = 1 + 2 * max(0, math.sqrt((mu_eff - 1) / (n + 1)) - 1) + c_sigma
    c_c = (4 + mu_eff / n) / (n + 4 + 2 * mu_eff / n)
    c_1 = 2 / ((n + 1.3) ** 2 + mu_eff)
    c_mu = min(1 - c_1, 2 * (mu_eff - 2 + 1 / mu_eff) / ((n + 2) ** 2 + mu_eff))
    chi = math.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n))
    idx = range(n)

    mean = list(problem.start) if run.used == 0 else problem.random(rng)
    cov = [[float(i == j) for j in idx] for i in idx]
    p_sigma, p_c = [0.0] * n, [0.0] * n
    while sigma > 1e-6 * problem.span:
        root = _cholesky(cov)
        cloud = []
        for _ in range(lam):
            z = [rng.gauss(0, 1) for _ in idx]
            y = [sum(root[i][j] * z[j] for j in range(i + 1)) for i in idx]
            x = problem.clip(m + sigma * v for m, v in zip(mean, y))
            cloud.append((run.evaluate(x), x, y, z))
        cloud.sort(key=lambda item: item[0])
        if run.due:
            run.frame(cloud[0][1], cloud[0][0], f"cloud radius {100 * sigma / problem.span:.2g}% of the map",
                      p=[problem.sketch(item[1]) for item in cloud[:24]], o=_ellipse(mean, sigma, cov) if n == 2 else None)
        top = cloud[:mu]
        y_w = [sum(w * item[2][i] for w, item in zip(weights, top)) for i in idx]
        z_w = [sum(w * item[3][i] for w, item in zip(weights, top)) for i in idx]
        mean = problem.clip(m + sigma * v for m, v in zip(mean, y_w))
        k = math.sqrt(c_sigma * (2 - c_sigma) * mu_eff)
        p_sigma = [(1 - c_sigma) * p + k * z for p, z in zip(p_sigma, z_w)]
        length = math.hypot(*p_sigma)
        fresh = length / math.sqrt(1 - (1 - c_sigma) ** 2) < (1.4 + 2 / (n + 1)) * chi * 1.5
        k = math.sqrt(c_c * (2 - c_c) * mu_eff) * fresh
        p_c = [(1 - c_c) * p + k * y for p, y in zip(p_c, y_w)]
        cov = [[(1 - c_1 - c_mu) * cov[i][j] + c_1 * p_c[i] * p_c[j]
                + c_mu * sum(w * item[2][i] * item[2][j] for w, item in zip(weights, top)) for j in idx] for i in idx]
        sigma *= math.exp(min(1.0, c_sigma / d_sigma * (length / chi - 1)))


def _cholesky(a):
    n = len(a)
    root = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            rest = a[i][j] - sum(root[i][k] * root[j][k] for k in range(j))
            root[i][j] = math.sqrt(max(rest, 1e-20)) if i == j else rest / root[j][j]
    return root


def _ellipse(mean, sigma, cov):
    """Centre, half-axes and angle of the one-sigma contour."""
    (a, b), (_, d) = cov
    middle, radius = (a + d) / 2, math.hypot((a - d) / 2, b)
    big, small = math.sqrt(max(middle + radius, 0)), math.sqrt(max(middle - radius, 0))
    return [float(f"{v:.4g}") for v in (*mean, sigma * big, sigma * small, 0.5 * math.atan2(2 * b, a - d))]
