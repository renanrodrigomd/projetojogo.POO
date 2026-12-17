"""Quadros de animação dos inimigos (assets/enemys/frames/<conjunto>/NN.png).

As pastas são geradas a partir das folhas de sprites (veja
tools/preparar_inimigos.py). Aqui só carregamos, escalamos e guardamos em
cache. Se algo faltar, devolvemos uma tupla vazia e o inimigo usa o desenho
antigo feito com formas, então o jogo nunca trava por causa de imagem.
"""

import functools

import pygame

from caminhos import asset


@functools.lru_cache(maxsize=None)
def quadros(conjunto, altura=None, largura=None, pixel_art=False, escala=None,
            base=("enemys", "frames")):
    """Quadros do conjunto escalados para `altura` OU `largura` (px),
    mantendo a proporção. Devolve () se não for possível carregar."""
    pasta = asset(*base, conjunto)

    try:
        arquivos = sorted(pasta.glob("*.png"))
        if not arquivos:
            return ()

        escalar = pygame.transform.scale if pixel_art else pygame.transform.smoothscale
        resultado = []

        for arquivo in arquivos:
            img = pygame.image.load(arquivo).convert_alpha()

            if escala is not None:
                novo = (round(img.get_width() * escala), round(img.get_height() * escala))
            elif altura is not None:
                novo = (round(img.get_width() * altura / img.get_height()), altura)
            else:
                novo = (largura, round(img.get_height() * largura / img.get_width()))

            resultado.append(escalar(img, novo))

        return tuple(resultado)

    except (pygame.error, OSError):
        return ()


@functools.lru_cache(maxsize=None)
def quadros_espelhados(conjunto, altura=None, largura=None, pixel_art=False, escala=None,
                       base=("enemys", "frames")):
    """Os mesmos quadros virados na horizontal (para a outra direção)."""
    return tuple(
        pygame.transform.flip(q, True, False)
        for q in quadros(conjunto, altura, largura, pixel_art, escala, base)
    )


# --- Efeitos visuais cacheados (todos opcionais: sem imagem, nada quebra) ---

_cache_tinta = {}
_cache_rotacao = {}
_cache_sombra = {}


def tingir(sprite, cor):
    """Cópia do sprite com `cor` SOMADA ao RGB (o alfa não muda). Serve para
    o clarão branco ao levar dano e para o alerta vermelho. Cacheada."""
    chave = (id(sprite), cor)

    if chave not in _cache_tinta:
        copia = sprite.copy()
        copia.fill((*cor, 0), special_flags=pygame.BLEND_RGB_ADD)
        _cache_tinta[chave] = copia

    return _cache_tinta[chave]


def brilho(sprite):
    return tingir(sprite, (150, 150, 150))


def rotacionado(sprite, angulo):
    """Sprite girado `angulo` graus (anti-horário), em passos de 2 graus
    para o cache continuar pequeno."""
    passo = int(round(angulo / 2.0)) * 2

    if passo == 0:
        return sprite

    chave = (id(sprite), passo)

    if chave not in _cache_rotacao:
        _cache_rotacao[chave] = pygame.transform.rotozoom(sprite, passo, 1.0)

    return _cache_rotacao[chave]


def sombra(largura, alpha=95, altura=10):
    """Elipse de sombra suave (duas camadas) para ancorar o inimigo no chão."""
    chave = (largura // 4, altura, alpha // 8)

    if chave not in _cache_sombra:
        s = pygame.Surface((largura, altura), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, alpha // 2), (0, 0, largura, altura))
        pygame.draw.ellipse(
            s, (0, 0, 0, alpha // 2),
            (largura * 0.12, altura * 0.15, largura * 0.76, altura * 0.7)
        )
        _cache_sombra[chave] = s

    return _cache_sombra[chave]
