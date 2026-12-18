import numpy as np
import pandas as pd

from src import guide_history as h


def test_history_is_strictly_before_first_alert_and_excludes_current_incident():
    ts = lambda s: pd.Timestamp(s, tz="UTC")  # noqa: E731
    win = pd.DataFrame(dict(OrgId="1", IncidentId="9", AlertId=["cur", "cur2"], DetectorId="7", AlertTitle="3",
                            Category="Recon", ts=[ts("2024-01-10 12:00"), ts("2024-01-10 12:05")]))
    hist = pd.DataFrame(dict(AlertId=["old1", "old2", "same", "cur", "future", "far"],
                             ts=[ts("2024-01-10 11:00"), ts("2024-01-09 00:00"), ts("2024-01-10 12:00"),
                                 ts("2024-01-10 12:00"), ts("2024-01-10 13:00"), ts("2023-12-01")],
                             dt="7:3", Category="Recon", DetectorId="7"))
    ns = hist.sort_values("ts")
    table = {"1": (ns.ts.dt.as_unit("ns").astype("int64").to_numpy(), ns.AlertId.to_numpy(), ns.dt.to_numpy(object),
                   ns.Category.to_numpy(object), ns.DetectorId.to_numpy(object))}
    start = int(ts("2023-12-01").value)
    f = h.history_features(win, table, start, 7 * 86400)[0]
    # only old1 and old2 qualify: not "same"/"cur" (not strictly earlier), "future" (later), "far" (outside 7 days)
    assert round(np.expm1(f["h_n_log"])) == 2 and f["h_novel_frac"] == 0 and round(np.expm1(f["h_dt_first_log"])) == 2
    assert f["h_avail_days"] == 7
    other = h.history_features(win.assign(OrgId="2"), table, start, 7 * 86400)[0]  # no history for another org
    assert other["h_n_log"] == 0 and other["h_novel_frac"] == 1
    assert not any(k.lower().startswith(("org", "incident", "alertid")) for k in f)
