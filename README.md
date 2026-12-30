# O2RusQuizBot

Telegram-бот для тестирования водителей (проект **O2RUS**, хакатон 2024 — победа
среди 100 участников). Бот проводит викторины и турниры, ведёт рейтинги участников
и позволяет директору начислять баллы.

Проект доведён до Middle-уровня: Poetry, чистая структура Django-проекта,
Celery + Redis, PostgreSQL, DRF REST API, JWT + RBAC, тесты, CI, Docker и
observability.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/maxter9595/O2RusQuizBot/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/maxter9595/O2RusQuizBot/actions/workflows/ci.yml)

> Единственные «картинки» в этом README — бейджи выше (License + CI). Все диаграммы
> ниже — текстовые (Mermaid), их можно читать прямо из исходника.

---

## Содержание

1. [Архитектура](#архитектура)
2. [Стек](#стек)
3. [Быстрый старт](#быстрый-старт)
4. [Структура проекта](#структура-проекта)
5. [Слой бота](#слой-бота)
6. [REST API](#rest-api)
7. [Безопасность](#безопасность)
8. [SQL / PostgreSQL](#sql--postgresql)
9. [Асинхронность и Celery](#асинхронность-и-celery)
10. [Observability](#observability)
11. [Тестирование](#тестирование)
12. [CI/CD](#cicd)
13. [Docker](#docker)
14. [System Design и trade-offs](#system-design-и-trade-offs)
15. [Migration Plan](#migration-plan)
16. [Ссылка на O2RUS](#ссылка-на-o2rus)
17. [Known limitations](#known-limitations)

---

## Архитектура

```mermaid
flowchart LR
    TG[Telegram] -->|webhook / polling| BOT[Telegram Bot\nbot.py / telebot]
    BOT -->|enqueue tasks| CELERY[Celery Worker]
    CELERY -->|broker| REDIS[(Redis)]
    CELERY -->|results| REDIS
    BOT -->|Django ORM| PG[(PostgreSQL)]
    CELERY -->|Django ORM| PG
    WEB[Django + DRF API] --> PG
    CLIENT[REST client / Swagger] -->|JWT| WEB
    WORKER[Celery Worker] -->|sendMessage| TG
```

- **Telegram Bot** (`bot.py`, `pyTelegramBotAPI`) принимает сообщения и работает с
  Django ORM. Тяжёлая исходящая отправка вынесена в Celery-задачи.
- **Celery + Redis** — асинхронная очередь: ретраи, exponential backoff, DLQ.
- **PostgreSQL** — основная БД (индексы, constraints, `EXPLAIN ANALYZE`).
- **Django + DRF** — REST API с JWT-аутентификацией, RBAC и OpenAPI-схемой.

Схема данных:

```mermaid
erDiagram
    ROLE ||--o{ AUTHORIZATION : "role"
    AUTHORIZATION ||--o| CUSTOM_USER : "username"
    AUTHORIZATION ||--o{ POINTS_TRANSACTION : "sender"
    QUESTION ||--o{ POINTS_TRANSACTION : "question"
    TOURNAMENT ||--o{ POINTS_TOURNAMENT : "tournament"
    AUTHORIZATION ||--o{ STANDINGS : "participant"
```

```mermaid
sequenceDiagram
    participant D as Driver (Telegram)
    participant B as Bot (handlers)
    participant S as Services
    participant DB as PostgreSQL
    participant C as Celery

    D->>B: /start, регистрация
    B->>S: auth_service.register
    S->>DB: INSERT CustomUser
    B-->>D: меню (keyboards/menu)
    D->>B: «Викторина»
    B->>S: points_service.start_quiz
    S->>DB: SELECT Question
    B-->>D: вопрос + клавиатура
    D->>B: ответ
    B->>S: points_service.answer
    S->>DB: INSERT PointsTransaction
    B->>C: send_quiz_result.delay
    C-->>D: результат
```

---

## Стек

| Слой | Технологии |
|---|---|
| Язык | Python 3.12 |
| Веб-фреймворк | Django 5.0.6, DRF 3.17.2 |
| Бот | pyTelegramBotAPI 4.38.1 |
| Очередь | Celery 5.7.0 + Redis 7.x (клиент redis-py 8.2.1) |
| БД | PostgreSQL (psycopg2), SQLite для локальной разработки и тестов |
| API | DRF + SimpleJWT + django-filter + drf-spectacular (Swagger) |
| Конфигурация | django-environ (`.env`) |
| Утилиты | openpyxl (Excel-экспорт рейтингов), pillow (картинки вопросов) |
| Безопасность | JWT, RBAC (ADMIN/OPERATOR/VIEWER), CORS, security headers |
| Тесты | pytest + pytest-django + pytest-asyncio + pytest-cov |
| Линтеры | ruff, black, mypy, bandit |
| Observability | django-prometheus + Prometheus + Grafana, JSON-логи с correlation id |
| Инфраструктура | Docker, docker-compose, GitHub Actions |

---

## Быстрый старт

### Локально (Poetry)

```bash
# 1. Установите Poetry: https://python-poetry.org/docs/#installation

# 2. Клонируйте и перейдите в проект
git clone https://github.com/maxter9595/O2RusQuizBot.git
cd O2RusQuizBot

# 3. Установите зависимости (вместо `pip install -r requirements.txt`)
poetry install

# 4. Создайте .env из примера и заполните секреты
cp .env.example .env
#   BOT_TOKEN, ADMIN_IDS, DJANGO_SECRET_KEY, JWT_SECRET ...

# 5. Примените миграции
poetry run python manage.py migrate

# 6. Создайте суперпользователя (для админки / токенов)
poetry run python manage.py createsuperuser

# 7. Запустите API
poetry run python manage.py runserver

# 8. Запустите бота (в отдельном терминале)
poetry run python bot.py
```

### Docker Compose

```bash
cp .env.example .env      # заполните BOT_TOKEN и секреты
docker compose -f docker/docker-compose.yml up --build
```

Поднимутся сервисы: `postgres`, `redis`, `web` (Django+DRF, порт 8000),
`worker` (Celery), `bot` (Telegram-бот), `prometheus` (порт 9090) и
`grafana` (порт 3000).

Swagger UI: http://localhost:8000/api/docs/
Healthcheck: http://localhost:8000/healthz/
Метрики Prometheus: http://localhost:8000/metrics/
Prometheus UI: http://localhost:9090/
Grafana: http://localhost:3000/ (admin/admin)

---

## Структура проекта

```
O2RusQuizBot/
├── config/                 # Django-проект
│   ├── settings/           # base.py / dev.py / prod.py / test.py
│   ├── urls.py             # роуты (API, JWT, Swagger, healthz)
│   ├── wsgi.py / asgi.py
│   ├── celery.py           # Celery-приложение
│   ├── logging.py          # JSON-логгер + correlation id
│   └── __init__.py
├── apps/
│   └── tgbot/              # Django-приложение (домен бота и викторины)
│       ├── bot.py          # инициализация bot + регистрация handlers
│       ├── constants.py    # магические числа → константы (ROLE_*, POT_DIVISOR, …)
│       ├── models.py       # модели + индексы + constraints + сигналы
│       ├── views.py        # DRF ViewSets
│       ├── serializers.py
│       ├── urls.py         # /api/v1/... router
│       ├── permissions.py  # RBAC
│       ├── pagination.py
│       ├── tasks.py        # Celery-задачи (retry, DLQ)
│       ├── middleware.py   # correlation id
│       ├── health.py / health_urls.py
│       ├── admin.py
│       ├── handlers/       # auth, menu, points, ratings, quiz
│       ├── services/       # auth_service, points_service, rating_service, excel_service
│       ├── keyboards/      # menu
│       ├── migrations/
│       └── tests/          # pytest (models, api, tasks, security, services, handlers, keyboards)
├── docker/                 # Dockerfile, docker-compose.yml, prometheus.yml, grafana/
├── scripts/                # entrypoint.sh, healthcheck.sh
├── .github/workflows/ci.yml
├── .env.example
├── .gitignore
├── manage.py
├── bot.py                  # тонкая точка входа (django.setup + bot.polling); логика в apps/tgbot/
├── pyproject.toml          # Poetry + ruff/black/mypy/pytest/bandit
├── poetry.lock
├── README.md
└── LICENSE
```

> Примечание: в целевой структуре упоминается `apps/quiz/`, однако в этом
> проекте домен «викторина» и «бот» живут в одном приложении `tgbot`
> (модели `Question`, `Tournament`, `PointsTransaction`, …). Разделение на
> `quiz` и `users` возможно позже и не требует изменения данных.

---

## Слой бота

После рефакторинга `bot.py` разделён на три слоя:

- **`apps/tgbot/handlers/`** — маршрутизация `@bot.message_handler` по сценариям:
  `auth`, `menu`, `points`, `ratings`, `quiz`. Handlers принимают сообщение,
  валидируют ввод и вызывают сервис.
- **`apps/tgbot/services/`** — чистая бизнес-логика без зависимости от Telegram:
  `auth_service` (регистрация/логин), `points_service` (начисление/перевод/ответ),
  `rating_service` (пересчёт рейтинга), `excel_service` (экспорт). Покрыты тестами
  в `tests/test_services.py`.
- **`apps/tgbot/keyboards/`** — составы клавиатур (`menu`), переиспользуются
  handlers.
- Пошаговые диалоги — через `register_next_step_handler`.
- Тяжёлая исходящая отправка — в Celery-задачах (`apps/tgbot/tasks.py`), handlers
  не блокируются на `send_message`.

---

## REST API

### Аутентификация

JWT (SimpleJWT): Access 2 часа, Refresh 7 дней.

```bash
# Получить пару токенов
curl -X POST http://localhost:8000/api/token/ \
  -H 'Content-Type: application/json' \
  -d '{"username": "admin", "password": "..."}'

# Обновить access-токен
curl -X POST http://localhost:8000/api/token/refresh/ \
  -H 'Content-Type: application/json' \
  -d '{"refresh": "..."}'

# Использовать
curl http://localhost:8000/api/v1/questions/ \
  -H 'Authorization: Bearer <access>'
```

### Эндпоинты (версия `/api/v1/`)

| Ресурс | Endpoint | CRUD | Роли |
|---|---|---|---|
| Вопросы | `questions/` | full | read: VIEWER+, write: OPERATOR+ |
| Турниры | `tournaments/` | full | read: VIEWER+, write: OPERATOR+ |
| Результаты (баллы) | `results/` | full | read: VIEWER+, write: OPERATOR+ |
| Результаты турниров | `tournament-results/` | full | read: VIEWER+, write: OPERATOR+ |
| Рейтинг | `standings/` | read-only | VIEWER+ |
| Пользователи (PII) | `users/` | read-only | OPERATOR+ |
| Роли | `roles/` | full | read: VIEWER+, write: ADMIN |

- **Пагинация** — `PageNumberPagination`: `?page=2&page_size=50` (max 100).
- **Фильтрация** — `django-filter`: `?tour_id=1`, `?correct_answer=A`,
  `?sender_telegram__telegram_id=111111`.
- **Сортировка** — `?ordering=-points_datetime`.
- **Поиск** — `?search=текст`.
- **Версионирование** — `URLPathVersioning` (`/api/v1/...`).
- **Контракт** — OpenAPI/Swagger: `/api/schema/` и `/api/docs/`.

### Пример

```bash
curl -X POST http://localhost:8000/api/v1/questions/ \
  -H 'Authorization: Bearer <access>' \
  -H 'Content-Type: application/json' \
  -d '{
        "tour_id": 1,
        "tour_question_number_id": 1,
        "question_text": "Какой знак?",
        "answer_a": "A", "answer_b": "B", "answer_c": "C", "answer_d": "D",
        "correct_answer": "A"
      }'
```

---

## Безопасность

- **JWT** — `djangorestframework-simplejwt`: Access 2 ч, Refresh 7 дн, ротация
  refresh-токенов, отдельный `JWT_SECRET` (`SIGNING_KEY`).
- **RBAC** — роли через Django Groups: `ADMIN` (полный доступ), `OPERATOR`
  (контент + чтение результатов), `VIEWER` (только чтение). Группы создаются
  автоматически при миграции (`post_migrate`). Классы разрешений — в
  `apps/tgbot/permissions.py`.
- **AUTH_USER_MODEL** — используется стандартный `auth.User` (JWT/RBAC
  привязаны к нему). Legacy-модель `CustomUser` (связка с `Authorization`)
  остаётся доменной моделью бота и не задействована для аутентификации DRF.
- **OWASP Top 10**:
  - *Injection* — везде Django ORM (параметризованные запросы), без сырого SQL.
  - *Broken Auth* — JWT с короткоживущим access, проверка 401/403 в тестах.
  - *XSS* — `SECURE_BROWSER_XSS_FILTER`, `SECURE_CONTENT_TYPE_NOSNIFF`.
  - *CSRF* — `CsrfViewMiddleware`; API-эндпоинты на JWT (не CSRF-зависимы).
  - *Security Misconfiguration* — `DEBUG=False` в prod, HSTS, `SECURE_SSL_REDIRECT`.
  - *Sensitive Data Exposure* — PII (`users/`) закрыт OPERATOR+; пароли хешируются.
  - *CORS* — `django-cors-headers` с белым списком `CORS_ALLOWED_ORIGINS`.
- **Секреты** — `django-environ` + `.env`; `.env` в `.gitignore`, в репозитории
  только `.env.example`.
- **Скан** — `bandit` в CI.

---

## SQL / PostgreSQL

### Индексы

Добавлены составные (composite) B-tree индексы под горячие запросы бота:

- `Question`: уникальный constraint `(tour_id, tour_question_number_id)` +
  индекс `tour_id` (частый фильтр по туру).
- `PointsTransaction`: `(sender_telegram, question)`,
  `(sender_telegram, transferor_telegram, question)`,
  `(sender_telegram, question, is_done)` — устранение `filter(...).exists()` N+1.
- `PointsTournament`: `(sender_telegram, tournament)`,
  `(sender_telegram, transferor_telegram, tournament)`.
- `Standings`: индексы по `total_points`, `quiz_points`, `tournament_points`.
- `Role`: уникальный `role_name`.

### Оптимизация запросов

- DRF-вьюсеты используют `select_related(...)` для `sender_telegram`,
  `receiver_telegram`, `transferor_telegram`, `question`, `tournament`,
  `participant_telegram` (устраняет N+1).
- Пагинация ограничивает размер ответа.

### EXPLAIN ANALYZE

Для анализа медленных запросов (в консоли `dbshell`):

```sql
EXPLAIN ANALYZE
SELECT * FROM tgbot_pointstransaction
WHERE sender_telegram_id = '111111' AND question_id = 42;
```

Проверяйте, что в плане используется `Index Scan` (не `Seq Scan`) по составным
индексам `idx_pt_sender_question` / `idx_pt_snd_trf_q`.

### Транзакции и конкурентность

Для операций «прочитал → изменил» (например, начисление баллов с последующим
пересчётом рейтинга) следует оборачивать логику в `transaction.atomic()` и при
необходимости `select_for_update()`. Сейчас пересчёт рейтинга выполняется
синхронно в `apps/tgbot/services/points_service.py`; при росте нагрузки эту логику стоит вынести в
Celery-задачу с `transaction.atomic()`.

---

## Асинхронность и Celery

Бот написан на **pyTelegramBotAPI** (синхронный, polling), поэтому асинхронность
реализована через **Celery**: медленная исходящая отправка в Telegram вынесена
из обработчиков в задачи, которые выполняются воркером.

```python
# apps/tgbot/tasks.py (упрощённо)
@shared_task(bind=True, max_retries=3, acks_late=True, reject_on_worker_lost=True)
def send_quiz_result(self, chat_id, text):
    try:
        _bot().send_message(chat_id, text)
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            dead_letter.delay(...)          # финальная неудача -> DLQ
            return
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))
```

- **Exponential backoff** — 60s → 120s → 240s.
- **DLQ** — после исчерпания ретраев сообщение уходит в `dead_letter` (в проде —
  отдельная очередь `dlq` или персистентная таблица для реплея).
- **`acks_late` + `reject_on_worker_lost`** — задача не теряется при падении
  воркера.
- `broadcast_message` — рассылка батчами с rate limiting (через `countdown`).

Запуск воркера:

```bash
poetry run celery -A config worker -l info -Q default,broadcast,dlq
```

### Почему не django-aiogram

Рассматривался переход на `django-aiogram` (aiogram 3, async). Решение —
**оставить pyTelegramBotAPI + Celery**: переписывание обработчиков бота
(`apps/tgbot/handlers/`) на async — рискованная работа, которая не даёт выигрыша,
пока нагрузка невелика. Async-обработка уже покрыта Celery (ретраи, DLQ, горизонтальное
масштабирование воркеров). При необходимости перейти на aiogram позже Celery-
задачи останутся без изменений — поменяется только слой бота.

---

## Observability

- **Structured logging** — JSON-логгер (`config/logging.py`) с correlation id:
  middleware (`apps/tgbot/middleware.py`) читает/генерирует `X-Request-ID` и
  прокидывает его в каждую строку лога.
- **Healthcheck** — `/healthz/` проверяет доступность БД (liveness + readiness);
  используется в Docker `HEALTHCHECK` и `scripts/healthcheck.sh`.
- **Метрики** — `django-prometheus` экспортирует HTTP-метрики (request rate,
  latency, error rate) и (в prod) метрики БД. Endpoint: `/metrics`.
- **Prometheus** — scrape-конфиг в `docker/prometheus.yml` (job `django` →
  `web:8000/metrics`). UI: http://localhost:9090/.
- **Grafana** — автопровижининг датасорса Prometheus и готовый дашборд
  (`docker/grafana/dashboards/django.json`): request rate, p95 latency, error
  rate (5xx), DB queries. UI: http://localhost:3000/ (admin/admin).

### Примеры PromQL

```promql
# RPS по вьюхам
sum(rate(django_http_requests_total_by_view_transport_method_total[5m])) by (view)

# p95 latency
histogram_quantile(0.95,
  sum(rate(django_http_requests_latency_seconds_by_view_method_bucket[5m])) by (le, view))

# 5xx ошибки
sum(rate(django_http_responses_total_by_status_view_method_total{status=~"5.."}[5m]))
```

---

## Тестирование

```bash
poetry run pytest
# покрытие: --cov=apps --cov-fail-under=60
```

Что покрыто:

- **Модели** — constraints (уникальность вопроса/роли), индексы, валидаторы
  (телефон/дата рождения), сигналы (создание `CustomUser`/`Standings`).
- **API** — CRUD, пагинация, фильтрация, сортировка, статусы 400/401/403/404.
- **Tasks** — eager-режим Celery: успех, ретрай → DLQ, `notify_admin`,
  `broadcast_message`.
- **Безопасность** — JWT (получение/обновление/неверный пароль), RBAC
  (viewer/operator/admin, 401/403).
- **Services** — auth_service, points_service (create/update/transfer/answer),
  rating_service (compute_rating), excel_service.
- **Handlers** — start/register/login/logout/main_menu, добавление баллов, викторина.
- **Keyboards** — составы клавиатур.

Покрытие ≥ 60% (порог `--cov-fail-under` в `pyproject.toml`); на последнем прогоне — 69.55% (75 тестов).

---

## CI/CD

`.github/workflows/ci.yml` на каждый push/PR:

0. `pipx install poetry` + `actions/setup-python` (`cache: poetry`)
1. `poetry install --with dev`
2. `ruff check .`
3. `black --check .`
4. `mypy apps config`
5. `bandit -c pyproject.toml -r apps config -q`
6. `pytest --cov=apps --cov-fail-under=60`
7. `cp .env.example .env && docker compose -f docker/docker-compose.yml config -q`

Poetry-кэш через `actions/setup-python` (`cache: poetry`), Python 3.12.

---

## Docker

- **Multi-stage** — builder (Poetry, только runtime-зависимости) → runtime
  (копируется venv, non-root пользователь `app`, healthcheck).
- **Non-root** — `USER app`.
- **Healthcheck** — `/healthz/` через `scripts/healthcheck.sh`.
- **Compose** — `postgres`, `redis`, `web`, `worker` (Celery), `bot`,
  `prometheus`, `grafana`.

```bash
docker compose -f docker/docker-compose.yml up --build
```

---

## System Design и trade-offs

### Почему Celery + Redis, а не синхронная отправка

Отправка сообщений в Telegram — сетевой I/O с возможными таймаутами и лимитами
(rate limit). Синхронная отправка блокировала бы бота. Celery отделяет
обработку от доставки: бот мгновенно отвечает, а доставка идёт асинхронно с
ретраями.

### Почему PostgreSQL, а не SQLite

SQLite удобен для локальной разработки, но не подходит под конкурентный доступ
воркера и API одновременно. PostgreSQL даёт нормальные индексы, constraints,
`EXPLAIN ANALYZE` и конкурентность (MVCC). Для тестов остаётся in-memory SQLite
(быстро и изолированно).

### Почему DRF, а не чистый Django

DRF даёт из коробки сериализацию, ViewSets, пагинацию, фильтрацию,
версионирование, JWT и OpenAPI/Swagger — то, что для REST API пришлось бы
писать вручную.

### Масштабирование

- **Горизонтально** — несколько Celery-воркеров (`--concurrency`), очереди
  `default` / `broadcast` позволяют распределять нагрузку (очередь `dlq` объявлена
  в `-Q`, но пока не используется — `dead_letter` выполняется в `default`).
- **Rate limiting** — `broadcast_message` размазывает отправку через `countdown`.
- **Retry + DLQ** — надёжная доставка при сбоях.

### Отказоустойчивость

- **Redis недоступен** — задачи не теряются благодаря `acks_late` (воркер не
  подтверждает до завершения). Для критичной доставки — `redis` с persistence
  (AOF) или `broker_transport_options` с visibility timeout.
- **Telegram API недоступен** — `send_quiz_result` ретраит с backoff, затем
  уходит в DLQ (сообщение можно переотправить позже).
- **БД недоступна** — `/healthz/` вернёт 503, оркестратор перезапустит контейнер.

---

## Migration Plan

Структура изменена с монолитной на стандартную Django-структуру. Импорты
обновлены; `manage.py`, `wsgi.py`, `asgi.py` и `bot.py` используют новый
`DJANGO_SETTINGS_MODULE`.

| Было | Стало |
|---|---|
| `quiz/` (проект, одиночный `settings.py`) | `config/` + `config/settings/{base,dev,prod,test}.py` |
| `tgbot/` (приложение) | `apps/tgbot/` |
| `requirements.txt` | `pyproject.toml` + `poetry.lock` (Poetry) |
| `res/` | удалено (см. ниже) |
| `bot.py` в корне | остался точкой входа бота; логика вынесена в `apps/tgbot/` |

### Что было в `res/` и куда перенесено

- `res/QuizDb.jpg` (схема БД) — **удалено**; схема заменена на текстовую
  Mermaid-диаграмму в этом README (см. «Архитектура»).
- `res/bot_demo.mp4` (видеодемонстрация, ~36 МБ) — **удалено** (ссылка на демо
  в Google Drive была в оригинальном README, при рерайте не перенесена).

Оба файла остаются в истории git; из рабочей копии удалены, чтобы не раздувать
репозиторий. Секреты перенесены из `quiz/settings.py` в `.env` (см.
`.env.example`), `BOT_TOKEN`/`SECRET_KEY` больше не хранятся в коде.

---

## Ссылка на O2RUS

Проект создан в рамках хакатона **O2RUS** (2024) и занял первое место среди 100
участников. Рекомендуем ознакомиться с организатором мероприятия для контекста
задачи — тестирование водителей.

---

## Known limitations

- **DLQ объявлена, но не используется** — `dead_letter` выполняется в очереди
  `default`; очередь `dlq` присутствует в `-Q`, но routing в неё не настроен.
- **Пересчёт рейтинга синхронный** — `apps/tgbot/services/points_service.py`
  пересчитывает `Standings` в рамках запроса; при росте нагрузки — вынести в
  Celery-задачу с `transaction.atomic()` + `select_for_update()`.
- **`AUTH_USER_MODEL` — стандартный `auth.User`** — `CustomUser` остаётся
  доменной моделью бота и не участвует в DRF-аутентификации.
- **SQLite в тестах, PostgreSQL в prod** — поведение индексов/constraints может
  отличаться; интеграционные тесты на PG не настроены.
- **Покрытие 69.55%** — порог 60% пройден, но `handlers/` и `keyboards/` покрыты
  частично; цель — 80%+.

---

## License

[MIT](./LICENSE)
