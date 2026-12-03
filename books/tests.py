"""
Автотесты ЛЗ 13.

Каждый тест — один сценарий и строится по схеме Arrange – Act – Assert:
  Arrange — подготовить данные (пользователь, книги, вход на сайт)
  Act     — выполнить действие (открыть страницу или отправить форму)
  Assert  — проверить результат (код ответа, текст, запись в БД)

Запуск всех тестов:      py manage.py test
Запуск одного класса:    py manage.py test books.tests.PriceTests
Тесты независимы: Django создаёт отдельную тестовую базу, db.sqlite3 не трогается.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import Book
from .services import apply_discount

# Модель пользователя, которая используется в проекте (стандартная User)
User = get_user_model()


def make_book(owner, title="Web", author="Author", price="100"):
    """Вспомогательная функция: быстро создаёт книгу в тестовой БД."""
    return Book.objects.create(title=title, author=author, price=Decimal(price), owner=owner)


# =====================================================================
# МОДУЛЬНЫЕ ТЕСТЫ — проверяют отдельную функцию или метод, без страниц сайта
# =====================================================================

class PriceTests(TestCase):
    """Функция apply_discount из books/services.py (расчёт цены со скидкой)."""

    def test_apply_discount(self):
        # Скидка 10% от 100 -> 90
        self.assertEqual(apply_discount(100, 10), Decimal("90"))

    def test_zero_discount(self):
        # Скидка 0% -> цена не меняется
        self.assertEqual(apply_discount(100, 0), Decimal("100"))

    def test_half_discount(self):
        # Скидка 50% от 200 -> 100
        self.assertEqual(apply_discount(200, 50), Decimal("100"))

    def test_negative_discount_raises(self):
        # Негативный случай: отрицательная скидка недопустима -> ValueError
        with self.assertRaises(ValueError):
            apply_discount(100, -5)

    def test_discount_over_100_raises(self):
        # Негативный случай: скидка больше 100% недопустима -> ValueError
        with self.assertRaises(ValueError):
            apply_discount(100, 101)


class BookModelTests(TestCase):
    """Методы модели Book из books/models.py."""

    def setUp(self):
        # Arrange: перед каждым тестом создаём пользователя-владельца
        self.user = User.objects.create_user("u", password="p")

    def test_str_returns_title(self):
        # Строковое представление книги — её название
        self.assertEqual(str(make_book(self.user, title="Django")), "Django")

    def test_price_with_discount(self):
        # Метод модели считает цену со скидкой: 200 минус 25% = 150
        book = make_book(self.user, price="200")
        self.assertEqual(book.price_with_discount(25), Decimal("150"))


# =====================================================================
# ИНТЕГРАЦИОННЫЕ ТЕСТЫ: список, поиск, пагинация
# Проверяют страницу целиком: запрос -> view -> БД -> шаблон -> ответ
# Сценарий пользователя: открыл список, поискал книгу, перелистнул страницы
# =====================================================================

class BookListTests(TestCase):
    def setUp(self):
        # Arrange: 12 книг "Book 01".."Book 12" + "Django Web" = 13 записей.
        # При 5 записях на странице получается 3 страницы: 5 + 5 + 3.
        self.user = User.objects.create_user("u", password="p")
        for i in range(1, 13):
            make_book(self.user, title=f"Book {i:02d}")
        make_book(self.user, title="Django Web")

    def test_list_page_returns_200_and_books(self):
        # Сценарий: гость открывает /books/ — видит список (вход не нужен)
        r = self.client.get(reverse("book_list"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Book 01")  # первая по алфавиту книга на странице

    def test_search_finds_matching_book(self):
        # Сценарий: ввёл "django" в поиск -> остаётся только "Django Web"
        r = self.client.get(reverse("book_list"), {"q": "django"})
        self.assertContains(r, "Django Web")
        self.assertNotContains(r, "Book 01")  # остальные книги отфильтрованы

    def test_search_without_results(self):
        # Сценарий: ввёл "zzz" -> страница открывается, книг нет, есть сообщение
        r = self.client.get(reverse("book_list"), {"q": "zzz"})
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, "Book 01")
        self.assertContains(r, "Ничего не найдено")

    def test_pagination_first_page(self):
        # На первой странице 5 книг и подпись "Страница 1 из 3"
        r = self.client.get(reverse("book_list"))
        self.assertEqual(len(r.context["page_obj"]), 5)
        self.assertContains(r, "Страница 1 из 3")

    def test_pagination_last_page(self):
        # На последней (третьей) странице остаток: 13 - 5 - 5 = 3 книги
        r = self.client.get(reverse("book_list"), {"page": 3})
        self.assertEqual(len(r.context["page_obj"]), 3)

    def test_pagination_keeps_search_query(self):
        # Поиск + страница: по слову "book" найдено 12 книг (5 + 5 + 2),
        # значит на странице 3 должно быть 2 книги
        r = self.client.get(reverse("book_list"), {"q": "book", "page": 3})
        self.assertEqual(len(r.context["page_obj"]), 2)

    def test_page_out_of_range_returns_last_page(self):
        # Негативный случай: пользователь вручную вписал page=999.
        # Ошибки нет — сайт показывает последнюю страницу (третью)
        r = self.client.get(reverse("book_list"), {"page": 999})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["page_obj"].number, 3)


# =====================================================================
# СЦЕНАРИЙ СОЗДАНИЯ ЗАПИСИ
# Сценарий пользователя: вошёл -> заполнил форму -> сохранил -> книга в БД
# =====================================================================

class BookCreateTests(TestCase):
    def setUp(self):
        # Arrange: создаём пользователя и входим на сайт под ним
        self.user = User.objects.create_user("u", password="p")
        self.client.login(username="u", password="p")

    def test_create_form_page_opens(self):
        # Вошедшему пользователю открывается страница с формой
        r = self.client.get(reverse("book_create"))
        self.assertEqual(r.status_code, 200)

    def test_create_book_redirects_and_saves(self):
        # Act: отправляем форму (POST) с верными данными
        r = self.client.post(
            reverse("book_create"),
            {"title": "Web", "author": "Author", "price": "100"},
        )
        # Assert 1: после сохранения произошёл редирект на список книг
        self.assertRedirects(r, reverse("book_list"))
        # Assert 2: запись появилась в БД, владелец — вошедший пользователь
        book = Book.objects.get(title="Web")
        self.assertEqual(book.owner, self.user)
        self.assertEqual(book.price, Decimal("100"))

    def test_owner_can_edit_book(self):
        # Arrange: у пользователя есть своя книга
        book = make_book(self.user)
        # Act: меняет название и цену через форму редактирования
        r = self.client.post(
            reverse("book_edit", args=[book.pk]),
            {"title": "New title", "author": "Author", "price": "50"},
        )
        # Assert: редирект на список и новое название сохранено в БД
        self.assertRedirects(r, reverse("book_list"))
        book.refresh_from_db()  # перечитываем книгу из БД
        self.assertEqual(book.title, "New title")


# =====================================================================
# НЕГАТИВНЫЕ СЦЕНАРИИ — проверяем то, что НЕ должно работать:
# неверные данные, чужие записи, доступ без входа, подделка запроса (CSRF)
# =====================================================================

class NegativeScenariosTests(TestCase):
    def setUp(self):
        # Arrange: два пользователя. Тесты идут от имени "a",
        # а книга "Foreign" принадлежит "b" — это чужая запись для "a".
        self.user = User.objects.create_user("a", password="p")
        self.other = User.objects.create_user("b", password="p")
        self.foreign_book = make_book(self.other, title="Foreign")
        self.client.login(username="a", password="p")
        # Корректные данные формы; в тестах портим из них одно поле
        self.valid = {"title": "Web", "author": "Author", "price": "100"}

    # --- Невалидные данные: форма возвращает ошибку, запись не создаётся ---

    def test_empty_title_is_rejected(self):
        # Пустое название
        r = self.client.post(reverse("book_create"), {**self.valid, "title": ""})
        self.assertEqual(r.status_code, 200)  # форма показана снова, редиректа нет
        self.assertIn("title", r.context["form"].errors)  # ошибка у поля title
        self.assertFalse(Book.objects.filter(owner=self.user).exists())  # книги нет в БД

    def test_blank_spaces_title_is_rejected(self):
        # Название из одних пробелов тоже считается пустым
        r = self.client.post(reverse("book_create"), {**self.valid, "title": "   "})
        self.assertIn("title", r.context["form"].errors)
        self.assertFalse(Book.objects.filter(owner=self.user).exists())

    def test_negative_price_is_rejected(self):
        # Отрицательная цена (правило MinValueValidator в models.py)
        r = self.client.post(reverse("book_create"), {**self.valid, "price": "-5"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("price", r.context["form"].errors)
        self.assertFalse(Book.objects.filter(owner=self.user).exists())

    # --- Чужая и несуществующая запись: ответ 404 ---

    def test_foreign_book_edit_returns_404(self):
        # Пользователь "a" пытается открыть редактирование книги пользователя "b".
        # Сайт отвечает 404, чтобы не раскрывать данные другого человека.
        r = self.client.get(reverse("book_edit", args=[self.foreign_book.pk]))
        self.assertEqual(r.status_code, 404)

    def test_foreign_book_cannot_be_changed(self):
        # То же, но пользователь отправляет форму с изменениями (POST)
        r = self.client.post(
            reverse("book_edit", args=[self.foreign_book.pk]),
            {"title": "Hacked", "author": "X", "price": "1"},
        )
        self.assertEqual(r.status_code, 404)
        self.foreign_book.refresh_from_db()
        # Название осталось прежним — чужую книгу изменить не удалось
        self.assertEqual(self.foreign_book.title, "Foreign")

    def test_missing_book_returns_404(self):
        # Книги с таким номером нет вообще -> 404
        r = self.client.get(reverse("book_edit", args=[99999]))
        self.assertEqual(r.status_code, 404)

    # --- Доступ без входа ---

    def test_anonymous_is_redirected_to_login(self):
        # Client() — новый клиент без входа (аноним)
        anonymous = Client()
        r = anonymous.get(reverse("book_create"))
        self.assertEqual(r.status_code, 302)  # 302 = перенаправление
        # Ведёт на страницу входа, с возвратом на /books/new/ после входа
        self.assertRedirects(
            r, f"{reverse('login')}?next={reverse('book_create')}"
        )

    def test_anonymous_post_does_not_create_book(self):
        # Аноним отправляет форму напрямую (в обход страницы) -> книга не создаётся
        anonymous = Client()
        anonymous.post(reverse("book_create"), self.valid)
        self.assertFalse(Book.objects.filter(title="Web").exists())

    # --- Защита от подделки запроса (CSRF, тема ЛЗ 12) ---

    def test_post_without_csrf_token_is_rejected(self):
        # По умолчанию тестовый клиент CSRF не проверяет, поэтому включаем проверку.
        # Запрос без CSRF-токена похож на отправку формы с чужого сайта.
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)  # вход выполнен, но токена в запросе нет
        r = client.post(reverse("book_create"), self.valid)
        self.assertEqual(r.status_code, 403)  # 403 = запрещено
        self.assertFalse(Book.objects.filter(title="Web").exists())