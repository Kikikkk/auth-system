from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from access_control.permissions import HasAccessPermission

# "Хранилище" в памяти для демонстрации — не настоящая БД
PRODUCTS = [
    {'id': 1, 'name': 'Ноутбук', 'owner_id': 1},
    {'id': 2, 'name': 'Смартфон', 'owner_id': 2},
    {'id': 3, 'name': 'Наушники', 'owner_id': 2},
]


class ProductListView(APIView):
    permission_classes = [HasAccessPermission]
    element_name = 'products'

    def get(self, request):
        return Response(PRODUCTS)

    def post(self, request):
        new_product = {
            'id': len(PRODUCTS) + 1,
            'name': request.data.get('name', 'Без названия'),
            'owner_id': request.user.id,
        }
        PRODUCTS.append(new_product)
        return Response(new_product, status=status.HTTP_201_CREATED)


class ProductDetailView(APIView):
    permission_classes = [HasAccessPermission]
    element_name = 'products'

    def get_object(self, pk):
        for p in PRODUCTS:
            if p['id'] == pk:
                return p
        return None

    def get(self, request, pk):
        obj = self.get_object(pk)
        if obj is None:
            return Response({'detail': 'Не найдено.'}, status=status.HTTP_404_NOT_FOUND)

        # object-level permission проверяем вручную, т.к. это dict, а не Django Model
        obj_stub = type('Obj', (), obj)()  # превращаем dict в объект с атрибутами
        self.check_object_permissions(request, obj_stub)
        return Response(obj)

    def put(self, request, pk):
        obj = self.get_object(pk)
        if obj is None:
            return Response({'detail': 'Не найдено.'}, status=status.HTTP_404_NOT_FOUND)

        obj_stub = type('Obj', (), obj)()
        self.check_object_permissions(request, obj_stub)

        obj['name'] = request.data.get('name', obj['name'])
        return Response(obj)

    def delete(self, request, pk):
        obj = self.get_object(pk)
        if obj is None:
            return Response({'detail': 'Не найдено.'}, status=status.HTTP_404_NOT_FOUND)

        obj_stub = type('Obj', (), obj)()
        self.check_object_permissions(request, obj_stub)

        PRODUCTS.remove(obj)
        return Response({'detail': 'Удалено.'}, status=status.HTTP_200_OK)