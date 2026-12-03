# Книги — учебный проект для ЛЗ 13 (тесты)

Минимальный сайт на Django: список книг с поиском и пагинацией, вход,
создание и редактирование своих книг.

## Установка

```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux / macOS
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Сайт: http://127.0.0.1:8000/books/ (вход: /accounts/login/, админка: /admin/).

## Запуск тестов — одной командой

```bash
python manage.py test
```

Один класс или один тест:

```bash
python manage.py test books.tests.PriceTests
python manage.py test books.tests.NegativeScenariosTests.test_foreign_book_edit_returns_404
```

## Покрытие

```bash
coverage run manage.py test
coverage report
coverage html          # подробный отчёт в папке htmlcov/index.html
```

## Что покрыто тестами (books/tests.py)

| Группа | Что проверяется |
|---|---|
| Модульные | `apply_discount` (10 %, 0 %, 50 %, отрицательная и >100 % скидка), `Book.__str__`, `price_with_discount` |
| Список и поиск | страница 200, поиск находит / не находит, пагинация (5 на страницу), `?page=999`, поиск + страница |
| Создание | форма открывается, POST -> редирект -> запись в БД с владельцем, редактирование своей книги |
| Негативные | пустое название, название из пробелов, отрицательная цена, чужая книга (GET и POST -> 404), несуществующая книга -> 404, аноним -> редирект на вход, POST анонима ничего не создаёт, POST без CSRF-токена -> 403 |

Тесты независимы: каждый сам создаёт данные, Django использует отдельную
тестовую базу, рабочая `db.sqlite3` не затрагивается.
