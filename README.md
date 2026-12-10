# Гранд сводка ИД

Десктопное приложение для совместной работы над исходными данными проточных частей турбин.

## Окружение

Windows x64, Python **3.12+** 64-bit. Виртуальное окружение в корне проекта: папка **`venv`** (как на рабочих ПК) или **`.venv`**.

Пакеты — `requirements.txt`. При запуске из исходников недостающие **основные** пакеты ставит `src/bootstrap.py`. **`pywin32` не обязателен**: без него программа и exe запускаются, «🛠 Связаться с ОАП» открывает черновик Outlook через PowerShell/COM.

На рабочем ПК pypi.org часто недоступен (SSL). Не вызывайте `py -3 -m pip install` и не обновляйте pip, если пакеты уже стоят в venv. Пропуск автоустановки: `GRAND_SUMMARY_SKIP_BOOTSTRAP=1`.

## Сборка exe

Из **корня** проекта. Не `py -3 compile.py`: это системный Python, pip лезет на pypi и падает по SSL.

Если приглашение `(venv)`:

```powershell
python compile.py
```

Иначе (папка `venv`, типичный рабочий ПК):

```powershell
.\venv\Scripts\python.exe compile.py
```

Если окружение в `.venv`:

```powershell
.\.venv\Scripts\python.exe compile.py
```

`compile.py` / `compile.bat` сами переключаются на `venv` или `.venv`, если они есть. Без pywin32 сборка не ставит его с pypi. Двойной щелчок: `compile.bat` (в конце ждёт клавишу). На шару обновлений само не копирует.

Итог в `dist/`:

```text
dist/
├─ GrandSummary.exe              ← лаунчер
├─ manifest.json
└─ releases/<APP_VERSION>/
   └─ GrandSummary.exe           ← приложение
```

Версия — `APP_VERSION` в `src/app_info.py`. Папка `data` с базой и папка `бекап` появляются рядом с лаунчером — их можно переносить вместе с программой. Каталог `dist` можно копировать целиком.

## PyCharm на новом компьютере

1. Откройте папку проекта.
2. Settings → Python Interpreter → Add Interpreter → Virtualenv: папка `venv` или `.venv` в корне проекта, базовый Python 3.12+.
3. Запустите конфигурацию **«Гранд сводка»** (зелёный треугольник).

При первом запуске программа сама ставит пакеты из `requirements.txt` в выбранный интерпретатор. Повторные запуски это пропускают, пока список пакетов не изменится.

Конфигурации в репозитории:

- **Гранд сводка** — окно Windows (`run_desktop.py`)
- **Гранд сводка API** — сервер для браузера (`run_web.py`, порт 8000)
- **Гранд сводка тесты** — `pytest tests`

Нужна сеть на первый `pip`. Node.js для десктопа не нужен.

## Запуск как программа (окно Windows)

```powershell
python run_desktop.py
```

Или `.\venv\Scripts\python.exe run_desktop.py`. Не `py -3`, если собираете/запускаете из venv.

Откроется окно «Гранд сводка ИД». Браузер и второй терминал не нужны. Закрытие окна завершает программу.

## Запуск в браузере (разработка)

Конфигурация PyCharm **«Гранд сводка API»** или:

```powershell
python run_web.py
```

Либо вручную:

```powershell
python -m uvicorn backend.main:app --reload --port 8000
```

В другом терминале:

```powershell
cd frontend
npm run dev
```

Откройте http://127.0.0.1:5173 — фронт проксирует `/api` на порт 8000.

Имя пользователя Windows подставляется автоматически.

## Настройки

- `GRAND_SUMMARY_DB` — путь к SQLite или URL (`sqlite:///...`, `postgresql://user:pass@host/db`). По умолчанию `data/grand_summary.db`.
- `GRAND_SUMMARY_ACL` — JSON с списками `editors` / `readers`. По умолчанию `data/acl.json` (`"editors": ["*"]`).
- `templates/rules.json` — справочники и правила унификации.
- `templates/triangle_mapping.json` — подписи файла тепловиков → ключи каталога.
- Каталог объектов читается с шары `\\fileserver\УТЗ\10 Служба технического директора\05 СКБт!Общая\objects` (только чтение). Переопределение: `GRAND_SUMMARY_OBJECTS_DIR` / `GRAND_SUMMARY_OBJECTS_FILE`.
- База материалов — `\\fileserver\УТЗ\...\APP_Directory\Material_Lib\БД Материалов`. Переопределение: `GRAND_SUMMARY_MATERIALS_DIR`.

## Вкладки

1. **Объект и треугольники** — выбор объекта, импорт Excel тепловиков.
2. **Таблица ИД** — шаблон `ТЗ/default.XLS`, режимы просмотра и редактирования, жёлтый черновик, зелёное сохранение с комментарием, кнопка «Редактировать структуру».
3. **Отчёт** — служебная записка Word с подсветкой изменений.

В меню «Справка»: инструкция, журнал изменений приложения (поиск и дерево версий) и журнал изменений пользователей (таблица / лента).

## Тесты

```powershell
python -m pytest tests -q
```
