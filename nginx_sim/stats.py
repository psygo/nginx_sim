"""Statistics for paired comparisons: every balancer of a cell sees the same requests for
a given seed, so per-seed ratios cancel most of the seed-to-seed noise."""
import math

T975 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
        2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
        2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]


def t975(df):
    """97.5 % quantile of Student's t with df degrees of freedom."""
    return T975[df - 1] if df <= len(T975) else 1.96


def mean_ci(xs):
    """Mean and the half-width of its 95 % confidence interval."""
    n = len(xs)
    m = sum(xs) / n
    if n < 2:
        return m, float("nan")
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return m, t975(n - 1) * sd / math.sqrt(n)


def paired_ratio(a, b):
    """Geometric-mean ratio a/b over the seeds both have, with a 95 % CI: (g, lo, hi).
    a and b map seed -> value."""
    seeds = sorted(set(a) & set(b))
    m, h = mean_ci([math.log(a[s] / b[s]) for s in seeds])
    return math.exp(m), math.exp(m - h), math.exp(m + h)


def fmt_ratio(r):
    """"-12 % [-15, -9]" for a paired_ratio result."""
    g, lo, hi = r[:3]
    if math.isnan(lo):
        return f"{(g - 1) * 100:+.0f} %"
    return f"{(g - 1) * 100:+.0f} % [{(lo - 1) * 100:+.0f}, {(hi - 1) * 100:+.0f}]"
