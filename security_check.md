# Measurement Bundle — Security Check

Date: 2026-05-12

## Confirmed clean

- HF token used during measurement: revoked at session close (no token content in any artifact in this repository)
- Spheron H100 SXM5 instance: terminated at session close (instance ID and public IP redacted from this record post-termination)
- Spheron SSH key: public-key-only entry, no private material in this repository
- All `.json` measurement files: contain only model_id, request stats, timing — no PII, no tokens
- `run.log` / `bench.log` files: vLLM serve logs containing model paths, request progress, scheduler info — no tokens
- `gpu_telemetry_*.csv`: nvidia-smi output, no secrets
- `pip_freeze.txt` / `nvidia_smi_full.txt` / `uname.txt`: environment metadata, no secrets
- No `.env`, no `~/.huggingface/token` content in any artifact in this repository
- No customer data — all benchmarks used synthetic random prompts (`vllm bench serve --dataset-name random`)

## Token leak history (transparent record)

During initial setup, an HF token was inadvertently exposed in a chat session. That token was revoked the same day. A replacement token (read-only, scoped to this measurement, name redacted) was used for the actual measurements and has also been revoked at session close. Both tokens are no longer valid.

## Post-session checklist (completed)

1. Spheron instance terminated (Console verified `Terminated` state)
2. HF tokens revoked at https://huggingface.co/settings/tokens
3. Spheron billing confirmed stopped (final usage: ~1.93 hours, ~$7.13)
4. Local SSH key retained for future measurement rounds; public key remains registered with Spheron account only

## Non-secrets in this repository (transparency)

The following are NOT secrets but appear in the artifacts for reproducibility and are worth flagging for readers:

- vLLM logs reference an internal `tcp://10.0.0.X:NNNN` distributed-init address (RFC 1918 private VLAN inside the now-terminated Spheron instance — not reachable externally).
- `findings/environment/uname.txt` contains the auto-generated Spheron compute-instance hostname pattern — this hostname is gone post-termination.
- `/home/ubuntu/` paths in bench logs are the standard Ubuntu user on a Spheron compute instance — not personal paths.

These do not enable any access to the measurement environment, which no longer exists.
