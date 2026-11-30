# Engine provenance (copied from SAHAYAK-AI, read-only)

Source: `D:\sahayak-work\SAHAYAK-AI` at commit `b109a34`. Files were **copied**, never edited
in place; SAHAYAK-AI was not modified.

| IWAMIS file | Origin | Change |
|---|---|---|
| `backend/engine/verification.py` | `backend/agents/verification.py` (sha256 `74dfedd3…4bf4614`) | id-prefix exclusions + source label configurable via domain pack |
| `backend/engine/llm/router.py` | `backend/agents/llm_router.py` (sha256 `024565b9…3c2bd`) | defaults → small models (`llama3.2:3b` / `llama3.1:8b`) |
| `backend/engine/llm/client.py` | `backend/agents/llm.py` `_chat_once` | generalised; `keep_alive` 5m instead of -1 (shared GPU) |
| `backend/engine/audit.py`, `models.AuditLog` | `backend/audit.py`, `models/sahayak_models.py` | + role, template_id, verification columns |
| `backend/engine/db.py` | `sahayak_db.py` / `ihrms_db.py` pattern | two engines: read-only data + state |

New in IWAMIS (SAHAYAK had none): JWT auth + bcrypt, role→module RBAC with row scope,
domain-pack loader/validator, template renderer, glossary router, entity extraction.
