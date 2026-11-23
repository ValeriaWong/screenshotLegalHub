"""Local model-credential encryption.

Model API keys are stored in SQLite as Fernet ciphertext; the master key
lives in the (never committed) data directory at
``<data_dir>/.credentials/model-master.key``. This module contains no
secret material: the key file is created on first use when absent and is
never logged or returned. Back up the database together with the key file;
losing the key file makes stored keys undecryptable.
"""
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


class ModelSecrets:
    def __init__(self, data_dir):
        self.key_path = Path(data_dir) / ".credentials" / "model-master.key"
        self._fernet = Fernet(self._load_or_create_key())

    def _load_or_create_key(self):
        if self.key_path.is_file():
            return self.key_path.read_bytes().strip()
        self.key_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.key_path.parent, 0o700)
        except OSError:
            pass
        key = Fernet.generate_key()
        fd = os.open(self.key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            os.write(fd, key)
        finally:
            os.close(fd)
        try:
            os.chmod(self.key_path, 0o600)
        except OSError:
            pass
        return key

    def encrypt(self, value):
        return self._fernet.encrypt(value.encode()).decode()

    def decrypt(self, value):
        try:
            return self._fernet.decrypt(value.encode()).decode()
        except (InvalidToken, ValueError) as error:
            raise ValueError("Stored model credential cannot be decrypted with the local master key") from error
