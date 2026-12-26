"""Testes unitários e de integração do app Brick."""

from datetime import date
from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory
from urllib.parse import unquote

from django.contrib import admin
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from . import services
from .models import Categoria, ConfiguracaoLoja, Item, Vendedor


def criar_dados_base():
    categoria = Categoria.objects.create(nome='Eletrônicos', slug='eletronicos')
    outra_categoria = Categoria.objects.create(nome='Móveis', slug='moveis')
    vendedor = Vendedor.objects.create(
        nome='Maria Silva',
        cpf='123.456.789-00',
        telefone='11999999999',
    )
    return categoria, outra_categoria, vendedor


def criar_item(categoria, vendedor, **kwargs):
    padroes = {
        'codigo': 'BRK-001',
        'titulo': 'Notebook Usado',
        'descricao': 'Em ótimo funcionamento',
        'categoria': categoria,
        'vendedor': vendedor,
        'condicao': Item.Condicao.OTIMO,
        'status': Item.Status.EM_ESTOQUE,
        'preco_compra': Decimal('1000.00'),
        'preco_venda': Decimal('1500.00'),
        'comprado_em': date(2026, 1, 10),
    }
    padroes.update(kwargs)
    return Item.objects.create(**padroes)


class ServicesTests(TestCase):
    def setUp(self):
        self.categoria, _, self.vendedor = criar_dados_base()

    def test_reservar_item_em_estoque(self):
        item = criar_item(self.categoria, self.vendedor)
        services.reservar_item(item)
        item.refresh_from_db()
        self.assertEqual(item.status, Item.Status.RESERVADO)

    def test_erro_ao_reservar_item_reservado_ou_vendido(self):
        reservado = criar_item(
            self.categoria, self.vendedor, codigo='BRK-002', status=Item.Status.RESERVADO
        )
        vendido = criar_item(
            self.categoria, self.vendedor, codigo='BRK-003', status=Item.Status.VENDIDO
        )
        with self.assertRaises(ValueError):
            services.reservar_item(reservado)
        with self.assertRaises(ValueError):
            services.reservar_item(vendido)

    def test_concluir_venda_preenche_vendido_em(self):
        item = criar_item(self.categoria, self.vendedor, codigo='BRK-004')
        services.concluir_venda(item)
        item.refresh_from_db()
        self.assertEqual(item.status, Item.Status.VENDIDO)
        self.assertIsNotNone(item.vendido_em)

    def test_erro_ao_vender_item_ja_vendido(self):
        item = criar_item(
            self.categoria, self.vendedor, codigo='BRK-005', status=Item.Status.VENDIDO
        )
        with self.assertRaises(ValueError):
            services.concluir_venda(item)

    def test_devolver_ao_estoque_limpa_vendido_em(self):
        item = criar_item(self.categoria, self.vendedor, codigo='BRK-006')
        services.concluir_venda(item)
        self.assertIsNotNone(item.vendido_em)

        services.devolver_ao_estoque(item)
        item.refresh_from_db()
        self.assertEqual(item.status, Item.Status.EM_ESTOQUE)
        self.assertIsNone(item.vendido_em)

    def test_devolver_ao_estoque_quando_ja_disponivel(self):
        item = criar_item(self.categoria, self.vendedor, codigo='BRK-007')
        retorno = services.devolver_ao_estoque(item)
        self.assertEqual(retorno.status, Item.Status.EM_ESTOQUE)

    def test_otimizar_foto_webp_redimensiona_e_converte(self):
        buffer_png = BytesIO()
        imagem_original = Image.new('RGB', (2400, 1600), color=(40, 120, 200))
        imagem_original.save(buffer_png, format='PNG')
        arquivo = SimpleUploadedFile('foto.png', buffer_png.getvalue(), content_type='image/png')

        resultado = services.otimizar_foto_webp(arquivo, largura_max=1200, qualidade=80)

        self.assertTrue(resultado.name.endswith('.webp'))
        with Image.open(BytesIO(resultado.read())) as img_final:
            self.assertEqual(img_final.format, 'WEBP')
            self.assertLessEqual(img_final.width, 1200)
            self.assertLessEqual(img_final.height, 1200)
            self.assertEqual(img_final.size, (1200, 800))


class ItemModelTests(TestCase):
    def setUp(self):
        self.categoria, _, self.vendedor = criar_dados_base()

    def test_calculo_lucro_bruto_e_margem(self):
        item = criar_item(
            self.categoria,
            self.vendedor,
            preco_compra=Decimal('100.00'),
            preco_venda=Decimal('150.00'),
        )
        self.assertEqual(item.lucro_bruto, Decimal('50.00'))
        self.assertEqual(item.margem_percentual, Decimal('33.3'))

    def test_margem_percentual_com_preco_venda_zero(self):
        item = criar_item(
            self.categoria,
            self.vendedor,
            codigo='BRK-ZERO',
            preco_compra=Decimal('100.00'),
            preco_venda=Decimal('0.00'),
        )
        self.assertEqual(item.margem_percentual, Decimal('0.0'))

    def test_link_whatsapp_contem_dados_do_item(self):
        item = criar_item(
            self.categoria,
            self.vendedor,
            codigo='BRK-010',
            titulo='Cadeira Ergonômica',
            preco_venda=Decimal('1250.50'),
        )
        link = item.link_whatsapp
        self.assertTrue(link.startswith('https://wa.me/'))
        decodificado = unquote(link)
        self.assertIn('Cadeira Ergonômica', decodificado)
        self.assertIn('BRK-010', decodificado)
        self.assertIn('1.250,50', decodificado)


