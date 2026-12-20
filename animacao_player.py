"""Animação do jogador.

Separa "como o personagem aparece" de "como ele se move" (Player.py):

- passos sincronizados com a DISTÂNCIA percorrida (os pés não patinam: se o
  jogador anda devagar ou está encostado numa parede, a caminhada acompanha);
- poses de pulo: decolagem, subida, ápice, queda e pouso (agachado);
- squash & stretch: estica ao pular e amassa ao pousar, proporcional ao
  impacto;
- poeira nos passos, derrapadas, decolagens e pousos;
- respiração leve quando está parado;
- recuo e clarão do tiro;
- flash branco ao levar dano e piscar translúcido (em vez de sumir).

Se as imagens não carregarem, `sprites` fica None e o Player usa o desenho
antigo por formas, então o jogo nunca trava por falta de arquivo.
"""

import math
import random

import pygame

from caminhos import asset

ALTURA_SPRITE = 76          # px na tela (a hitbox tem 60; a cabeça passa um pouco)
QUADROS_ANDANDO = 12
QUADROS_PULO = 8

# --- Caminhada -------------------------------------------------------------
PX_POR_QUADRO = 11.0        # distância por quadro de animação (~130 px por ciclo)
QUADRO_PARADO = 4           # quadro da caminhada com a postura mais neutra
VELOCIDADE_MINIMA_PASSO = 0.6

# --- Poses da folha de pulo (assets/player/pulando/pulo_XX.png) ------------
POSE_AGACHADO_FUNDO = 7
POSE_AGACHADO = 6
POSE_SUBIDA_RAPIDA = 5
POSE_SUBINDO = 4
POSE_SUBINDO_LENTO = 2
POSE_APICE = 0
POSE_CAINDO = 1
POSE_CAINDO_RAPIDO = 3

# --- Boca da arma (px de jogo, relativo ao centro da hitbox / à base) -------
BOCA_DX = 15.6
BOCA_ALTURA = 34.7

# --- Deformação (squash & stretch) -----------------------------------------
STRETCH_DECOLAR = 0.85
SQUASH_POUSO = 0.95
AMORTECIMENTO = 0.78

# Movimento do corpo ao andar (aumente para exagerar)
INCLINACAO_POR_VEL = 1.9   # graus por px/quadro de velocidade
INCLINACAO_POR_ACEL = 4.0  # inclina para trás ao frear
INCLINACAO_MAX = 12.0
BALANCO_VERTICAL = 5.0     # px de sobe-e-desce a cada passo
BALANCO_LATERAL = 0.05     # variação de largura a cada passo        # fração que sobra da deformação a cada quadro

_sprites = None             # (andando, pulo), cada um = (direita, esquerda)


def _ler_pasta(nome, prefixo, quantidade):
    return [
        pygame.image.load(
            asset("player", nome, f"{prefixo}_{i:02d}.png")
        ).convert_alpha()
        for i in range(quantidade)
    ]


def carregar_sprites():
    """Carrega e cacheia os quadros. Devolve ((dir, esq) andando, (dir, esq)
    pulo) ou None se algum arquivo faltar."""
    global _sprites

    if _sprites is not None:
        return _sprites or None

    try:
        andando = _ler_pasta("andando", "andando", QUADROS_ANDANDO)
        pulo = _ler_pasta("pulando", "pulo", QUADROS_PULO)

        # Os quadros de pulo já foram gerados na mesma escala da caminhada
        # (tools/preparar_player.py), então basta uma escala para os dois.
        escala = ALTURA_SPRITE / andando[0].get_height()

        def ajustar(lista):
            direita = [
                pygame.transform.smoothscale(
                    f, (max(1, round(f.get_width() * escala)),
                        max(1, round(f.get_height() * escala)))
                )
                for f in lista
            ]
            esquerda = [pygame.transform.flip(f, True, False) for f in direita]
            return direita, esquerda

        _sprites = (ajustar(andando), ajustar(pulo))

    except (pygame.error, FileNotFoundError, OSError):
        _sprites = []

    return _sprites or None


def pose_no_ar(vy):
    """Índice da pose de pulo conforme a velocidade vertical (vy < 0 sobe)."""
    if vy < -7:
        return POSE_SUBIDA_RAPIDA
    if vy < -3:
        return POSE_SUBINDO
    if vy < -0.8:
        return POSE_SUBINDO_LENTO
    if vy <= 0.8:
        return POSE_APICE
    if vy < 5:
        return POSE_CAINDO
    return POSE_CAINDO_RAPIDO


