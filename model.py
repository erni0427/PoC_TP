# model.py
import random
import csv
import os
from agents import PigAgent, Feeder
from broker import MessageBroker

class Simulation:
    def __init__(self, N=20, width=20, height=20, seed=1, params=None, out_dir="output"):
        random.seed(seed)
        self.seed = seed
        self.time = 0
        self.width = width
        self.height = height
        self.N = N
        self.params = params or {}
        # default params (tuneable)
        self.params.setdefault("hunger_rate", 0.01)
        self.params.setdefault("feeding_duration", 8)
        self.params.setdefault("alpha", 2.0)
        self.params.setdefault("p_fight_base", 0.2)
        self.params.setdefault("dominance_delta", 0.05)

        self.out_dir = out_dir
        os.makedirs(self.out_dir, exist_ok=True)

        # broker
        self.broker = MessageBroker(events_path=os.path.join(self.out_dir, "events.csv"), model=self)

        # feeders placed horizontally in middle row
        mid_y = self.height // 2
        positions = [
            (self.width // 4, mid_y),
            (self.width // 2, mid_y),
            (3 * self.width // 4, mid_y)
        ]
        self.feeders = []
        for i, pos in enumerate(positions):
            f = Feeder(unique_id=f"feeder_{i}", pos=pos, capacity=2, idx=i+1)
            self.feeders.append(f)

        # pigs
        self.pigs = []
        for i in range(self.N):
            x = random.randrange(self.width)
            y = random.randrange(self.height)
            pig = PigAgent(unique_id=f"pig_{i}", model=self, pos=(x,y), dominance=random.random(), threshold=0.6)
            self.pigs.append(pig)

        # prepare metrics CSV
        self.metrics_path = os.path.join(self.out_dir, "metrics.csv")
        with open(self.metrics_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["tick", "feeding_count", "mean_hunger", "conflicts", "messages_published", "messages_delivered", "avg_latency_ms"])

        # counters
        self.conflicts = 0

    def step(self):
        # random activation order
        order = list(self.pigs)
        random.shuffle(order)
        # step pigs
        for p in order:
            p.step()
        # collect metrics
        feeding_count = sum(1 for f in self.feeders for _ in f.occupants)
        mean_hunger = sum(p.hunger for p in self.pigs) / max(1, len(self.pigs))
        bm = getattr(self, "broker_metrics", {"messages_published":0, "messages_delivered":0, "avg_latency_ms":0.0})
        with open(self.metrics_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([self.time, feeding_count, mean_hunger, self.conflicts, bm.get("messages_published",0), bm.get("messages_delivered",0), round(bm.get("avg_latency_ms",0.0),3)])
        self.time += 1

    def run(self, ticks=500, verbose=True, print_every=20):
        if verbose:
            print(f"Running simulation: N={self.N}, grid={self.width}x{self.height}, ticks={ticks}")
        for t in range(ticks):
            self.step()
            if verbose and (t % print_every == 0):
                bm = getattr(self, "broker_metrics", {})
                print(f"t={t} MeanHunger={round(sum(p.hunger for p in self.pigs)/len(self.pigs),3)} Feeding={sum(1 for f in self.feeders for _ in f.occupants)} Conflicts={self.conflicts} msgs_pub={bm.get('messages_published',0)} msgs_del={bm.get('messages_delivered',0)}")
        if verbose:
            print("Done.")
