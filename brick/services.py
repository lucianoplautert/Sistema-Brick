"""Regras de negócio e processamento de imagens do Brick."""

from io import BytesIO
from uuid import uuid4

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageOps

from .models import Item


def otimizar_foto_webp(arquivo, largura_max: int = 1200, qualidade: int = 80) -> ContentFile:
    """Corrige rotação EXIF, redimensiona e converte a imagem para WebP."""
    if hasattr(arquivo, 'seek'):
        arquivo.seek(0)

    with Image.open(arquivo) as img:
        imagem = ImageOps.exif_transpose(img)
        if imagem.mode not in ('RGB', 'RGBA'):
            imagem = imagem.convert('RGB')
        imagem.thumbnail((largura_max, largura_max), Image.Resampling.LANCZOS)

        buffer = BytesIO()
        imagem.save(buffer, format='WEBP', quality=qualidade, method=6)

    nome_arquivo = f'{uuid4().hex}.webp'
    return ContentFile(buffer.getvalue(), name=nome_arquivo)


@transaction.atomic
def reservar_item(item: Item) -> Item:
    """Marca um item em estoque como reservado."""
    if item.status != Item.Status.EM_ESTOQUE:
        raise ValueError(
            f'O item {item.codigo} não pode ser reservado porque está com status '
            f'"{item.get_status_display()}".'
        )
    item.status = Item.Status.RESERVADO
    item.save(update_fields=['status'])
    return item


@transaction.atomic
def concluir_venda(item: Item) -> Item:
    """Conclui a venda de um item em estoque ou reservado."""
    if item.status == Item.Status.VENDIDO:
        raise ValueError(f'O item {item.codigo} já está marcado como vendido.')
    item.status = Item.Status.VENDIDO
    item.vendido_em = timezone.now()
    item.save(update_fields=['status', 'vendido_em'])
    return item


@transaction.atomic
def devolver_ao_estoque(item: Item) -> Item:
    """Retorna um item reservado ou vendido para o estoque."""
    if item.status == Item.Status.EM_ESTOQUE:
        return item
    item.status = Item.Status.EM_ESTOQUE
    item.vendido_em = None
    item.save(update_fields=['status', 'vendido_em'])
    return item
