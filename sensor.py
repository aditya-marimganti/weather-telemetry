import argparse
import random
import socket
import threading
import time
import uuid
from collections import deque

from cryptography.fernet import InvalidToken

from common import (DEFAULT_HOST, DEFAULT_PORT, KEY_FILE, decrypt, encrypt,
                    load_cipher, log, recv_msg, send_msg)

ACK_TIMEOUT = 5
MAX_PENDING = 1000


class WeatherSensor:
    def __init__(self, sensor_id, cipher, args, test=None):
        self.sensor_id = sensor_id
        self.cipher = cipher
        self.address = (args.host, args.port)
        self.interval = args.interval
        self.test = test
        self.pending = deque(maxlen=MAX_PENDING)
        self.sock = None

    def make_reading(self):
        reading = {
            "id": str(uuid.uuid4()),
            "sensor": self.sensor_id,
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "temp_c": round(random.uniform(20, 40), 1),
            "humidity": round(random.uniform(30, 90), 1),
            "pressure_hpa": round(random.uniform(995, 1025), 1),
            "wind_kmh": round(random.uniform(0, 50), 1),
        }
        if self.test == "faulty":
            reading["temp_c"] = 500.0
        elif self.test == "storm":
            reading["wind_kmh"] = 95.0
        self.test = None
        return reading

    def connect(self):
        if self.sock is None:
            self.sock = socket.create_connection(self.address,
                                                 timeout=ACK_TIMEOUT)
            log(f"{self.sensor_id} connected")

    def disconnect(self):
        if self.sock:
            self.sock.close()
        self.sock = None

    def send_pending(self):
        while self.pending:
            reading = self.pending[0]
            send_msg(self.sock, encrypt(self.cipher, reading))

            ack = decrypt(self.cipher, recv_msg(self.sock))
            if ack.get("id") != reading["id"] or "status" not in ack:
                raise ConnectionError("ACK does not match the reading")

            self.pending.popleft()
            log(f"{self.sensor_id} ACK {ack['status']} "
                f"(reading from {reading['time'][-8:]})")

    def run(self):
        while True:
            self.pending.append(self.make_reading())
            try:
                self.connect()
                self.send_pending()
            except (OSError, InvalidToken, ValueError) as e:
                self.disconnect()
                log(f"{self.sensor_id} FAILED: {e or 'invalid ACK'} | "
                    f"{len(self.pending)} reading(s) waiting")
            time.sleep(self.interval)


def main():
    parser = argparse.ArgumentParser(description="Simulated weather sensors")
    parser.add_argument("--host", default=DEFAULT_HOST,
                        help="IP address of the server")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--key", default=KEY_FILE)
    parser.add_argument("--sensors", type=int, default=3)
    parser.add_argument("--interval", type=float, default=5,
                        help="seconds between readings (keep below 60)")
    parser.add_argument("--test", choices=["faulty", "storm"],
                        help="demo: change the first reading of WS-01")
    args = parser.parse_args()

    try:
        cipher = load_cipher(args.key)
    except FileNotFoundError:
        print(f"{args.key} not found. Run: python generate_key.py")
        return

    for number in range(1, args.sensors + 1):
        sensor = WeatherSensor(f"WS-{number:02d}", cipher, args,
                               test=args.test if number == 1 else None)
        threading.Thread(target=sensor.run, daemon=True).start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log("Sensors stopped")


if __name__ == "__main__":
    main()
