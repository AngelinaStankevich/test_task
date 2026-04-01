CREATE TABLE IF NOT EXISTS default.astros_raw
(
    raw_data     String,
    _inserted_at DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(_inserted_at)
ORDER BY (raw_data);

-- PARSED таблица: сюда попадут уже распарсенные данные
CREATE TABLE IF NOT EXISTS default.people
(
    craft        String,
    name         String,
    _inserted_at DateTime
)
ENGINE = ReplacingMergeTree(_inserted_at)
ORDER BY (craft, name);

-- Materialized View: автоматически парсит JSON при каждой вставке в astros_raw
CREATE MATERIALIZED VIEW IF NOT EXISTS default.mv_astros_to_people
TO default.people
AS
SELECT
    JSONExtractString(person, 'craft') AS craft,
    JSONExtractString(person, 'name')  AS name,
    _inserted_at
FROM default.astros_raw
ARRAY JOIN JSONExtractArrayRaw(raw_data, 'people') AS person;