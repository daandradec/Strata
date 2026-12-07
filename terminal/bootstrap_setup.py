"""Read-only checks and a fixed, conservative Windows bootstrap profile (protocol 2, local fork).

Used only by setup.py's --bootstrap-check / --bootstrap-install. Normal setup stays interactive and keeps its own
recommendations. Nothing here downloads, installs or writes, except write_generated(), which setup calls for the two
files a bootstrap install generates.

Protocol 2 (0.2.x layout): Qwen4-35B-A3B, Balanced (default) or Compact, 131072 tokens of context, port 38181 on
127.0.0.1, pictures off, MTP drafting on, one request at a time. setup.py lives in <checkout>/terminal, so the data
folder must be a sibling of the checkout, not of terminal/.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import platform
import uuid

PROTOCOL = 2
FAMILY = "qwen4-35b-a3b"
MODELS = ("Balanced", "Compact")
DEFAULT_MODEL = "Balanced"
CONTEXT = 131072
PORT = 38181
MIN_VRAM_GIB = 11.5                       # a 12 GB-class card: Compact fits whole, Balanced streams its experts
MIN_RAM_GIB = {"Balanced": 48, "Compact": 32}   # pack spill + PLE table + Windows; conservative, not upstream's minimum
# Download sizes from the model card (strata-engine/Qwen4-35B-A3B-Strata): pack + PLE Q8_0 (worst case) + MTP.
DOWNLOAD_GB = {"Balanced": 22.64 + 21.76 + 0.38, "Compact": 11.49 + 21.76 + 0.38}
PRIVATE_KEYS = ("before_load", "mcp_servers", "api_key")


def stem(model):
    """The name setup gives this model's run config and start script (strata-<stem>.json, run-<stem>.bat)."""
    return f"{FAMILY}-{model.lower()}"


def generated_names(model):
    return (f"strata-{stem(model)}.json", f"run-{stem(model)}.bat")


def check(s, directory, model=DEFAULT_MODEL):
    errors = []
    report = {"protocol": PROTOCOL, "transactional_config": True, "ok": False, "errors": errors,
              "family": FAMILY, "model": model, "context": CONTEXT, "port": PORT}
    if model not in MODELS:
        errors.append(f"The automatic profile installs only {' or '.join(MODELS)}.")
        return report
    report["download_gb"] = round(DOWNLOAD_GB[model], 2)
    if os.environ.get("STRATA_SKIP_SHA256") == "1":
        errors.append("STRATA_SKIP_SHA256 disables engine verification; clear it before safe bootstrap.")
        return report
    if not directory or not Path(directory).is_absolute():
        errors.append("An absolute --data-dir is required.")
        return report
    data = Path(directory).resolve()
    checkout = s.ROOT.resolve().parent                 # setup.py is <checkout>/terminal/setup.py
    report["data_dir"] = str(data)
    if not data.is_dir() or data == checkout or data.parent != checkout.parent:
        errors.append("Strata and the existing data clone must be separate sibling directories.")
    if not s.WIN or platform.machine().lower() not in ("amd64", "x86_64"):
        errors.append("The automatic profile requires Windows x64.")
    if errors:
        return report
    # The installer's hardware readers only: not main(), --check or data_folder().
    try:
        ram = float(s.ram_gb())
        _, avx2, _ = s.cpu_info()
        page = s.page_file_gb()
        report["ram_gib"] = round(ram, 2) if math.isfinite(ram) else 0
        if not math.isfinite(ram) or ram < MIN_RAM_GIB[model]:
            errors.append(f"The automatic {model} profile requires {MIN_RAM_GIB[model]} GiB of physical RAM.")
        if not avx2:
            errors.append("The automatic profile requires an AVX2 CPU; experimental builds are not selected.")
        if page is not None and page < 4:
            errors.append("The Windows page file is below 4 GiB; configure it before installing.")
        nvidia = [g for g in s.gpus() if int(g.get("arch", 0)) >= 75
                  and s.gpu_problem(g) is None and s.driver_major(g) >= s.MIN_DRIVER
                  and math.isfinite(float(g.get("vram_gb", 0))) and g["vram_gb"] >= MIN_VRAM_GIB]
        if nvidia:
            gpu, backend = max(nvidia, key=lambda g: g["vram_gb"]), "cuda"
        else:
            amd = [g for g in s.amd_gpus() if s.amd_problem(g) is None and not g.get("uma")
                   and math.isfinite(float(g.get("vram_gb", 0))) and g["vram_gb"] >= MIN_VRAM_GIB]
            gpu, backend = (max(amd, key=lambda g: g["vram_gb"]), "hip") if amd else (None, None)
        if gpu is None:
            errors.append("No supported 12 GB-class discrete GPU/driver was found for the automatic 128K profile. "
                          "Use manual setup for smaller or experimental configurations.")
        else:
            report.update(backend=backend, gpu=int(gpu["index"]), gpu_name=gpu["name"])
    except Exception as error:
        errors.append(f"Hardware inspection failed ({type(error).__name__}); nothing was installed.")
    report["ok"] = not errors
    return report


def apply(s, args, report):
    """Select only this profile; never turn a hardware warning into consent."""
    if not report["ok"]:
        raise ValueError("; ".join(report["errors"]))
    args.family, args.model, args.context = FAMILY, report["model"], CONTEXT
    args.port, args.host, args.browser = PORT, "127.0.0.1", False
    args.yes = args.setup = args.no_start = True
    args.vision, args.mtp, args.low_ram = "no", "on", "off"
    args.backend, args.gpu, args.gpus = report["backend"], str(report["gpu"]), None
    args.cuda = "13" if report["backend"] == "cuda" else None
    args.models_dir, args.gguf_dir = str(Path(args.data_dir) / "models"), None
    args.vram_reserve_mib, args.parallel = 1500, 1
    args.source, args.prebuilt = None, s.PREBUILT_URL
    args.experimental_speed_projection = "off"


def atomic(path, content):
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with temporary.open("xb") as output:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def journal_open(data):
    """True while a companion installer transaction (data/.install-state/pending.json) is open: the companion then
    keeps its own backups, so setup's .bak is skipped. A standalone strict install keeps the .bak."""
    return data is not None and (Path(data) / ".install-state" / "pending.json").is_file()


def write_generated(root, data, path, content):
    """Journal the intended bytes BEFORE an atomic config replacement.

    The companion installer can recover safely after its Job Object kills the process tree: unknown user edits never
    match an intended/original hash and are left alone. Standalone bootstrap mode has no journal but still writes
    atomically.
    """
    path = Path(path)
    allowed = {name for model in MODELS for name in generated_names(model)}
    if path.parent.resolve() != Path(root).resolve() or path.name not in allowed:
        raise ValueError("Unexpected generated bootstrap file")
    state = Path(data) / ".install-state"
    journal = state / "pending.json"
    if journal.is_file():
        for item in (state, journal):
            info = item.lstat()
            if item.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400:
                raise ValueError("Redirected bootstrap journal")
        try:
            record = json.loads(journal.read_text(encoding="utf-8"))
        except ValueError:
            record = None
        if (not isinstance(record, dict) or not isinstance(record.get("expected"), dict)
                or record.get("protocol") != PROTOCOL or record.get("fork_dir") != str(Path(root).resolve().parent)
                or record.get("data_dir") != str(Path(data).resolve())):
            raise ValueError("Unexpected bootstrap transaction")
        record["expected"][path.name] = hashlib.sha256(content).hexdigest()
        atomic(journal, (json.dumps(record, indent=2) + "\n").encode("utf-8"))
    atomic(path, content)
