"""Views públicas da vitrine do Brick."""

from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Categoria, ConfiguracaoLoja, Item


def contexto_loja(request) -> dict:
    """Disponibiliza a configuração da loja para páginas completas (pula HTMX)."""
    if request.headers.get('HX-Request') == 'true':
        return {'loja': None}
    return {'loja': ConfiguracaoLoja.objects.first()}


def catalogo(request):
    """Lista apenas itens em estoque com busca e filtro por categoria via HTMX."""
    itens = Item.objects.select_related('categoria').filter(status=Item.Status.EM_ESTOQUE)

    termo_busca = request.GET.get('q', '').strip()
    categoria_slug = request.GET.get('categoria', '').strip()

    if termo_busca:
        itens = itens.filter(
            Q(titulo__icontains=termo_busca)
            | Q(descricao__icontains=termo_busca)
            | Q(codigo__icontains=termo_busca)
        )

    if categoria_slug:
        itens = itens.filter(categoria__slug=categoria_slug)

    contexto = {
        'itens': itens,
        'termo_busca': termo_busca,
        'categoria_ativa': categoria_slug,
    }

    if request.headers.get('HX-Request') == 'true':
        return render(request, 'brick/grid_itens.html', contexto)

    contexto['categorias'] = Categoria.objects.all()
    return render(request, 'brick/catalogo.html', contexto)


def detalhe_item(request, pk: int):
    """Exibe os detalhes do item mesmo após reserva ou venda."""
    item = get_object_or_404(Item.objects.select_related('categoria'), pk=pk)
    return render(request, 'brick/detalhe.html', {'item': item})
