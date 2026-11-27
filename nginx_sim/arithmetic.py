"""nginx's time base and its integer response-time average."""


EPOCH_S = 1_700_000_000          # ngx_time() offset, so checked=0 behaves as in nginx


def ewma(avg, v, alpha=0.05, precise=False):
    """ngx_http_upstream_response_time_avg: integer EWMA, alpha=0.05.

    nginx stores the average as integer ms, so a sample can only move it if
    |v - avg| * alpha >= 0.5.  `precise` keeps a fractional average instead
    (what a fixed-point implementation in C would do)."""
    if avg:
        x = v * alpha + avg * (1 - alpha)
        return x if precise else int(0.5 + x)
    return v
