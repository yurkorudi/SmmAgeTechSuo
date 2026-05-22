# SmmAge Tech Support

Система тікетів для клієнтів: Telegram-бот приймає звернення, технічна група бере їх у роботу та закриває з коментарем, Flask показує статистику.

## Перший запуск

1. Створіть базу MySQL:

```sql
CREATE DATABASE smmage_support CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

2. Скопіюйте `.env.example` у `.env` і заповніть значення:

```powershell
Copy-Item .env.example .env
```

3. Встановіть залежності:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

4. Створіть таблиці:

```powershell
python -m app.init_db
```

5. Запустіть бота:

```powershell
python -m bot.main
```

6. Запустіть веб-статистику:

```powershell
flask --app app.web run --debug
```

## Основний сценарій

- Клієнт пише боту `/start`, потім `/ticket`.
- Бот створює тікет і надсилає його у технічну групу.
- Спеціаліст натискає `Взяти тікет`.
- Клієнт отримує повідомлення, що тікет взято в роботу.
- Спеціаліст натискає `Виконано`, після чого надсилає коментар у групу.
- Клієнт отримує фінальний статус і коментар.
