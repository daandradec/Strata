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
- S5 Switching: the user picks the model per launch: Qwen3.8 IQ3_XXS (quality, default) or Qwen4 Compact (speed);
  Balanced removed after S8 (L8).
  One model at a time on port 38181, bound to 127.0.0.1.
- S6 Strict bootstrap: "Reimplementarlo sobre el CLI nuevo". Same contract as the old `setup.py`
  `--bootstrap-check` (read-only JSON diagnostic) / `--bootstrap-install` (fixed profile, no risk acceptance, no
  migration of other installs), with tests. After L8 the profiles are Qwen3.8 IQ3_XXS (default) and Qwen4 Compact.
- S7 Codex config/catalog and the Strata-data compaction extension and launchers keep working with the new server.
- S8 Comparison and report: "comparala contra nuestro qwen 3.8 IQ3_XSS actual de strata contra el balanced que es
  equivalente y me dices si lo supera en las metricas que propones evaluar y asi al final darme un reporte para
  decidir si podemos eliminar por completo tranquilamente todo lo del qwen 3.8 IQ3_XXS para asi recuperar el espacio".
  Deleting Qwen3.8 files is NOT part of this work: the report recommends, the user decides.

- S10 Audit result: the tokenizers of both models and the Qwen4 MTP were overwritten; "Sí, reparalo ahora (recomendado)".
- S11 "haz la reparación, luego el ajuste a nuestro compact pero sin borrar el estado actual para comparar si da mejores resultados (yo solo usaria maximo 2 conversaciones a la vez con ese modelo) y si se puede vision por cpu"
- S12 "y el UD_Q4_L_XL es descargable por strata o requiere una implementación diferente? si se puede nativo con strata entonces si haz las pruebas y me reportas que resultados obtiene y velocidad para decidir si conservarlo o no"

- S13 "sobre qwen 3.8 he decidido que lo borremos ya tanto su modelo como su integración con codex y gentle-shell y
  aparición en el .bat pero sin borrar el código asociado (Tanto en este repo como en ../Strata-Data) por si en algun
  momento quisiese volverlo a tener y solo sea descargar las 73Gb nuevamente." Approved plan A-I ("Sí, ejecutala completa").
- S14 Context: "256K en ambos (recomendado)" for UD-Q4_K_XL and Compact (262144); launchers keep at least 131072.

- S15 "elimina el backup de qwen38-config, cierra la version web del puerto 38181, borrame las ramas restantes que no son
  la de main ni la de qwen4-upgrade ... borra los residuos que quedasen como el strata/terminal." Fork: "Borrar esas 2,
  conservar main y qwen4-local"; residues: Qwen3.8 terminal leftovers, my copies/tests, old engine + llama.cpp.
- S16 "que el .bat no me abra el modo de navegador (solo lo debe abrir el script start_web_strata.ps1)"
- S17 "que el instalador de la opción de descargar los 3, compact, ud-q3 y qwen-3.8 pero por defecto que sea ud-q4 tanto
  por parametro como por cli (si la hay)." ("ud-q3" read as UD-Q4_K_XL, the only UD build here.)

- S18 "Supongamos que enciendo strata y lo comienzo a usar con gentle-shell cuando ya tenia abierto docker desktop y
  algunos programas que coman 1.5Gb de mi VRAM total o 15gb de RAM, que no nos quepa el modelo, ¿tenemos acomodación
  automatica ... que sepa levantar y acomodar el tamaño del contexto y demas de memoria (1 hilo paralelo de conversacion)
  hasta cercano al tope disponible al momento de levantarse?" Decision: "Sí, implementalo (recomendado)".
