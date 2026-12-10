Колёса для сборки и запуска без pypi.org (рабочий ПК, SSL).

`compile.py` и `src/bootstrap.py` ставят пакеты так:

```text
python -m pip install --no-index --find-links vendor/wheels …
```

Не удаляйте `.whl`. Обновить с машины с интернетом:

```powershell
py -3 -m pip download reportlab pyinstaller openpyxl python-multipart httpx -d vendor\wheels --only-binary=:all: --python-version 312 --platform win_amd64 --implementation cp --abi cp312
```
