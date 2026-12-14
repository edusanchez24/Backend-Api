import re

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from .models import Cliente, Producto, ProductoTalla, Venta, VentaDetalle


class ProductoSerializer(serializers.ModelSerializer):
    tallas = serializers.SerializerMethodField()

    class Meta:
        model = Producto
        fields = ('id', 'nombre', 'codigo', 'precio', 'descripcion', 'stock', 'activo', 'tallas')
        read_only_fields = ('stock',)

    def get_tallas(self, obj):
        return ProductoTallaSerializer(obj.tallas.all(), many=True).data


class ProductoTallaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductoTalla
        fields = '__all__'

    def validate_stock(self, value):
        if value < 0:
            raise serializers.ValidationError('El stock no puede ser negativo.')
        return value

    def validate(self, attrs):
        producto = attrs.get('producto', getattr(self.instance, 'producto', None))
        talla = attrs.get('talla', getattr(self.instance, 'talla', None))
        if producto and producto.tallas.exclude(pk=getattr(self.instance, 'pk', None)).filter(
            talla=talla
        ).exists():
            raise serializers.ValidationError(
                {'talla': 'Ya existe esta talla para el producto seleccionado.'}
            )
        return attrs


class ClienteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cliente
        fields = ('id', 'rut', 'nombre', 'telefono', 'direccion', 'correo')
        read_only_fields = ('id',)

    def validate_rut(self, value):
        import re
        if not re.fullmatch(r'\d{1,10}-[\dKk]', value):
            raise serializers.ValidationError('Usa un RUT con formato 12345678-9.')
        return value.upper()


class CompradorRegistroSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={'input_type': 'password'},
    )
    rut = serializers.CharField(max_length=12)
    nombre = serializers.CharField(max_length=128)
    correo = serializers.EmailField()
    telefono = serializers.CharField(max_length=30)
    direccion = serializers.CharField(max_length=200)

    def validate_username(self, value):
        if get_user_model().objects.filter(username=value).exists():
            raise serializers.ValidationError('Este nombre de usuario ya está registrado.')
        return value

    def validate_rut(self, value):
        rut = value.strip().upper()
        if not re.fullmatch(r'\d{1,10}-[\dK]', rut):
            raise serializers.ValidationError('Usa un RUT con formato 12345678-9.')
        return rut

    def validate(self, attrs):
        existing_client = Cliente.objects.filter(rut=attrs['rut']).first()
        if existing_client:
            if existing_client.user_id:
                raise serializers.ValidationError({
                    'rut': 'Este RUT ya está asociado a una cuenta.',
                })
            if (
                not existing_client.correo
                or existing_client.correo.casefold() != attrs['correo'].casefold()
            ):
                raise serializers.ValidationError({
                    'rut': 'Para vincular este RUT, el correo debe coincidir con el registrado.',
                })

        user = get_user_model()(
            username=attrs['username'],
            email=attrs['correo'],
        )
        try:
            validate_password(attrs['password'], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({'password': error.messages}) from error
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        User = get_user_model()
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['correo'],
            password=validated_data['password'],
            is_staff=False,
            is_superuser=False,
        )
        cliente = Cliente.objects.select_for_update().filter(
            rut=validated_data['rut']
        ).first()
        if cliente:
            if (
                cliente.user_id
                or not cliente.correo
                or cliente.correo.casefold() != validated_data['correo'].casefold()
            ):
                raise serializers.ValidationError({
                    'rut': 'Este RUT no se puede vincular con los datos ingresados.',
                })
            cliente.user = user
            cliente.nombre = validated_data['nombre']
            cliente.telefono = validated_data['telefono']
            cliente.direccion = validated_data['direccion']
            cliente.correo = validated_data['correo']
            cliente.save(update_fields=(
                'user',
                'nombre',
                'telefono',
                'direccion',
                'correo',
            ))
        else:
            Cliente.objects.create(
                user=user,
                rut=validated_data['rut'],
                nombre=validated_data['nombre'],
                correo=validated_data['correo'],
                telefono=validated_data['telefono'],
                direccion=validated_data['direccion'],
            )
        return user


class VentaDetalleWriteSerializer(serializers.Serializer):
    producto = serializers.PrimaryKeyRelatedField(queryset=Producto.objects.all())
    talla = serializers.PrimaryKeyRelatedField(
        queryset=ProductoTalla.objects.all(), required=False, allow_null=True
    )
    cantidad = serializers.IntegerField(min_value=1)

    def validate_cantidad(self, value):
        if value < 1:
            raise serializers.ValidationError('La cantidad debe ser al menos 1.')
        return value


class VentaDetalleSerializer(serializers.ModelSerializer):
    class Meta:
        model = VentaDetalle
        fields = '__all__'
        read_only_fields = ('subtotal',)

    def validate_cantidad(self, value):
        if value < 1:
            raise serializers.ValidationError('La cantidad debe ser al menos 1.')
        return value

    def validate(self, attrs):
        producto = attrs.get('producto', getattr(self.instance, 'producto', None))
        talla = attrs.get('talla', getattr(self.instance, 'talla', None))
        cantidad = attrs.get('cantidad', getattr(self.instance, 'cantidad', None))

        if talla and producto and talla.producto_id != producto.pk:
            raise serializers.ValidationError(
                {'talla': 'La talla seleccionada no pertenece al producto.'}
            )
        if cantidad is not None and cantidad < 1:
            raise serializers.ValidationError(
                {'cantidad': 'La cantidad debe ser al menos 1.'}
            )
        return attrs


class VentaSerializer(serializers.ModelSerializer):
    cliente_detalle = ClienteSerializer(source='cliente', read_only=True)
    detalles = VentaDetalleSerializer(many=True, read_only=True)
    items = VentaDetalleWriteSerializer(many=True, write_only=True, required=False)

    class Meta:
        model = Venta
        fields = (
            'id', 'rut_cliente', 'cliente', 'cliente_detalle', 'total', 'fecha',
            'detalles', 'items',
        )
        read_only_fields = ('total', 'fecha')

    def validate_rut_cliente(self, value):
        import re
        if value and not re.fullmatch(r'\d{1,10}-[\dKk]', value):
            raise serializers.ValidationError('Usa un RUT con formato 12345678-9.')
        return value.upper() if value else value
