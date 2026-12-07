import argparse
import csv
import os
import socket
import threading
from collections import Counter

from cryptography.fernet import InvalidToken

from common import (DEFAULT_HOST, DEFAULT_PORT, KEY_FILE, decrypt, encrypt,
                    load_cipher, log, recv_msg, send_msg)

CSV_FILE = "readings.csv"
FIELDS = ["id", "sensor", "time", "temp_c", "humidity",
          "pressure_hpa", "wind_kmh", "status"]

VALID_RANGES = {
    "temp_c": (-40, 60),
    "humidity": (0, 100),
    "pressure_hpa": (870, 1085),
    "wind_kmh": (0, 400),
}
WIND_ALERT_KMH = 60


class WeatherServer:
    def __init__(self, cipher, drop_ack=False):
        self.cipher = cipher
        self.drop_ack = drop_ack
        self.lock = threading.Lock()
        self.stats = Counter()
        self.seen_ids = self.load_seen_ids()

    def load_seen_ids(self):
        if not os.path.exists(CSV_FILE):
            return set()
        with open(CSV_FILE, newline="") as f:
            return {row["id"] for row in csv.DictReader(f)}

    def save(self, reading, status):
        is_new_file = not os.path.exists(CSV_FILE)
        with open(CSV_FILE, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            if is_new_file:
                writer.writeheader()
            writer.writerow({**reading, "status": status})

    def process(self, reading):
        with self.lock:
            status = "OK"
            if reading["id"] in self.seen_ids:
                status = "DUPLICATE"
            elif not all(low <= reading[field] <= high
                         for field, (low, high) in VALID_RANGES.items()):
                status = "REJECTED"
            elif reading["wind_kmh"] > WIND_ALERT_KMH:
                status = "ALERT"

            if status in ("OK", "ALERT"):
                self.save(reading, status)
                self.seen_ids.add(reading["id"])
            self.stats[status] += 1
            return status

    def should_drop_ack(self):
        with self.lock:
            drop, self.drop_ack = self.drop_ack, False
            return drop

    def handle_client(self, conn, addr):
        name = f"{addr[0]}:{addr[1]}"
        log(f"CONNECTED    {name}")
        try:
            with conn:
                conn.settimeout(60)
                while True:
                    token = recv_msg(conn)
                    reading = decrypt(self.cipher, token)
                    status = self.process(reading)

                    log(f"{reading['sensor']} {status}\n"
                        f"    encrypted : {token[:50].decode()}...\n"
                        f"    decrypted : {reading['temp_c']} C, "
                        f"{reading['humidity']} %, "
                        f"{reading['pressure_hpa']} hPa, "
                        f"{reading['wind_kmh']} km/h")

                    if self.should_drop_ack():
                        log(f"DEMO         ACK to {reading['sensor']} skipped")
                        continue

                    ack = {"id": reading["id"], "status": status}
                    send_msg(conn, encrypt(self.cipher, ack))

        except InvalidToken:
            log(f"SECURITY     {name} refused: wrong key or changed data")
        except (KeyError, TypeError, ValueError) as e:
            log(f"BAD MESSAGE  {name}: {e}")
        except OSError as e:
            log(f"DISCONNECTED {name}: {e}")

    def run(self, host, port):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
            if os.name != "nt":
                server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind((host, port))
            server.listen()
            server.settimeout(1)
            log(f"Server listening on {host}:{port} (Ctrl+C to stop)")

            while True:
                try:
                    conn, addr = server.accept()
                except socket.timeout:
                    continue
                threading.Thread(target=self.handle_client,
                                 args=(conn, addr), daemon=True).start()


def main():
    parser = argparse.ArgumentParser(description="Weather station server")
    parser.add_argument("--host", default=DEFAULT_HOST,
                        help="use 0.0.0.0 to accept sensors on other computers")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--key", default=KEY_FILE)
    parser.add_argument("--drop-ack", action="store_true",
                        help="demo: skip the first ACK")
    args = parser.parse_args()

    try:
        cipher = load_cipher(args.key)
    except FileNotFoundError:
        print(f"{args.key} not found. Run: python generate_key.py")
        return

    server = WeatherServer(cipher, args.drop_ack)
    try:
        server.run(args.host, args.port)
    except KeyboardInterrupt:
        log(f"Server stopped. Totals: {dict(server.stats)}")
    except OSError as e:
        log(f"Could not start the server: {e}")


if __name__ == "__main__":
    main()
