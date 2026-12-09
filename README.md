# Robot Telemetry Service

Сервіс приймає і зберігає телеметрію робота з чотирма сервоприводами: кути, напруга живлення, час. Курсовий проєкт з DevOps: FastAPI + PostgreSQL, тести, контейнеризація, CI на GitHub Actions.

## Що вміє

| Метод | Шлях | Опис |
|---|---|---|
| `POST` | `/telemetry` | Приймає запис, перевіряє його і зберігає. Відповідь: `201`. |
| `GET` | `/telemetry` | Останні записи, найновіші першими. Параметри: `device_id`, `limit` (1–500, типово 50). |
| `GET` | `/health` | `200`, якщо API і база працюють. `503`, якщо база недоступна. |

Документація з можливістю тестувати запити: `http://localhost:8000/docs` (коли сервіс запущено).

## Структура проєкту

```
app/
  main.py          ендпоінти і фабрика застосунку
  schemas.py       контракти запитів і відповідей, валідація
  models.py        таблиця telemetry
  database.py      engine і сесії (URL бази передається ззовні)
simulator/
  simulate.py      симулятор робота: надсилає дані без заліза
tests/             pytest: API, валідація, health
.github/workflows/ci.yml   CI: лінтер, тести, збірка і перевірка стеку
Dockerfile         багатоетапний образ, запуск від непривілейованого користувача
docker-compose.yml API + PostgreSQL 16
```

## Запуск через Docker Compose

```bash
docker compose up -d --build --wait
curl http://localhost:8000/health
python3 simulator/simulate.py --count 10
curl "http://localhost:8000/telemetry?limit=5"
docker compose down -v
```

`--wait` чекає, поки контейнери стануть `healthy`. Без нього перший запит може прийти до готовності застосунку.

## Запуск без Docker

Типово використовується SQLite-файл `telemetry.db`. Для PostgreSQL задайте `DATABASE_URL`.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

uvicorn app.main:app --reload        # SQLite
```

## Тести і лінтер

```bash
ruff check .
pytest -v
```

## Правила валідації

- `device_id`: від 1 до 64 символів, лише літери, цифри, `-` і `_`.
- `recorded_at`: обов'язково з часовим поясом (ISO 8601). Зберігається в UTC. Час без поясу неоднозначний, тому запит відхиляється.
- `voltage_v`: від 0 до 15 В.
- `angles_deg`: рівно 4 значення, кожне від 0 до 180 градусів.
- Невідомі поля відхиляються з помилкою `422`, а не ігноруються мовчки.

## CI (GitHub Actions)

Пайплайн запускається на кожен push і pull request:

1. **Lint and tests:** `ruff check` і `pytest`.
2. **Build image and smoke-test the stack** (лише якщо перший етап пройшов): збирає образ, піднімає API і PostgreSQL через `docker compose`, перевіряє `/health`, надсилає дані симулятором і перевіряє, що записи збереглися в базі.

## Рішення, які варто пояснити

- **SQLite у тестах.** Тести швидкі і не потребують зовнішніх сервісів. Робота з PostgreSQL перевіряється через Docker Compose і CI.
- **Багатоетапний Dockerfile.** Залежності встановлюються в окремому етапі, у фінальному образі немає кешу pip. Контейнер працює від користувача `appuser`, не від root.
- **Health-check перевіряє і сервіс, і базу** (`SELECT 1`).
- **`pool_pre_ping`.** Перед використанням з'єднання перевіряється, тому після перезапуску бази API відновлюється без перезапуску.
- **Валідація на рівні схеми.** Некоректні дані не потрапляють у базу.

## Чого свідомо немає

- **Міграції (Alembic).** Таблиця створюється через `create_all` при старті. Для курсового проєкту це прийнятно, для продакшену ні.
- **Автентифікація.** Будь-хто з доступом до порту може писати дані. У продакшені потрібні API-ключі або mTLS.
- **MQTT.** Реальні роботи часто шлють дані через MQTT, тут лише HTTP.
- **Моніторинг** (Prometheus, Grafana), **Kubernetes/Helm**, **staging і production** з ручним підтвердженням.
- **Секрети.** Пароль PostgreSQL у `docker-compose.yml` лише для локальної розробки.

## Статус перевірки

| Що перевірено | Як | Результат |
|---|---|---|
| Лінтер | `ruff check .` | Без зауважень |
| Тести | `pytest -v` (22 тести, SQLite) | 22 passed |
| API на PostgreSQL | `docker compose` + симулятор + `psql` | 5 записів, `count = 5` |
| Готовність сервісу | `docker compose up -d` без очікування | Перший запит отримав `Connection reset`: контейнер ще не був готовий. Виправлено через `--wait`. |
| CI на GitHub | Actions, запуск #1 | Обидва завдання зелені |
