"""Persist a decision already verified by the main chat. Never infer consent."""

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import re
import stat
import sys
import tempfile
from uuid import UUID


class Refused(Exception):
    """Only fixed, non-sensitive reason codes may be returned to the caller."""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def location():
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    if not home.is_absolute() or not home.is_dir():
        raise Refused("home_unavailable")
    # Resolve the trusted configuration root (e.g. macOS /tmp) first. Its
    # dedicated children may not redirect the consent operation elsewhere.
    path = home.resolve() / "devflow" / "goal-consent.json"
    for entry in (path.parent, path):
        try:
            info = entry.lstat()
        except FileNotFoundError:
            continue
        if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("redirected consent path")
        if entry == path.parent:
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError("invalid consent directory")
        elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("invalid consent file")
    return path


def contract(path):
    user = os.getlogin() if os.name == "nt" else os.getuid()
    identity = [user, os.path.normcase(str(Path.home())), os.path.normcase(str(path))]
    return {
        "domain": digest(encode(identity)),
        "type": "long-term-goal-risk",
        "scope": "explicit-goal-requests-when-strict-insufficient",
        "protection": "single-writer-v1",
        "riskVersion": "1",
        "source": "direct-user-turn",
    }


def valid_receipt(value):
    if not isinstance(value, str):
        return False
    try:
        receipt = UUID(value)
    except ValueError:
        return False
    return bool(receipt.int) and str(receipt) == value


def valid(record, expected):
    if not isinstance(record, dict):
        return False
    fields = {"status", "generation", "receipt", "decidedAt", "previousReceipts"}
    if "recoveredFrom" in record:
        anchor = record["recoveredFrom"]
        if not isinstance(anchor, str) or not re.fullmatch("[0-9a-f]{64}", anchor):
            return False
        fields.add("recoveredFrom")
    if record.keys() != expected.keys() | fields:
        return False
    if any(record[key] != value for key, value in expected.items()):
        return False
    if record["status"] not in ("active", "revoked"):
        return False
    history = record["previousReceipts"]
    if not isinstance(history, list) or not all(map(valid_receipt, history)):
        return False
    if len(set(history)) != len(history) or record["receipt"] in history:
        return False
    if not valid_receipt(record["receipt"]) or type(record["generation"]) is not int:
        return False
    if record["generation"] != len(history) + 1 or not isinstance(record["decidedAt"], str):
        return False
    decided = datetime.fromisoformat(record["decidedAt"])
    return decided.tzinfo == timezone.utc and decided <= datetime.now(timezone.utc)


def read(path):
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return {"status": "absent", "revision": "absent", "generation": 0}
    revision = digest(raw)
    try:
        record = json.loads(raw)
        if isinstance(record, dict):
            checksum = record.pop("checksum", None)
            # Canonical bytes also reject duplicate keys. The checksum detects
            # damage, not the identity or intent of the person giving consent.
            if (checksum == digest(encode(record))
                    and raw == encode(dict(record, checksum=checksum))
                    and valid(record, contract(path))):
                return dict(record, revision=revision)
    except (ValueError, RecursionError):
        pass
    # Even truncated JSON may contain intact turn IDs. Salvage only a deny
    # list, never a grant, generation, timestamp or assertion of completeness.
    candidates = re.findall(rb'"([a-fA-F0-9-]{36})"', raw)
    ids = (candidate.decode("ascii").lower() for candidate in candidates)
    return {"status": "invalid", "revision": revision, "generation": None,
            "reason": "invalid_record", "recoveredFrom": revision,
            "previousReceipts": list(dict.fromkeys(filter(valid_receipt, ids)))}


def replace(path, record):
    data = encode(dict(record, checksum=digest(encode(record))))
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    saved = read(path)
    if saved != dict(record, revision=digest(data)):
        raise OSError("readback failed")
    return saved


def update(path, action, revision, receipt):
    old = read(path)
    if revision != old["revision"]:
        raise Refused("revision_conflict")
    if old["status"] == "invalid" and action != "revoke":
        raise Refused("invalid_record")
    history = old.get("previousReceipts", [])
    if "receipt" in old:
        history.append(old["receipt"])
    if receipt in history:
        raise Refused("reused_receipt")
    record = {
        **contract(path),
        "status": "active" if action == "grant" else "revoked",
        "generation": len(history) + 1,
        "previousReceipts": history,
        "receipt": receipt,
        "decidedAt": datetime.now(timezone.utc).isoformat(),
    }
    if "recoveredFrom" in old:
        # The generation counts known decisions only after a recovery.
        record["recoveredFrom"] = old["recoveredFrom"]
    return replace(path, record)


def run(args):
    path = location()
    lock = path.with_suffix(".lock")
    if args == ["status"]:
        if os.path.lexists(lock):
            raise Refused("locked")
        return read(path)
    if len(args) != 3 or args[0] not in ("grant", "revoke"):
        raise Refused("invalid_arguments")
    receipt = args[2].lower()
    if not args[2].isascii() or not valid_receipt(receipt):
        raise Refused("invalid_receipt")
    path.parent.mkdir(mode=0o700, exist_ok=True)
    # Never steal a lock left by an interrupted writer.
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError:
        raise Refused("locked")
    try:
        return update(path, args[0], args[1], receipt)
    finally:
        lock.rmdir()


if __name__ == "__main__":
    try:
        result = run(sys.argv[1:])
    except (Refused, OSError, ValueError, RuntimeError) as error:
        reason = str(error) if isinstance(error, Refused) else "unavailable"
        result = {"status": "unavailable", "revision": None, "generation": None,
                  "reason": reason}
    result.pop("previousReceipts", None)
    print(json.dumps(result))
    sys.exit(0 if result["status"] in ("active", "revoked", "absent") else 1)
