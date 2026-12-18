import numpy as np
import pandas as pd

from src import guide_f1 as g


def test_featurize_uses_only_structure_and_threshold():
    rows = pd.DataFrame(dict(OrgId=["1"] * 4, IncidentId=["9"] * 4, AlertId=["a", "a", "b", "c"],
                             Timestamp=["2024-01-01T00:00:00Z"] * 3 + ["2024-01-01T02:00:00Z"],
                             DetectorId=["7", "7", "8", "8"], AlertTitle=["3", "3", "4", "4"],
                             Category=["x", "x", "y", "y"], MitreTechniques=["T1;T2", "T1;T2", "", "T3"],
                             EntityType=["Ip", "User", "Ip", "Ip"]))
    ids, feats = g.featurize(rows)
    f = feats[0]
    assert len(ids) == 1 and f["n_alerts"] == 3 and f["n_rows"] == 4 and f["d=8"] == 2
    assert f["m=T1"] == 1 and f["e=Ip"] == 3 and f["dt=7:3"] == 1 and f["span_log_h"] > 0
    assert not any(k.startswith(("Org", "Incident")) or "grade" in k.lower() for k in f)
    y = np.array([True, True, False, False])
    p = np.array([.9, .6, .4, .1])
    assert g.weighted_f1(y, p >= g.best_threshold(y, p, np.ones(4)), np.ones(4)) == 1.0