- S19 When not even 128K with 1 conversation fits: "No arrancar y explicar".
- S20 "incluyeme la propuesta de corrección de las Observaciones encontradas": "Sí, las 8" (#1 pending.json after a
  cut UD install; #2 PS Gentle partial todos test; #3 help test terminal width; #4 strict data_folder_for; #5 IQ3_XXS
  reinstall-only docs; #6 UD size from setup + prepared files; #7 one model list; #8 UD verify from real shape).

## Tasks

- T1 (S1) Freeze: tag + push, backup untracked/ignored to `E:\Strata-data\backup\strata-0.1.40.3\`. inline. commit: n/a (tag)
- T2 (S2) In-place update to v0.2.28 on `qwen4-local`, install the upstream engine/terminal for Windows+NVIDIA. inline.
- T3 (S3) Download Qwen4 Balanced, Compact, PLE, MTP into `E:\Strata-data`. background.
- T4 (S4,S5) Run profiles: Qwen3.8 IQ3_XXS (adopted files), Qwen4 Balanced, Qwen4 Compact; 128K; port 38181. inline.
- T5 (S5,S7) Port Strata-data launchers, Codex config/catalog, compaction checks. inline.
- T6 (S6) Reimplement strict bootstrap on the new CLI with tests. inline.
- T7 (S8) Benchmark the three profiles on the RTX 5070 Ti, same suite. inline.
- T8 (S8) Final report with the delete/keep recommendation. inline. 56a3d66 (Strata-data)
- T9 (S6,S1) Port the Strata-data installer to protocol 2 (new layout, IQ3_XXS + Compact), drop Balanced. inline.
- T10 Push `qwen4-local` (fork) and `qwen4-upgrade` (Strata-data).
- T11 (S10) Restore the 7 files a test run overwrote with "x" on 2026-12-06 23:24 (both tokenizers, Qwen4 MTP); find the cause; guard the tests. inline.
- T12 (S11) Tune Compact in a separate config (parallel 2, vision on CPU), keep the current one, benchmark both. inline.
- T13 (S12) If UD-Q4_K_XL is a native Strata build: download it, benchmark it against Compact, report speed and results. inline.
- T17 (S13,S14) Launchers: picker shows UD-Q4_K_XL (default, Enter) and Compact only; no -Model starts qwen4-ud;
  -Model qwen38 stays in the code (hidden); the 128K rule becomes "at least 131072"; tests + README. worker.
- T18 (S13) Delete Qwen3.8 data (models/IQ3_XXS, packs/iq3_xxs, mtp/rt); move its run configs to backup/qwen38-config;
  keep its engine and all code. inline.
- T19 (S13,S14) Gentle Shell + Codex: replace Qwen3.8 with UD-Q4_K_XL (backups first); compaction extension knows UD;
  context windows 262144. inline.
- T20 (S14) UD and Compact run configs at 262144; verify: suites, launcher starts, Gentle/Codex request, ~200K
  needle, free RAM, quick speed. inline.
- T21 Log, commit, push, rollback notes.
- T22 (S15) Housekeeping: stop whatever serves 38181; delete backup/qwen38-config (and fix the docs that cite it);
  delete merged Strata-data branches (5 local) and the fork's codex/safe-bootstrap + strata-local-installation (local +
  origin; tag qwen38-iq3xxs-stable keeps them); delete the residues chosen (Qwen3.8 engine + engine-feed + log, my test
  copies/.repair/bench leftovers, engine/.previous, third_party). inline.
- T23 (S16) start_model_qwen.ps1 / Iniciar-Strata.bat never open the browser; only start_web_strata.ps1 does. TDD.
- T24 (S17) Fork bootstrap: --bootstrap-model {UD-Q4_K_XL, Compact, IQ3_XXS}, default UD-Q4_K_XL. worker.
- T25 (S17) Strata-data installer: choose UD-Q4_K_XL (default), Compact, Qwen3.8 or all, by parameter and CLI. worker.
- T26 Review (item 5), log, commit, push.
- T27 (S18,S19) Launchers auto-fit at start: measure free VRAM / available RAM, pick the largest of 256K (default slots)
  -> 256K/1 -> 192K/1 -> 128K/1 that fits with headroom, raise UD's VRAM reserve when the card is shared, give Compact a
  RAM budget from available RAM; temp config copy, user configs untouched; refuse with an explanation below 128K/1.
  Pure decision function, TDD without GPU. worker.
- T28 (S18) Compaction extension: use the context the running server reports when it is smaller than the registry's.
  inline.
- T29 (S20 #1 #2 #8) Installer fixes: pending.json message + doc; PS Gentle path test with a partial todos; UD verify
  test from the real generated config shape. worker.
- T30 (S20 #3-#7) Fork bootstrap fixes: width-proof help test; strict mode never migrates data (risk item 1, own
  commit); IQ3_XXS documented as reinstall-only; UD size from setup's build table + prepared files in the space check;
  one source for the model list. worker.
- T31 Reviews, log, commit, push.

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
- L5 Evidence: T1 tag `qwen38-iq3xxs-stable` pushed, backup `E:\Strata-data\backup\strata-0.1.40.3` (1.4 GB). T2 engine
  0.1.73 (Qwen3.8) + q4-lite 0.1.75.1 (Qwen4). T3 54 GB downloaded (Balanced, Compact, PLE Q8_0, MTP). T6 fork commits
  cd735d443, 74796ff20 (35 tests OK; native review approved with advisories R1-001/R3-001 fixed; verify: S4-S6 met).
  T5 Strata-data 908a211 (launchers -Model, 14 tests), bf5f285 (compaction for Qwen4, adapter 35/35); Codex catalog +
  qwen4-balanced/compact profiles and Gentle Shell provider models added with backups. Tool ac25dd1fa local_compare.py.
- L6 First speed bench (WSL/Docker holding ~32 GB): Qwen3.8 10.1 tok/s decode (Oct 0.1.40.3 log: 60-75), Balanced 17.3
  decode / 199 prompt tok/s at 16K, Compact 151 / 3488. Causes from engine logs: Qwen3.8 RAM copy cut to 8.67 GiB
  ("16.92 GiB available"), PLE Q8 VirtualLock error 1455. User: "Sí, apagá WSL (wsl --shutdown) para las pruebas";
  WSL + Docker Desktop stopped, 45.2 GiB available; fair re-run `bench/run2.sh` (speed + quality + 100K needle).
- L7 Fair re-run (45 GiB RAM available): decode Qwen3.8 62.0 / Balanced 14.6 / Compact 161.7 tok/s; 16K prompt
  3,657 / 175 / 3,752 tok/s; tasks 11/11 / 11/11 / 9/11 (Compact: two code answers do not compile); 111K needle all
  pass (32 s / 602 s / 34 s). Report docs/qwen4-vs-qwen38.md. Recommendation: keep Qwen3.8 (Balanced does not beat it
  on this PC); deletion stays the user's decision (S8). Docker Desktop restarted after the run.
- L8 User: "Conservar Qwen3.8 y Compact, borrar Balanced (Recomendado)"; WSL: "No, lo manejo yo"; delivery: "Push de ambas
  ramas + portar el instalador".
- L9 Pause requested by the user ("pausemos de forma segura ya y mañana seguimos lo que falte"). State at pause:
  - Fork qwen4-local: commits up to c6854677a; native review of cd735d44..HEAD APPROVED (lineage review-646bb53ea715c3ed,
    burned); verify T9 S4-S6 met. Advisories (later work): local_compare.py runs model code unsandboxed (document it),
    Compact apply() leaves low_ram at the parser default, local_compare --out validated only at the end.
  - Strata-data qwen4-upgrade: commits up to 60597e9 (tests: bootstrap 46, launchers 14, repo 4, compaction 59+1 skip).
    Native review lineage review-a8536a5432f3defb is in CORRECTION_REQUIRED (budget 200 logical, base main ea06150):
    R3-001/R4-001/R4-002 CRITICAL - launchers' Set-StrataDefaultContext requires `--max-context`, but Qwen4 Compact
    configs use `--max-ctx` -> `-Model qwen4-compact` aborts with "Falta --max-context" (both launchers; tests used a
    fake `--max-context` fixture). Non-blocking: R1-001 Compact verify allows missing host; R3-002 web reuse guard
    needs health.model; R3-003/R4-003 one profile's InstallError aborts the run (README says only if none passes).
    Verifier F1 (lean blocker): IQ3_XXS verify requires "host", the hand-made E:\Strata\terminal\strata-iq3_xxs.json
    has none (server default is 127.0.0.1) -> installer aborts at IQ3 and never tries Compact. A1: launchers' CRLF
    became LF (.gitattributes). A2: hand-made run-qwen4-35b-a3b-compact.bat passes --open.
  - Next: (1) continue the review correction (capture correction plan via fresh gentle_review STATUS for lineage
    review-a8536a5432f3defb, workspaceRoot E:\Strata-data): accept `--max-ctx` in Set-StrataDefaultContext + a cold-start
    launcher test with a real-shaped Compact config; fix F1 (missing host = 127.0.0.1, per-profile skip) and A1 if in
    budget; (2) re-review until approved; (3) push qwen4-local and qwen4-upgrade (user approved push).
  - Nothing is running; Docker Desktop restarted; models on disk: Qwen3.8 IQ3_XXS + Qwen4 Compact (Balanced deleted).
- L10 Resumed ("retomemos, completa todo hasta terminar"). Strata-data: 6ac78a2 launchers accept --max-ctx (review
  review-a8536a5432f3defb corrected and APPROVED); 1effb31-equivalent fix: per-profile skip after rollback, missing host
  = loopback, README; CRLF restored on launchers; review review-acef901fdc56cb35 APPROVED. Added tests for rollback of a
  failed IQ3 install with Compact still installed and for the all-failed message. Incident: the first cold-start test
  used an empty fake python.exe and Windows showed "No se puede ejecutar esta aplicacion" dialogs to the user; fixed by
  copying where.exe as the fake. Tests: bootstrap 50, launchers 15, repository 4, compaction 59+1 skip.
- L11 "Quiero que audites esta descripción ... y me digas si realmente estamos aprovechando al máximo el modelo de Qwen4 Compact ... ¿cual cuantización estamos usando?" Audit found the 1-byte files (S7). Answers: repair now (S10); S11; S12.
- L12 T11 done: 8 files restored (the engine strata.exe was the 8th), hash-checked, both models load and answer
  "Paris"; cause = a gentle-ai-verify probe at 2026-12-06 23:24:21 whose path remap missed JSON-escaped backslashes
  (memory 2710). T12 done: 2 slots give Compact no measurable gain; keep the current config. T13: UD-Q4_K_XL is native
  (setup --family qwen4-35b-a3b --model UD-Q4_K_XL); installed with vision on CPU; setup updated q4_lite to 0.1.76.
  Clean run: UD 10/11 tasks, agent decode 193.6, prompts 5,149-5,950, 2 clients 118.6, 7.8 GB RAM free loaded; vision
  answered correctly. Report: docs/qwen4-vs-qwen38.md. Keeping or deleting UD is the user's decision.
- L13 "por ahroa quedemonos con ambos y ambos elegibles en el popup del bat, por otra parte ¿qwen 3.8 que es muy lento
  obtiene casi la misma calidad contra ud-q4 cierto? evalua y dime si conviene mejor borrarlo ahora que ud-q4 nos da
  tanta calidad". T15 done (6097126): picker + -Model qwen4-ud in both launchers, Compact kept; 70 tests OK. T16:
  33 checked answers each: Qwen3.8 32/33, UD 31/33; UD 2.5-3x faster, 7.8 vs 3.3 GB RAM free, vision. Qwen3.8's
  speed-suite run today was an outlier (35 tok/s; its served requests ran 48-75). Deleting Qwen3.8 is the user's call.
- L14 "¿hasta cuanta ventana de contexto maxima le podriamos subir a ud-q4 y a compact sin perder calidad o dejarlos sin
  la minima memoria recomendada para trabajar bien?" + S13. Answer: GGUF context_length 1048576 (no RoPE scaling);
  KV int8 ~1.5/2.95/5.8/11.6 GiB at 128K/256K/512K/1M; UD KV goes to RAM (7.8 GB free at 128K, ~6.4 at 256K est.),
  Compact KV displaces experts from VRAM. Chosen: 256K both; plan A-I approved.
- L15 T17 done (068e899, worker; 74 launcher/bootstrap tests OK, CRLF kept; web reuse accepts >= 131072).
  T18 done: models/IQ3_XXS, packs/iq3_xxs, mtp/ deleted (~79 GB, 692 GB free); run configs in backup/qwen38-config.
  T19 done (2dd93c4 compaction knows UD; Gentle models/settings and Codex catalog/profiles: Qwen3.8 -> UD, 262144;
  Codex provider base_url fixed 8081 -> 38181; backups in backup/qwen38-config/user-configs). T20 done: UD and Compact
  at 262144 pass a 222,262-token needle (UD 5,044 tok/s prompt, 7.2-7.6 GB RAM free; Compact 2,541 tok/s, 19.4 GB);
  launcher without -Model starts UD (images on); Codex --profile qwen4-ud -> "CODEX-OK"; pi --model
  strata/qwen4-35b-a3b-ud-q4_k_xl -> "GENTLE-OK". Reinstall notes: docs/backup-and-restore.md.
- L16 T22 done: nothing served on 38181; backup/qwen38-config deleted; Strata-data branches codex/* (4) and
  feat/strata-compaction deleted (all merged); fork codex/safe-bootstrap + strata-local-installation deleted (local +
  origin; tag qwen38-iq3xxs-stable kept); residues deleted (terminal/engine + engine-feed + iq3 log, compact-p2,
  .before-256k.bak, .repair, bench leftovers, engine/.previous, third_party, setup logs of Qwen3.8/Balanced); docs
  4eb9d99. T23 done (1c00c74): the model launcher starts python -m serve.server directly, never the --open .bat.
  T24 done (fork 5a8848795; review review-3421d3ab1d3535c0 APPROVED, 6 advisories). T25 done (b2f4130, worker + parent
  fix: verify accepts context >= 131072; review review-09de7f41bb5709f9 APPROVED, 3 advisories; the real 262144 UD and
  Compact configs pass verify read-only). Advisories left: R4-001 an interrupted UD install leaves a 6-name journal
  the previous installer revision cannot recover (delete .install-state/pending.json by hand); R3-002 no test of the
  PS Gentle path with a partial todos run; fork: help test depends on terminal width, data_folder_for in strict mode.
- L17 S18-S20 asked. Map (verify mxe3lldj): engines shrink expert cache/tiers from free VRAM, UD PLE lock needs
  table+arena+8 GiB available else SSD, UD arena falls back to file reads; never auto context/slots (upstream owner rule
  vram_fit.py:330, server.py:4065); parallel_for uses total VRAM; UD pins full-context KV host copy up front (exit 1 if
  pin fails); Compact RAM budget = physical - 2 GiB (ignores other programs); VRAM taken after start -> WDDM paging.
- L18 T28 done (fefd47d): compaction reads /health max_context, budget = min(registry, server), proactive compact on
  agent_settled. T29 done (1ab5493 approved; c7fc51d narrows the journal advice, R3-001). T30 done (fork ca1da7795 #4
  strict data_folder_for, review-efc749f9093f222b approved; 993a32352 #3 #5 #6 #7, review-20d807950609a38e approved;
  UD download_gb 38.86 + prepared_gb 27.97). T27 done: 2e6d4ed auto-fit; review review-7ee7cf03f91fa57f required a
  correction (Chat settings lost with the temp copy) -> 4ca92cc write-back; its targeted validator found a regression
  (a missing temp copy deleted the person's settings) and ESCALATED the lineage (native_stop_required: maintainer
  inspection `gentle-ai review repair --cwd=E:\Strata-data --preflight=true`, or disable RDD for the clone).
  6358a80 fixes that regression; fresh review review-8630715f9f0aabb4 over c7fc51d..6358a80 APPROVED (7 advisories:
  shared-card 1 GiB threshold likely always on with a desktop; UD needs ~29.2 GiB available so Docker/WSL refuse UD by
  S19; temp copy in %TEMP% - real Compact start from it loaded fine; Settings view edits apply only to a fitted start).
  Real-memory check: UD refused at 21.5 GB RAM with the Compact hint; Compact started 262144/2 slots from the copy,
  /health max_context 262144. Tests: launchers+bootstrap 105 OK, node 90 + 1 skip, fork 47 + 59 OK.
