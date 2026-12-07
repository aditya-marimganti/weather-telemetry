import sys

from cryptography.fernet import Fernet

from common import KEY_FILE

filename = sys.argv[1] if len(sys.argv) > 1 else KEY_FILE

try:
    with open(filename, "xb") as f:
        f.write(Fernet.generate_key())
    print(f"Key saved to {filename}")
except FileExistsError:
    print(f"{filename} already exists, so it was not changed")
