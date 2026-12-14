from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient
from unittest.mock import Mock, patch
from .forms import VentaForm
from .models import Cliente, Producto, ProductoTalla, Venta, VentaDetalle

# Create your tests here.
class VentaFlowTests(TestCase):
	def setUp(self):
		self.producto = Producto.objects.create(nombre='Teclado', codigo='TEC-001', precio=10000, stock=5)

	def test_venta_ocasional_guarda_rut_total_y_descuenta_stock(self):
		self.client.post('/ventas/nueva/', {
			'accion': 'agregar',
			'rut_cliente': '11111111-1',
			'producto': self.producto.pk,
			'cantidad': 2,
		})
		response = self.client.post('/ventas/nueva/', {'accion': 'registrar'})

		self.assertRedirects(response, '/ventas/')
		venta = Venta.objects.get()
		self.assertEqual(venta.rut_cliente, '11111111-1')
		self.assertIsNone(venta.cliente)
		self.assertEqual(venta.total, 20000)
		self.assertEqual(venta.detalles.get().cantidad, 2)
		self.assertEqual(Producto.objects.get(pk=self.producto.pk).stock, 3)

	def test_venta_puede_guardar_cliente_habitual(self):
		self.client.post('/ventas/nueva/', {
			'accion': 'agregar',
			'rut_cliente': '22222222-2',
			'producto': self.producto.pk,
			'cantidad': 1,
			'cliente_habitual': 'on',
			'nombre': 'Ana Perez',
			'telefono': '56912345678',
			'direccion': 'Av. Central 123',
			'correo': 'ana@example.com',
		})
		response = self.client.post('/ventas/nueva/', {'accion': 'registrar'})

		self.assertRedirects(response, '/ventas/')
		self.assertEqual(Cliente.objects.get(rut='22222222-2').nombre, 'Ana Perez')
		self.assertEqual(Venta.objects.get().cliente.rut, '22222222-2')

	def test_nombre_y_telefono_solo_aceptan_valores_validos(self):
		form = VentaForm(data={
			'rut_cliente': '23333333-3',
			'nombre': 'Ana Perez',
			'telefono': '56912345678',
			'producto': self.producto.pk,
			'cantidad': 1,
		})
		self.assertTrue(form.is_valid())

		form = VentaForm(data={
			'rut_cliente': '23333333-3',
			'nombre': 'Ana Perez2',
			'telefono': '+56912345678',
			'producto': self.producto.pk,
			'cantidad': 1,
		})
		self.assertFalse(form.is_valid())
		self.assertIn('nombre', form.errors)
		self.assertIn('telefono', form.errors)

		form = VentaForm(data={
			'rut_cliente': '12.345.678-9',
			'producto': self.producto.pk,
			'cantidad': 1,
		})
		self.assertFalse(form.is_valid())
		self.assertIn('rut_cliente', form.errors)

	def test_consulta_cliente_por_rut_devuelve_datos(self):
		Cliente.objects.create(
			rut='24444444-4',
			nombre='Luis Soto',
			telefono='999999999',
			direccion='Calle 1',
			correo='luis@example.com',
		)

		respuesta = self.client.get('/clientes/buscar/?rut=24444444-4')

		self.assertEqual(respuesta.status_code, 200)
		self.assertEqual(respuesta.json()['nombre'], 'Luis Soto')
		self.assertEqual(respuesta.json()['telefono'], '999999999')

	def test_selector_de_venta_muestra_codigo_y_nombre(self):
		form = VentaForm()

		self.assertIn('TEC-001 - Teclado', str(form['producto']))

	def test_no_permite_vender_mas_stock_disponible(self):
		response = self.client.post('/ventas/nueva/', {
			'accion': 'agregar',
			'rut_cliente': '33333333-3',
			'producto': self.producto.pk,
			'cantidad': 6,
		})

		self.assertEqual(response.status_code, 200)
		self.assertFalse(Venta.objects.exists())
		self.assertEqual(Producto.objects.get(pk=self.producto.pk).stock, 5)

	def test_no_permite_agregar_cantidad_cero(self):
		response = self.client.post('/ventas/nueva/', {
			'accion': 'agregar',
			'rut_cliente': '44444444-4',
			'producto': self.producto.pk,
			'cantidad': 0,
		})

		self.assertEqual(response.status_code, 200)
		self.assertFalse(Venta.objects.exists())
		self.assertContains(response, 'La cantidad debe ser al menos 1.')

	def test_puede_agregar_varios_productos_y_confirmar_una_venta(self):
		otro_producto = Producto.objects.create(nombre='Mouse', codigo='MOU-001', precio=5000, stock=4)
		cliente_data = {'rut_cliente': '55555555-5'}

		self.client.post('/ventas/nueva/', {
			'accion': 'agregar',
			**cliente_data,
			'producto': self.producto.pk,
			'cantidad': 2,
		})
		self.client.post('/ventas/nueva/', {
			'accion': 'agregar',
			**cliente_data,
			'producto': otro_producto.pk,
			'cantidad': 1,
		})
		confirmacion = self.client.post('/ventas/nueva/', {'accion': 'confirmar'})

		self.assertEqual(confirmacion.status_code, 200)
		self.assertContains(confirmacion, 'Confirmar venta')
		self.assertEqual(Venta.objects.count(), 0)

		respuesta = self.client.post('/ventas/nueva/', {'accion': 'registrar'})

		self.assertRedirects(respuesta, '/ventas/')
		self.assertEqual(Venta.objects.count(), 1)
		self.assertEqual(VentaDetalle.objects.count(), 2)
		self.assertEqual(Venta.objects.get().total, 25000)
		self.assertEqual(Producto.objects.get(pk=self.producto.pk).stock, 3)
		self.assertEqual(Producto.objects.get(pk=otro_producto.pk).stock, 3)

	def test_puede_eliminar_producto_del_carrito(self):
		self.client.post('/ventas/nueva/', {
			'accion': 'agregar',
			'rut_cliente': '66666666-6',
			'producto': self.producto.pk,
			'cantidad': 1,
		})

		respuesta = self.client.post('/ventas/nueva/', {
			'accion': 'eliminar',
			'producto_id': self.producto.pk,
		})

		self.assertRedirects(respuesta, '/ventas/nueva/')
		self.assertNotIn(str(self.producto.pk), self.client.session.get('venta_carrito', {}))

	def test_volver_desde_confirmacion_conserva_productos_y_datos(self):
		self.client.post('/ventas/nueva/', {
			'accion': 'agregar',
			'rut_cliente': '77777777-7',
			'producto': self.producto.pk,
			'cantidad': 1,
			'nombre': 'Luis Soto',
			'telefono': '999999999',
			'direccion': 'Calle 1',
			'correo': 'luis@example.com',
		})
		self.client.post('/ventas/nueva/', {'accion': 'confirmar'})

		respuesta = self.client.post('/ventas/nueva/', {'accion': 'volver'})

		self.assertRedirects(respuesta, '/ventas/nueva/')
		pagina = self.client.get('/ventas/nueva/')
		self.assertContains(pagina, 'Luis Soto')
		self.assertContains(pagina, 'TEC-001 - Teclado')


