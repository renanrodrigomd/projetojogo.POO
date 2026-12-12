"""Gerenciador central de áudio do SmachTech: Invasion Robotics."""

import functools
import pygame
from caminhos import BASE_DIR

# Mapeamento dos arquivos da pasta sons/
ARQUIVOS_SONS = {
    # Músicas / Trilhas
    "musica_menu": ("Telaprincipal.mp3",),
    "musica_partida": ("audiopartida.mp3",),

    # Telas e UI
    "botao": ("botãoclick.mp3",),
    "vitoria": ("telavitoria.mp3",),
    "derrota": ("teladerrota.mp3",),
    "porta_saida": ("portadesaida.mp3",),

    # Ambiente e Player
    "poca_acida": ("pocaacida.mp3",),
    "tiro_player": ("tiroplayer", "tiroplayer.mp3"),

    # Inimigos
    "tiro_terrestre": ("tiroterrestre", "ataqueinimigoterrestre.mp3"),
    "tiro_drone": ("tirodrone", "tirodrone.mp3"),
    "tiro_blindado": ("inimigoblindado", "tiroblindado.mp3"),
    "alerta_explosivo": ("explosivo", "alertadeexplosaodoinimigoexplosivo.mp3"),
    "explosao_explosivo": ("explosivo", "explosaoinimigoexplosivo.mp3"),
}

_musica_atual = None
_ultimo_toque_ms = {}
_COOLDOWN_PADRAO_MS = 180


def inicializar():
    if not pygame.mixer.get_init():
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)


@functools.lru_cache(maxsize=32)
def _carregar_efeito(chave):
    partes = ARQUIVOS_SONS.get(chave)
    if not partes:
        return None

    caminho = BASE_DIR.joinpath("sons", *partes)
    if not caminho.exists():
        print(f"[AVISO ÁUDIO] Arquivo não encontrado: {caminho}")
        return None

    som = pygame.mixer.Sound(str(caminho))
    som.set_volume(0.7)
    return som


def tocar(chave, cooldown_ms=_COOLDOWN_PADRAO_MS):
    """Toca um efeito sonoro curto sem encavalar repetições rápidas."""
    inicializar()
    agora = pygame.time.get_ticks()
    ultimo = _ultimo_toque_ms.get(chave, -999999)
    if agora - ultimo < cooldown_ms:
        return

    som = _carregar_efeito(chave)
    if som:
        _ultimo_toque_ms[chave] = agora
        som.play()


def tocar_musica(chave, loop=-1):
    """Toca uma trilha/faixa única e encerra áudios anteriores para não sobrepor."""
    global _musica_atual
    inicializar()

    if _musica_atual == chave and pygame.mixer.music.get_busy():
        return

    partes = ARQUIVOS_SONS.get(chave)
    if not partes:
        return

    caminho = BASE_DIR.joinpath("sons", *partes)
    if not caminho.exists():
        print(f"[AVISO ÁUDIO] Música não encontrada: {caminho}")
        return

    pygame.mixer.stop()
    pygame.mixer.music.stop()
    pygame.mixer.music.unload()
    pygame.mixer.music.load(str(caminho))
    pygame.mixer.music.set_volume(0.45)
    pygame.mixer.music.play(loop)
    _musica_atual = chave


def parar_tudo():
    """Para música e efeitos ativos."""
    global _musica_atual
    if pygame.mixer.get_init():
        pygame.mixer.stop()
        pygame.mixer.music.stop()
        pygame.mixer.music.unload()
    _musica_atual = None


def parar_musica():
    parar_tudo()