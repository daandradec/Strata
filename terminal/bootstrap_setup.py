"""Read-only checks and a fixed, conservative Windows bootstrap profile (protocol 2, local fork).

Used only by setup.py's --bootstrap-check / --bootstrap-install. Normal setup stays interactive and keeps its own
recommendations. Nothing here downloads, installs or writes, except write_generated(), which setup calls for the two
files a bootstrap install generates.

Protocol 2 (0.2.x layout), three profiles: UD-Q4_K_XL (the default) = Qwen4-35B-A3B UD-Q4_K_XL, Unsloth's GGUF (family
qwen4-35b-a3b, pictures read on the CPU, MTP drafting on); Compact (the fast option) = Qwen4-35B-A3B Compact (pictures
off, MTP drafting on); IQ3_XXS = Qwen3.8-Flash-Next IQ3_XXS (family qwen, pictures off, int8 KV, low-RAM mode off), kept
only to reinstall it (a ~75.8 GB download). All: 131072 tokens of context, port 38181 on 127.0.0.1, one request at a
time. setup.py lives in <checkout>/terminal, so the data folder must be a sibling of the checkout, not of terminal/.
MODELS is the one list of profiles: setup's --bootstrap-model choices and help come from it.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import platform
import uuid

PROTOCOL = 2
CONTEXT = 131072
PORT = 38181
# family: setup's --family; stem: setup's run tag lowercased (strata-<stem>.json, run-<stem>.bat).
# min_vram_gib: UD-Q4_K_XL 15.5 = a 16 GB card (measured on a 16 GB RTX 5070 Ti, hybrid: experts partly in RAM);
# IQ3_XXS 15.5 = a 16 GB card (measured on a 16 GB RTX 5070 Ti: 62 tok/s at 128K); Compact 11.5 = a 12 GB-class card.
# RAM: UD-Q4_K_XL 60 GiB (with it loaded a 64 GB PC kept 7.2-7.8 GB free); IQ3_XXS uses setup's own
# MODELS["IQ3_XXS"]["ram_gb"]; Compact 32 GiB (pack spill + PLE table + Windows; conservative, not upstream's minimum).
# title: the profile in setup's --help. UD-Q4_K_XL's sizes come from setup's own build table (download_gb, prepared_gb).
PROFILES = {
    "UD-Q4_K_XL": {"family": "qwen4-35b-a3b", "stem": "qwen4-35b-a3b-ud-q4_k_xl", "min_vram_gib": 15.5, "min_ram_gib": 60,
                   "title": "Qwen4-35B-A3B UD-Q4_K_XL"},
    "Compact": {"family": "qwen4-35b-a3b", "stem": "qwen4-35b-a3b-compact", "min_vram_gib": 11.5, "min_ram_gib": 32,
                # model card (strata-engine/Qwen4-35B-A3B-Strata): pack + PLE Q8_0 (worst case) + MTP
                "download_gb": 11.49 + 21.76 + 0.38, "title": "Qwen4-35B-A3B Compact (the fast option)"},
    "IQ3_XXS": {"family": "qwen", "stem": "iq3_xxs", "min_vram_gib": 15.5,
                "title": "Qwen3.8-Flash-Next IQ3_XXS (kept only to reinstall it)"},
}
MODELS = tuple(PROFILES)
DEFAULT_MODEL = "UD-Q4_K_XL"
PRIVATE_KEYS = ("before_load", "mcp_servers", "api_key")


def names(items):
    """'A', 'A or B', 'A, B or C': any count."""
    items = list(items)
    return " or ".join([", ".join(items[:-1]), items[-1]]) if len(items) > 1 else "".join(items)


def model_help():
    """setup's --bootstrap-model help, from MODELS."""
    return ", ".join(f"{m} = {PROFILES[m]['title']}" + (" (default)" if m == DEFAULT_MODEL else "") for m in MODELS)


def min_ram_gib(s, model):
    return PROFILES[model].get("min_ram_gib") or s.MODELS[model]["ram_gb"]


def download_gb(s, model):
    if model in s.qwen4_family.GGUF_BUILDS:            # setup's plan: the two shards, the picture reader, the drafter's tensors
        return round(s.qwen4_gguf_download_gb(True, True, False, model), 2)
    return round(PROFILES[model].get("download_gb") or s.MODELS[model]["download_gb"], 2)


def prepared_gb(s, model):
    """The disk the install writes beyond download_gb (install_qwen4_gguf's own need): the prepared files (trunk view,
    pack and drafter runtime: GGUF_QUANTS extra_gb) and the drafter runtime it counts while the fetched tensors are
    still there. 0 for the other profiles (no estimate of their own)."""
    if model in s.qwen4_family.GGUF_BUILDS:
        F = s.qwen4_fit
        return round(F.gguf_quant(model)["extra_gb"] + F.GGUF_MTP_BYTES / 1e9, 2)
    return 0.0


def generated_names(model):
    """The names setup gives this profile's run config and start script."""
    stem = PROFILES[model]["stem"]
    return (f"strata-{stem}.json", f"run-{stem}.bat")


def check(s, directory, model=DEFAULT_MODEL):
    errors = []
    report = {"protocol": PROTOCOL, "transactional_config": True, "ok": False, "errors": errors,
              "family": PROFILES[model]["family"] if model in PROFILES else None, "model": model,
              "context": CONTEXT, "port": PORT}
    if model not in MODELS:
        errors.append(f"The automatic profile installs only {names(MODELS)}.")
        return report
    report["download_gb"] = download_gb(s, model)
    report["prepared_gb"] = prepared_gb(s, model)          # free disk needed: download_gb + prepared_gb
    min_ram, min_vram = min_ram_gib(s, model), PROFILES[model]["min_vram_gib"]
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
        if not math.isfinite(ram) or ram < min_ram:
            errors.append(f"The automatic {model} profile requires {min_ram} GiB of physical RAM.")
        if not avx2:
            errors.append("The automatic profile requires an AVX2 CPU; experimental builds are not selected.")
        if page is not None and page < 4:
            errors.append("The Windows page file is below 4 GiB; configure it before installing.")
        nvidia = [g for g in s.gpus() if int(g.get("arch", 0)) >= 75
                  and s.gpu_problem(g) is None and s.driver_major(g) >= s.MIN_DRIVER
                  and math.isfinite(float(g.get("vram_gb", 0))) and g["vram_gb"] >= min_vram]
        if nvidia:
            gpu, backend = max(nvidia, key=lambda g: g["vram_gb"]), "cuda"
        else:
            amd = [g for g in s.amd_gpus() if s.amd_problem(g) is None and not g.get("uma")
                   and math.isfinite(float(g.get("vram_gb", 0))) and g["vram_gb"] >= min_vram]
            gpu, backend = (max(amd, key=lambda g: g["vram_gb"]), "hip") if amd else (None, None)
        if gpu is None:
            errors.append(f"No supported discrete GPU/driver with at least {min_vram} GiB of VRAM was found for the "
                          f"automatic {model} 128K profile. Use manual setup for smaller or experimental configurations.")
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
    model = report["model"]
    args.family, args.model, args.context = PROFILES[model]["family"], model, CONTEXT
    args.port, args.host, args.browser = PORT, "127.0.0.1", False
    args.yes = args.setup = args.no_start = True
    args.vision = "cpu" if model == "UD-Q4_K_XL" else "no"     # UD: setup --vision cpu (the picture reader on the CPU)
    if model == "IQ3_XXS":
        args.kv, args.low_ram = "int8", "off"
    else:
        args.mtp = "on"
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