class ProductoFilterTests(TestCase):
	def setUp(self):
		Producto.objects.create(nombre='Disponible', codigo='DIS-001', precio=1000, stock=2)
		Producto.objects.create(nombre='Agotado', codigo='AGO-001', precio=1000, stock=0)

	def test_muestra_todos_los_productos_por_defecto(self):
		respuesta = self.client.get('/productos/')

		self.assertContains(respuesta, 'Disponible')
		self.assertContains(respuesta, 'Agotado')

	def test_filtra_productos_disponibles(self):
		respuesta = self.client.get('/productos/?stock=disponibles')

		self.assertContains(respuesta, 'DIS-001')
		self.assertNotContains(respuesta, 'AGO-001')

	def test_filtra_productos_no_disponibles(self):
		respuesta = self.client.get('/productos/?stock=no_disponibles')

		self.assertNotContains(respuesta, 'DIS-001')
		self.assertContains(respuesta, 'AGO-001')

	def test_formulario_de_producto_muestra_errores_de_creacion(self):
		respuesta = self.client.post('/productos/nuevo/', {
			'nombre': '',
			'codigo': 'NUE-001',
			'precio': 1000,
			'descripcion': '',
			'stock': 1,
		})

		self.assertEqual(respuesta.status_code, 200)
		self.assertTrue(respuesta.context['form'].errors['nombre'])

	def test_formulario_de_producto_muestra_errores_de_edicion(self):
		producto = Producto.objects.get(codigo='DIS-001')
		respuesta = self.client.post(f'/productos/{producto.pk}/editar/', {
			'nombre': '',
			'codigo': producto.codigo,
			'precio': producto.precio,
			'descripcion': producto.descripcion or '',
			'stock': producto.stock,
		})

		self.assertEqual(respuesta.status_code, 200)
		self.assertTrue(respuesta.context['form'].errors['nombre'])


