# Product & Architecture Decisions

> **Maintained by:** Harshita  
> **Status:** Active Decision Log

---

## 1. Frozen Interface & Contract Decisions (H0)

1. **Strict Engine Signature:**
   - Frozen as: `rollout(history_physical, phase, steps, delta_physical=None) -> np.ndarray`.
   - History tensor: `[3, 6, 32, 36]`, `float32`, physical units, oldest first.
   - Perturbation tensor: `[6, 32, 36]`, `float32` or `None`. Applied only by the engine directly to the final day of history.
   - Returned tensor: `[steps, 6, 32, 36]`, `float32`, physical units.
2. **Official Server (`serve.py`) Purity:**
   - The benchmark server runs standalone (`python serve.py --port 8000`), binds `0.0.0.0`, and does not import frontend, database, training, or plotting libraries.
   - It exposes only `POST /health` and `POST /simulate`.
   - It supports both canonical nested lists and base64 payloads with explicit shape (`{"b64": "...", "shape": [...]}`).
3. **Product Adapter Architecture:**
   - The product adapter (`product_api`) runs as a distinct service (or helper) that communicates with the official server at `http://127.0.0.1:8000/simulate`.
   - No second model is loaded into memory.
   - Product uploads, scenario configs, and regional impact math remain strictly isolated from benchmark execution.
4. **Development Mock Policy:**
   - Before Vicky provides the trained model weights at H1, a clearly labeled `DevMockClimateEngine` is provided in `tests/platform/fixtures/mock_engine.py` for unit and end-to-end testing.
   - In production mode, `serve.py` will fail startup immediately if model checkpoints are absent. The dev mock is never active by default.

---

## 2. Unresolved Organizer Questions & Answers

1. **Question:** Are boolean values for `steps` valid in `/simulate`?  
   **Resolution:** No. Python's `isinstance(True, int)` is true, but bool is rejected as HTTP 422 to prevent contract ambiguity.
2. **Question:** Should we ever return partial steps if execution is interrupted?  
   **Resolution:** No. Either the complete requested steps are returned with HTTP 200, or an HTTP 422/500 error is returned. Never return a partial rollout.

## H0 revision 1.1.0

Correct temperature bounds; strict finite numeric tensor decoding; exact nested schema shapes; context hashing includes transform/schema and unrounded phase. Existing consumers remain API compatible, but H1 must pass actual transform version and wire validate_rollout without clipping. Engine signature unchanged. Vicky acknowledgement required before declaring producer contract frozen. Scientific report nested keys stay provisional. U08 science methodology belongs to Vicky; UI to Harshita. No H1 work begun in this change.

## Application completion decisions

The offline climate dashboard remains the directly served product. The independent marketing site is excluded from the offline runtime. Context initialization atomically replaces the current browser context. There is no request queue; busy work is rejected. Imported scenarios retain configurations, and fresh output is obtained through explicit rerun. Recorded validation and shock reports must match the loaded checkpoint; no live accuracy or ensemble uncertainty is fabricated.

---

## 3. Model Research Freeze (C6-A)

**Decision:** Retain C3-A (`MonsoonResCNN`, SHA-256 `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`) as production. C5-A and C6-A are completed, non-promoted research candidates. C6-A improved forecast and Arabian-propagation diagnostics but failed the predeclared Bay warm-ocean stability gate (617/718 passed-all versus C3-A's 703/718). Further model training requires explicit authorization and a measurable complete-system failure. See `reports/science/final_model_research_audit.md`.
