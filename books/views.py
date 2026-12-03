from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render

from .forms import BookForm
from .models import Book

PAGE_SIZE = 5


def book_list(request):
    q = request.GET.get("q", "").strip()
    books = Book.objects.all()
    if q:
        books = books.filter(title__icontains=q)
    page_obj = Paginator(books, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "books/list.html", {"page_obj": page_obj, "q": q})


@login_required
def book_create(request):
    if request.method == "POST":
        form = BookForm(request.POST)
        if form.is_valid():
            book = form.save(commit=False)
            book.owner = request.user
            book.save()
            return redirect("book_list")
    else:
        form = BookForm()
    return render(request, "books/form.html", {"form": form, "heading": "Новая книга"})


@login_required
def book_edit(request, pk):
    # Чужая или несуществующая запись -> 404
    book = get_object_or_404(Book, pk=pk, owner=request.user)
    if request.method == "POST":
        form = BookForm(request.POST, instance=book)
        if form.is_valid():
            form.save()
            return redirect("book_list")
    else:
        form = BookForm(instance=book)
    return render(request, "books/form.html", {"form": form, "heading": "Изменить книгу"})
