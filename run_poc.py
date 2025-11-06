import argparse
import os
import random
import numpy as np
import time
import csv
from datetime import datetime
from simulation import Simulation

parser = argparse.ArgumentParser(description="Run Proof of Concept simulation")
parser.add_argument("--seed", type=int, default=123, help="Semilla aleatoria para reproducibilidad")
parser.add_argument("--output", type=str, default="output", help="Carpeta de salida de resultados")
parser.add_argument("--fast-comm", action="store_true", help="Modo de comunicación rápida (mayor frecuencia de mensajes)")
parser.add_argument("--many-agents", action="store_true", help="Modo con alta densidad de agentes para generar más conflictos")
parser.add_argument("--hetero-demo", action="store_true", help="Ejecutar demo heterogeneo (3 agentes: Dominant/Neutral/Subordinate)")

args = parser.parse_args()

# Setup output folder
os.makedirs(args.output, exist_ok=True)
print(f"📂 Resultados se guardarán en: {args.output}")

# seeds
random.seed(args.seed)
np.random.seed(args.seed)
print(f"🔢 Usando semilla: {args.seed}")

# simulation params
N = 30
width = 20
height = 20
if args.many_agents:
    N = 35

COMM_INTERVAL = 0.3 if args.fast_comm else 1.0
TOTAL_TICKS = 500

# sim = Simulation(num_agents=N, width=width, height=height, comm_interval=COMM_INTERVAL, hetero_demo=args.hetero_demo)
if args.hetero_demo:
    sim = Simulation(num_agents=30, width=width, height=height, comm_interval=COMM_INTERVAL, hetero_demo_counts=(10,10,10))
else:
    sim = Simulation(num_agents=N, width=width, height=height, comm_interval=COMM_INTERVAL)

print(f"Running simulation: N={N}, grid={width}x{height}, ticks={TOTAL_TICKS}")
print(f"Mode: {'FAST COMM' if args.fast_comm else 'NORMAL'}, many_agents={args.many_agents}, hetero_demo={args.hetero_demo}")

events_path = os.path.join(args.output, "events.csv")
metrics_path = os.path.join(args.output, "metrics.csv")

with open(events_path, "w", newline="") as fev, open(metrics_path, "w", newline="") as fmet:
    event_writer = csv.DictWriter(fev, fieldnames=[
        "tick", "timestamp_iso", "event_type", "msg_id", "origin", "recipient",
        "latency_ms", "msg_type", "extra", "expected_recipients", "published_ts", "delivered_ts"
    ])
    metrics_writer = csv.DictWriter(fmet, fieldnames=[
        "tick", "feeding_count", "mean_hunger", "conflicts",
        "messages_published", "messages_delivered", "expected_recipients", "lost_messages",
        "avg_latency_ms", "cpu_percent", "mem_mb"
    ])
    event_writer.writeheader()
    metrics_writer.writeheader()

    for t in range(TOTAL_TICKS):
        tick_start = time.time()
        sim.step()

        # get events produced this tick
        events = sim.get_event_log()
        for e in events:
            out = {
                "tick": t,
                "timestamp_iso": datetime.utcnow().isoformat(),
                "event_type": e.get("event_type"),
                "msg_id": e.get("msg_id"),
                "origin": e.get("origin"),
                "recipient": e.get("recipient"),
                "latency_ms": e.get("latency_ms"),
                "msg_type": e.get("msg_type"),
                "extra": e.get("extra"),
                "expected_recipients": e.get("expected_recipients", ""),
                "published_ts": e.get("published_ts", ""),
                "delivered_ts": e.get("delivered_ts", "")
            }
            event_writer.writerow(out)

        # metrics
        metrics = sim.get_metrics()
        metrics["tick"] = t
        metrics_writer.writerow(metrics)

        if t % 20 == 0:
            print(f"t={t} MeanHunger={metrics['mean_hunger']:.3f} Feeding={metrics['feeding_count']} "
                  f"Conflicts={metrics['conflicts']} msgs_pub={metrics['messages_published']} msgs_del={metrics['messages_delivered']}")

print("Done.")
print(f"Outputs written to '{args.output}' (events.csv, metrics.csv).")
