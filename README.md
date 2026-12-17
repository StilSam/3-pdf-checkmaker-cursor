# PDF Checkmaker

Интерактивное консольное приложение выбирает CSV/JSON-файл и HTML-шаблон, создаёт PDF через WeasyPrint и автоматически открывает результат.

## Требования

- Python 3.10 или новее
- Для WeasyPrint могут потребоваться системные библиотеки проекта (см. раздел установки ниже)

## Установка

Из корня проекта:

```bash
python -m venv .venv
```

Активировать окружение:

Windows (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

Если PowerShell запрещает запуск скриптов, для текущего окна можно разрешить их запуск временно:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Или активировать окружение из командной строки `cmd.exe`:

```bat
.venv\Scripts\activate.bat
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Установить зависимости:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

На macOS, если установщик WeasyPrint сообщает о системных библиотеках, установите Homebrew-пакеты:

```bash
brew install pango libffi
```

На Windows для WeasyPrint нужны native-библиотеки GObject/Pango. Самый простой вариант — установить MSYS2:

1. Установите [MSYS2](https://www.msys2.org/) в стандартный каталог `C:\msys64`.
2. Откройте ярлык **MSYS2 MINGW64** и выполните:

```bash
pacman -Syu
```

После запроса на закрытие оболочки откройте снова **MSYS2 MINGW64** и выполните:

```bash
pacman -S --needed mingw-w64-x86_64-pango
```

3. Проверьте наличие библиотеки:

```powershell
Test-Path C:\msys64\mingw64\bin\libgobject-2.0-0.dll
```

Команда должна вывести `True`.

4. Перед запуском приложения в том же окне PowerShell добавьте каталог DLL во временный `PATH`:

```powershell
$env:PATH = "C:\msys64\mingw64\bin;$env:PATH"
cd "D:\User\Documents\ZeroCoder\ZC-AIc-WC-2026-12\3-pdf-checkmaker-cursor"
.\.venv\Scripts\Activate.ps1
python main.py
```

Для постоянного запуска добавьте `C:\msys64\mingw64\bin` в переменную `PATH` пользователя через «Изменение переменных среды Windows» и откройте новое окно терминала. Архитектура Python и MSYS2 должна совпадать: для обычного 64-битного Python используйте каталог MINGW64.

## Запуск

```bash
python main.py
```

Скрипт выводит найденные данные и шаблоны, после чего последовательно предлагает выбрать:

1. CSV/JSON-файл из `data/`;
2. HTML-шаблон из `templates/`;
3. номер invoice/check.

PDF сохраняется в `output/` и автоматически открывается системной программой (`startfile` на Windows, `open` на macOS, `xdg-open` на Linux). В macOS и Windows кириллица поддерживается локальными шрифтами из `fonts/` при наличии правил `@font-face` в шаблоне.

## Формат данных

CSV:

- поле идентификатора должно называться `invoice_id`;
- товары объединяются по одинаковому `invoice_id`;
- поддерживаемые поля товаров: `item_name`/`name`, `qty`/`quantity`, `unit`, `price`/`unit_price`.

JSON:

- поддерживается объект или список записей;
- вложенные массивы ищутся в ключах `invoices`, `checks`, `data` или `records`;
- поддерживается идентификатор `invoice_id`, `check_id` или `id`;
- поля продавца и покупателя могут быть строками или объектами `{name, inn, address}`;
- товары находятся в массиве `items`.
