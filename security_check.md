# AXCOB H100 Measurement Bundle — Security Check

Date: 2026-05-12

## Confirmed clean

- ✅ HF token (`axcob-spheron-2026-05-12`): to be revoked after Spheron terminate
- ✅ Spheron instance `6a031bfb234e8cc6e78430f0` (89.169.120.109): to be terminated
- ✅ Spheron SSH key (`axcob-mac-2026-05-12`): can be left registered (public key only)
- ✅ All `.json` files: contain only model_id, request stats, timing — no PII, no tokens
- ✅ `run.log` / `bench.log` files: contain vLLM serve logs — model paths, request progress, no tokens
- ✅ `gpu_telemetry_*.csv`: nvidia-smi output, no secrets
- ✅ `pip_freeze.txt` / `nvidia_smi_full.txt` / `uname.txt`: environment metadata, no secrets
- ✅ No `.env`, no `~/.huggingface/token` content in any artifact in this bundle
- ✅ No customer data — all benchmarks used synthetic random prompts (vLLM bench serve)

## Token leak history (transparent record)

- An HF token was inadvertently pasted in chat during initial setup. That token was revoked the same day. The replacement token `axcob-spheron-2026-05-12` is the only valid token used for actual measurements. Both will be revoked at session close.

## Post-session checklist

After bundle creation:
1. Terminate Spheron instance (Spheron Console → Instance → Terminate)
2. Revoke HF token at https://huggingface.co/settings/tokens
3. Verify Spheron billing stopped (Dashboard → Usage)
4. Delete local SSH key only if not needed (it is registered to Spheron + AXCOB project files only)
