import json
import struct
import threading
import time

from cryptography.fernet import Fernet

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5000
KEY_FILE = "secret.key"
MAX_MESSAGE_SIZE = 64 * 1024


def send_msg(sock, data):
    header = struct.pack("!I", len(data))
    sock.sendall(header + data)


def recv_exact(sock, size):
    buffer = b""
    while len(buffer) < size:
        chunk = sock.recv(size - len(buffer))
        if not chunk:
            raise ConnectionError("connection closed by the other side")
        buffer += chunk
    return buffer


def recv_msg(sock):
    length = struct.unpack("!I", recv_exact(sock, 4))[0]
    if length > MAX_MESSAGE_SIZE:
        raise ValueError("message is too large")
    return recv_exact(sock, length)


def load_cipher(key_file):
    with open(key_file, "rb") as f:
        return Fernet(f.read().strip())


def encrypt(cipher, message):
    return cipher.encrypt(json.dumps(message).encode())


def decrypt(cipher, token):
    return json.loads(cipher.decrypt(token))


_print_lock = threading.Lock()


def log(text):
    with _print_lock:
        print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)
