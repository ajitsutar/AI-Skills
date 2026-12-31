"""Small fictional inputs. No network, random seed or external price history."""
from research_calendar import archived_sessions


def _annual():
    def fact(year, value, sequence, filed=None):
        return dict(start=f"{year}-01-01", end=f"{year}-12-31", val=value,
                    filed=filed or f"{year+1}-02-25", form="10-K",
                    accn=f"0000000001-{(year+1)%100:02d}-{sequence:06d}")

    observations = [fact(2023, 100, 1), fact(2024, 112, 2), fact(2024, 125, 3, "2025-03-01")]
    units = {"USD": observations}
    payload = {"cik": 1, "facts": {"us-gaap": {"Revenues": {"units": units}}}}
    return dict(workflow="revenue", ticker="DEMO", cik="1", concept="Revenues",
                hurdle=0.10, as_of="2025-02-28T21:00:00Z", payload=payload)


def sample(name):
    if name == "revenue":
        return _annual()
    grid = archived_sessions("2024-01-02", "2024-02-29", "XNYS", None)
    if name == "crossover":
        bars = []
        for row, close in zip(grid, (10, 9, 8, 11, 12, 9, 7, 10, 12)):
            opening = bars[-1]["close"] if bars else close
            bars.append(dict(timestamp=row["close"], available_at=row["close"],
                             session_open=row["open"], session_close=row["close"],
                             open=opening, high=max(opening, close), low=min(opening, close),
                             close=close, volume=500))
        return dict(workflow=name, symbol="DEMO", bars=bars, as_of=bars[-1]["timestamp"],
                    fast=2, slow=3)

    def panel(**series):
        dates = [x["date"] for x in grid[:len(next(iter(series.values())))]]
        return dict(workflow=name, dates=dates, cutoff=dates[-1], closes=series)

    if name == "risk":
        return dict(panel(ONE=[100, 90, 99, 99, 90], TWO=[100, 100, 100, 100, 100]),
                    weights={"ONE": 0.6, "TWO": 0.4}, p=0.625, es_limit=0.05)
    if name == "momentum":
        return dict(panel(MKT=[100, 101, 99, 102, 103, 106, 105],
                          ONE=[94, 96, 96, 94, 98, 101, 103],
                          TWO=[94, None, 96, 100, 103, 105, 108],
                          THREE=[102, 99, 103, 105, 102, 103, 101]),
                    lookback=5, skip=1, beta_days=6, min_pairs=4, market="MKT")
    if name == "factors":
        paths = {k: [100.] for k in ("DEMO", "MKT", "STYLE")}
        for i in range(32):
            m, s, noise = ((i % 3 - 1) / 100, (i % 5 - 2) / 500, (i % 7 - 3) / 1200)
            for symbol, ret in [("MKT", m), ("STYLE", m+s), ("DEMO", .001+.8*m-.25*s+noise)]:
                paths[symbol].append(round(paths[symbol][-1]*(1+ret), 8))
        return dict(panel(**paths), asset="DEMO", market="MKT", growth="STYLE", lags=2)
    raise ValueError("Unknown example")