class VentaFilterTests(TestCase):
	def setUp(self):
		Venta.objects.create(rut_cliente='12345678-9', total=1000)
		Venta.objects.create(rut_cliente='98765432-1', total=2000)

	def test_filtra_ventas_por_coincidencia_parcial_de_rut(self):
		respuesta = self.client.get('/ventas/?rut=3456')

		self.assertContains(respuesta, '12345678-9')
		self.assertNotContains(respuesta, '98765432-1')
		self.assertContains(respuesta, '3456')

	def test_sin_busqueda_muestra_todas_las_ventas(self):
		respuesta = self.client.get('/ventas/')

		self.assertContains(respuesta, '12345678-9')
		self.assertContains(respuesta, '98765432-1')


class ApiTests(TestCase):
	def setUp(self):
		self.api = APIClient()
		self.user = get_user_model().objects.create_user(
			username='auditor',
			password='ClaveSegura123!',
		)
		self.cliente = Cliente.objects.create(
			user=self.user,
			rut='12345678-9',
			nombre='Auditor',
			correo='auditor@example.com',
		)
		self.producto = Producto.objects.create(
			nombre='Zapatilla',
			codigo='ZAP-001',
			precio=50000,
			stock=5,
		)
		self.talla = ProductoTalla.objects.create(
			producto=self.producto,
			talla='42',
			stock=5,
		)

	def test_catalogo_es_publico_y_clientes_requieren_jwt(self):
		respuesta = self.api.get('/api/productos/')
		self.assertEqual(respuesta.status_code, 200)
		self.assertIn('Zapatilla', str(respuesta.json()))

		respuesta = self.api.get('/api/clientes/')
		self.assertEqual(respuesta.status_code, 401)

	def test_comprador_no_puede_modificar_inventario_ni_ver_clientes(self):
		self.api.force_authenticate(user=self.user)
		respuesta = self.api.post('/api/productos/', {
			'nombre': 'Producto no autorizado',
			'precio': 1000,
		}, format='json')
		self.assertEqual(respuesta.status_code, 403)
		self.assertEqual(self.api.get('/api/clientes/').status_code, 403)

	def test_token_jwt_y_venta_recalculan_stock_y_total(self):
		token = self.api.post('/api/token/', {
			'username': 'auditor',
			'password': 'ClaveSegura123!',
		}, format='json')
		self.assertEqual(token.status_code, 200)
		self.api.credentials(HTTP_AUTHORIZATION=f"Bearer {token.json()['access']}")

		respuesta = self.api.post('/api/ventas/', {
			'rut_cliente': '12345678-9',
			'items': [{
				'producto': self.producto.pk,
				'talla': self.talla.pk,
				'cantidad': 2,
			}],
		}, format='json')
		self.assertEqual(respuesta.status_code, 201)
		self.assertEqual(respuesta.json()['total'], 100000)
		self.talla.refresh_from_db()
		self.assertEqual(self.talla.stock, 3)

	def test_venta_no_se_registra_si_supera_stock(self):
		self.api.force_authenticate(user=self.user)
		respuesta = self.api.post('/api/ventas/', {
			'rut_cliente': '12345678-9',
			'items': [{
				'producto': self.producto.pk,
				'talla': self.talla.pk,
				'cantidad': 6,
			}],
		}, format='json')
		self.assertEqual(respuesta.status_code, 400)
		self.assertFalse(Venta.objects.exists())
		self.talla.refresh_from_db()
		self.assertEqual(self.talla.stock, 5)

	def test_eliminar_venta_restaura_stock(self):
		self.api.force_authenticate(user=self.user)
		respuesta = self.api.post('/api/ventas/', {
			'rut_cliente': '12345678-9',
			'items': [{
				'producto': self.producto.pk,
				'talla': self.talla.pk,
				'cantidad': 2,
			}],
		}, format='json')
		venta_id = respuesta.json()['id']

		admin = get_user_model().objects.create_user(
			username='admin-ventas',
			password='ClaveSegura123!',
			is_staff=True,
		)
		self.api.force_authenticate(user=admin)
		self.assertEqual(
			self.api.delete(f'/api/ventas/{venta_id}/').status_code,
			204,
		)
		self.talla.refresh_from_db()
		self.assertEqual(self.talla.stock, 5)

	def test_comprador_solo_ve_sus_ventas(self):
		otra_cliente = Cliente.objects.create(
			rut='98765432-1',
			nombre='Otra persona',
			correo='otra@example.com',
		)
		Venta.objects.create(cliente=self.cliente, rut_cliente=self.cliente.rut, total=1000)
		Venta.objects.create(cliente=otra_cliente, rut_cliente=otra_cliente.rut, total=2000)
		self.api.force_authenticate(user=self.user)

		respuesta = self.api.get('/api/ventas/')

		self.assertEqual(respuesta.status_code, 200)
		self.assertEqual(len(respuesta.json()), 1)
		self.assertEqual(respuesta.json()[0]['rut_cliente'], self.cliente.rut)


