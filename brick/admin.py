"""Configuração do painel administrativo do Brick."""

from django.contrib import admin, messages

from . import services
from .models import Categoria, ConfiguracaoLoja, Item, Vendedor

admin.site.site_header = 'Brick — Gestão Interna'
admin.site.site_title = 'Brick Admin'
admin.site.index_title = 'Administração da Loja'


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ('nome', 'slug')
    prepopulated_fields = {'slug': ('nome',)}
    search_fields = ('nome',)


@admin.register(Vendedor)
class VendedorAdmin(admin.ModelAdmin):
    list_display = ('nome', 'cpf', 'telefone', 'criado_em')
    search_fields = ('nome', 'cpf')


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = (
        'codigo',
        'titulo',
        'categoria',
        'preco_compra',
        'preco_venda',
        'exibir_margem',
        'status',
    )
    list_filter = ('status', 'condicao', 'categoria')
    search_fields = ('codigo', 'titulo', 'vendedor__nome', 'vendedor__cpf')
    autocomplete_fields = ('vendedor',)
    readonly_fields = ('vendido_em', 'criado_em')
    list_select_related = ('categoria', 'vendedor')
    actions = ('marcar_como_reservado', 'marcar_como_vendido', 'voltar_para_estoque')

    @admin.display(description='Margem')
    def exibir_margem(self, obj: Item) -> str:
        return f'{obj.margem_percentual}%'

    def save_model(self, request, obj: Item, form, change: bool) -> None:
        if 'foto' in form.changed_data and obj.foto:
            foto_otimizada = services.otimizar_foto_webp(obj.foto)
            obj.foto.save(foto_otimizada.name, foto_otimizada, save=False)
        super().save_model(request, obj, form, change)

    def _executar_acao_em_lote(self, request, queryset, acao, verbo_sucesso: str) -> None:
        sucessos = 0
        erros = []
        for item in queryset:
            try:
                acao(item)
                sucessos += 1
            except ValueError as exc:
                erros.append(str(exc))

        if sucessos:
            self.message_user(
                request,
                f'{sucessos} item(ns) {verbo_sucesso} com sucesso.',
                level=messages.SUCCESS,
            )
        for erro in erros:
            self.message_user(request, erro, level=messages.ERROR)

    @admin.action(description='Marcar como reservado')
    def marcar_como_reservado(self, request, queryset) -> None:
        self._executar_acao_em_lote(request, queryset, services.reservar_item, 'reservado(s)')

    @admin.action(description='Marcar como vendido')
    def marcar_como_vendido(self, request, queryset) -> None:
        self._executar_acao_em_lote(
            request, queryset, services.concluir_venda, 'marcado(s) como vendido(s)'
        )

    @admin.action(description='Voltar para estoque')
    def voltar_para_estoque(self, request, queryset) -> None:
        self._executar_acao_em_lote(
            request, queryset, services.devolver_ao_estoque, 'devolvido(s) ao estoque'
        )


@admin.register(ConfiguracaoLoja)
class ConfiguracaoLojaAdmin(admin.ModelAdmin):
    list_display = ('nome_loja', 'possui_logo', 'inverter_logo_no_claro', 'atualizado_em')
    readonly_fields = ('atualizado_em',)

    @admin.display(boolean=True, description='Logo cadastrado')
    def possui_logo(self, obj: ConfiguracaoLoja) -> bool:
        return bool(obj.logo or obj.logo_escuro)

    def has_add_permission(self, request) -> bool:
        return not ConfiguracaoLoja.objects.exists()

    def has_delete_permission(self, request, obj=None) -> bool:
        return False

    def save_model(self, request, obj: ConfiguracaoLoja, form, change: bool) -> None:
        for campo in ('logo', 'logo_escuro'):
            arquivo = getattr(obj, campo)
            if campo in form.changed_data and arquivo:
                otimizado = services.otimizar_foto_webp(arquivo, largura_max=400, qualidade=90)
                arquivo.save(otimizado.name, otimizado, save=False)
        super().save_model(request, obj, form, change)
