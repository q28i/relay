# Relay Content Recipes & Deterministic Planning

- **Text Variant Pools**: Reusable pools with explicit `{field}` placeholders (`{name}`, `{phone}`, `{email}`, `{group_name}`, `{customer_tier}`, `{language}`, `{telegram_chat_id}`). Unknown placeholders fail validation before dispatch.
- **Content Recipes**: Ordered list of component rules (`image`, `video`, `document`, `text`) with `min_count` / `max_count` (or exact count) and `distinct` selection.
- **Deterministic Seeded Selection**: Selection is computed **before** dispatch using `SHA-256(campaign_seed:recipient_key:recipe_version:rule_index)` and persisted in `campaign_recipient_plans`. Preview, Dry Run, Retry, Restart, and Recovery all resolve to the exact same planned content.
