# python/tests/test_plotter.py
import sys, os, io
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from plotter import load_csv, compute_cpu_means, compute_stack_means

BEFORE_CSV = """t,phase,cpu_sensor,cpu_control,cpu_comms,cpu_logger,cpu_idle,latency_us,response_us,hwm_sensor,hwm_control,hwm_comms,hwm_logger
1000,before,12,34,8,3,43,3,82345,128,96,210,64
2000,before,11,33,9,4,43,3,80100,128,96,210,64
"""

AFTER_CSV = """t,phase,cpu_sensor,cpu_control,cpu_comms,cpu_logger,cpu_idle,latency_us,response_us,hwm_sensor,hwm_control,hwm_comms,hwm_logger
3000,after,12,14,8,3,63,3,4200,128,96,210,64
4000,after,11,13,9,4,63,3,3900,128,96,210,64
"""

def test_load_csv_returns_rows():
    rows = load_csv(io.StringIO(BEFORE_CSV))
    assert len(rows) == 2
    assert rows[0]['phase'] == 'before'
    assert int(rows[0]['cpu_control']) == 34

def test_compute_cpu_means():
    rows = load_csv(io.StringIO(BEFORE_CSV))
    means = compute_cpu_means(rows)
    assert means['sensor']  == 11.5
    assert means['control'] == 33.5
    assert means['idle']    == 43.0

def test_compute_stack_means():
    rows = load_csv(io.StringIO(BEFORE_CSV))
    means = compute_stack_means(rows)
    assert means['comms'] == 210.0
