# analyze_poc.py
"""
Análisis del PoC:
- Lee output/metrics.csv y output/events.csv
- Calcula resumen de métricas (published, delivered, latencia, throughput, conflictos, etc.)
- Genera y guarda gráficos en output/analysis/
- Guarda summary.json con el resumen
"""

import csv
import os
import json
from datetime import datetime

# Intentar usar pandas/matplotlib si están disponibles (mejor experiencia),
# pero funcionar con csv + matplotlib básico si pandas no está.
try:
    import pandas as pd
except Exception:
    pd = None

try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None

OUTPUT_DIR = "output"
ANALYSIS_DIR = os.path.join(OUTPUT_DIR, "analysis")
METRICS_CSV = os.path.join(OUTPUT_DIR, "metrics.csv")
EVENTS_CSV = os.path.join(OUTPUT_DIR, "events.csv")

os.makedirs(ANALYSIS_DIR, exist_ok=True)


def read_metrics_pure_csv(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)
    return rows


def read_events_pure_csv(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)
    return rows


def safe_float(x, default=None):
    try:
        if x is None or x == "" or str(x).lower() == "nan":
            return default
        return float(x)
    except Exception:
        return default


def analyze(metrics_path=METRICS_CSV, events_path=EVENTS_CSV):
    # Leer
    if pd:
        try:
            metrics_df = pd.read_csv(metrics_path)
        except Exception:
            metrics_df = None
        try:
            events_df = pd.read_csv(events_path)
        except Exception:
            events_df = None
    else:
        metrics_rows = read_metrics_pure_csv(metrics_path)
        events_rows = read_events_pure_csv(events_path)
        metrics_df = None
        events_df = None

    # Convertir a estructuras comunes si no hay pandas
    if metrics_df is None and pd and os.path.exists(metrics_path):
        # fallback: try pandas read again more safely
        try:
            metrics_df = pd.read_csv(metrics_path)
        except Exception:
            metrics_df = None

    if events_df is None and pd and os.path.exists(events_path):
        try:
            events_df = pd.read_csv(events_path)
        except Exception:
            events_df = None

    # If pandas available and loaded -> use it, else use pure-csv lists
    if pd and isinstance(metrics_df, pd.DataFrame):
        ticks = list(metrics_df["tick"].astype(int))
        feeding = list(metrics_df["feeding_count"].astype(float))
        mean_hunger = list(metrics_df["mean_hunger"].astype(float))
        conflicts = list(metrics_df["conflicts"].astype(float))
        msgs_pub_series = metrics_df.get("messages_published")
        msgs_del_series = metrics_df.get("messages_delivered")
        msgs_pub = list(msgs_pub_series.astype(float)) if msgs_pub_series is not None else None
        msgs_del = list(msgs_del_series.astype(float)) if msgs_del_series is not None else None
    else:
        # Use pure csv lists
        metrics_rows = read_metrics_pure_csv(metrics_path)
        ticks = [int(r["tick"]) for r in metrics_rows] if metrics_rows else []
        feeding = [int(r.get("feeding_count", 0) or 0) for r in metrics_rows] if metrics_rows else []
        mean_hunger = [safe_float(r.get("mean_hunger"), 0.0) for r in metrics_rows] if metrics_rows else []
        conflicts = [int(r.get("conflicts", 0) or 0) for r in metrics_rows] if metrics_rows else []
        msgs_pub = [int(r.get("messages_published", 0) or 0) for r in metrics_rows] if metrics_rows else []
        msgs_del = [int(r.get("messages_delivered", 0) or 0) for r in metrics_rows] if metrics_rows else []

    # Events
    if pd and isinstance(events_df, pd.DataFrame):
        events = events_df.to_dict(orient="records")
    else:
        events = read_events_pure_csv(events_path)

    # Resumen contable de eventos
    total_published = 0
    total_delivered = 0
    latencies = []
    events_per_tick = {}
    for e in events:
        et = (e.get("event_type") or e.get("event") or e.get("type") or "").strip()
        if et.lower() == "published":
            total_published += 1
        if et.lower() == "delivered":
            total_delivered += 1
        # latencia
        latency = safe_float(e.get("latency_ms") or e.get("latency") or None)
        if latency is not None:
            latencies.append(latency)
        # tick count
        tick_val = e.get("tick")
        try:
            if tick_val is None or tick_val == "":
                continue
            t = int(float(tick_val))
            events_per_tick[t] = events_per_tick.get(t, 0) + 1
        except Exception:
            pass

    # Métricas agregadas
    total_ticks = max(ticks) + 1 if ticks else (max(events_per_tick.keys()) + 1 if events_per_tick else 0)
    mean_hunger_overall = (sum(mean_hunger) / len(mean_hunger)) if mean_hunger else 0.0
    mean_feeding = (sum(feeding) / len(feeding)) if feeding else 0.0
    total_conflicts = sum(conflicts) if conflicts else 0
    avg_latency = (sum(latencies) / len(latencies)) if latencies else 0.0
    min_latency = min(latencies) if latencies else 0.0
    max_latency = max(latencies) if latencies else 0.0

    # Throughput: messages delivered per second / per tick (approx)
    # Using delivered events and total_ticks as proxy
    throughput_per_tick = (total_delivered / total_ticks) if total_ticks else 0.0

    summary = {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "ticks": total_ticks,
        "mean_hunger": round(mean_hunger_overall, 3),
        "mean_feeding_count": round(mean_feeding, 3),
        "total_conflicts": int(total_conflicts),
        "messages_published": int(total_published),
        "messages_delivered": int(total_delivered),
        "avg_latency_ms": round(avg_latency, 3),
        "min_latency_ms": round(min_latency, 3),
        "max_latency_ms": round(max_latency, 3),
        "throughput_per_tick": round(throughput_per_tick, 3),
    }

    # Guardar summary
    with open(os.path.join(ANALYSIS_DIR, "summary.json"), "w", encoding="utf-8") as fo:
        json.dump(summary, fo, indent=2)

    print("\n📊 --- RESUMEN MÉTRICAS ---")
    print(f"Ticks totales: {total_ticks}")
    print(f"Hambre promedio: {summary['mean_hunger']:.3f}")
    print(f"Agentes alimentándose promedio: {summary['mean_feeding_count']:.3f}")
    print(f"Conflictos totales: {summary['total_conflicts']}")
    print(f"Mensajes publicados: {summary['messages_published']}")
    print(f"Mensajes entregados: {summary['messages_delivered']}")
    print(f"Latencia promedio: {summary['avg_latency_ms']} ms")
    print(f"Latencia (min/max): {summary['min_latency_ms']} / {summary['max_latency_ms']} ms")
    print(f"Throughput (delivered/tick): {summary['throughput_per_tick']}")
    print(f"Resumen guardado en: {os.path.join(ANALYSIS_DIR, 'summary.json')}")

    # Graficar (si matplotlib está presente)
    if not plt:
        print("\n⚠️ matplotlib no está disponible: se saltan los gráficos (instala matplotlib para ver figuras).")
        return summary

    # Helper: safe plotting arrays
    def safe_arr(arr):
        return list(arr) if arr is not None else []

    # 1) Conflictos por tick (acumulado)
    if conflicts:
        cum_conflicts = []
        acc = 0
        for c in conflicts:
            acc += int(c)
            cum_conflicts.append(acc)
        plt.figure(figsize=(7, 5))
        plt.plot(safe_arr(ticks), cum_conflicts)
        plt.title("Conflictos por tick")
        plt.xlabel("Tick")
        plt.ylabel("Conflicts")
        plt.grid(True)
        p = os.path.join(ANALYSIS_DIR, "conflicts.png")
        plt.savefig(p, bbox_inches="tight")
        plt.close()

    # 2) Feeding count por tick
    if feeding:
        plt.figure(figsize=(7, 5))
        plt.plot(safe_arr(ticks), safe_arr(feeding))
        plt.title("Número de agentes alimentándose por tick")
        plt.xlabel("Tick")
        plt.ylabel("Feeding count")
        plt.grid(True)
        p = os.path.join(ANALYSIS_DIR, "feeding_count.png")
        plt.savefig(p, bbox_inches="tight")
        plt.close()

    # 3) Mean hunger por tick
    if mean_hunger:
        plt.figure(figsize=(7, 5))
        plt.plot(safe_arr(ticks), safe_arr(mean_hunger))
        plt.title("Evolución del hambre promedio")
        plt.xlabel("Tick")
        plt.ylabel("Mean hunger")
        plt.grid(True)
        p = os.path.join(ANALYSIS_DIR, "mean_hunger.png")
        plt.savefig(p, bbox_inches="tight")
        plt.close()

    # 4) Events per tick (bar) - si hay datos
    if events_per_tick:
        ticks_list = sorted(events_per_tick.keys())
        counts = [events_per_tick[t] for t in ticks_list]
        plt.figure(figsize=(7, 4))
        plt.bar(ticks_list, counts)
        plt.title("Eventos por tick")
        plt.xlabel("Tick")
        plt.ylabel("Eventos")
        plt.grid(True)
        p = os.path.join(ANALYSIS_DIR, "events_per_tick.png")
        plt.savefig(p, bbox_inches="tight")
        plt.close()

    # 5) Latency histogram (si latencias disponibles)
    if latencies:
        plt.figure(figsize=(7, 5))
        plt.hist(latencies, bins=40)
        plt.title("Distribución de latencias (ms)")
        plt.xlabel("Latency (ms)")
        plt.ylabel("Frecuencia")
        plt.grid(True)
        p = os.path.join(ANALYSIS_DIR, "latency_hist.png")
        plt.savefig(p, bbox_inches="tight")
        plt.close()

    print(f"✅ Gráficos guardados en: {ANALYSIS_DIR}")
    return summary


if __name__ == "__main__":
    summary = analyze()