class CompradorRegistroTests(TestCase):
	def setUp(self):
		self.api = APIClient()
		self.data = {
			'username': 'cliente_aurora',
			'password': 'S3gura!ClaveNube93',
			'rut': '17654321-K',
			'nombre': 'Aurora Compradora',
			'correo': 'aurora@example.com',
			'telefono': '+56912345678',
			'direccion': 'Av. Central 123',
		}

	def test_registro_crea_comprador_no_administrador_y_devuelve_tokens(self):
		respuesta = self.api.post('/api/registro/', self.data, format='json')

		self.assertEqual(respuesta.status_code, 201)
		user = get_user_model().objects.get(username='cliente_aurora')
		self.assertFalse(user.is_staff)
		self.assertFalse(user.is_superuser)
		self.assertEqual(user.cliente.rut, '17654321-K')
		self.assertEqual(respuesta.json()['cliente']['nombre'], 'Aurora Compradora')
		self.assertIn('access', respuesta.json())
		self.assertIn('refresh', respuesta.json())

		self.api.credentials(HTTP_AUTHORIZATION=f"Bearer {respuesta.json()['access']}")
		perfil = self.api.get('/api/perfil/')
		self.assertEqual(perfil.status_code, 200)
		self.assertFalse(perfil.json()['is_staff'])
		self.assertEqual(perfil.json()['rut'], '17654321-K')

	def test_registro_rechaza_contrasena_que_no_supera_validadores_django(self):
		self.data['password'] = '123'

		respuesta = self.api.post('/api/registro/', self.data, format='json')

		self.assertEqual(respuesta.status_code, 400)
		self.assertFalse(get_user_model().objects.filter(username='cliente_aurora').exists())

	def test_registro_rechaza_username_y_rut_duplicados(self):
		existing_user = get_user_model().objects.create_user(
			username='cliente_aurora',
			password='Otra!ClaveSegura938',
		)
		Cliente.objects.create(
			user=existing_user,
			rut='17654321-K',
			correo='aurora@example.com',
		)

		duplicate_username = self.api.post('/api/registro/', self.data, format='json')
		self.assertEqual(duplicate_username.status_code, 400)

		self.data['username'] = 'otra_cuenta'
		duplicate_rut = self.api.post('/api/registro/', self.data, format='json')
		self.assertEqual(duplicate_rut.status_code, 400)


