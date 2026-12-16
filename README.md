# RateWatch API

REST API для спостереження за офіційними курсами валют НБУ: поточні курси, історія, статистика,
конвертер та персональні списки спостереження з пороговими сповіщеннями.
Курсова робота з дисципліни «Мережні інформаційні технології».

**Стек:** Python 3, FastAPI, SQLAlchemy + SQLite, httpx, Nginx + systemd (розгортання).
**Зовнішнє джерело:** API НБУ `https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange`.

## Запуск локально
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env            # задайте ADMIN_API_KEY
.venv/bin/uvicorn app.main:app --port 8000
```
Вебінтерфейс: http://127.0.0.1:8000/ · Swagger: http://127.0.0.1:8000/docs · Тести: `.venv/bin/python -m pytest`

## Автентифікація
Усі `/api/*` вимагають заголовок `X-API-Key`. Без ключа або з хибним: `401`. Ключ без прав: `403`.
Ролі: `admin` (керує ключами) і `user` (курси та власний список). У БД лише SHA-256 хеші ключів.
Перший admin-ключ береться зі змінної `ADMIN_API_KEY`. Ліміт: `RATE_LIMIT_PER_MINUTE` на ключ, далі `429`.
Журнал звернень (ключ, час, шлях, статус) у таблиці `request_logs`, власні записи: `GET /api/usage`.

## Карта ендпоінтів
Службові (публічні, без ключа, не входять до 10 обов'язкових):

| Метод і шлях | Опис |
|---|---|
| `GET /health` | чи працює сервіс |
| `GET /version` | версія застосунку та git-хеш (автоматично) |
| `GET /docs`, `/openapi.json` | Swagger UI і схема OpenAPI |

Основні (15, потрібен `X-API-Key`):

| Метод і шлях | Доступ | Опис |
|---|---|---|
| `POST /api/keys` | admin | створити ключ (показується один раз) |
| `GET /api/keys` | admin | перелік ключів |
| `DELETE /api/keys/{id}` | admin | відкликати ключ |
| `GET /api/rates` | будь-який | поточні курси всіх валют НБУ |
| `GET /api/rates/convert?from=&to=&amount=` | будь-який | конвертація |
| `GET /api/rates/{code}` | будь-який | курс однієї валюти |
| `GET /api/rates/{code}/history?days=` | будь-який | історія курсу |
| `GET /api/rates/{code}/stats?days=` | будь-який | мін, макс, середнє, зміна % |
| `POST /api/watchlist` | власник | додати поріг спостереження |
| `GET /api/watchlist` | власник | мій список |
| `GET /api/watchlist/{id}` | власник | один запис |
| `PUT /api/watchlist/{id}` | власник | змінити поріг/примітку |
| `DELETE /api/watchlist/{id}` | власник | видалити |
| `GET /api/alerts` | власник | які пороги спрацювали |
| `GET /api/usage` | будь-який | журнал моїх звернень |

## Коли НБУ недоступний
Курси кешуються в БД. Якщо НБУ не відповідає, віддаються збережені дані з `"stale": true`; якщо кешу немає, повертається `503`.

## Розгортання
Див. `deploy/DEPLOY.md` (Nginx, systemd, certbot).
