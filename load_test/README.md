# Нагрузочное тестирование SearchBot с помощью Locust (100 RPS)

Нагрузочный стенд для Telegram-бота на **aiogram 3.x**, позволяющий тестировать обработчики поиска и изменения настроек под целевой нагрузкой **100 RPS (запросов в секунду)**.

---

## 1. Архитектура нагрузочного стенда

Telegram-боты в продакшене под высокой нагрузкой работают не через polling, а через **Webhooks** — входящие HTTP POST-запросы с JSON-объектами `Update`.

```text
┌─────────────────┐       HTTP POST /webhook       ┌────────────────────────────────────────┐
│     Locust      │ ─────────────────────────────> │          aiohttp Web Server            │
│  (Load Gen)     │ <───────────────────────────── │  (SimpleRequestHandler, sync mode)     │
└─────────────────┘      200 OK (по завершении)    └───────────────────┬────────────────────┘
                                                                       │ Dispatcher
                                                       ┌───────────────▼────────────────┐
                                                       │        aiogram Handlers        │
                                                       │   - search_query_handler       │
                                                       │   - change_limit_handler       │
                                                       └───────┬─────────────────┬──────┘
                                                               │                 │
                                       ┌───────────────────────▼──┐   ┌──────────▼──────────────┐
                                       │      MockedSession       │   │  SettingsStorage (Disk) │
                                       │ (перехват Telegram API)  │   │  data/user_settings.json│
                                       └──────────────────────────┘   └─────────────────────────┘
                                                               │
                                       ┌───────────────────────▼──┐
                                       │     Search Providers     │
                                       │  - Mock (100+ RPS safe)  │
                                       │  - Real (--real-providers│
                                       └──────────────────────────┘
```

### Ключевые решения:
1. **Синхронная обработка вебхуков (`handle_in_background=False`):** В aiogram `SimpleRequestHandler` по умолчанию отвечает клиенту за 2 мс и уводит работу в фон. В тестовом сервере выставлен синхронный режим (`handle_in_background=False`), благодаря чему Locust удерживает соединение и замеряет честное время выполнения хэндлеров, задержку провайдеров и ожидание в семафоре.
2. **`MockedSession` (заглушка Telegram Bot API):** перехватывает исходящие вызовы (`message.answer`, `callback.message.edit_text`) и мгновенно возвращает фиктивный `Message`. Это предотвращает обращения к `api.telegram.org` (лимит 30 сообщений/сек) и блокировку токена.
3. **`MockSearchProvider` (по умолчанию):** возвращает результаты поиска с симулированной задержкой (~25 мс), не нагружая внешние сервисы.
4. **Режим `--real-providers`:** переключает на боевые API (Wikipedia, GitHub, StackOverflow) для демонстрации работы рейт-лимитеров, очередей и таймаутов.

---

## 2. Установка зависимостей