class AnimadorPlayer:
    def __init__(self):
        self.sprites = carregar_sprites()

        self.fase = 0.0               # progresso do ciclo de caminhada (em quadros)
        self.pose = "parado"          # parado | andando | ar | pouso
        self.indice = QUADRO_PARADO   # quadro dentro do conjunto da pose
        self.esticar = 0.0            # >0 estica (pulo), <0 amassa (pouso)

        self._t_decolar = 0
        self._t_pouso = 0
        self._kick = 0
        self._flash_tiro = 0
        self._boca = (0.0, 0.0)       # onde o último tiro saiu (mundo)
        self._poeira = []             # [x, y, vx, vy, vida, vida_max, raio]
        self._dist_passo = 0.0
        self._cd_derrapada = 0
        self._vel_antes = 0.0
        self._vx_antes = 0.0
        self.inclinacao = 0.0         # graus; + = tomba para a direita
        self.balanco = 0.0            # intensidade 0..1 do balanço do corpo

        self._cache_brilho = {}
        self._cache_circulos = {}

    # ------------------------------------------------------------ eventos

    def ao_decolar(self, x_pes, y_pes):
        self.esticar = STRETCH_DECOLAR
        self._t_decolar = 3
        self._t_pouso = 0
        self._soltar_poeira(x_pes, y_pes, 3, 0.6)

    def ao_pousar(self, impacto, x_pes, y_pes):
        """`impacto` = velocidade vertical (px/quadro) no instante do pouso."""
        forca = min(1.0, impacto / 13.0)

        if impacto >= 5:
            self.esticar = -SQUASH_POUSO * forca
            self._t_pouso = 5 if impacto < 10 else 6
        else:
            self.esticar = -0.35 * forca

        self._soltar_poeira(x_pes, y_pes, round(3 + 6 * forca), 0.6 + forca)

    def ao_atirar(self, x_boca, y_boca):
        self._kick = 3
        self._flash_tiro = 3
        self._boca = (x_boca, y_boca)

    # ---------------------------------------------------------- atualização

    def atualizar(self, x_pes, y_pes, no_chao, vy, vx, dx_real,
                  direcao_input, empurrado=False):
        """Chamado uma vez por quadro, DEPOIS das colisões.

        dx_real = quanto o jogador realmente andou neste quadro (já com a
        parede aplicada), por isso os passos nunca patinam.
        """
        self.esticar *= AMORTECIMENTO
        if abs(self.esticar) < 0.02:
            self.esticar = 0.0

        if self._t_decolar > 0:
            self._t_decolar -= 1
        if self._kick > 0:
            self._kick -= 1
        if self._flash_tiro > 0:
            self._flash_tiro -= 1
        if self._cd_derrapada > 0:
            self._cd_derrapada -= 1

        velocidade = abs(vx)
        sinal = 1 if vx > 0 else -1

        if not no_chao:
            self._t_pouso = 0
            self.pose = "ar"
            self.indice = pose_no_ar(vy)

            # No primeiro instante do pulo ainda aparece o impulso agachado.
            if self._t_decolar > 0 and vy < 0:
                self.indice = POSE_AGACHADO

        else:
            if self._t_pouso > 0:
                self._t_pouso -= 1

                # Quem pousa correndo retoma a corrida quase de imediato.
                if velocidade > 2.5 and self._t_pouso <= 3:
                    self._t_pouso = 0

            if self._t_pouso > 0:
                self.pose = "pouso"
                self.indice = (
                    POSE_AGACHADO_FUNDO if self._t_pouso >= 4 else POSE_AGACHADO
                )

            elif velocidade > VELOCIDADE_MINIMA_PASSO and not empurrado:
                self.pose = "andando"
                self.fase += abs(dx_real) / PX_POR_QUADRO
                self.indice = int(self.fase) % QUADROS_ANDANDO

                # Largada: um sopro de poeira atrás dos pés.
                if self._vel_antes < 1.0 and velocidade >= 1.0 and direcao_input:
                    self._soltar_poeira(x_pes - sinal * 10, y_pes, 2, 0.5)

                # Passos rápidos levantam um pouco de poeira.
                if velocidade > 3.8:
                    self._dist_passo += abs(dx_real)

                    if self._dist_passo >= 46:
                        self._dist_passo = 0.0
                        self._soltar_poeira(x_pes - sinal * 8, y_pes, 1, 0.4)

                # Derrapada ao inverter a direção.
                if (direcao_input and vx * direcao_input < 0
                        and velocidade > 2.5 and self._cd_derrapada == 0):
                    self._cd_derrapada = 3
                    self._soltar_poeira(x_pes, y_pes, 2, 0.7)

            else:
                self.pose = "parado"
                self.indice = QUADRO_PARADO
                self._dist_passo = 0.0

        self._vel_antes = velocidade

        # Inclinação do corpo: tomba para a frente ao correr e para trás
        # ao frear/derrapar (usa a aceleração). No ar, inclina menos.
        acel = vx - self._vx_antes
        alvo = vx * INCLINACAO_POR_VEL - acel * INCLINACAO_POR_ACEL
        if not no_chao:
            alvo *= 0.55
        alvo = max(-INCLINACAO_MAX, min(INCLINACAO_MAX, alvo))
        self.inclinacao += (alvo - self.inclinacao) * 0.3
        self._vx_antes = vx

        alvo_b = min(1.0, velocidade / 4.0) if self.pose == "andando" else 0.0
        self.balanco += (alvo_b - self.balanco) * 0.25
        self._atualizar_poeira()

    # --------------------------------------------------------------- poeira

    def _soltar_poeira(self, x, y, quantidade, forca):
        for _ in range(quantidade):
            self._poeira.append([
                x + random.uniform(-6, 6), y - random.uniform(0, 3),
                random.uniform(-1.6, 1.6) * forca, -random.uniform(0.1, 0.7) * forca,
                0, random.randint(14, 22), random.uniform(2.2, 4.0),
            ])

        del self._poeira[:-24]  # no máximo 24 partículas vivas

    def _atualizar_poeira(self):
        vivas = []

        for p in self._poeira:
            p[0] += p[2]
            p[1] += p[3]
            p[2] *= 0.90
            p[3] *= 0.92
            p[4] += 1

            if p[4] < p[5]:
                vivas.append(p)

        self._poeira = vivas

    def _circulo(self, raio, alpha):
        chave = (raio, alpha // 12)

        if chave not in self._cache_circulos:
            s = pygame.Surface((raio * 2 + 2, raio * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(
                s, (205, 212, 224, chave[1] * 12), (raio + 1, raio + 1), raio
            )
            self._cache_circulos[chave] = s

        return self._cache_circulos[chave]

    def _desenhar_poeira(self, tela, camera_x, camera_y):
        for x, y, _, _, idade, vida, raio in self._poeira:
            t = idade / vida
            r = max(1, round(raio * (1 + 1.3 * t)))
            alpha = int(150 * (1 - t))

            if alpha < 12:
                continue

            c = self._circulo(r, alpha)
            tela.blit(c, (round(x - camera_x) - r - 1, round(y - camera_y) - r - 1))

    # ---------------------------------------------------------------- desenho

    def _brilho(self, sprite):
        """Cópia clareada (flash de dano). Cacheada por sprite."""
        chave = id(sprite)

        if chave not in self._cache_brilho:
            clara = sprite.copy()
            clara.fill((150, 150, 150, 0), special_flags=pygame.BLEND_RGB_ADD)
            self._cache_brilho[chave] = clara

        return self._cache_brilho[chave]

    def _sprite(self, esquerda):
        andando, pulo = self.sprites
        conjunto = andando if self.pose in ("parado", "andando") else pulo
        lista = conjunto[1] if esquerda else conjunto[0]
        return lista[self.indice % len(lista)]

    def desenhar(self, tela, x_hit, y_hit, largura_hit, altura_hit, esquerda,
                 camera_x=0, camera_y=0, alpha=255, flash=False):
        """(x_hit, y_hit) = canto da hitbox na tela. Os pés ficam na base."""
        self._desenhar_poeira(tela, camera_x, camera_y)

        sprite = self._sprite(esquerda)
        sinal = -1 if esquerda else 1

        if flash:
            sprite = self._brilho(sprite)

        # Squash & stretch. Nas poses de pouso (já agachadas) a deformação
        # é menor para não exagerar.
        esticar = self.esticar * (0.5 if self.pose == "pouso" else 1.0)
        sx = 1 - 0.10 * esticar
        sy = 1 + 0.14 * esticar

        if self.pose == "parado":
            # Respiração: sobe e desce quase imperceptivelmente.
            sy *= 1 + 0.012 * math.sin(pygame.time.get_ticks() / 1000 * 5.4)

        # Ciclo de passo: ponto mais baixo no apoio, mais alto entre os pés.
        subida = 0.0
        if self.balanco > 0.01:
            onda = abs(math.sin(math.pi * self.fase / (QUADROS_ANDANDO / 2)))
            subida = onda * BALANCO_VERTICAL * self.balanco
            sy *= 1 - 0.045 * (1 - onda) * self.balanco
            sx *= 1 + BALANCO_LATERAL * (1 - onda) * self.balanco

        largura = max(1, round(sprite.get_width() * sx))
        altura = max(1, round(sprite.get_height() * sy))

        if (largura, altura) != sprite.get_size():
            sprite = pygame.transform.smoothscale(sprite, (largura, altura))

        if alpha < 255:
            sprite = sprite.copy()
            sprite.set_alpha(alpha)

        recuo = -sinal * self._kick * 0.8  # coice do tiro
        ancora_x = x_hit + largura_hit // 2 + round(recuo)
        ancora_y = y_hit + altura_hit

        ancora_y -= round(subida)
        angulo = self.inclinacao

        if abs(angulo) >= 1.0:
            # Gira em torno dos pés (pivô na base), não do centro.
            h = sprite.get_height()
            sprite = pygame.transform.rotozoom(sprite, -angulo, 1.0)
            a = math.radians(-angulo)
            cx = ancora_x - (h / 2) * math.sin(a)
            cy = ancora_y - (h / 2) * math.cos(a)
            tela.blit(sprite, sprite.get_rect(center=(round(cx), round(cy))))
        else:
            tela.blit(sprite, sprite.get_rect(midbottom=(ancora_x, ancora_y)))

        if self._flash_tiro > 0:
            fx = round(self._boca[0] - camera_x)
            fy = round(self._boca[1] - camera_y)
            raio = 4 + self._flash_tiro * 2
            pygame.draw.circle(tela, (255, 190, 70), (fx, fy), raio)
            pygame.draw.circle(tela, (255, 250, 210), (fx, fy), max(2, raio - 4))