class ViewsTests(TestCase):
    def setUp(self):
        self.eletronicos, self.moveis, self.vendedor = criar_dados_base()
        self.em_estoque = criar_item(
            self.eletronicos,
            self.vendedor,
            codigo='BRK-101',
            titulo='Monitor Full HD',
            descricao='Tela IPS de 24 polegadas',
            status=Item.Status.EM_ESTOQUE,
        )
        self.cadeira = criar_item(
            self.moveis,
            self.vendedor,
            codigo='BRK-102',
            titulo='Mesa de Madeira',
            descricao='Acabamento rústico',
            status=Item.Status.EM_ESTOQUE,
        )
        self.reservado = criar_item(
            self.eletronicos,
            self.vendedor,
            codigo='BRK-103',
            titulo='Mouse Sem Fio',
            status=Item.Status.RESERVADO,
        )
        self.vendido = criar_item(
            self.eletronicos,
            self.vendedor,
            codigo='BRK-104',
            titulo='Teclado Mecânico',
            status=Item.Status.VENDIDO,
        )

    def test_catalogo_lista_apenas_itens_em_estoque(self):
        resposta = self.client.get(reverse('catalogo'))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Monitor Full HD')
        self.assertContains(resposta, 'Mesa de Madeira')
        self.assertNotContains(resposta, 'Mouse Sem Fio')
        self.assertNotContains(resposta, 'Teclado Mecânico')

    def test_catalogo_filtra_por_busca_e_categoria(self):
        resposta_q = self.client.get(reverse('catalogo'), {'q': 'IPS'})
        self.assertContains(resposta_q, 'Monitor Full HD')
        self.assertNotContains(resposta_q, 'Mesa de Madeira')

        resposta_codigo = self.client.get(reverse('catalogo'), {'q': 'BRK-102'})
        self.assertContains(resposta_codigo, 'Mesa de Madeira')
        self.assertNotContains(resposta_codigo, 'Monitor Full HD')

        resposta_cat = self.client.get(reverse('catalogo'), {'categoria': 'moveis'})
        self.assertContains(resposta_cat, 'Mesa de Madeira')
        self.assertNotContains(resposta_cat, 'Monitor Full HD')

    def test_catalogo_htmx_retorna_apenas_fragmento(self):
        resposta = self.client.get(
            reverse('catalogo'),
            {'q': 'Monitor'},
            HTTP_HX_REQUEST='true',
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertTemplateUsed(resposta, 'brick/grid_itens.html')
        conteudo = resposta.content.decode('utf-8').lower()
        self.assertNotIn('<!doctype html>', conteudo)
        self.assertIn('monitor full hd', conteudo)

    def test_detalhe_item_vendido_e_reservado_exibe_aviso(self):
        resposta_vendido = self.client.get(reverse('detalhe', args=[self.vendido.pk]))
        self.assertEqual(resposta_vendido.status_code, 200)
        self.assertContains(resposta_vendido, 'Item vendido')
        self.assertNotContains(resposta_vendido, 'Comprar no WhatsApp')

        resposta_reservado = self.client.get(reverse('detalhe', args=[self.reservado.pk]))
        self.assertEqual(resposta_reservado.status_code, 200)
        self.assertContains(resposta_reservado, 'Item reservado')
        self.assertNotContains(resposta_reservado, 'Comprar no WhatsApp')

    def test_detalhe_item_em_estoque_exibe_botao_whatsapp(self):
        resposta = self.client.get(reverse('detalhe', args=[self.em_estoque.pk]))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Comprar no WhatsApp')

    def test_paginas_completas_exibem_botao_modo_noturno(self):
        resposta_catalogo = self.client.get(reverse('catalogo'))
        self.assertEqual(resposta_catalogo.status_code, 200)
        self.assertContains(resposta_catalogo, 'id="btn-tema"')
        self.assertContains(resposta_catalogo, 'brick-tema')

        resposta_detalhe = self.client.get(reverse('detalhe', args=[self.em_estoque.pk]))
        self.assertEqual(resposta_detalhe.status_code, 200)
        self.assertContains(resposta_detalhe, 'id="btn-tema"')
        self.assertContains(resposta_detalhe, 'brick-tema')

        resposta_htmx = self.client.get(
            reverse('catalogo'),
            HTTP_HX_REQUEST='true',
        )
        self.assertEqual(resposta_htmx.status_code, 200)
        self.assertNotContains(resposta_htmx, 'id="btn-tema"')
        self.assertNotContains(resposta_htmx, 'brick-tema')


class ConfiguracaoLojaTests(TestCase):
    def test_singleton_mantem_registro_unico(self):
        ConfiguracaoLoja.objects.create(nome_loja='Brick Antigo')
        segunda = ConfiguracaoLoja(nome_loja='Brick Novo')
        segunda.save()

        self.assertEqual(ConfiguracaoLoja.objects.count(), 1)
        registro = ConfiguracaoLoja.objects.get()
        self.assertEqual(registro.pk, 1)
        self.assertEqual(registro.nome_loja, 'Brick Novo')

    def test_navbar_exibe_fallback_texto_sem_logo(self):
        resposta = self.client.get(reverse('catalogo'))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, '<strong>Brick</strong>', html=True)
        self.assertNotContains(resposta, 'class="logo-marca"')

    def test_navbar_exibe_logo_quando_configurado(self):
        categoria, _, vendedor = criar_dados_base()
        item = criar_item(categoria, vendedor)

        with TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                buffer_png = BytesIO()
                imagem_rgba = Image.new('RGBA', (800, 200), color=(20, 120, 80, 180))
                imagem_rgba.save(buffer_png, format='PNG')
                arquivo = SimpleUploadedFile(
                    'logo.png', buffer_png.getvalue(), content_type='image/png'
                )

                logo_webp = services.otimizar_foto_webp(arquivo, largura_max=400, qualidade=90)
                with Image.open(BytesIO(logo_webp.read())) as img_final:
                    self.assertEqual(img_final.format, 'WEBP')
                    self.assertEqual(img_final.mode, 'RGBA')
                    self.assertLessEqual(img_final.width, 400)

                logo_webp.seek(0)
                loja = ConfiguracaoLoja(nome_loja='Brick')
                loja.logo.save(logo_webp.name, logo_webp, save=False)
                loja.save()

                resposta_catalogo = self.client.get(reverse('catalogo'))
                self.assertEqual(resposta_catalogo.status_code, 200)
                self.assertContains(resposta_catalogo, 'class="logo-marca"')
                self.assertContains(resposta_catalogo, loja.logo.url)

                resposta_detalhe = self.client.get(reverse('detalhe', args=[item.pk]))
                self.assertEqual(resposta_detalhe.status_code, 200)
                self.assertContains(resposta_detalhe, 'class="logo-marca"')
                self.assertContains(resposta_detalhe, loja.logo.url)

    def test_admin_permissoes_singleton(self):
        model_admin = admin.site._registry[ConfiguracaoLoja]
        request = RequestFactory().get('/admin/')

        self.assertTrue(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))

        ConfiguracaoLoja.objects.create(nome_loja='Brick')
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))

    def test_navbar_aplica_classe_inverter_logo_no_claro(self):
        with TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                buffer_png = BytesIO()
                Image.new('RGBA', (200, 60), color=(255, 255, 255, 255)).save(
                    buffer_png, format='PNG'
                )
                arquivo = SimpleUploadedFile(
                    'logo_branco.png', buffer_png.getvalue(), content_type='image/png'
                )
                logo_webp = services.otimizar_foto_webp(arquivo, largura_max=400, qualidade=90)
                loja = ConfiguracaoLoja(nome_loja='Brick', inverter_logo_no_claro=True)
                loja.logo.save(logo_webp.name, logo_webp, save=False)
                loja.save()

                resposta = self.client.get(reverse('catalogo'))
                self.assertEqual(resposta.status_code, 200)
                self.assertContains(resposta, 'logo-inverter-claro')

    def test_navbar_renderiza_logo_claro_e_escuro_quando_ambos_cadastrados(self):
        with TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                buf1 = BytesIO()
                buf2 = BytesIO()
                Image.new('RGBA', (200, 60), color=(0, 0, 0, 255)).save(buf1, format='PNG')
                Image.new('RGBA', (200, 60), color=(255, 255, 255, 255)).save(buf2, format='PNG')

                webp_claro = services.otimizar_foto_webp(
                    SimpleUploadedFile('claro.png', buf1.getvalue(), content_type='image/png'),
                    largura_max=400,
                    qualidade=90,
                )
                webp_escuro = services.otimizar_foto_webp(
                    SimpleUploadedFile('escuro.png', buf2.getvalue(), content_type='image/png'),
                    largura_max=400,
                    qualidade=90,
                )
                loja = ConfiguracaoLoja(nome_loja='Brick')
                loja.logo.save(webp_claro.name, webp_claro, save=False)
                loja.logo_escuro.save(webp_escuro.name, webp_escuro, save=False)
                loja.save()

                resposta = self.client.get(reverse('catalogo'))
                self.assertEqual(resposta.status_code, 200)
                self.assertContains(resposta, 'logo-claro')
                self.assertContains(resposta, 'logo-escuro')
                self.assertContains(resposta, loja.logo.url)
                self.assertContains(resposta, loja.logo_escuro.url)
