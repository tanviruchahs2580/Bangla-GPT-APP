# Production pgvector provisioning — runbook (rehearsed 2026-12-12)

Status: **rehearsed on a disposable local container; production provisioning
is an owner/DevOps act.** Every command below was executed verbatim against
`pgvector/pgvector:pg16` (PostgreSQL 16.16, pgvector 1.0.0) on 2026-12-12:
all 40 Alembic migrations applied, `tests/test_pgvector_store.py` passed
against the real extension, a 1,598-chunk generation was built, validated
and activated, and rollback (re-activating the retained generation) was
exercised end-to-end. Production activation additionally requires: a real
host with credentials managed outside the repo, backup/retention for the
database, and an explicit owner go decision (project `AGENTS.md` §14).

## 1. Provision the host

- PostgreSQL 16 with the `vector` extension available (the
  `pgvector/pgvector:pg16` image, or a managed Postgres with pgvector).
- Database created; credentials only via environment/secret store — never
  committed. Application connects as a non-superuser owner of the app schema;
  migrations are run by an operator account once per deploy.

## 2. Migrate (disposable rehearsal used exactly this)

```bash
cd apps/api
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DB alembic upgrade head
```

Migration `c7d9e1f3a5b7` creates `rag_index_generations`,
`rag_active_generation`, and `rag_vector_chunks` (`vector(384)`).

## 3. Build and activate a generation (offline tooling)

```bash
cd apps/api
python scripts/build_index_generation.py \
  --database-url postgresql+psycopg://USER:PASSWORD@HOST:5432/DB \
  --data-dir ../../data/nctb --activate
```

The build is idempotent (same corpus digest → same generation id; interrupted
builds resume safely), validates chunk count/dimension server-side, and only
then flips the active pointer (compare-and-swap). `--activate` is omitted
until the owner approves cutover.

**Serving lane (landed 2026-12-13, default-off):** `RAG_VECTOR_BACKEND=pgvector`
binds the dense lane to the active generation (`retrieval/pgvector_lane.py`,
assembled in `initialize/dependencies.py`). It refuses to boot — loudly, with
no silent fallback — without a PostgreSQL URL, without an active generation,
on embedder identity/dimension mismatch, or when the generation's row count
disagrees with the loaded corpus. Boot smoke on the rehearsal DB (real
15-source corpus, 2,486 chunks) served hybrid hits including Banglish
queries. The default remains `memory` until the owner flips it per §5's
gates; `retained → retired` cleanup is `GenerationManager.retire` plus an
explicit `PgVectorStore.delete_generation` call by the operator.

## 4. Rollback

The previously active generation is `retained`, not deleted. Rollback is
re-activation (pointer flip), rehearsed 2026-12-12:

```python
manager.activate(previous_generation_id)  # retained -> active; current -> retained
```

`retired` cleanup is a separate, deliberate step once rollback is no longer
required — never part of activation.

## 5. Verification gates before cutover

1. `BGPT_PGVECTOR_TEST_URL=... pytest tests/test_pgvector_store.py` — real
   extension semantics (exact cosine, SQL metadata filters, isolation).
2. Generation row shows `state=active`, `chunk_count` equals the corpus
   digest's chunk count, `rag_active_generation` points at it.
3. Retrieval comparison on the staging lane (dense vs BM25 vs hybrid) —
   numbers recorded in `staging-retrieval-report.md`; cutover only on
   measured evidence, per the pre-registered benchmark protocol.

## 6. Known limits (recorded, not hidden)

- `bm25_artifact_sha256` is recorded NULL: the serving BM25 index is still
  rebuilt in-process per worker at boot. Persisting the BM25 artifact is
  Phase 2 work; the generation identity already reserves the field.
- The default embedder remains the local 384-d hashing embedder until the
  educator-labelled benchmark (golden-v4) selects a neural model. Changing
  embedder/dimension is a manifest-breaking event by design.
