# Profile: Supabase

- Enable row-level security on exposed tables and write policies for every intended operation.
- Derive authorization from trusted claims and database relationships, never editable user metadata.
- Remember UPDATE generally needs both SELECT visibility and UPDATE permission.
- Keep service-role keys out of clients; use private-schema security-definer functions sparingly and safely.
- Review views, storage upserts, token refresh, and account-switch behavior for policy bypasses.
- Verify current Supabase documentation before relying on fast-changing platform behavior.