class AsistenteIATests(TestCase):
	def setUp(self):
		self.api = APIClient()
		self.user = get_user_model().objects.create_user(
			username='asistente',
			password='ClaveSegura123!',
			is_staff=True,
		)
		self.api.force_authenticate(user=self.user)
		self.producto = Producto.objects.create(
			nombre='Zapatilla',
			codigo='ZAP-IA',
			precio=50000,
			stock=3,
		)
		ProductoTalla.objects.create(
			producto=self.producto,
			talla='42',
			stock=3,
		)

	def test_requiere_autenticacion_y_pregunta(self):
		self.api.force_authenticate(user=None)
		respuesta = self.api.post('/api/asistente-ia/', {'pregunta': 'Stock?'}, format='json')
		self.assertEqual(respuesta.status_code, 401)

		self.api.force_authenticate(user=self.user)
		respuesta = self.api.post('/api/asistente-ia/', {'pregunta': '  '}, format='json')
		self.assertEqual(respuesta.status_code, 400)
		self.assertEqual(
			respuesta.json()['error'],
			'Debes ingresar una consulta para analizar.',
		)

	def test_comprador_no_administrador_no_puede_usar_asistente(self):
		buyer = get_user_model().objects.create_user(
			username='comprador-ia',
			password='ClaveSegura123!',
		)
		self.api.force_authenticate(user=buyer)

		respuesta = self.api.post(
			'/api/asistente-ia/',
			{'pregunta': '¿Qué debo reponer?'},
			format='json',
		)

		self.assertEqual(respuesta.status_code, 403)

	@patch.dict('os.environ', {'GROQ_API_KEY': ''})
	@patch('inventario.api_views.requests.get')
	@patch('inventario.api_views.requests.post')
	def test_retorna_error_si_falta_clave_de_groq(self, mock_post, mock_get):
		respuesta = self.api.post(
			'/api/asistente-ia/', {'pregunta': 'Resumen'}, format='json'
		)

		self.assertEqual(respuesta.status_code, 500)
		self.assertEqual(
			respuesta.json()['error'],
			'Clave de Groq no configurada en el servidor.',
		)
		mock_post.assert_not_called()
		mock_get.assert_not_called()

	@patch.dict('os.environ', {'GROQ_API_KEY': 'test-key'})
	@patch('inventario.api_views.requests.get')
	@patch('inventario.api_views.requests.post')
	def test_descubre_modelos_prioriza_llm_y_devuelve_respuesta(self, mock_post, mock_get):
		Venta.objects.create(rut_cliente='12345678-9', total=50000)
		mock_post.return_value.status_code = 200
		mock_post.return_value.json.return_value = {
			'choices': [{'message': {'content': 'Reponer talla 42.'}}],
		}
		mock_get.return_value.status_code = 200
		mock_get.return_value.json.return_value = {
			'data': [
				{'id': 'vendor/model-without-priority'},
				{'id': 'org/whisper-large-v3'},
				{'id': 'org/meta-llama-guard-4'},
				{'id': 'org/speech-tts-model'},
				{'id': 'org/text-embedding-model'},
				{'id': 'gemma/gemma2-9b-it'},
				{'id': 'qwen/qwen3-32b'},
				{'id': 'llama/llama-3.3-70b-versatile'},
			],
		}

		respuesta = self.api.post(
			'/api/asistente-ia/',
			{'pregunta': '¿Qué debo reponer?'},
			format='json',
		)

		self.assertEqual(respuesta.status_code, 200)
		self.assertEqual(respuesta.json(), {
			'respuesta': 'Reponer talla 42.',
			'modelo': 'llama/llama-3.3-70b-versatile',
			'datos_analizados': {
				'productos_evaluados': 1,
				'alertas_stock_critico': 1,
			},
		})
		payload = mock_post.call_args.kwargs['json']
		self.assertEqual(mock_post.call_args.kwargs['timeout'], 20)
		self.assertEqual(payload['model'], 'llama/llama-3.3-70b-versatile')
		self.assertNotIn('rut_cliente', str(payload))
		self.assertEqual(
			mock_post.call_args.args[0],
			'https://api.groq.com/openai/v1/chat/completions',
		)
		self.assertEqual(
			mock_post.call_args.kwargs['headers'],
			{'Authorization': 'Bearer test-key'},
		)
		mock_get.assert_called_once_with(
			'https://api.groq.com/openai/v1/models',
			headers={'Authorization': 'Bearer test-key'},
			timeout=10,
		)

	@patch.dict('os.environ', {'GROQ_API_KEY': 'test-key'})
	@patch('inventario.api_views.requests.get')
	@patch('inventario.api_views.requests.post')
	def test_usa_modelos_de_respaldo_si_falla_la_consulta_de_modelos(self, mock_post, mock_get):
		mock_get.return_value.status_code = 503
		mock_get.return_value.text = 'Service unavailable'
		mock_post.side_effect = [
			Mock(status_code=400, text='model is unavailable'),
			Mock(
				status_code=200,
				json=Mock(return_value={
					'choices': [{'message': {'content': 'Reponer stock.'}}],
				}),
			),
		]

		with self.assertLogs('inventario.api_views', level='WARNING') as logs:
			respuesta = self.api.post(
				'/api/asistente-ia/',
				{'pregunta': '¿Qué debo reponer?'},
				format='json',
			)

		self.assertEqual(respuesta.status_code, 200)
		self.assertEqual(
			respuesta.json()['modelo'],
			'openai/gpt-oss-120b',
		)
		self.assertEqual(mock_post.call_count, 2)
		self.assertEqual(
			[
				call.kwargs['json']['model']
				for call in mock_post.call_args_list
			],
			[
				'llama-3.3-70b-versatile',
				'openai/gpt-oss-120b',
			],
		)
		self.assertIn('Groq models error 503: Service unavailable', logs.output[0])
		self.assertIn('Groq error 400: model is unavailable', logs.output[1])

	@patch.dict('os.environ', {'GROQ_API_KEY': 'test-key'})
	@patch('inventario.api_views.requests.get')
	@patch('inventario.api_views.requests.post')
	def test_devuelve_detalle_si_fallan_los_modelos_descubiertos(self, mock_post, mock_get):
		mock_get.return_value.status_code = 200
		mock_get.return_value.json.return_value = {
			'data': [
				{'id': 'llama/model-a'},
				{'id': 'qwen/model-b'},
				{'id': 'gemma/model-c'},
				{'id': 'deepseek/model-d'},
			],
		}
		mock_post.return_value.status_code = 403
		mock_post.return_value.text = 'Token lacks permission'

		with self.assertLogs('inventario.api_views', level='WARNING') as logs:
			respuesta = self.api.post(
				'/api/asistente-ia/',
				{'pregunta': 'Resumen'},
				format='json',
			)

		self.assertEqual(respuesta.status_code, 502)
		self.assertEqual(respuesta.json(), {
			'error': 'Error al conectar con el proveedor de IA.',
			'detalle': 'HTTP 403: Token lacks permission',
		})
		self.assertEqual(mock_post.call_count, 3)
		self.assertEqual(len(logs.output), 3)

	@patch.dict('os.environ', {'GROQ_API_KEY': 'test-key'})
	@patch('inventario.api_views.requests.get')
	@patch('inventario.api_views.requests.post')
	def test_mapea_errores_del_proveedor(self, mock_post, mock_get):
		from requests.exceptions import RequestException, Timeout

		mock_get.return_value.status_code = 200
		mock_get.return_value.json.return_value = {
			'data': [
				{'id': 'llama/model-a'},
				{'id': 'qwen/model-b'},
				{'id': 'gemma/model-c'},
			],
		}
		mock_post.return_value.status_code = 429
		mock_post.return_value.text = 'Rate limited'
		respuesta = self.api.post(
			'/api/asistente-ia/', {'pregunta': 'Resumen'}, format='json'
		)
		self.assertEqual(respuesta.status_code, 429)
		self.assertEqual(mock_post.call_count, 3)

		for error, expected_status in (
			(Timeout(), 504),
			(RequestException(), 502),
		):
			with self.subTest(error=type(error).__name__):
				mock_post.side_effect = error
				respuesta = self.api.post(
					'/api/asistente-ia/', {'pregunta': 'Resumen'}, format='json'
				)
				self.assertEqual(respuesta.status_code, expected_status)

	@patch.dict('os.environ', {'GROQ_API_KEY': 'test-key'})
	@patch('inventario.api_views.requests.get')
	@patch('inventario.api_views.requests.post')
	def test_detalle_de_autenticacion_se_conserva_tras_intentar_tres_modelos(self, mock_post, mock_get):
		mock_get.return_value.status_code = 200
		mock_get.return_value.json.return_value = {
			'data': [
				{'id': 'llama/model-a'},
				{'id': 'qwen/model-b'},
				{'id': 'gemma/model-c'},
			],
		}
		mock_post.return_value.status_code = 401
		mock_post.return_value.text = 'Invalid API key'

		with self.assertLogs('inventario.api_views', level='WARNING'):
			respuesta = self.api.post(
				'/api/asistente-ia/',
				{'pregunta': 'Resumen'},
				format='json',
			)

		self.assertEqual(respuesta.status_code, 502)
		self.assertEqual(respuesta.json()['detalle'], 'HTTP 401: Invalid API key')
		self.assertEqual(mock_post.call_count, 3)


