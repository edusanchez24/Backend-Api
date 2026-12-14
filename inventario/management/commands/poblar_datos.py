from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from inventario.models import Cliente, Producto, ProductoTalla, Venta, VentaDetalle


PRODUCTOS = (
    {
        'nombre': "Nike Air Force 1 '07",
        'codigo': 'SKU-AF1-07',
        'precio': 129990,
        'descripcion': 'Ícono urbano de cuero con amortiguación Air.',
        'stocks': (5, 4, 2, 1, 4, 3),
    },
    {
        'nombre': 'Adidas Samba OG',
        'codigo': 'SKU-SAMBA-OG',
        'precio': 109990,
        'descripcion': 'Silueta clásica con perfil bajo y suela de goma.',
        'stocks': (4, 2, 5, 3, 1, 4),
    },
    {
        'nombre': 'New Balance 550',
        'codigo': 'SKU-NB-550',
        'precio': 119990,
        'descripcion': 'Diseño retro de básquet para uso diario.',
        'stocks': (3, 5, 2, 4, 4, 1),
    },
    {
        'nombre': 'Air Jordan 1 Low',
        'codigo': 'SKU-AJ1-LOW',
        'precio': 139990,
        'descripcion': 'Estilo Jordan clásico en una silueta baja.',
        'stocks': (2, 3, 4, 5, 1, 4),
    },
    {
        'nombre': 'Puma Palermo',
        'codigo': 'SKU-PALERMO',
        'precio': 99990,
        'descripcion': 'Inspiración terrace con acabado de gamuza.',
        'stocks': (5, 1, 3, 4, 2, 4),
    },
    {
        'nombre': 'Converse Chuck 70',
        'codigo': 'SKU-CHUCK-70',
        'precio': 79990,
        'descripcion': 'Lona premium y detalles de inspiración vintage.',
        'stocks': (4, 3, 1, 5, 2, 4),
    },
)

CLIENTES = (
    {
        'rut': '11111111-1',
        'nombre': 'Camila Rojas',
        'correo': 'camila.rojas@example.com',
        'telefono': '+56911111111',
        'direccion': 'Av. Providencia 1234, Providencia, Santiago',
    },
    {
        'rut': '22222222-2',
        'nombre': 'Matías Fuentes',
        'correo': 'matias.fuentes@example.com',
        'telefono': '+56922222222',
        'direccion': 'Calle Huérfanos 456, Santiago Centro',
    },
    {
        'rut': '33333333-3',
        'nombre': 'Valentina Soto',
        'correo': 'valentina.soto@example.com',
        'telefono': '+56933333333',
        'direccion': 'Av. Irarrázaval 789, Ñuñoa, Santiago',
    },
    {
        'rut': '44444444-4',
        'nombre': 'Benjamín Vega',
        'correo': 'benjamin.vega@example.com',
        'telefono': '+56944444444',
        'direccion': 'Av. Las Condes 3210, Las Condes, Santiago',
    },
)

# (days ago, client index, product code, size, quantity)
VENTAS = (
    (0, 0, 'SKU-AF1-07', '40', 1),
    (1, 1, 'SKU-SAMBA-OG', '39', 1),
    (1, 2, 'SKU-NB-550', '41', 1),
    (2, 3, 'SKU-AJ1-LOW', '38', 1),
    (3, 0, 'SKU-PALERMO', '39', 1),
    (3, 1, 'SKU-CHUCK-70', '40', 1),
    (4, 2, 'SKU-AF1-07', '43', 2),
    (5, 3, 'SKU-SAMBA-OG', '41', 2),
    (5, 0, 'SKU-NB-550', '42', 2),
    (6, 1, 'SKU-AJ1-LOW', '43', 2),
    (7, 2, 'SKU-PALERMO', '38', 2),
    (7, 3, 'SKU-CHUCK-70', '40', 2),
)


class Command(BaseCommand):
    help = 'Agrega productos, clientes y ventas ficticias sin modificar datos existentes.'

    @transaction.atomic
    def handle(self, *args, **options):
        created_products = 0
        existing_products = 0
        created_sizes = 0
        products_by_code = {}
        sizes_by_code = {}

        for data in PRODUCTOS:
            product, created = Producto.objects.get_or_create(
                codigo=data['codigo'],
                defaults={
                    'nombre': data['nombre'],
                    'precio': data['precio'],
                    'descripcion': data['descripcion'],
                    'activo': True,
                },
            )
            products_by_code[data['codigo']] = product
            if created:
                created_products += 1
                for size, stock in zip(range(38, 44), data['stocks']):
                    _, size_created = ProductoTalla.objects.get_or_create(
                        producto=product,
                        talla=str(size),
                        defaults={'stock': stock},
                    )
                    created_sizes += int(size_created)
            else:
                existing_products += 1

            sizes_by_code[data['codigo']] = {
                talla.talla: talla
                for talla in product.tallas.all()
            }

        clients_by_rut = {}
        created_clients = 0
        existing_clients = 0
        for data in CLIENTES:
            client, created = Cliente.objects.get_or_create(
                rut=data['rut'],
                defaults={
                    'nombre': data['nombre'],
                    'correo': data['correo'],
                    'telefono': data['telefono'],
                    'direccion': data['direccion'],
                },
            )
            clients_by_rut[data['rut']] = client
            if created:
                created_clients += 1
            else:
                existing_clients += 1

        created_sales = 0
        existing_sales = 0
        created_details = 0
        now = timezone.now()
        for days_ago, client_index, product_code, size, quantity in VENTAS:
            client = CLIENTES[client_index]
            client_record = clients_by_rut[client['rut']]
            product = products_by_code[product_code]
            total = product.precio * quantity
            sale, created = Venta.objects.get_or_create(
                cliente=client_record,
                rut_cliente=client_record.rut,
                total=total,
            )
            if not created:
                existing_sales += 1
                continue

            talla = sizes_by_code[product_code].get(size)
            _, detail_created = VentaDetalle.objects.get_or_create(
                venta=sale,
                producto=product,
                talla=talla,
                defaults={'cantidad': quantity},
            )
            created_details += int(detail_created)
            Venta.objects.filter(pk=sale.pk).update(
                fecha=now - timedelta(days=days_ago, hours=1)
            )
            created_sales += 1

        self.stdout.write(self.style.SUCCESS('Datos de muestra listos:'))
        self.stdout.write(
            f'Productos: {created_products} creados, '
            f'{existing_products} existentes omitidos.'
        )
        self.stdout.write(f'Tallas creadas: {created_sizes}.')
        self.stdout.write(
            f'Clientes: {created_clients} creados, '
            f'{existing_clients} existentes omitidos.'
        )
        self.stdout.write(
            f'Ventas: {created_sales} creadas, '
            f'{existing_sales} referencias ya existentes omitidas.'
        )
        self.stdout.write(f'Detalles de venta creados: {created_details}.')
