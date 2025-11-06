import csv
import os
import threading
import time
import json

class Aggregator:
    """Registra eventos (events.csv) y métricas por tick (metrics.csv)."""
    def __init__(self, out_dir='output'):
        os.makedirs(out_dir, exist_ok=True)
        self.events_path = os.path.join(out_dir, 'events.csv')
        self.metrics_path = os.path.join(out_dir, 'metrics.csv')
        self.lock = threading.Lock()
        # initialize files with headers
        with open(self.events_path, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['tick','timestamp_iso','event_type','msg_id','origin','recipient','latency_ms','msg_type','extra'])
        with open(self.metrics_path, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['tick','feeding_count','mean_hunger','conflicts','messages_published','messages_delivered','avg_latency_ms','cpu_percent','mem_mb'])

    def record_event(self, tick, event_type, msg_id, origin, recipient, latency_ms, msg_type, extra=None):
        # allow tick=None (PoC convenience)
        tick_val = tick if tick is not None else ''
        row = [tick_val, time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime()), event_type, msg_id, origin, recipient or '', latency_ms or '', msg_type or '', json.dumps(extra or {})]
        with self.lock:
            with open(self.events_path, 'a', newline='', encoding='utf-8') as f:
                w = csv.writer(f)
                w.writerow(row)

    def record_metrics(self, tick, feeding_count, mean_hunger, conflicts, messages_published, messages_delivered, avg_latency_ms, cpu_percent, mem_mb):
        row = [tick, feeding_count, mean_hunger, conflicts, messages_published, messages_delivered, avg_latency_ms, cpu_percent, mem_mb]
        with self.lock:
            with open(self.metrics_path, 'a', newline='', encoding='utf-8') as f:
                w = csv.writer(f)
                w.writerow(row)
