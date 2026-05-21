# python/collector.py
import json, csv, os, sys

DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')

def parse_frame(line: str):
    """Parse one JSON UART frame into a flat dict. Returns None on failure."""
    try:
        obj = json.loads(line.strip())
        return {
            't':           obj['t'],
            'phase':       obj['phase'],
            'cpu_sensor':  obj['cpu']['sensor'],
            'cpu_control': obj['cpu']['control'],
            'cpu_comms':   obj['cpu']['comms'],
            'cpu_logger':  obj['cpu']['logger'],
            'cpu_idle':    obj['cpu']['idle'],
            'latency_us':  obj['latency_us'],
            'response_us': obj['response_us'],
            'hwm_sensor':  obj['stack_hwm']['sensor'],
            'hwm_control': obj['stack_hwm']['control'],
            'hwm_comms':   obj['stack_hwm']['comms'],
            'hwm_logger':  obj['stack_hwm']['logger'],
        }
    except (json.JSONDecodeError, KeyError):
        return None

FIELDNAMES = [
    't', 'phase',
    'cpu_sensor', 'cpu_control', 'cpu_comms', 'cpu_logger', 'cpu_idle',
    'latency_us', 'response_us',
    'hwm_sensor', 'hwm_control', 'hwm_comms', 'hwm_logger',
]

def main(port: str):
    import serial
    os.makedirs(DATA_DIR, exist_ok=True)
    files = {
        'before': open(os.path.join(DATA_DIR, 'data_before.csv'), 'w', newline=''),
        'after':  open(os.path.join(DATA_DIR, 'data_after.csv'),  'w', newline=''),
    }
    writers = {p: csv.DictWriter(f, fieldnames=FIELDNAMES) for p, f in files.items()}
    for w in writers.values():
        w.writeheader()

    print(f"Collecting on {port}. Press USER button on board to toggle phase. Ctrl-C to stop.")
    ser = serial.Serial(port, 115200, timeout=2)
    frames = 0
    try:
        while True:
            raw = ser.readline().decode('utf-8', errors='ignore')
            row = parse_frame(raw)
            if row:
                phase = row['phase']
                if phase in writers:
                    writers[phase].writerow(row)
                    frames += 1
                    print(f"\r{frames} frames  phase={phase}  response_us={row['response_us']}   ", end='')
                else:
                    print(f"\nWARN: unknown phase {phase!r}, skipping.", flush=True)
    except KeyboardInterrupt:
        print(f"\nDone. {frames} frames collected.")
    finally:
        ser.close()
        for f in files.values():
            f.close()

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python collector.py COM3")
        sys.exit(1)
    main(sys.argv[1])