class PoblarDatosCommandTests(TestCase):
	def test_crea_catalogo_clientes_ventas_y_es_idempotente(self):
		output = StringIO()
		call_command('poblar_datos', stdout=output)

		self.assertEqual(Producto.objects.count(), 6)
		self.assertEqual(ProductoTalla.objects.count(), 36)
		self.assertEqual(Cliente.objects.count(), 4)
		self.assertEqual(Venta.objects.count(), 12)
		self.assertEqual(VentaDetalle.objects.count(), 12)
		self.assertTrue(ProductoTalla.objects.filter(stock__in=(1, 2)).exists())
		self.assertEqual(
			Producto.objects.filter(precio__gte=79990, precio__lte=139990).count(),
			6,
		)

		oldest_sale = Venta.objects.order_by('fecha').first()
		self.assertGreaterEqual(
			oldest_sale.fecha,
			timezone.now() - timedelta(days=8),
		)
		self.assertIn('12 creadas', output.getvalue())

		call_command('poblar_datos', stdout=StringIO())

		self.assertEqual(Producto.objects.count(), 6)
		self.assertEqual(ProductoTalla.objects.count(), 36)
		self.assertEqual(Cliente.objects.count(), 4)
		self.assertEqual(Venta.objects.count(), 12)
		self.assertEqual(VentaDetalle.objects.count(), 12)

	def test_omite_productos_clientes_y_ventas_existentes_sin_modificarlos(self):
		product = Producto.objects.create(
			nombre='Producto existente',
			codigo='SKU-AF1-07',
			precio=10000,
			stock=99,
			activo=False,
		)
		size = ProductoTalla.objects.create(
			producto=product,
			talla='38',
			stock=99,
		)
		client = Cliente.objects.create(
			rut='11111111-1',
			nombre='Cliente existente',
			correo='existing@example.com',
			telefono='123456',
			direccion='Dirección existente',
		)
		old_date = timezone.now() - timedelta(days=30)
		sale = Venta.objects.create(
			cliente=client,
			rut_cliente=client.rut,
			total=10000,
		)
		Venta.objects.filter(pk=sale.pk).update(fecha=old_date)
		call_command('poblar_datos', stdout=StringIO())

		product.refresh_from_db()
		size.refresh_from_db()
		client.refresh_from_db()
		sale.refresh_from_db()
		self.assertEqual(product.nombre, 'Producto existente')
		self.assertEqual(product.precio, 10000)
		self.assertFalse(product.activo)
		self.assertEqual(size.stock, 99)
		self.assertEqual(client.nombre, 'Cliente existente')
		self.assertEqual(client.correo, 'existing@example.com')
		self.assertEqual(sale.total, 10000)
		self.assertEqual(sale.fecha, old_date)
		self.assertFalse(sale.detalles.exists())

