import base64
import binascii
import json
import os
import uuid

import app
import hash_utils


CACHE = "cache/credentials.json"
PROTECTED_PREFIX = "dpapi:"


def load():
    try:
        with open(CACHE, "r") as saved:
            entries = json.load(saved)
    except (IOError, ValueError, TypeError):
        return {}
    if not isinstance(entries, dict):
        return {}
    return dict((slot, entry) for slot, entry in entries.items()
                if isinstance(entry, dict) and entry.get("login") and "password" in entry)


def read_password(encoded):
    encoded = str(encoded)
    if encoded.startswith(PROTECTED_PREFIX):
        password = app.UnprotectSavedAccount(base64.b64decode(encoded[len(PROTECTED_PREFIX):]))
        if password:
            return password
        raise ValueError("Windows could not read the saved password")

    encrypted = base64.urlsafe_b64decode(encoded)
    if len(encrypted) not in (hash_utils.BLOCK_SIZE, 2 * hash_utils.BLOCK_SIZE):
        raise ValueError("Invalid legacy saved password size")
    key = hash_utils.generate_key(hash_utils.get_mac_address())
    decrypted = ''.join(chr(ord(x) ^ ord(y)) for x, y in zip(encrypted, key))
    padding = ord(decrypted[-1])
    if not 1 <= padding <= hash_utils.BLOCK_SIZE or decrypted[-padding:] != chr(padding) * padding:
        raise ValueError("Legacy saved password key changed")
    return decrypted[:-padding]


def save(slot, login, password):
    protected = app.ProtectSavedAccount(password)
    if not protected:
        return False
    entries = load()
    entries[slot] = {"login": login, "password": PROTECTED_PREFIX + base64.b64encode(protected)}
    return write(entries)


def remove(slot):
    entries = load()
    if slot not in entries:
        return False
    del entries[slot]
    return write(entries)


def write(entries):
    temporary = "cache/credentials-" + uuid.uuid4().hex + ".tmp"
    try:
        if not os.path.isdir("cache"):
            os.mkdir("cache")
        with open(temporary, "w") as saved:
            json.dump(entries, saved)
            saved.flush()
        return app.CommitSavedAccountCache(temporary)
    except (IOError, OSError):
        return False
    finally:
        if os.path.isfile(temporary):
            try:
                os.remove(temporary)
            except OSError:
                pass
