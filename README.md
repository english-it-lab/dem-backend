# Бэкенд (Digital Event Manager API)

FastAPI + PostgreSQL. Зависимости — **uv**, ORM — **SQLAlchemy 2.0** (async), миграции — **Alembic**. Код разбит на слои (repository → service → adapter), чтобы хранение, бизнес-правила и HTTP-доставка не смешивались.

## Требования

- Python 3.12 (версия закреплена в `.python-version`)
- [uv](https://github.com/astral-sh/uv) — зависимости описаны в `pyproject.toml` + `uv.lock`
- Docker — для PostgreSQL (и, по желанию, для запуска всего стека)

## Быстрый старт

```bash
uv sync && cp .env.example .env
docker compose up db -d
uv run alembic upgrade head && uv run uvicorn app.main:app --reload
```

API: `http://localhost:8000`, Swagger UI: `http://localhost:8000/docs`.

Любую команду внутри виртуального окружения запускайте через `uv run <команда>`.

## Отправка кодов по почте

После копирования `.env.example` в `.env` укажите SMTP-настройки ящика, с которого будут уходить письма. Сервер должен поддерживать TLS с начала соединения (`SMTP_SSL`). Для Mail.ru укажите полный адрес ящика и пароль для внешнего приложения с правом отправки писем. [Инструкция Mail.ru по настройке SMTP](https://help.mail.ru/mail/login/mailer/)

```dotenv
SMTP_SERVER=smtp.mail.ru
SMTP_PORT=465
EMAIL_LOGIN=your-address@mail.ru
EMAIL_PASSWORD=your-app-password
```

Подставьте свои значения в локальный `.env` и перезапустите API. Файл `.env` исключён из Git.

Если у вас нет своего почтового ящика для отправки тестовых писем, за логином и паролем тестового SMTP-ящика обращайтесь в Telegram. [@yuriygolyshev](https://t.me/yuriygolyshev)

### Проверка через Swagger

1. Откройте [Swagger UI](http://127.0.0.1:8000/docs) и вызовите `POST /api/v1/auth/request-code` с адресом ящика, к которому у вас есть доступ.
2. Возьмите код из полученного письма. Если письма нет, проверьте папку «Спам» и лог бэкенда. API может вернуть `204`, даже если SMTP-отправка завершилась ошибкой.
3. Вызовите `POST /api/v1/auth/login` с тем же email и кодом. При успешном входе API вернёт `200` и `access_token`.

### Ошибка проверки TLS-сертификата

Если Python сообщает `CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate`, остановите локальный API и запустите его из корня репозитория с набором доверенных сертификатов `certifi`. Настройка действует для этого процесса Python и сохраняет проверку сертификата и имени SMTP-сервера. [Документация Python о проверке TLS](https://docs.python.org/3.12/library/ssl.html#ssl.create_default_context)

```bash
uv run --with certifi python -c "import certifi, os, uvicorn; os.environ['SSL_CERT_FILE'] = certifi.where(); uvicorn.run('app.main:app', host='127.0.0.1', port=8000)"
```

## Структура проекта

```
app/
  adapters/api        # роутеры FastAPI + DI-зависимости (слой доставки)
  core                # конфигурация
  db                  # async engine и сессии
  models              # ORM-модели SQLAlchemy (metadata для Alembic)
  repositories        # слой хранения
  schemas             # Pydantic DTO
  services            # бизнес-логика
alembic/              # окружение миграций + версии
tests/                # pytest (моки + SQLite в памяти; внешняя БД не нужна)
docs/                 # API, техническое задание и уставы проекта
Dockerfile            # production-образ на uv
```

Подробная карта и правила для участников — в `AGENTS.md`.
Контракт каталога — в [GET /api/v1/events/](docs/api-events.md).

## Режимы запуска

| Режим | Команда | Примечания |
|-------|---------|------------|
| БД в Docker, API локально (по умолчанию) | `docker compose up db -d` + `uv run uvicorn app.main:app --reload` | в `.env` стоит `DB_HOST=localhost`; самый быстрый hot-reload |
| Всё в Docker | `docker compose up --build` | контейнер api сам ставит `DB_HOST=db`, монтирует `app/` и перезапускается при изменениях; миграции применяются на старте |

PostgreSQL опубликован на `localhost:5432` с учётными данными из `.env`.

Фронтенд ходит в API через прокси по относительному пути `/api/v1` (dev-сервер Vite или nginx), поэтому для стандартных портов CORS настраивать не нужно. Если браузер обращается к API напрямую с другого origin, добавьте его в `CORS_ORIGINS` в `.env` (через запятую).

## Миграции

```bash
# создать новую ревизию после изменения app/models
uv run alembic revision --autogenerate -m "короткое описание"

# применить миграции
uv run alembic upgrade head

# применить внутри запущенного docker compose
docker compose exec api uv run alembic upgrade head
```

Alembic берёт metadata из `app.models.Base`. Проверяйте сгенерированный diff: autogenerate не видит переименования и часть ограничений.

## Как добавить сущность (на примере университетов)

1. **Схема** — `app/schemas/__init__.py` (все DTO в одном файле: `UniversityBase` / `UniversityCreate` / `UniversityRead` / `UniversityUpdate`)
2. **Репозиторий** — `app/repositories/university.py`
3. **Сервис** — `app/services/university.py`
4. **Фабрика** — `get_university_service` в `app/adapters/api/dependencies.py`
5. **Роутер** — `app/adapters/api/v1/universities.py`, подключение в `app/adapters/api/v1/__init__.py`
6. **Тесты** — `tests/api/test_universities.py`

Роутеры зависят только от сервисов и никогда не обращаются к репозиториям напрямую.

## Тесты и линтер

```bash
uv run pytest
uv run ruff check .
uv run ruff format .
```

## CI/CD и релизы

Пайплайн описан в `.github/workflows/ci.yml`.

- На каждом PR запускаются `ruff`, `pytest`, проверка миграций на чистом PostgreSQL (`alembic upgrade head`, `alembic check`, откат и повторное применение), сборка образа и скан Trivy. Отдельный workflow проверяет, что заголовок PR соответствует Conventional Commits.
- После merge в `main` образ публикуется в GHCR как `ghcr.io/english-it-lab/dem-backend:sha-<коммит>`, а release-please обновляет PR «chore(main): release X.Y.Z» с CHANGELOG.
- Merge этого PR создает тег `vX.Y.Z` и GitHub Release. Уже проверенный образ получает теги `X.Y.Z` и `X.Y` без пересборки, к релизу прикладывается `openapi.json`, а в репозиторий `dem-deploy` уходит PR с новой версией.

Версия вычисляется из сообщений коммитов: `fix:` дает patch, `feat:` дает minor (до 1.0.0), `feat!:` или `BREAKING CHANGE:` дает major. Поэтому PR лучше вливать через squash merge с заголовком в формате Conventional Commits.

Выкатка на стенды описана в репозитории `dem-deploy`.

## Swagger UI

После запуска сервера интерактивная документация доступна по адресу `http://localhost:8000/docs`.
