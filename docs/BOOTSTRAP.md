# Conservative Windows bootstrap (local fork)

This is a local addition of this fork, not part of upstream Strata. It installs one fixed, safe profile without
questions, for the companion `daandradec/Strata-data` repository. That repository's `install/Instalar-Strata.ps1`
(and its double-click BAT) gets this fork as a sibling folder and passes the data clone's absolute path.

The code is `terminal/bootstrap_setup.py` and a few hooks in `terminal/setup.py`. This is protocol 2 (the 0.2.x
layout, two profiles). Protocol 1 (Qwen3.8 IQ3_XXS only, root `setup.py`) is in the tag `qwen38-iq3xxs-stable`.

## The two modes

Run them with the Terminal's Python, from the checkout:

```sh
terminal\.venv\Scripts\python.exe terminal\setup.py --bootstrap-check --data-dir E:\Strata-data
terminal\.venv\Scripts\python.exe terminal\setup.py --bootstrap-install --bootstrap-model Compact --data-dir E:\Strata-data
```

- `--bootstrap-check --data-dir ABSOLUTE_PATH` prints one line of JSON. It returns 0 only when the profile passes,
  and 1 otherwise. It is read-only: it does not call `data_folder()`, create folders, save settings, move an old
  layout, download or start anything.
- `--bootstrap-install --data-dir ABSOLUTE_PATH` checks again, then runs normal setup with the fixed profile below.
  It does not start the model.
- `--bootstrap-model IQ3_XXS|Compact` picks the profile. IQ3_XXS is the default. It works only with one of the two
  modes. Qwen4 Balanced is not offered: `--bootstrap-model Balanced` stops with a usage error.

In both modes only `--bootstrap-check`, `--bootstrap-install`, `--bootstrap-model` and `--data-dir` are accepted.
Any other option (`--model`, `--yes`, `--host`, `--port`, ...) stops with a usage error, because it could change
the profile. Use normal setup or `strata launch` for anything else.

## The profile

| Setting | `IQ3_XXS` (default) | `Compact` |
| --- | --- | --- |
| Model | Qwen3.8-Flash-Next IQ3_XXS (`--family qwen`) | Qwen4-35B-A3B Compact (`--family qwen4-35b-a3b`) |
| Context | 131072 tokens (128K), never reduced silently | the same |
| Server | port 38181, host 127.0.0.1, no browser, not started | the same |
| Engine | NVIDIA: CUDA 13 engine. AMD: HIP engine | the same |
| Options | pictures off, 8-bit KV cache, low-RAM mode off | pictures off, MTP drafting on |
| Common | one request at a time, VRAM reserve 1500 MiB, model files in `<data-dir>\models` | the same |
| Run config | `terminal\strata-iq3_xxs.json` | `terminal\strata-qwen4-35b-a3b-compact.json` |
| Start script | `terminal\run-iq3_xxs.bat` | `terminal\run-qwen4-35b-a3b-compact.bat` |

These are the names normal setup gives the same model, so the bootstrap updates the same files.

The download estimate in the JSON (`download_gb`): IQ3_XXS is setup's own figure for that build (75.8 GB). Compact
is the build plus the Q8_0 PLE table (the worst case) plus the MTP layer: 11.49 + 21.76 + 0.38 = 33.63 GB.

The install uses setup's normal, verified downloader and disk-space checks. It uses the given data folder
directly: it never scans or moves other installs, never moves an old checkout layout, and never writes the
per-user Strata settings (the remembered data folder). A risk warning cannot be accepted in this mode: it stops
setup, even with `--yes` behind it.

## The automatic gate

The check refuses, with a reason in `errors`, when any of these fails:

- Windows x64.
- The data folder is an existing absolute folder, a sibling of the checkout (not the checkout, not inside it).
- Physical RAM: IQ3_XXS at least setup's own figure for that build (`MODELS["IQ3_XXS"]["ram_gb"]`, 60 GiB);
  Compact at least 32 GiB.
- An AVX2 CPU.
- A Windows page file of 4 GiB or more (when Windows reports one).
- One supported discrete GPU with enough memory: IQ3_XXS at least 15.5 GiB (a 16 GB card; measured on a 16 GB
  RTX 5070 Ti, which runs it at 62 tok/s with 128K of context), Compact at least 11.5 GiB (a 12 GB-class card). It
  must be an NVIDIA card of compute capability 7.5 or newer with a driver of at least `MIN_DRIVER`, or a supported
  AMD card that is not an integrated one. The card with the most memory is used.
- `STRATA_SKIP_SHA256=1` is not set. It would skip the engine's verification, so it is refused, not inherited.

These are conservative choices for an install with no questions. They are not new minimums for Strata: smaller or
experimental PCs keep the normal, interactive setup unchanged. The legacy `--check` is unchanged and is not this
read-only mode.

Each error names the profile and the threshold it missed. On the PC this was written on (RTX 5070 Ti 16 GB,
63.9 GiB RAM, Windows 11), both profiles pass.

## Your own config is kept

Before any write, `--bootstrap-install` reads the run config of the selected profile that it would replace. It stops, and changes nothing,
when that file cannot be read as a JSON object, or when it has `before_load`, `mcp_servers` or `api_key`.

## Safe writes

The JSON says `transactional_config: true`. When the companion installer has a transaction open in
`<data-dir>\.install-state\pending.json` (protocol 2, `fork_dir` = the checkout, `data_dir` = the data folder),
the SHA-256 of each generated file is written to that journal **before** the file is replaced atomically. After an
interruption the companion can tell its own writes from later edits by the user. Only the four generated files of
the two profiles (above), in `terminal\`, can be written this way; a journal of another protocol or checkout, or one that is not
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
