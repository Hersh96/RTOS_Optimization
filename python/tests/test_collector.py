# python/tests/test_collector.py
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from collector import parse_frame

SAMPLE = (
    '{"t":5432,"phase":"before",'
    '"cpu":{"sensor":12,"control":34,"comms":8,"logger":3,"idle":43},'
    '"latency_us":3,"response_us":82345,'
    '"stack_hwm":{"sensor":128,"control":96,"comms":210,"logger":64}}'
)

def test_parse_frame_returns_flat_dict():
    row = parse_frame(SAMPLE)
    assert row is not None
    assert row['phase'] == 'before'
    assert row['cpu_sensor'] == 12
    assert row['cpu_idle'] == 43
    assert row['response_us'] == 82345
    assert row['hwm_comms'] == 210

def test_parse_frame_returns_none_on_invalid():
    assert parse_frame("not json") is None
    assert parse_frame("") is None
