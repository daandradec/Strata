# Conservative Windows bootstrap (local fork)

This is a local addition of this fork, not part of upstream Strata. It installs one fixed, safe profile without
questions, for the companion `daandradec/Strata-data` repository. That repository's `install/Instalar-Strata.ps1`
(and its double-click BAT) gets this fork as a sibling folder and passes the data clone's absolute path.

The code is `terminal/bootstrap_setup.py` and a few hooks in `terminal/setup.py`. This is protocol 2 (the 0.2.x
layout, three profiles). UD-Q4_K_XL is the default and Compact is the fast option. IQ3_XXS (Qwen3.8-Flash-Next) is
kept only so it can be installed again (a download of about 75.8 GB); protocol 2 is how to do that. Protocol 1
(Qwen3.8 IQ3_XXS only, root `setup.py` of the old 0.1.40.3 fork) is kept in the tag `qwen38-iq3xxs-stable`, the
rollback point of the old fork, not the way to install Qwen3.8 here.

## The two modes

Run them with the Terminal's Python, from the checkout:

```sh
terminal\.venv\Scripts\python.exe terminal\setup.py --bootstrap-check --data-dir E:\Strata-data
terminal\.venv\Scripts\python.exe terminal\setup.py --bootstrap-install --data-dir E:\Strata-data
terminal\.venv\Scripts\python.exe terminal\setup.py --bootstrap-install --bootstrap-model Compact --data-dir E:\Strata-data
```

- `--bootstrap-check --data-dir ABSOLUTE_PATH` prints one line of JSON. It returns 0 only when the profile passes,
  and 1 otherwise. It is read-only: it does not call `data_folder()`, create folders, save settings, move an old
  layout, download or start anything.
- `--bootstrap-install --data-dir ABSOLUTE_PATH` checks again, then runs normal setup with the fixed profile below.
  It does not start the model.
- `--bootstrap-model UD-Q4_K_XL|Compact|IQ3_XXS` picks the profile. UD-Q4_K_XL is the default, Compact the fast
  option, and IQ3_XXS is there only to install Qwen3.8 again. The list comes from `bootstrap_setup.MODELS`, the
  one list setup's choices and help use. It works only with one of the two modes. Write the name in full, as here: an abbreviation (`UD`, `ud-q4_k_xl`) stops with a usage
  error. Qwen4 Balanced is not offered: `--bootstrap-model Balanced` stops with a usage error.

In both modes only `--bootstrap-check`, `--bootstrap-install`, `--bootstrap-model` and `--data-dir` are accepted.
Any other option (`--model`, `--yes`, `--host`, `--port`, ...) stops with a usage error, because it could change
the profile. Use normal setup or `strata launch` for anything else.

## The profiles

| Setting | `UD-Q4_K_XL` (default) | `Compact` (the fast option) | `IQ3_XXS` (only to install it again) |
| --- | --- | --- | --- |
| Model | Qwen4-35B-A3B UD-Q4_K_XL, Unsloth's GGUF (`--family qwen4-35b-a3b --model UD-Q4_K_XL`) | Qwen4-35B-A3B Compact (`--family qwen4-35b-a3b`) | Qwen3.8-Flash-Next IQ3_XXS (`--family qwen`) |
| Context | 131072 tokens (128K), never reduced silently | the same | the same |
| Server | port 38181, host 127.0.0.1, no browser, not started | the same | the same |
| Engine | NVIDIA: CUDA 13 engine. AMD: HIP engine | the same | the same |
| Options | pictures read on the CPU (`--vision cpu`), MTP drafting on | pictures off, MTP drafting on | pictures off, 8-bit KV cache, low-RAM mode off |
| Common | one request at a time, VRAM reserve 1500 MiB, model files in `<data-dir>\models` | the same | the same |
| Run config | `terminal\strata-qwen4-35b-a3b-ud-q4_k_xl.json` | `terminal\strata-qwen4-35b-a3b-compact.json` | `terminal\strata-iq3_xxs.json` |
| Start script | `terminal\run-qwen4-35b-a3b-ud-q4_k_xl.bat` | `terminal\run-qwen4-35b-a3b-compact.bat` | `terminal\run-iq3_xxs.bat` |

These are the names normal setup gives the same model, so the bootstrap updates the same files.

The JSON has two disk figures. The free disk the install needs is `download_gb` + `prepared_gb`.

