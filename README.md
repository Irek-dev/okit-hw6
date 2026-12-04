# ОКиТ: ДЗ №6

Статический анализ Python-клиента и тесты с исходным Java-сервером.
Правки и диагностика по заданию перечислены в [REPORT.md](REPORT.md).

## Локальный запуск

Нужны Python 3.13 и Java 21 в PATH. Сервер уже в `server/`, отдельно
запускать его не надо: два системных теста сами поднимают JAR на свободном
порту, ждут готовности и останавливают процесс. База и лог остаются во
временной папке pytest, а не в репозитории.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
bash scripts/check.sh
```

Команда запускает Black → Flake8 → Cognitive Complexity → Pyrefly →
Vulture → Bandit → pytest. Если любой шаг не прошёл, общий код возврата
ненулевой. Результаты всех шагов записываются в `static-analysis.md`.

Для проверки только тестов достаточно `python -m pytest -q`.
Для отдельного анализа тестов: `python -m vulture tests` и
`python -m bandit -r tests`. Результаты этих двух команд объяснены в отчёте.

## GitHub Actions

При push и pull request выполняется та же команда `bash scripts/check.sh`.
Фактический отчёт появляется в Summary и в артефакте `static-analysis`.
Архив для сдачи должен содержать `GitHubURL.txt` с адресом опубликованного
репозитория и аналитический отчёт. Локальная копия адрес не подставляет.
