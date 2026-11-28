from django.http import HttpResponse

from shop.models import Item


def items(request):
    names = [Item.objects.filter(name=item.name).count() for item in Item.objects.all()]  # the loop
    return HttpResponse(str(names))


def pair(request):
    names = [Item.objects.filter(name=item.name).count() for item in Item.objects.all()[:2]]  # two rows
    return HttpResponse(str(names))


def about(request):
    Item.objects.count()  # asked once
    return HttpResponse(str(Item.objects.count()))  # and again
