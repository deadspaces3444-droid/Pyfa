# Pyfa Web — отдельный гибридный web-клиент

Код в этой папке можно вынести в отдельный репозиторий без зависимости UI от wxPython. Страница работает как статический клиент; Python API добавляет загрузку battle report по ссылке и долговременное SQLite-хранилище EFT-фитов. Внутри настольного Pyfa кнопка импорта передаёт fit обратно нативному Python/EOS.

## Запуск

Требуются Python 3.10+; backend использует только стандартную библиотеку.

```sh
cd web_client
python server.py --host 127.0.0.1 --port 8080
```

Откройте `http://127.0.0.1:8080`. SQLite по умолчанию находится в `~/.local/share/pyfa-web/fits.sqlite3`; путь можно переопределить переменной `PYFA_WEB_DB`. Приложение также можно открыть как `index.html` напрямую: в таком режиме доступны локальная библиотека EFT и разбор заранее сохранённого нормализованного JSON, но недоступны API-загрузка боя и SQLite. Для установленной PWA/Service Worker обслуживайте сайт через HTTPS или localhost.

**Не публикуйте backend в публичную сеть без аутентификации и reverse proxy.** По умолчанию он слушает только localhost. Встроенная SQLite — локальное пользовательское хранилище, не многопользовательская база.

## Возможности

- Библиотека EFT: импорт одного или нескольких блоков, поиск, просмотр, редактирование исходного текста, переименование, удаление, экспорт и JSON backup/restore.
- При запуске Python backend сохранённые фиты синхронизируются с локальной SQLite; без backend они остаются в `localStorage`.
- Разбор боя: загрузка разрешённых ссылок EVE Tools/zKillboard через Python API, прямой browser-side zKillboard/ESI fallback при недоступности backend, или импорт JSON-отчёта Pyfa. Прямой fallback зависит от CORS-заголовков источников. Показываются summary, пилоты, killmail, уничтоженное/выпавшее имущество; неизвестные сведения не выдумываются.
- Локальный каталог 7 128 типов из имеющегося EVE SDE-derived snapshot, фильтр по типам, распознавание строк EFT и ограниченная базовая оценка CPU/Powergrid.
- Внутри настольного Pyfa — импорт выбранного EFT-блока через `Port.importFitFromBuffer`, сохранение в EOS и открытие штатного окна фита.
- PWA shell может работать офлайн; SQLite и URL-загрузка требуют доступного Python backend.

Каталог пересобирается в корне Pyfa командой `node web_client/generate-catalog.js`. Быстрые проверки: `node web_client/test.js` и `python -m unittest web_client.test_server`.

## Ограничения

Это отдельная веб-версия анализа боя и библиотеки фитов, **не замена расчётному движку Pyfa**. CPU/Powergrid-сводка не учитывает навыки, импланты, rigs, состояния модулей, эффекты, модификаторы и всё поведение EOS. Каталог не доказывает правильность размещения по слотам. Перед боевым применением импортируйте fit в настольный Pyfa и проверьте симуляцию.

MIT code license and attribution are in `LICENSE-MIT` and `CREDITS.md`. Pyfa desktop keeps its existing GPL license; EVE Online and related marks are trademarks of CCP hf. See `CREDITS.md` for data attribution.
