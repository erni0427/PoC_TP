import random
import psutil
from broker import Broker
from agents import PigAgent, DominantPig, SubordinatePig, FeederAgent

class Simulation:
    """
    Simula el entorno multiagente.
    Puede ejecutar:
      - un modo homogéneo (todos iguales)
      - un modo heterogéneo con dominantes, neutros y subordinados
    """

    def __init__(self, num_agents=10, width=10, height=10, comm_interval=1.0, hetero_demo_counts=None):
        self.broker = Broker(latency_mean_ms=300, latency_std_ms=100, reliability=0.97)
        self.width = width
        self.height = height
        self.comm_interval = comm_interval
        self.ticks = 0
        self.agents = []

        if hetero_demo_counts:
            n_dom, n_neu, n_sub = hetero_demo_counts
            idx = 1
            for _ in range(n_dom):
                a = PigAgent(agent_id=f"pig_{idx}", broker=self.broker,
                             x=random.randint(0, width-1), y=random.randint(0, height-1),
                             role="dominant")
                self.agents.append(a)
                self.broker.subscribe(a, "feed_status")
                idx += 1
            for _ in range(n_neu):
                a = PigAgent(agent_id=f"pig_{idx}", broker=self.broker,
                             x=random.randint(0, width-1), y=random.randint(0, height-1),
                             role="neutral")
                self.agents.append(a)
                self.broker.subscribe(a, "feed_status")
                idx += 1
            for _ in range(n_sub):
                a = PigAgent(agent_id=f"pig_{idx}", broker=self.broker,
                             x=random.randint(0, width-1), y=random.randint(0, height-1),
                             role="subordinate")
                self.agents.append(a)
                self.broker.subscribe(a, "feed_status")
                idx += 1
        else:
            for i in range(num_agents):
                a = PigAgent(agent_id=f"pig_{i+1}", broker=self.broker,
                             x=random.randint(0, width-1), y=random.randint(0, height-1),
                             role="neutral")
                self.agents.append(a)
                self.broker.subscribe(a, "feed_status")

        self.event_log = []

    def step(self):
        """Ejecuta un tick de simulación."""
        self.broker.advance_to_tick(self.ticks)

        for agent in self.agents:
            try:
                agent.step(self.ticks, self.comm_interval)
            except TypeError:
                agent.step(tick=self.ticks, comm_interval=self.comm_interval)

        events = self.broker.pop_message_log()
        self.event_log = events
        self.ticks += 1

    def get_event_log(self):
        logs = list(self.event_log)
        self.event_log = []
        return logs

    def get_metrics(self):
        feeding_count = sum(1 for a in self.agents if getattr(a, "is_feeding", False))
        mean_hunger = sum(getattr(a, "hunger", 0.0) for a in self.agents) / max(1, len(self.agents))
        conflicts = sum(getattr(a, "conflicts", 0) for a in self.agents)

        published = [e for e in self.event_log if e.get("event_type") == "published"]
        delivered = [e for e in self.event_log if e.get("event_type") == "delivered"]

        messages_published = len(published)
        messages_delivered = len(delivered)
        expected_total = sum(e.get("expected_recipients", 0) for e in published)
        lost_messages = max(0, expected_total - messages_delivered)

        avg_latency = (
            sum(e.get("latency_ms", 0) for e in delivered) / messages_delivered
            if messages_delivered > 0 else 0.0
        )

        cpu_percent = psutil.cpu_percent(interval=None)
        mem_mb = psutil.virtual_memory().used / (1024 * 1024)

        return {
            "feeding_count": feeding_count,
            "mean_hunger": round(mean_hunger, 4),
            "conflicts": conflicts,
            "messages_published": messages_published,
            "messages_delivered": messages_delivered,
            "expected_recipients": expected_total,
            "lost_messages": lost_messages,
            "avg_latency_ms": round(avg_latency, 3),
            "cpu_percent": cpu_percent,
            "mem_mb": mem_mb
        }
