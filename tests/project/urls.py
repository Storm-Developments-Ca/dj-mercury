from django.urls import path
from shop import views

urlpatterns = [
    path("items/", views.items),
    path("about/", views.about),
    path("pair/", views.pair),
]
