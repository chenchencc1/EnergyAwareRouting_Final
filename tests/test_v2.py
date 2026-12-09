"""Second-stage behavior regression checks for the final delivery."""
import json

import numpy as np
import pytest
import yaml

from formal import freeze, cases
from src.routing import telemetry, value, select
from src.simulation_v2 import METHODS


def routing_config():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    return yaml.safe_load((root / 'configs/final.yaml').read_text())['routing']


def test_v2_method_coverage():
    assert len(METHODS) == 14
    assert len(set(METHODS)) == len(METHODS)
    assert {'R_GRU', 'E_tuned', 'F_v2', 'G_v2', 'G_gap', 'G_noSOC'} <= set(METHODS)


def test_v2_delayed_telemetry_is_causal():
    history = [10, 20, 30, 40]
    assert [telemetry(history, t, 2, 50) for t in range(4)] == [50, 50, 10, 20]


def test_v2_value_matches_battery_counterfactual():
    v = value(50, 30, 0, 100, 0)
    assert v['success_loss'] == 0
    assert v['failure_loss'] == 30
    assert v['vd'] == pytest.approx(2.5)
    assert v['urgency'] == 1
    assert value(None, 30, 0, 100, 0)['vd'] != value(None, 30, 0, 100, 0)['vd']


def test_v2_routing_rejects_invalid_probabilities():
    inc = np.array([[1., 0.], [0., 1.]])
    for probabilities in ([np.nan, .9], [-.1, .9], [1.1, .9]):
        with pytest.raises(ValueError):
            select(inc, np.array([2., 3.]), np.array(probabilities), 100,
                   'G_v2', 20, 50, 0, 100, routing_config())


def test_v2_formal_freeze_without_git(tmp_path, monkeypatch):
    from pathlib import Path
    import formal
    root = Path(__file__).resolve().parents[1]
    base = yaml.safe_load((root / 'configs/final.yaml').read_text())
    monkeypatch.setattr(formal, 'ROOT', root)
    monkeypatch.setattr(formal.subprocess, 'check_output',
                        lambda *a, **kw: (_ for _ in ()).throw(OSError('git absent')))
    # Simulate an extracted ZIP where no .git directory exists.
    original_exists = Path.exists
    monkeypatch.setattr(Path, 'exists', lambda p: False if p == root / '.git' else original_exists(p))
    freeze(tmp_path, base, cases(), list(range(200, 220)))
    assert json.loads((tmp_path / 'runtime.json').read_text())['commit'] is None
