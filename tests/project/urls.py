# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from django.urls import path
from shop import views

urlpatterns = [
    path("items/", views.items),
    path("about/", views.about),
    path("pair/", views.pair),
]
