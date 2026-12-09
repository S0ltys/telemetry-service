# Розгортання на Linux-сервері

Інструкція для сервера з Docker Engine і Docker Compose v2. Образ береться з GHCR, збирати його на сервері не потрібно.

## 1. Підготовка сервера

- Встановити Docker Engine і Docker Compose v2.
- Створити користувача для запуску (наприклад, `deploy`) і додати його до групи `docker`.
- Клонувати репозиторій: `git clone https://github.com/S0ltys/telemetry-service.git && cd telemetry-service`.

## 2. Налаштування середовища

```bash
cp .env.example .env
sed -i "s|^API_KEY=.*|API_KEY=$(openssl rand -hex 32)|" .env
sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(openssl rand -hex 16)|" .env
chmod 600 .env
```

`.env` не потрапляє в Git (є в `.gitignore`). Ключ API і пароль бази не можна публікувати.

## 3. Перший запуск

```bash
IMAGE_TAG=sha-9a9bd7b docker compose -f compose.prod.yml up -d --wait
curl http://127.0.0.1:8000/health
```

Очікувана відповідь: `{"status":"ok"}`. Міграції застосовуються самим API під час старту, окремої команди не потрібно.

Порт PostgreSQL на хост не публікується. Порт 8000 публікується; для доступу ззовні поставте перед ним reverse proxy з HTTPS.

## 4. Оновлення

```bash
IMAGE_TAG=sha-<новий_коміт> docker compose -f compose.prod.yml pull api
IMAGE_TAG=sha-<новий_коміт> docker compose -f compose.prod.yml up -d --wait api
```

Перед оновленням, яке змінює схему бази, зробіть резервну копію (розділ 5).

## 5. Резервні копії

Створення копії:

```bash
scripts/backup.sh
```

Скрипт робить дамп `pg_dump -Fc` у `backups/`, перевіряє його через `pg_restore --list` і видаляє копії старші за 14 днів (змінна `RETAIN_DAYS`).

Щоденний запуск о 03:00 через cron (`crontab -e`):

```
0 3 * * * cd /home/deploy/telemetry-service && scripts/backup.sh >> /home/deploy/backup.log 2>&1
```

Копії лежать на тому самому сервері. Якщо сервер втрачено, разом із ним втрачаються і база, і копії. Для надійності копіюйте `backups/` на інший сервер або в об'єктне сховище. Це окреме налаштування, якого в проєкті немає.

Відновлення:

```bash
CONFIRM_RESTORE=yes scripts/restore.sh backups/telemetry-YYYYMMDD-HHMMSS.dump
```

Скрипт зупиняє API, пересоздає базу і відновлює дамп. Команда знищує поточні дані, тому без `CONFIRM_RESTORE=yes` вона не виконується. Перед відновленням перевірте, що файл є і не порожній.

## 6. Rollback образу

```bash
scripts/rollback.sh sha-<попередній_коміт>
curl http://127.0.0.1:8000/health
```

Теги `sha-...` є в пакеті GHCR (`https://github.com/S0ltys?tab=packages`).

Rollback повертає код, але не схему бази. Якщо нова версія вже застосувала міграцію, старий код може працювати з нею некоректно. Відкат міграції виконується окремо:

```bash
docker compose -f compose.prod.yml run --rm api alembic downgrade -1
```

Міграція може видаляти дані. Перед відкатом обов'язково зробіть `scripts/backup.sh`.

## 7. Діагностика

```bash
docker compose -f compose.prod.yml ps
docker compose -f compose.prod.yml logs -f api
docker compose -f compose.prod.yml logs -f db
```

Перезапуск (`docker compose -f compose.prod.yml restart api`) не виправляє помилку конфігурації чи схеми бази. Спершу читайте логи.

## 8. Зупинка

```bash
docker compose -f compose.prod.yml down
```

Ця команда зберігає дані в томі `pgdata`. Команду з `-v` не запускайте: вона видаляє том разом із даними.

## Автоматичне розгортання і відкат

CI розгортає образ на VM після публікації в GHCR (завдання `deploy` у `.github/workflows/ci.yml`). Завдання запускається лише для `main`, і лише якщо задано змінну репозиторію `VM_HOST`.

Потрібно один раз:

1. На VM: Docker із плагіном Compose, каталог `~/telemetry-service` і файл `.env` (як у розділі вище).
2. У репозиторії: змінні `VM_HOST` (IP або DNS) і `VM_USER`; секрет `SSH_PRIVATE_KEY` (приватний ключ, відповідний ключу в `~/.ssh/authorized_keys` на VM).

Що робить `scripts/deploy.sh <tag>` на VM:

1. Завантажує образ за тегом і запускає його через `docker compose up -d --wait`.
2. Чекає до 90 с, доки `/health` поверне `200` і `"version"` з тегом нового релізу. Просто `200` недостатньо: старий контейнер, який ще працює, теж відповідає `200`.
3. Якщо успіху немає, автоматично повертає попередній тег із `.last_good_tag` і завершується з кодом `1`, тож конвеєр позначає реліз червоним.
4. Записує кожну дію в `deploy.log`.

Ручний відкат на будь-який тег: `scripts/rollback.sh sha-1234567`. Схема бази при відкаті не змінюється (див. розділ про міграції в звіті).

Щоденний бекап: `scripts/install-cron.sh` додає в crontab завдання о 03:00. Повторний запуск замінює рядок, а не дублює його. Копії зберігаються на тому ж сервері, тож для захисту від втрати VM їх треба переносити окремо.
