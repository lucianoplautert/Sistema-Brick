"""Modelos de domínio do sistema Brick."""

from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import quote

from django.conf import settings
from django.db import models


class Categoria(models.Model):
    nome = models.CharField('Nome', max_length=60, unique=True)
    slug = models.SlugField('Slug', max_length=60, unique=True)

    class Meta:
        ordering = ['nome']
        verbose_name = 'Categoria'
        verbose_name_plural = 'Categorias'

    def __str__(self) -> str:
        return self.nome


class Vendedor(models.Model):
    """Pessoa física ou fornecedor que vendeu o item usado para a loja."""

    nome = models.CharField('Nome', max_length=120)
    cpf = models.CharField('CPF', max_length=14, unique=True)
    telefone = models.CharField('Telefone', max_length=20, blank=True)
    criado_em = models.DateTimeField('Criado em', auto_now_add=True)

    class Meta:
        ordering = ['nome']
        verbose_name = 'Vendedor'
        verbose_name_plural = 'Vendedores'

    def __str__(self) -> str:
        return f'{self.nome} ({self.cpf})'


class Item(models.Model):
    """Peça única (estoque = 1) adquirida para revenda."""

    class Status(models.TextChoices):
        EM_ESTOQUE = 'em_estoque', 'Em estoque'
        RESERVADO = 'reservado', 'Reservado'
        VENDIDO = 'vendido', 'Vendido'

    class Condicao(models.TextChoices):
        NOVO = 'novo', 'Novo'
        OTIMO = 'otimo', 'Ótimo'
        BOM = 'bom', 'Bom'
        REPARO = 'reparo', 'Para reparo'

    codigo = models.CharField('Código', max_length=20, unique=True)
    titulo = models.CharField('Título', max_length=120)
    descricao = models.TextField('Descrição', blank=True)
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name='itens',
        verbose_name='Categoria',
    )
    vendedor = models.ForeignKey(
        Vendedor,
        on_delete=models.PROTECT,
        related_name='itens',
        verbose_name='Vendedor',
    )
    condicao = models.CharField(
        'Condição',
        max_length=20,
        choices=Condicao.choices,
        default=Condicao.BOM,
    )
    status = models.CharField(
        'Status',
        max_length=20,
        choices=Status.choices,
        default=Status.EM_ESTOQUE,
        db_index=True,
    )
    preco_compra = models.DecimalField('Preço de compra', max_digits=10, decimal_places=2)
    preco_venda = models.DecimalField('Preço de venda', max_digits=10, decimal_places=2)
    foto = models.ImageField('Foto', upload_to='itens/%Y/%m/', blank=True, null=True)
    comprado_em = models.DateField('Comprado em')
    vendido_em = models.DateTimeField('Vendido em', blank=True, null=True)
    criado_em = models.DateTimeField('Criado em', auto_now_add=True)

    class Meta:
        ordering = ['-criado_em']
        verbose_name = 'Item'
        verbose_name_plural = 'Itens'

    def __str__(self) -> str:
        return f'{self.codigo} - {self.titulo}'

    @property
    def lucro_bruto(self) -> Decimal:
        return self.preco_venda - self.preco_compra

    @property
    def margem_percentual(self) -> Decimal:
        if self.preco_venda <= Decimal('0'):
            return Decimal('0.0')
        margem = (self.lucro_bruto / self.preco_venda) * Decimal('100')
        return margem.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)

    @property
    def link_whatsapp(self) -> str:
        preco_formatado = f'{self.preco_venda:,.2f}'.replace(',', '_').replace('.', ',').replace('_', '.')
        mensagem = (
            f'Olá! Tenho interesse no item "{self.titulo}" '
            f'(Código: {self.codigo}) por R$ {preco_formatado}.'
        )
        return f'https://wa.me/{settings.LOJA_WHATSAPP}?text={quote(mensagem)}'


class ConfiguracaoLoja(models.Model):
    """Registro único (singleton) com a identidade visual editável pelo admin."""

    nome_loja = models.CharField('Nome da loja', max_length=80, default='Brick')
    logo = models.ImageField('Logo (modo claro / padrão)', upload_to='loja/', blank=True, null=True)
    logo_escuro = models.ImageField(
        'Logo (modo noturno — opcional)',
        upload_to='loja/',
        blank=True,
        null=True,
        help_text='Opcional. Se informado, substitui o logo padrão no modo noturno.',
    )
    inverter_logo_no_claro = models.BooleanField(
        'Inverter cores do logo no modo claro',
        default=False,
        help_text='Marque se o logo padrão for branco com fundo transparente, para ficar escuro no tema claro.',
    )
    atualizado_em = models.DateTimeField('Atualizado em', auto_now=True)

    class Meta:
        verbose_name = 'Configuração da loja'
        verbose_name_plural = 'Configuração da loja'

    def __str__(self) -> str:
        return self.nome_loja

    def save(self, *args, **kwargs) -> None:
        self.pk = 1
        kwargs.pop('force_insert', None)
        super().save(*args, **kwargs)
