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

Активируйте виртуальное окружение и установите зависимости:

```bash
source .venv/bin/activate
pip install -r requirements.txt
```
*(Используется стабильная версия `locust==2.46.6`)*

---

## 3. Запуск тестового сервера бота (Терминал 1)

Сервер слушает входящие вебхуки на `http://127.0.0.1:8080/webhook`.

### Вариант А: Безопасный режим с моками (Рекомендуется для 100 RPS)
```bash
python -m load_test.server
```

### Вариант Б: Режим с реальными внешними API
```bash
python -m load_test.server --real-providers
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
locust -f load_test/locustfile.py SingleSearchUser --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080
```

#### 2. Только множественный поиск (Multi Search):
```bash
locust -f load_test/locustfile.py MultiSearchUser --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080
```

#### 3. Только совместный сценарий (Settings + Search):
```bash
locust -f load_test/locustfile.py SettingsAndSearchUser --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080
```

#### 4. Комплексный смешанный тест (все 3 сценария одновременно):
При запуске без указания конкретного класса Locust распределяет 100 пользователей по весам (40% single, 40% multi, 20% settings+search), выдавая **суммарно ровно 100 RPS**:
```bash
locust -f load_test/locustfile.py --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080
```

---

### Б. Фильтрация по тегам Locust
Каждая задача снабжена тегами для гибкого запуска:
```bash
# Запустить только поисковые задачи:
locust -f load_test/locustfile.py --tags search --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080

# Запустить только сценарий с настройками:
locust -f load_test/locustfile.py --tags settings --headless -u 100 -r 25 --run-time 1m --host http://127.0.0.1:8080
```

---

### В. Режим с графическим веб-интерфейсом (Web UI)
Запустите Locust:
```bash
locust -f load_test/locustfile.py --host http://127.0.0.1:8080
```
Откройте браузер по адресу: **http://127.0.0.1:8089**
- **Number of users:** `100`
- **Ramp up (spawn rate):** `25`
- Нажмите **Start swarming** для интерактивного мониторинга RPS, Response Time (p50, p95, p99) и отчета об ошибках.