- `download_gb`: UD-Q4_K_XL is setup's own plan for it, read from setup's build table at check time (no copy of the
  number is kept here): the model's two files (36.24 GB), the picture reader (0.90 GB) and the drafter's tensors that
  the install fetches (1.72 GB), 38.86 GB today. Compact is the build plus the Q8_0 PLE table (the worst case) plus
  the MTP layer: 11.49 + 21.76 + 0.38 = 33.63 GB. IQ3_XXS is setup's own figure for that build (75.8 GB).
- `prepared_gb`: the files the install writes beside the download, as setup's UD-Q4_K_XL install counts them: the
  model view for the engine (24.1 GB), its expert table (0.78 GB) and the drafter's runtime, setup's `extra_gb` of
  27.0 GB, plus the drafter runtime it counts again while the fetched tensors are still on the disk (0.97 GB): 27.97 GB
  today. Compact and IQ3_XXS have no estimate of their own here: 0.

The check reports these figures; it does not measure the free disk. The install's own disk-space check enforces it.

The install uses setup's normal, verified downloader and disk-space checks. It uses the given data folder
directly: it never scans or moves other installs, never moves an old checkout layout, and never writes the
per-user Strata settings (the remembered data folder). This holds in the model's own install steps too: in this mode
setup's `data_folder_for()` returns the given `--data-dir` as it is, without `data_folder()`'s scan, move, copy or
settings write. A risk warning cannot be accepted in this mode: it stops
setup, even with `--yes` behind it.

## The automatic gate

The check refuses, with a reason in `errors`, when any of these fails:

- Windows x64.
- The data folder is an existing absolute folder, a sibling of the checkout (not the checkout, not inside it).
- Physical RAM: UD-Q4_K_XL at least 60 GiB (with it loaded, a 64 GB PC kept 7.2-7.8 GB free); IQ3_XXS at least
  setup's own figure for that build (`MODELS["IQ3_XXS"]["ram_gb"]`, 60 GiB); Compact at least 32 GiB.
- An AVX2 CPU.
- A Windows page file of 4 GiB or more (when Windows reports one).
- One supported discrete GPU with enough memory: UD-Q4_K_XL at least 15.5 GiB (a 16 GB card; measured on a 16 GB
  RTX 5070 Ti, with part of the experts in RAM), IQ3_XXS at least 15.5 GiB (a 16 GB card; measured on a 16 GB
  RTX 5070 Ti, which runs it at 62 tok/s with 128K of context), Compact at least 11.5 GiB (a 12 GB-class card). It
  must be an NVIDIA card of compute capability 7.5 or newer with a driver of at least `MIN_DRIVER`, or a supported
  AMD card that is not an integrated one. The card with the most memory is used.
- `STRATA_SKIP_SHA256=1` is not set. It would skip the engine's verification, so it is refused, not inherited.

These are conservative choices for an install with no questions. They are not new minimums for Strata: smaller or
experimental PCs keep the normal, interactive setup unchanged. The legacy `--check` is unchanged and is not this
read-only mode.

Each error names the profile and the threshold it missed. On the PC this was written on (RTX 5070 Ti 16 GB,
63.9 GiB RAM, Windows 11), all three profiles pass. The thresholds are inclusive: 60 GiB of RAM and 15.5 GiB of
VRAM pass.

## Your own config is kept

Before any write, `--bootstrap-install` reads the run config of the selected profile that it would replace. It stops, and changes nothing,
when that file cannot be read as a JSON object, or when it has `before_load`, `mcp_servers` or `api_key`.

## Safe writes

The JSON says `transactional_config: true`. When the companion installer has a transaction open in
`<data-dir>\.install-state\pending.json` (protocol 2, `fork_dir` = the checkout, `data_dir` = the data folder),
the SHA-256 of each generated file is written to that journal **before** the file is replaced atomically. After an
interruption the companion can tell its own writes from later edits by the user. Only the six generated files of
the three profiles (above), in `terminal\`, can be written this way; a journal of another protocol or checkout, or one that is not
a valid JSON object with an `expected` object, is refused as an unexpected transaction.

While that journal is open, setup does not write the usual `.bak` copy of the run config; the companion keeps its own
backups in the data folder. A standalone `--bootstrap-install` (no journal) keeps the `.bak` of a config it replaces.
Outside bootstrap mode setup's `.bak` and its risk questions work as before.

## Tests

The tests use mocked hardware and temporary folders. They stop the install before any package, engine or model
step. No GPU and no download are needed:

```sh
terminal\.venv\Scripts\python.exe -m unittest terminal/tests/terminal/test_local_bootstrap.py -v
```
