# Qwen4-35B-A3B upgrade (in-place Strata update, Balanced + Compact, compare with Qwen3.8 IQ3_XXS)

Update `E:\Strata` in place from the 0.1.40.3 fork to upstream v0.2.28, keep every local customization (launchers,
Codex wiring, compaction, strict bootstrap), add Qwen4-35B-A3B Balanced and Compact, and measure them against the
current Qwen3.8-Flash-Next IQ3_XXS so the user can decide whether to delete Qwen3.8.

## Specs

- S1 Do not lose local work: "sin que perdamos lo que ya implementamos aqui y en la carpeta \"../Strata-data\" que
  hicimos para hacer funcionar qwen 3.8". Before any reset: tag `qwen38-iq3xxs-stable` pushed to `origin`, and a copy
  of every untracked/ignored file of `E:\Strata` (engine, `.venv`, configs, logs) outside git, so rollback is
  "checkout the tag + restore the copy".
- S2 Update strategy chosen by the user: "Reemplazar E:\Strata in-place" (backup tag, then upstream v0.2.28 in the
  same folder, branch `qwen4-local`).
- S3 Models: "quiero ambos tanto balanced como compact para poder elegir yo mismo cuando quiero calidad y velocidad,
  ultra queda fuera." Download Balanced, Compact, PLE (Q8_0 when RAM holds it), MTP. No Ultra.
- S4 Context: "almenos los 128k de tokens de contexto en vez de 64k". Every profile starts with >= 131072 context.
- S5 Switching: the user picks the model per launch (quality = Balanced, speed = Compact; Qwen3.8 kept until S8).
  One model at a time on port 38181, bound to 127.0.0.1.
- S6 Strict bootstrap: "Reimplementarlo sobre el CLI nuevo". Same contract as the old `setup.py`
  `--bootstrap-check` (read-only JSON diagnostic) / `--bootstrap-install` (fixed profile, no risk acceptance, no
  migration of other installs), with tests.
- S7 Codex config/catalog and the Strata-data compaction extension and launchers keep working with the new server.
- S8 Comparison and report: "comparala contra nuestro qwen 3.8 IQ3_XSS actual de strata contra el balanced que es
  equivalente y me dices si lo supera en las metricas que propones evaluar y asi al final darme un reporte para
  decidir si podemos eliminar por completo tranquilamente todo lo del qwen 3.8 IQ3_XXS para asi recuperar el espacio".
  Deleting Qwen3.8 files is NOT part of this work: the report recommends, the user decides.

## Tasks

- T1 (S1) Freeze: tag + push, backup untracked/ignored to `E:\Strata-data\backup\strata-0.1.40.3\`. inline. commit: n/a (tag)
- T2 (S2) In-place update to v0.2.28 on `qwen4-local`, install the upstream engine/terminal for Windows+NVIDIA. inline.
- T3 (S3) Download Qwen4 Balanced, Compact, PLE, MTP into `E:\Strata-data`. background.
- T4 (S4,S5) Run profiles: Qwen3.8 IQ3_XXS (adopted files), Qwen4 Balanced, Qwen4 Compact; 128K; port 38181. inline.
- T5 (S5,S7) Port Strata-data launchers, Codex config/catalog, compaction checks. inline.
- T6 (S6) Reimplement strict bootstrap on the new CLI with tests. inline.
- T7 (S8) Benchmark the three profiles on the RTX 5070 Ti, same suite. inline.
- T8 (S8) Final report with the delete/keep recommendation. inline.

## Log

- L1 User (original request): "actualizame Strata, actualmente lo tenemos funcionando bien con qwen 3.8 flash pero
  ahora que ha salido qwen 4 35a3b quiero poderlo tener ya que parece lograrse una calidad igual con una velocidad muy
  superior y caber mejor en nuestros 16gb de ram, asi que audita como podriamos actualizar y disponer del nuevo modelo,
  investiga en el repositorio remoto y sin que perdamos lo que ya implementamos aqui y en la carpeta
  \"../Strata-data\" que hicimos para hacer funcionar qwen 3.8, audita y presentame la propuesta de implementacion
  adecuada"
- L2 Decisions: in-place update; Balanced + Compact measured; strict bootstrap reimplemented on the new CLI.
- L3 User: "perfecto, quiero ambos tanto balanced como compact para poder elegir yo mismo cuando quiero calidad y
  velocidad, ultra queda fuera. Por otra parte comparala contra nuestro qwen 3.8 IQ3_XSS actual de strata contra el
  balanced que es equivalente y me dices si lo supera en las metricas que propones evaluar y asi al final darme un
  reporte para decidir si podemos eliminar por completo tranquilamente todo lo del qwen 3.8 IQ3_XXS para asi recuperar
  el espacio de memoria dado que tendriamos el remplazo."
- L4 Audit facts: upstream/main = v0.2.28, 9,424 commits past base d5ea713; `setup.py`, `serve/`, `src/` removed
  (now `terminal/`, `engine/`, `app/`, `strata launch`). Qwen4 builds: Compact 11.49 GB, Balanced 22.64 GB,
  Ultra 28.08 GB, UD-Q4_K_XL; PLE Q4 11.52 GB / Q8_0 21.76 GB; MTP 0.38 GB. KV 10,560 B/token.
