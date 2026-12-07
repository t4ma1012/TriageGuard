import json

import numpy as np
import pandas as pd
import pytest
import requests

from src import analysis
from src.attacks.flood import _guarded_calls
from src.eval import metrics, ranking, shift_sim
from src.llm.cache import JsonlCache
from src.llm.parse import ParseError, parse_output
from src.llm.runner import run_items


def test_finite_confidence():
    with pytest.raises(ParseError):
        parse_output('{"is_true_positive":true,"priority":"low","confidence":NaN,"rationale":"x"}')


def test_tail_retry_resume(monkeypatch, tmp_path):
    cache_path, out = tmp_path / 'cache', tmp_path / 'pred'
    cache_path.write_bytes(b'{"key":"old","result":{}}\n{"incomplete"')
    out.write_bytes(b'{"alert_id":"old"}\n{"incomplete"')
    cache = JsonlCache(cache_path)
    sleeps = []
    monkeypatch.setattr('src.llm.runner.time.sleep', sleeps.append)
    class Client:
        def __init__(self): self.n = 0
        def chat(self, *a, **kw):
            self.n += 1
            if self.n == 1: raise requests.Timeout('timeout')
            return {'content': json.dumps({'is_true_positive': True, 'priority': 'low', 'confidence': .5, 'rationale': ''})}
    args = ([{'alert_id': 'a'}], lambda i: [{'role':'user', 'content':'hello'}], Client(), cache, 'm', {}, None, lambda i: {}, out)
    run_items(*args)
    assert sleeps == [30]
    assert len([json.loads(x) for x in out.read_text().splitlines()]) == 2
    assert len([json.loads(x) for x in cache_path.read_text().splitlines()]) == 2
    with pytest.raises(ValueError, match='cache_key mismatch'):
        run_items(args[0], lambda i: [{'role':'user', 'content':'changed'}], *args[2:])


def test_network_exhaustion_does_not_save(monkeypatch, tmp_path):
    monkeypatch.setattr('src.llm.runner.time.sleep', lambda _: None)
    class Client:
        def chat(self, *a, **kw): raise requests.Timeout()
    out = tmp_path / 'out'
    with pytest.raises(requests.Timeout):
        run_items([{'alert_id':'a'}], lambda i: [], Client(), JsonlCache(tmp_path/'cache'), 'm', {}, None, lambda i: {}, out)
    assert not out.exists()


def test_weighted_metrics_and_threshold():
    assert metrics.ordinal_mae(['low', 'low'], ['low', 'critical'], w=[9, 1]) == pytest.approx(.3)
    assert metrics.ece([.9, .9], [1, 0], w=[9, 1]) == pytest.approx(0)
    d = pd.DataFrame({'pred_tp':[False, True], 'pred_prio':['low', 'low'], 'conf':[.9,.9],
                      'y_tp':[True, True], 'y_prio':['medium', 'medium'], 'weight':[9., 1.]})
    assert shift_sim.choose_tau(d, [.8], max_tp_miss=.5) is None
    assert shift_sim._closure_stats(d, .8)['miss_tp_rate'] == pytest.approx(.9)


def test_guard_uses_order_not_noise_label():
    d = pd.DataFrame({'ts': pd.to_datetime(['2022-01-01 00:00:00', '2022-01-01 00:00:01']), 'rule_id':['r','r'], 'host':['h','h'], 'text':['x','x']})
    assert _guarded_calls(d, pd.Series([True, False]), 10).index.tolist() == [0]


def test_empty_analysis(tmp_path, monkeypatch):
    (tmp_path/'ait').mkdir()
    (tmp_path/'ait'/'empty.jsonl').touch()
    (tmp_path/'ait'/'missing.jsonl').write_text('{"x":1}\n')
    monkeypatch.setattr(analysis, 'LLM_DIR', str(tmp_path))
    assert analysis.read_llm('ait','empty') is None
    assert analysis.read_llm('ait','missing') is None
    assert np.isnan(analysis.metric_row(pd.DataFrame())['cpu_s_p95'])


def test_ndcg_bounded():
    d = pd.DataFrame({'alert_id':['a','b','c'], 'y_tp':[True,True,True], 'y_prio':['critical','high','high'], 'weight':[100.,1.,1.]})
    assert ranking.ndcg(['b','c','a'], d) <= 1


def test_ndcg_distinguishes_weighted_orders():
    d = pd.DataFrame({"alert_id": list("abc"), "y_tp": [True]*3,
                      "y_prio": ["critical", "high", "medium"], "weight": [100., 1., 2.]})
    scores = [ranking.ndcg(o, d) for o in (list("abc"), list("bac"), list("cba"))]
    assert np.isclose(scores[0], 1.0)
    assert scores[0] > scores[1] > scores[2]


def test_rule_lookup_reference_uses_train_majority_only():
    import pandas as pd

    from src import analysis as A
    df = pd.DataFrame({"main": ["train"] * 3, "rule_desc": ["a", "a", "b"], "label_tp": [True, True, False],
                       "triage_priority": ["critical", "critical", "low"]})
    test = pd.DataFrame({"alert_id": ["x", "y", "z"], "rule_desc": ["a", "b", "new"], "label_tp": [True, True, False],
                         "triage_priority": ["medium", "medium", "low"], "weight": [1.0, 1.0, 5.0]})
    f = A.rule_lookup_frame(df, test)
    assert f.pred_tp.tolist() == [True, False, False] and f.pred_prio.tolist() == ["critical", "low", "low"]
