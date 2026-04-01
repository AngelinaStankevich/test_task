{{ config(
    materialized='table',
    engine='ReplacingMergeTree()',
    order_by='(craft, name)'
) }}

SELECT
    craft,
    name,
    _inserted_at AS last_seen_at,
    COUNT(*) OVER (PARTITION BY craft) AS crew_size
FROM {{ source('default', 'people') }}