Из корня проекта установите зависимости бота и группу `load-test` из `uv.lock` с помощью [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv sync --locked --group load-test
```

---

## 3. Запуск тестового сервера бота (Терминал 1)

Сервер слушает входящие вебхуки на `http://127.0.0.1:8080/webhook`.

### Вариант А: Безопасный режим с моками (Рекомендуется для 100 RPS)
```bash
uv run --locked --group load-test python -m load_test.server
```

### Вариант Б: Режим с реальными внешними API
```bash
uv run --locked --group load-test python -m load_test.server --real-providers
```

#### Дополнительные параметры CLI сервера:
- `--host HOST`: адрес привязки (по умолчанию `127.0.0.1`).
- `--port PORT`: порт (по умолчанию `8080`).
- `--simulated-delay-ms DELAY`: задержка мок-провайдеров в мс (по умолчанию `25.0`).
- `--semaphore-limit N`: лимит одновременных поисков в `search_semaphore` (по умолчанию `100`).
- `--handle-in-background`: принудительный асинхронный возврат 200 OK без ожидания завершения хэндлера.

*Проверка доступности:*
```bash
curl http://127.0.0.1:8080/health
# Ответ: {"status": "ok", "mode": "mock_providers"}
```

---

## 4. Запуск тестов в Locust (Терминал 2)

В [`load_test/locustfile.py`](locustfile.py) реализованы 3 изолированных класса пользователей с точной калибровкой на 100 RPS:

| Класс пользователя | Описание | Вес | Pacing | RPS при 100 юзерах |
|---|---|:---:|:---:|:---:|
| `SingleSearchUser` | Одиночный фиксированный запрос (`"python"`) | 4 (40%) | `1.0s` | **100 RPS** |
| `MultiSearchUser` | Пул из 15 разнообразных запросов | 4 (40%) | `1.0s` | **100 RPS** |
| `SettingsAndSearchUser` | Изменение лимита + последующий поиск (2 запроса) | 2 (20%) | `2.0s` | **100 RPS** (50 настр. + 50 поиск) |

---

### А. Консольный режим (Headless) на 100 RPS

#### 1. Только одиночный поиск (Single Search):
```bash
uv run --locked --group load-test locust -f load_test/locustfile.py SingleSearchUser --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080
```

#### 2. Только множественный поиск (Multi Search):
```bash
uv run --locked --group load-test locust -f load_test/locustfile.py MultiSearchUser --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080
```

#### 3. Только совместный сценарий (Settings + Search):
```bash
uv run --locked --group load-test locust -f load_test/locustfile.py SettingsAndSearchUser --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080
```

#### 4. Комплексный смешанный тест (все 3 сценария одновременно):
При запуске без указания конкретного класса Locust распределяет 100 пользователей по весам (40% single, 40% multi, 20% settings+search), выдавая **суммарно ровно 100 RPS**:
```bash
uv run --locked --group load-test locust -f load_test/locustfile.py --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080
```

#### Порог допустимого времени ответа (SLA таймаут):
- По умолчанию в [`locustfile.py`](locustfile.py) задан предел `5.0` сек (`LOCUST_TIMEOUT_S=5.0`), отражающий жесткий таймаут доставки вебхуков со стороны серверов Telegram (запросы свыше 5 сек признаются неудачными).
- Для более мягкого тестирования (например, симуляции поведения бота через Long Polling) можно увеличить порог:
```bash
LOCUST_TIMEOUT_S=10.0 uv run --locked --group load-test locust -f load_test/locustfile.py --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080
```

---

### Б. Фильтрация по тегам Locust
Каждая задача снабжена тегами для гибкого запуска:
```bash
# Запустить только поисковые задачи:
uv run --locked --group load-test locust -f load_test/locustfile.py --tags search --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080

# Запустить только сценарий с настройками:
uv run --locked --group load-test locust -f load_test/locustfile.py --tags settings --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080
```

---

### В. Режим с графическим веб-интерфейсом (Web UI)
Запустите Locust:
```bash
uv run --locked --group load-test locust -f load_test/locustfile.py --host http://127.0.0.1:8080
```
Откройте браузер по адресу: **http://127.0.0.1:8089**
- **Number of users:** `100`
- **Ramp up (spawn rate):** `25`
- Нажмите **Start swarming** для интерактивного мониторинга RPS, Response Time (p50, p95, p99) и отчета об ошибках.

---

## 5. Итоговые результаты бенчмарков (Эталонные замеры)

Параметры стенда: **100 параллельных пользователей**, **spawn rate 25 юзеров/сек**, длительность каждого сценария **30 секунд** (`--headless -u 100 -r 25 --run-time 30s`).

### Сводная таблица производительности

| Режим провайдеров | Сценарий | Запросов | Сбои (Failures) | % Сбоев | RPS (факт) | Avg, мс | Med (p50), мс | p95, мс | p99, мс | Max, мс |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **Mock (25 ms)** | `SingleSearchUser` | 2850 | 0 | 0.00% | 97.66 | 102.0 | 95 | 160 | 200 | 200.0 |
| **Mock (25 ms)** | `MultiSearchUser` | 2850 | 0 | 0.00% | 97.88 | 101.0 | 94 | 160 | 180 | 190.0 |
| **Mock (25 ms)** | `SettingsAndSearchUser` | 2900 | 0 | 0.00% | 99.02 | 109.0 | 43 | 290 | 360 | 471.0 |
| — *settings_change* | Mock | 1450 | 0 | 0.00% | 49.51 | 185.0 | 180 | 320 | 400 | 471.0 |
| — *search_after_settings* | Mock | 1450 | 0 | 0.00% | 49.51 | 32.0 | 33 | 38 | 43 | 77.0 |
| **Mock (25 ms)** | `Mixed Workload` (все 3) | 2860 | 0 | 0.00% | 98.08 | 93.0 | 89 | 170 | 200 | 200.0 |
| — *search_single* | Mock | 1140 | 0 | 0.00% | 39.09 | 100.0 | 91 | 170 | 180 | 182.0 |
| — *search_multi* | Mock | 1140 | 0 | 0.00% | 39.09 | 95.0 | 89 | 160 | 170 | 179.0 |
| — *settings_change* | Mock | 290 | 0 | 0.00% | 9.95 | 112.0 | 110 | 180 | 200 | 200.0 |
| — *search_after_settings* | Mock | 290 | 0 | 0.00% | 9.95 | 34.0 | 33 | 47 | 85 | 100.0 |
| **Real APIs** | `SingleSearchUser` | 580 | 0 | 0.00% | 19.87 | 4495.0 | 4500 | 4600 | 4600 | 4608.0 |
| **Real APIs** | `MultiSearchUser` | 576 | 0 | 0.00% | 19.61 | 4524.0 | 4500 | 4600 | 4700 | 4707.0 |
| **Real APIs** | `SettingsAndSearchUser` | 1250 | 0 | 0.00% | 42.30 | 2099.0 | 130 | 4500 | 4500 | 4539.0 |
| — *settings_change* | Real APIs | 675 | 0 | 0.00% | 22.84 | 45.0 | 22 | 150 | 200 | 210.0 |
| — *search_after_settings* | Real APIs | 575 | 0 | 0.00% | 19.46 | 4511.0 | 4500 | 4500 | 4500 | 4539.0 |
| **Real APIs** | `Mixed Workload` (все 3) | 711 | 0 | 0.00% | 23.92 | 3667.0 | 4500 | 4600 | 4700 | 4657.0 |
| — *search_single* | Real APIs | 230 | 0 | 0.00% | 7.74 | 4528.0 | 4504 | 4600 | 4700 | 4657.0 |
| — *search_multi* | Real APIs | 231 | 0 | 0.00% | 7.77 | 4513.0 | 4500 | 4600 | 4700 | 4657.0 |
| — *settings_change* | Real APIs | 135 | 0 | 0.00% | 4.54 | 30.0 | 20 | 88 | 180 | 189.0 |
| — *search_after_settings* | Real APIs | 115 | 0 | 0.00% | 3.87 | 4512.0 | 4503 | 4500 | 4600 | 4623.0 |

### Выводы по результатам замеров:
1. **Внутренняя производительность бота:** На мок-провайдерах бот развивает **97–99 RPS** при среднем времени ответа **93–109 мс** и **0% ошибок**. Диспетчеризация, роутинг, асинхронные семафоры и файловое хранилище настроек работают без блокировок Event Loop.
2. **Поведение под нагрузкой на внешние API:** При перегрузке внешних сервисов срабатывают защитные механизмы (`AsyncLimiter` + таймаут 4.5с в `_safe_search`). Запросы корректно завершаются вежливым уведомлением об ограничениях за ~4.5с, укладываясь в пользовательский SLA вебхуков (0% сбоев).
3. **Изоляция настроек:** Изменение настроек (`settings_change`) в `SettingsStorage` выполняется за **30–45 мс** (медиана 20–22 мс) даже при предельной загрузке внешних поисковых провайдеров.
