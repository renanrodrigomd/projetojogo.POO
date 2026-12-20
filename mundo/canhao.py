"""Canhão de plasma secreto (easter egg da fase 3).

Só existe se as duas primeiras fases foram vencidas rápido (veja
progressao.py). O jogador chega perto, SEGURA a tecla E para carregar
(8 quadros de carga) e SOLTA com a carga cheia: o disparo de plasma varre
o mapa inteiro e elimina todos os robôs de uma vez. Um uso por partida.

Estados: "repouso" -> "carregando" -> "pronto" -> "disparando" -> "usado"
"""

import pygame

from config import CHAO_Y, COR_CIANO, COR_DESTAQUE
from sprites_inimigos import quadros, quadros_espelhados
from ui.fontes import texto


class CanhaoPlasma:
    TEMPO_CARGA = 2200        # ms segurando até a carga cheia
    PERDA_CARGA = 2.5         # a carga some 2,5x mais rápido do que sobe
    RAIO_USO = 170            # px de distância para poder carregar
    VELOCIDADE = 3.6          # px/ms da frente do disparo (3600 px/s)
    DURACAO_CLARAO = 380      # ms mostrando o quadro de disparo
    ESCALA = 0.40             # folha do canhão (364x337 -> 146x135)
    LARGURA_PLASMA = 420
    BOCA_X = 0.50             # onde o cano termina (fração da largura, a partir do centro)
    BOCA_Y = 0.50             # altura do cano (fração da altura, de cima para baixo)

    def __init__(self, x):
        self.x = float(x)          # centro do canhão no mapa
        self.carga = 0.0           # 0..1
        self.estado = "repouso"
        self._alcance = 0.0        # quanto a frente do disparo já andou
        self._t_disparo = 0.0
        self._tempo = 0.0
        self._segurava = False

    # --- leitura -------------------------------------------------------

    @property
    def usado(self):
        return self.estado == "usado"

    @property
    def disparando(self):
        return self.estado == "disparando"

    @property
    def alcance(self):
        """Distância (px) que o disparo já cobriu a partir do canhão."""
        return self._alcance

    def atinge(self, x):
        """True se a frente do disparo já passou pela posição x."""
        return self.disparando and abs(x - self.x) <= self._alcance

    def perto(self, jogador_x):
        return abs(jogador_x - self.x) <= self.RAIO_USO

    # --- lógica --------------------------------------------------------

    def atualizar(self, dt, jogador_x, segurando, largura_mapa):
        """Avança um quadro. Devolve True no instante em que dispara."""
        self._tempo += dt
        disparou = False

        if self.estado in ("repouso", "carregando", "pronto"):
            quer_carregar = segurando and self.perto(jogador_x)

            if quer_carregar and self.estado != "pronto":
                self.carga = min(1.0, self.carga + dt / self.TEMPO_CARGA)
            elif not quer_carregar and self.estado != "pronto":
                self.carga = max(0.0, self.carga - dt / self.TEMPO_CARGA * self.PERDA_CARGA)

            if self.estado == "pronto":
                # Carga cheia: solta o botão para disparar; se sair de perto
                # sem soltar, a energia se dissipa aos poucos.
                if not segurando and self._segurava:
                    self._disparar()
                    disparou = True
                elif not self.perto(jogador_x):
                    self.estado = "carregando"
                    self.carga = 0.9
            elif self.carga >= 1.0:
                self.estado = "pronto"
            elif self.carga > 0:
                self.estado = "carregando"
            else:
                self.estado = "repouso"

        elif self.estado == "disparando":
            self._t_disparo += dt
            self._alcance += self.VELOCIDADE * dt

            if self._alcance > largura_mapa + 800:
                self.estado = "usado"

        self._segurava = segurando
        return disparou

    def _disparar(self):
        self.estado = "disparando"
        self.carga = 0.0
        self._alcance = 0.0
        self._t_disparo = 0.0

    # --- desenho -------------------------------------------------------

    def _quadro(self):
        lista = quadros_espelhados("canhao", escala=self.ESCALA)  # cano p/ a direita

        if not lista:
            return None

        if self.estado == "disparando" and self._t_disparo < self.DURACAO_CLARAO:
            i = 7
        elif self.estado == "pronto":
            i = 6 if (self._tempo // 90) % 2 == 0 else 5   # pulsa
        elif self.estado == "usado" or self.estado == "disparando":
            i = 0
        else:
            i = min(6, int(self.carga * 7))

        return lista[i]

    def desenhar(self, tela, camera_x, camera_y, jogador_x=None):
        quadro = self._quadro()
        sx = round(self.x - camera_x)

        if not (-300 < sx < tela.get_width() + 300):
            return

        base = CHAO_Y + 4 - round(camera_y)

        if quadro is None:
            self._desenhar_simples(tela, sx, base)
            return

        retangulo = quadro.get_rect(midbottom=(sx, base))
        tela.blit(quadro, retangulo)

        self._desenhar_disparo(tela, retangulo, camera_x)
        self._desenhar_avisos(tela, retangulo, jogador_x)

    def _desenhar_simples(self, tela, sx, base):
        """Sem imagens: um bloco simples para o jogo continuar funcionando."""
        pygame.draw.rect(tela, (40, 44, 56), (sx - 50, base - 70, 100, 70))
        pygame.draw.rect(tela, COR_CIANO, (sx - 50, base - 70, 100, 70), 3)

    def _desenhar_disparo(self, tela, ret, camera_x):
        if not self.disparando:
            return

        plasma = quadros_espelhados("plasma", largura=self.LARGURA_PLASMA)

        if not plasma:
            return

        sprite = plasma[0]
        boca_x = ret.centerx + ret.width * self.BOCA_X
        boca_y = ret.top + ret.height * self.BOCA_Y
        ponta = boca_x + self._alcance

        if ponta - sprite.get_width() > tela.get_width():
            return

        tela.blit(sprite, sprite.get_rect(midright=(round(ponta), round(boca_y))))

    def _desenhar_avisos(self, tela, ret, jogador_x):
        if self.estado in ("disparando", "usado"):
            return

        pulso = 0.5 + 0.5 * ((self._tempo // 60) % 10) / 10

        if self.estado == "pronto":
            texto(tela, "SOLTE  [E]  PARA DISPARAR", 18, COR_DESTAQUE,
                  (ret.centerx, ret.top - 18), True)
        elif self.carga > 0:
            self._barra(tela, ret)
        elif jogador_x is None or self.perto(jogador_x):
            texto(tela, "SEGURE  [E]  PARA CARREGAR", 16, COR_CIANO,
                  (ret.centerx, ret.top - 18), True, alfa=150 + 105 * pulso)
        else:
            texto(tela, "CANHÃO DE PLASMA", 14, COR_CIANO,
                  (ret.centerx, ret.top - 18), True, alfa=150 + 105 * pulso)

    def _barra(self, tela, ret):
        largura, altura = 90, 8
        x = ret.centerx - largura // 2
        y = ret.top - 20

        pygame.draw.rect(tela, (12, 16, 28), (x - 2, y - 2, largura + 4, altura + 4),
                         border_radius=4)
        pygame.draw.rect(tela, COR_CIANO if self.carga < 1 else COR_DESTAQUE,
                         (x, y, round(largura * self.carga), altura), border_radius=3)
        pygame.draw.rect(tela, (90, 110, 150), (x - 2, y - 2, largura + 4, altura + 4),
                         1, border_radius=4)
