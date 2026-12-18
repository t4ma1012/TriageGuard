import pandas as pd

from src import guide_seq as g


def test_window_excludes_future_and_features_are_ordered():
    rows = pd.DataFrame(dict(
        OrgId="1", IncidentId="9", AlertId=["a", "b", "c", "late", "late"],
        Timestamp=["2024-01-01T00:00:00Z", "2024-01-01T00:00:30Z", "2024-01-01T00:10:00Z",
                   "2024-01-01T05:00:00Z", "2024-01-01T05:00:00Z"],
        DetectorId=["1", "2", "2", "9", "9"], AlertTitle=["x", "y", "y", "z", "z"],
        Category=["Recon", "Exec", "Exec", "Impact", "Impact"], MitreTechniques=["", "T1", "T1", "T9", "T9"],
        EntityType=["Ip", "User", "Ip", "Ip", "User"]))
    rows["ts"] = pd.to_datetime(rows.Timestamp, utc=True)
    win = g.window(rows, 3600)
    assert set(win.AlertId) == {"a", "b", "c"}  # the 5-hour alert is a future alert, excluded
    _, base, seq = g.featurize(win)
    assert base[0]["n_alerts"] == 3 and "c=Impact" not in base[0] and "m=T9" not in base[0]
    assert "tc=Recon>Exec" in seq[0] and seq[0]["p0c=Recon"] == 1 and "tc=Recon>Exec" not in base[0]
    assert seq[0]["bin0_alerts"] == 2 and seq[0]["bin300_alerts"] == 1 and seq[0]["span_log"] > 0
