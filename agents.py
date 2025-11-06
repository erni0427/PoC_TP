
import uuid
import random
import time


class PigAgent:
    """
    Clase base para agentes (cerdos) con roles explícitos:
    - Dominant: más influyente y con más probabilidad de alimentarse.
    - Neutral: comportamiento medio.
    - Subordinate: menos influyente, evita conflictos.
    """

    def __init__(self, agent_id, broker, x, y, role="neutral"):
        self.id = agent_id
        self.broker = broker
        self.x = x
        self.y = y
        self.role = role  # 'dominant' | 'neutral' | 'subordinate'

        # Configurar comportamiento según rol
        if role == "dominant":
            self.influence_weight = 1.3
            self.threshold = 0.55
            self.comm_prob = 0.9
        elif role == "subordinate":
            self.influence_weight = 0.8
            self.threshold = 0.65
            self.comm_prob = 0.4
        else:  # neutral
            self.influence_weight = 1.0
            self.threshold = 0.6
            self.comm_prob = 0.7

        self.hunger = random.uniform(0.3, 0.6)
        self.is_feeding = False
        self.last_comm_time = 0.0
        self.conflicts = 0

    # -------------------------------------------------
    # Ciclo de vida del agente
    # -------------------------------------------------
    def step(self, tick, comm_interval):
        """Ejecuta un paso de la simulación para el agente."""
        # Aumenta el hambre con el tiempo
        self.hunger = min(1.0, self.hunger + random.uniform(0.005, 0.015))

        # Decide si alimentarse
        if self.hunger > self.threshold and random.random() < 0.4 * self.influence_weight:
            self.try_feed()
        else:
            self.is_feeding = False

        # Comunicar su estado cada cierto tiempo
        now = time.time()
        if now - self.last_comm_time >= comm_interval:
            if random.random() < self.comm_prob:
                self.broadcast_status(tick)
            self.last_comm_time = now

    def try_feed(self):
        """Decisión de alimentación, considerando el rol y conflictos potenciales."""
        others = [a for a in self.broker.subscribers.get("feed_status", []) if a != self]
        feeders = [a for a in others if getattr(a, "is_feeding", False)]

        if not feeders:
            self.is_feeding = True
        else:
            if self.role == "dominant":
                # Dominante puede desplazar subordinados
                for a in feeders:
                    if getattr(a, "role", "") == "subordinate":
                        a.is_feeding = False
                        a.conflicts += 1
                self.is_feeding = True
            elif self.role == "subordinate":
                # Subordinado evita conflicto
                self.is_feeding = False
            else:
                # Neutral compite con cierta probabilidad
                if random.random() < 0.5:
                    self.is_feeding = True
                else:
                    self.conflicts += 1
                    self.is_feeding = False

        if self.is_feeding:
            self.hunger = max(0.0, self.hunger - 0.2)

    # -------------------------------------------------
    # Comunicación con el broker
    # -------------------------------------------------
    def broadcast_status(self, tick):
        """Envía el estado actual al canal 'feed_status'."""
        payload = {
            "tick": tick,
            "id": self.id,
            "role": self.role,
            "hunger": round(self.hunger, 3),
            "feeding": self.is_feeding,
            "conflicts": self.conflicts,
        }

        msg = {
            "msg_id": str(uuid.uuid4()),
            "type": "feed_status",
            "origin": self.id,
            "origin_agent": self,
            "payload": payload,
            "published_ts": time.time(),
            "published_tick": tick,
        }

        self.broker.publish(origin=self, msg_dict=msg)

    def receive_message(self, msg_id, origin, msg_type, payload):
        """Reacciona a los mensajes recibidos."""
        if msg_type != "feed_status" or payload.get("id") == self.id:
            return

        # Si ambos comen al mismo tiempo => posible conflicto
        if payload.get("feeding") and self.is_feeding:
            self.conflicts += 1

        # Subordinados se inhiben si un dominante está alimentándose
        if payload.get("role") == "dominant" and self.role == "subordinate" and payload.get("feeding"):
            if random.random() < 0.5:
                self.is_feeding = False

        # Ligera influencia social: si otro come, aumenta hambre propia
        if payload.get("feeding"):
            self.hunger = min(1.0, self.hunger + 0.02 * self.influence_weight)

    # -------------------------------------------------
    # Estado y métricas
    # -------------------------------------------------
    def get_state(self):
        return {
            "id": self.id,
            "role": self.role,
            "hunger": self.hunger,
            "feeding": self.is_feeding,
            "conflicts": self.conflicts,
        }


# -------------------------------------------------
# Clases derivadas (roles explícitos)
# -------------------------------------------------
class DominantPig(PigAgent):
    def __init__(self, agent_id, broker, x=0, y=0):
        super().__init__(agent_id, broker, x, y, role="dominant")


class SubordinatePig(PigAgent):
    def __init__(self, agent_id, broker, x=0, y=0):
        super().__init__(agent_id, broker, x, y, role="subordinate")


class FeederAgent:
    """
    Representa un comedero fijo que limita la cantidad de animales alimentándose.
    """
    def __init__(self, agent_id, broker, x=0, y=0, capacity=3):
        self.id = agent_id
        self.broker = broker
        self.x = x
        self.y = y
        self.capacity = capacity
        self.occupied = 0

    def receive_message(self, msg_id, origin, msg_type, payload):
        """Responde a pedidos de alimentación."""
        if msg_type == "feed_request":
            accepted = False
            if self.occupied < self.capacity:
                self.occupied += 1
                accepted = True
            ack_payload = {"accepted": accepted, "feeder_id": self.id}
            self.broker.publish(self, "feed_ack", ack_payload, current_tick=payload.get("tick", 0))

    def step(self, tick, comm_interval):
        """Libera capacidad de forma gradual."""
        if self.occupied > 0 and random.random() < 0.05:
            self.occupied -= 1

    def get_state(self):
        return {
            "id": self.id,
            "feeder": True,
            "capacity": self.capacity,
            "occupied": self.occupied,
        }
