
import time
import random
import uuid

class Broker:
    """
    Broker simple con:
     - Suscripciones por tipo de mensaje.
     - Publish flexible: acepta (origin, msg_type, payload) o (msg_dict).
     - Entregas con latencia simulada y confiabilidad.
     - Deduplicación por msg_id y TTL.
    """

    def __init__(self, latency_mean_ms=300.0, latency_std_ms=50.0, reliability=0.98,
                 tick_duration_ms=100, dedup_ttl_ticks=200):
        self.subscribers = {}  # { msg_type: [agent, ...] }
        self.latency_mean_ms = latency_mean_ms
        self.latency_std_ms = latency_std_ms
        self.reliability = reliability
        self.tick_duration_ms = tick_duration_ms
        self.dedup_ttl_ticks = dedup_ttl_ticks

        self.message_log = []
        self.pending_deliveries = []
        self.seen_msg_ids = {}
        self.current_tick = 0

    # ---------------------------
    # Subscription
    # ---------------------------
    def subscribe(self, agent, msg_type):
        if msg_type not in self.subscribers:
            self.subscribers[msg_type] = []
        if agent not in self.subscribers[msg_type]:
            self.subscribers[msg_type].append(agent)

    def unsubscribe(self, agent, msg_type):
        if msg_type in self.subscribers and agent in self.subscribers[msg_type]:
            self.subscribers[msg_type].remove(agent)

    # ---------------------------
    # Publish API
    # ---------------------------
    def publish(self, origin, msg_type=None, payload=None, current_tick=None, msg_dict=None):
        """
        Publicación flexible:
         - publish(origin, msg_type, payload, current_tick=...)
         - publish(origin, msg_dict=msg) donde msg contiene msg_id, type, origin_agent, payload, etc.
        """
        if msg_dict is None:
            # construir mensaje básico
            msg_id = str(uuid.uuid4())
            msg_dict = {
                "msg_id": msg_id,
                "type": msg_type,
                "origin_agent": origin,
                "origin": getattr(origin, "id", str(origin)),
                "payload": payload or {},
                "published_ts": time.time(),
                "published_tick": current_tick or self.current_tick,
            }
        else:
            msg_dict.setdefault("msg_id", str(uuid.uuid4()))
            msg_dict.setdefault("published_ts", time.time())
            msg_dict.setdefault("published_tick", current_tick or self.current_tick)
            msg_type = msg_dict["type"]

        # deduplicación
        if self._is_seen(msg_dict["msg_id"]):
            self.message_log.append({
                "event_type": "duplicate_ignored",
                "msg_id": msg_dict["msg_id"],
                "origin": msg_dict["origin"],
                "recipient": "BROKER",
                "latency_ms": None,
                "msg_type": msg_type,
                "extra": "duplicate message ignored"
            })
            return []

        self._mark_seen(msg_dict["msg_id"], msg_dict["published_tick"])

        # registrar evento publicado
        recipients = list(self.subscribers.get(msg_type, []))
        expected_recipients = len(recipients)
        pub_event = {
            "event_type": "published",
            "msg_id": msg_dict["msg_id"],
            "origin": msg_dict["origin"],
            "recipient": "ALL",
            "msg_type": msg_type,
            "extra": str(msg_dict.get("payload", {})),
            "expected_recipients": expected_recipients,
            "published_ts": msg_dict["published_ts"],
            "published_tick": msg_dict["published_tick"],
        }
        self.message_log.append(pub_event)

        # programar entregas
        for r in recipients:
            if random.random() > self.reliability:
                continue
            latency_ms = max(0.0, random.gauss(self.latency_mean_ms, self.latency_std_ms))
            latency_ticks = max(0, int(round(latency_ms / float(self.tick_duration_ms))))
            deliver_at = msg_dict["published_tick"] + latency_ticks

            self.pending_deliveries.append({
                "deliver_at_tick": deliver_at,
                "recipient": r,
                "msg_id": msg_dict["msg_id"],
                "origin": msg_dict["origin_agent"],
                "msg_type": msg_type,
                "payload": msg_dict["payload"],
                "latency_ms_sampled": latency_ms,
                "published_ts": msg_dict["published_ts"],
                "published_tick": msg_dict["published_tick"],
            })

        return [pub_event]

    # ---------------------------
    # Delivery (cada tick)
    # ---------------------------
    def advance_to_tick(self, tick):
        self.current_tick = int(tick)
        self._cleanup_seen(self.current_tick)

        due = [p for p in self.pending_deliveries if p["deliver_at_tick"] <= self.current_tick]
        self.pending_deliveries = [p for p in self.pending_deliveries if p["deliver_at_tick"] > self.current_tick]

        for p in due:
            recipient = p["recipient"]
            try:
                recipient.receive_message(p["msg_id"], p["origin"], p["msg_type"], p["payload"])
            except Exception:
                continue

            delivered_ts = time.time()
            latency_ms = (delivered_ts - p["published_ts"]) * 1000.0
            self.message_log.append({
                "event_type": "delivered",
                "msg_id": p["msg_id"],
                "origin": getattr(p["origin"], "id", str(p["origin"])),
                "recipient": getattr(recipient, "id", str(recipient)),
                "latency_ms": round(latency_ms, 3),
                "msg_type": p["msg_type"],
                "published_tick": p["published_tick"],
                "delivered_tick": self.current_tick,
            })

    # ---------------------------
    # Dedup helpers
    # ---------------------------
    def _is_seen(self, msg_id):
        expire = self.seen_msg_ids.get(msg_id)
        return expire is not None and expire >= self.current_tick

    def _mark_seen(self, msg_id, base_tick):
        self.seen_msg_ids[msg_id] = base_tick + int(self.dedup_ttl_ticks)

    def _cleanup_seen(self, cur_tick):
        remove = [k for k, v in self.seen_msg_ids.items() if v < cur_tick]
        for k in remove:
            del self.seen_msg_ids[k]

    # ---------------------------
    # Utilidades
    # ---------------------------
    def pop_message_log(self):
        logs = list(self.message_log)
        self.message_log = []
        return logs
