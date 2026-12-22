-- NOTE: this file originally tried to insert with a non-existent roles_json
-- column and was replaced. The two appendix scenarios are seeded idempotently
-- by app/seed.py on every backend start; 003 keeps a hand-run SQL equivalent.
-- Kept as a no-op for servers that already executed the old version.
SELECT 1;
