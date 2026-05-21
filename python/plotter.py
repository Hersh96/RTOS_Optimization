# python/plotter.py
import csv, os, statistics
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

DATA_DIR   = os.path.join(os.path.dirname(__file__), 'data')
CHARTS_DIR = os.path.join(os.path.dirname(__file__), 'charts')
BLUE  = '#2196F3'
GREEN = '#4CAF50'

def load_csv(source):
    if isinstance(source, str):
        with open(source, newline='') as f:
            return list(csv.DictReader(f))
    return list(csv.DictReader(source))

def compute_cpu_means(rows):
    tasks = ['sensor', 'control', 'comms', 'logger', 'idle']
    return {t: statistics.mean(float(r[f'cpu_{t}']) for r in rows) for t in tasks}

def compute_stack_means(rows):
    tasks = ['sensor', 'control', 'comms', 'logger']
    return {t: statistics.mean(float(r[f'hwm_{t}']) for r in rows) for t in tasks}

def chart_cpu_utilization(before_rows, after_rows, out_path):
    tasks  = ['sensor', 'control', 'comms', 'logger', 'idle']
    labels = [t.capitalize() for t in tasks]
    b_vals = [compute_cpu_means(before_rows)[t] for t in tasks]
    a_vals = [compute_cpu_means(after_rows)[t]  for t in tasks]
    x = range(len(tasks))
    fig, ax = plt.subplots(figsize=(9, 5))
    bars_b = ax.bar([i - 0.2 for i in x], b_vals, 0.4, label='Before', color=BLUE)
    bars_a = ax.bar([i + 0.2 for i in x], a_vals, 0.4, label='After',  color=GREEN)
    ax.set_title('CPU Utilization per Task — Before vs After Optimization')
    ax.set_ylabel('CPU Usage (%)')
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 100)
    ax.legend()
    ax.bar_label(bars_b, fmt='%.0f%%', padding=2, fontsize=8)
    ax.bar_label(bars_a, fmt='%.0f%%', padding=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {out_path}")

def chart_response_time(before_rows, after_rows, out_path):
    def series(rows):
        return ([float(r['t']) / 1000.0 for r in rows],
                [float(r['response_us']) / 1000.0 for r in rows])
    bt, bv = series(before_rows)
    at, av = series(after_rows)
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(bt, bv, color=BLUE,  alpha=0.8, label='Before', linewidth=1.2)
    ax.plot(at, av, color=GREEN, alpha=0.8, label='After',  linewidth=1.2)
    ax.set_title('ControlTask Response Time — Before vs After (Priority Inversion Fix)')
    ax.set_xlabel('Uptime (s)')
    ax.set_ylabel('Response Time (ms)')
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {out_path}")

def chart_latency_histogram(before_rows, after_rows, out_path):
    b_vals = [float(r['latency_us']) for r in before_rows if float(r['latency_us']) > 0]
    a_vals = [float(r['latency_us']) for r in after_rows  if float(r['latency_us']) > 0]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(b_vals, bins=20, alpha=0.6, color=BLUE,  label='Before (1000 Hz tick)')
    ax.hist(a_vals, bins=20, alpha=0.6, color=GREEN, label='After (500 Hz tick)')
    ax.set_title('Context Switch Latency Distribution — Before vs After Tick Rate Tuning')
    ax.set_xlabel('Latency (µs)')
    ax.set_ylabel('Count')
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {out_path}")

def chart_stack_watermarks(before_rows, allocated_words, out_path):
    tasks  = ['sensor', 'control', 'comms', 'logger']
    labels = [t.capitalize() for t in tasks]
    alloc  = [w * 4 for w in allocated_words]   # words → bytes
    means  = compute_stack_means(before_rows)
    # hwm is minimum free bytes; peak used = allocated - free
    peak_used = [alloc[i] - means[tasks[i]] for i in range(len(tasks))]
    x = list(range(len(tasks)))
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(x, alloc,     label='Allocated',  color='#9E9E9E', alpha=0.7, zorder=1)
    ax.bar(x, peak_used, label='Peak Used',  color=BLUE,      alpha=0.9, zorder=2)
    ax.set_title('Task Stack Usage — Allocated vs Peak Used (Before Right-Sizing)')
    ax.set_ylabel('Bytes')
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {out_path}")

def main():
    before_path = os.path.join(DATA_DIR, 'data_before.csv')
    after_path  = os.path.join(DATA_DIR, 'data_after.csv')
    if not os.path.exists(before_path) or not os.path.exists(after_path):
        print("ERROR: run collector.py first to generate data_before.csv and data_after.csv")
        return
    os.makedirs(CHARTS_DIR, exist_ok=True)
    before_rows = load_csv(before_path)
    after_rows  = load_csv(after_path)
    print(f"Loaded {len(before_rows)} before rows, {len(after_rows)} after rows.")
    if not before_rows or not after_rows:
        print("ERROR: one or both CSVs is empty — collect more data and re-run.")
        return

    # Update allocated_words after Task 14 right-sizing (sensor, control, comms, logger)
    allocated_words = [256, 256, 256, 512]

    chart_cpu_utilization(before_rows, after_rows,
                          os.path.join(CHARTS_DIR, '1_cpu_utilization.png'))
    chart_response_time(before_rows, after_rows,
                        os.path.join(CHARTS_DIR, '2_response_time.png'))
    chart_latency_histogram(before_rows, after_rows,
                            os.path.join(CHARTS_DIR, '3_latency_histogram.png'))
    chart_stack_watermarks(before_rows, allocated_words,
                           os.path.join(CHARTS_DIR, '4_stack_watermarks.png'))
    print(f"\nAll 4 charts saved to {CHARTS_DIR}/")

if __name__ == '__main__':
    main()
