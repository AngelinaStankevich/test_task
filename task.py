import time
import logging
import requests
import clickhouse_connect

# Настройка логов — будем видеть в консоли что происходит
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger(__name__)

# Настройки
API_URL = "http://api.open-notify.org/astros.json"
MAX_RETRIES = 5   # максимум 5 попыток
BASE_BACKOFF = 2  # задержка: 2, 4, 8, 16, 32 секунды


def fetch_astros() -> str:
    """
    Скачивает JSON с API.
    При любой ошибке повторяет попытку до 5 раз.
    Каждый раз ждёт дольше: 2, 4, 8, 16, 32 секунды.
    После 5 неудачных попыток — выбрасывает ошибку.
    """
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.info(f"Попытка {attempt}/{MAX_RETRIES}: скачиваем данные...")
            response = requests.get(API_URL, timeout=10)

            if response.status_code == 200:
                # Всё хорошо — возвращаем данные
                logger.info("✅ Данные успешно получены")
                return response.text

            elif response.status_code == 429:
                # 429 = сервер говорит "слишком много запросов, подожди"
                wait = int(response.headers.get("Retry-After", BASE_BACKOFF ** attempt))
                logger.warning(f"⚠️ 429 Too Many Requests. Ждём {wait} сек...")
                time.sleep(wait)

            else:
                # Любой другой плохой статус (500, 503 и т.д.)
                wait = BASE_BACKOFF ** attempt
                logger.warning(f"⚠️ Статус {response.status_code}. Ждём {wait} сек...")
                time.sleep(wait)

        except requests.exceptions.RequestException as e:
            # Нет интернета, таймаут и т.д.
            wait = BASE_BACKOFF ** attempt
            logger.error(f"❌ Ошибка сети: {e}. Ждём {wait} сек...")
            time.sleep(wait)

    # Если дошли сюда — все 5 попыток провалились
    raise RuntimeError(f"❌ Не удалось получить данные после {MAX_RETRIES} попыток")


def insert_raw(client, raw_json: str) -> None:
    """Вставляет сырой JSON в таблицу astros_raw."""
    client.insert(
        "astros_raw",
        [[raw_json]],
        column_names=["raw_data"]
    )
    logger.info("✅ Данные вставлены в astros_raw")


def deduplicate(client) -> None:
    """
    Запускает дедупликацию.
    ReplacingMergeTree не удаляет дубли сразу —
    OPTIMIZE заставляет его сделать это прямо сейчас.
    """
    logger.info("🔄 Запускаем дедупликацию...")
    client.command("OPTIMIZE TABLE default.astros_raw FINAL")
    client.command("OPTIMIZE TABLE default.people FINAL")
    logger.info("✅ Дедупликация выполнена")


def main():
    # Подключаемся к ClickHouse
    logger.info("Подключаемся к ClickHouse...")
    client = clickhouse_connect.get_client(
        host="localhost",
        port=8123,
        database="default"
    )
    logger.info("✅ Подключились к ClickHouse")

    # Скачиваем данные с API
    raw_json = fetch_astros()

    # Вставляем сырой JSON в ClickHouse
    insert_raw(client, raw_json)

    # Дедуплицируем
    deduplicate(client)

    # Смотрим что получилось в таблице people
    result = client.query("SELECT craft, name, _inserted_at FROM default.people FINAL")
    logger.info(f"Записей в таблице people: {result.row_count}")
    for row in result.result_rows:
        logger.info(f"  🧑‍🚀 {row[1]} — {row[0]}")


if __name__ == "__main__":
    main()
