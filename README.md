# AnimeCardsReload

Telegram-бот «AnimeCards» — коллекционная карточная игра: гача-баннеры, инвентарь, экономика (йены), магазин, реферальная система, VIP, промокоды, титулы и PvP-арена с сезонами.

Проект является Telegram-only приложением: единственная точка входа запуска бота.

## Стек

- Python 3.14+
- [aiogram 3](https://github.com/aiogram/aiogram) — Telegram-фреймворк
- [SQLAlchemy 2.x](https://www.sqlalchemy.org/) (asyncio) — работа с БД
- PostgreSQL (asyncpg) / SQLite (aiosqlite) — хранилище данных
- Redis — FSM-хранилище диспетчера (состояния и данные пользователей)
- [Dishka](https://github.com/realmhost/dishka) — Dependency Injection
- [Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) — конфигурация из `.env`
- [uv](https://docs.astral.sh/uv/) — управление зависимостями и запуска
- pytest + pytest-asyncio — тесты

## Требования к окружению

- Python 3.14+ (версия фиксируется в `.python-version`)
- uv
- PostgreSQL (или SQLite для локальной разработки)
- Redis

## Установка зависимостей

```bash
uv sync
```

Команда создаст виртуальное окружение `.venv` и установит все зависимости из `uv.lock`.

## Настройка `.env`

Файл конфигурации находится в `src/animecards/backend/.env`:

```env
BOT_TOKEN=токен_бота_from_BotFather
DB_URL=postgresql+asyncpg://user:password@host:5432/animecards
# либо SQLite:
# DB_URL=sqlite+aiosqlite:///path/to/db.sqlite3

DB_ECHO=false
REDIS_URL=redis://localhost:6379/0
```

| Переменная  | Обязательная | Описание                                            |
| ----------- | ------------ | --------------------------------------------------- |
| `BOT_TOKEN` | да           | Токен Telegram-бота                                 |
| `DB_URL`    | да           | URL базы данных (PostgreSQL или SQLite)             |
| `DB_ECHO`   | нет          | Логирование SQL-запросов (по умолчанию `false`)     |
| `REDIS_URL` | нет          | URL Redis (по умолчанию `redis://localhost:6379/0`) |

Файл `.env` не попадает в git (см. `.gitignore`).

## Запуск бота

```bash
uv run animecards
```

При запуске:

1. Создаётся контейнер Dishka (провайдеры конфигурации, БД и сервисов).
2. Инициализируется база данных (создание таблиц при отсутствии).
3. Создаётся бот и диспетчер с Redis-хранилищем, middlewares и фильтрами.
4. Все роутеры регистрируются автоматически (см. «Архитектура»).
5. Запускается фоновая PvP-задача (подбор соперников, завершение сезонов).
6. Бот переходит в polling.

Остановка — `Ctrl+C`: фоновые задачи отменяются, сессии и соединения освобождаются.

## Запуск тестов

```bash
uv run pytest
```

Тесты используют SQLite во временных каталогах и не требуют реального Telegram-токена, PostgreSQL или Redis.

## Архитектура

```mermaid
graph TD
    T[Telegram] --> D[aiogram Dispatcher]
    D --> M[Middlewares / Filters]
    M --> H[Handlers]
    H --> DI[Dishka DI]
    DI --> S[Services]
    S --> R[Repositories]
    R --> DB[(PostgreSQL / SQLite)]
    D --> FS[(Redis FSM storage)]
    SCHED[PvP Scheduler] --> S
```

- **`src/animecards/__init__.py`** — точка входа (`animecards`): сборка контейнера Dishka, инициализация БД, создание бота и диспетчера, запуск фоновой задачи и polling, корректное завершение.
- **`src/animecards/backend/bot/`** — Telegram-слой:
  - `handlers/` — роутеры aiogram; регистрируются автоматически через `pkgutil` (`setup_routers`);
  - `middlewares/` — антиспам (throttling) и обновление данных пользователя;
  - `filters/` — пользовательские фильтры (например, только личные сообщения);
  - `keyboards/`, `messages/` — клавиатуры и тексты;
  - `services/` — сервисы, работающие с Telegram (изображения профиля/баннера/реферального QR, уведомления);
  - `clients/` — HTTP-клиенты внешних сервисов рендеринга изображений;
  - `utils/` — настройки диспетчера, логгер, PvP-планировщик, форматирование;
  - `pagination.py` — система пагинации с реестром целей.
- **`src/animecards/backend/services/`** — бизнес-логика: гача (`gachaservice`), PvP (`pvpservice`), рефералы, промокоды, магазин, инвентарь, предметы, титулы, VIP, сезоны, баннеры, профили, пользователи.
- **`src/animecards/backend/providers/`** — Dishka-провайдеры: `ConfigProvider`, `DatabaseProvider`, `ServiceProvider`. Все провайдеры регистрируются в одном месте — в точке входа.
- **`src/animecards/database/`** — модели SQLAlchemy, репозитории, создание engine/sessionmaker и инициализация БД.
- **`src/animecards/schemas/`** — Pydantic-схемы для наград, PvP-эффектов и титулов.
- **`scripts/`** — утилиты: добавление карт, миграции данных и переименования моделей.
- **`src/assets/`** — изображения карт, баннеров, предметов и фонов.

### Ключевые решения

- **Dependency Injection** — все зависимости хендлеров получаются через `FromDishka[...]`; контейнер настраивается для aiogram (`setup_dishka`) в точке входа.
- **Автоматическая регистрация роутеров** — каждый публичный модуль в `bot/handlers/` с атрибутом `router` подключается к диспетчеру автоматически.
- **Фоновые задачи** — PvP-планировщик запускается как `asyncio.Task` и отменяется при остановке приложения.
- **Бизнес-логика отделена от Telegram-хендлеров** — хендлеры только оркестрируют вызовы сервисов и форматирование ответов.
