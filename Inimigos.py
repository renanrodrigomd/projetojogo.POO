import math
import random
import pygame
import audio
from tiros import Tiro, Missil, MissilTerrestre, TiroDrone
from sprites_inimigos import quadros, quadros_espelhados, rotacionado


class Inimigo:
    NOME = "Robô"
    VOA = False  # True para os que ignoram barreiras do chão
    DICA = "Fique em movimento e atire primeiro."
    CLASSE_TIRO = Tiro  # cada inimigo pode usar seu próprio projétil
    SPRITE_CENTRALIZADO = False  # True: sprite centrado na hitbox (voadores)
    FLASH_MS = 110

    def __init__(self, x, y, chao_y=610, largura_mapa=10000):
        self.posx = float(x)
        self.posy = float(y)
        self.largura = 40
        self.altura = 60
        self._alvo_x = None
        self._alvo_y = None

        self.chao_y = chao_y
        self.largura_mapa = largura_mapa

        self.vivo = True
        self._vida = 0
        self._vida_max = 0
        self.vida = 2
        self.velocidade = 3
        self.alcance_ataque = 500
        self.cooldown_tiro = 2000
        self.ultimo_tiro = 0

        self.angulo_olhar = 0
        self.tiros = []

        # Sprites: viram para o jogador e animam quando se movem.
        self.virado_esquerda = True
        self.frame_sprite = 0
        self._tempo_frame_sprite = 0
        self._x_anterior = self.posx
        self._movendo = False

        # Suporte ao movimento suave e à flutuação do inimigo explosivo.
        self.velocidade_x = 0.0
        self.desloc_visual_y = 0

    @property
    def vida(self):
        return self._vida

    @vida.setter
    def vida(self, valor):
        # Nunca fica negativa; a primeira vez que a vida é definida
        # (ou aumentada) vira a vida máxima usada nas barras do HUD.
        self._vida = max(0, valor)
        self._vida_max = max(self._vida_max, self._vida)

        if self._vida == 0:
            self.vivo = False

    @property
    def vida_max(self):
        return self._vida_max

    def get_rect(self):
        return pygame.Rect(
            round(self.posx),
            round(self.posy),
            self.largura,
            self.altura
        )

    def olhar_player(self, player_x, player_y):
        self._alvo_x = player_x
        self._alvo_y = player_y

        centro_x = self.posx + self.largura / 2
        centro_y = self.posy + self.altura / 2

        dx = player_x - centro_x
        dy = player_y - centro_y

        if dx != 0:
            self.virado_esquerda = dx < 0

        if dx != 0 or dy != 0:
            angulo = math.degrees(math.atan2(dy, dx))
            passo = 360 / 16
            self.angulo_olhar = round(angulo / passo) * passo
            self.angulo_olhar %= 360

    def pode_atacar(self, player_x, player_y):
        centro_x = self.posx + self.largura / 2
        centro_y = self.posy + self.altura / 2

        distancia = math.hypot(
            player_x - centro_x,
            player_y - centro_y
        )

        return distancia <= self.alcance_ataque

    def mover(self, player_x, player_y):
        pass

    def atirar(self):
        if not self.vivo:
            return

        agora = pygame.time.get_ticks()

        if agora - self.ultimo_tiro < self.cooldown_tiro:
            return

        self.ultimo_tiro = agora

        radianos = math.radians(self.angulo_olhar)
        dx = math.cos(radianos)
        dy = math.sin(radianos)

        x, y = self.origem_tiro()

        self.tiros.append(self.CLASSE_TIRO(x, y, dx, dy))

        if isinstance(self, InimigoTerrestre):
            audio.tocar("tiro_terrestre")
        elif isinstance(self, InimigoAereo):
            audio.tocar("tiro_drone")
        elif isinstance(self, InimigoBlindado):
            audio.tocar("tiro_blindado")

    def origem_tiro(self):
        """De onde o projétil sai (por padrão, o centro do inimigo)."""
        return self.posx + self.largura / 2, self.posy + self.altura / 2

    def receber_dano(self):
        self.vida -= 1

        if self.vida <= 0:
            self.vivo = False
            self.limpar_tiros()

    def limpar_tiros(self):
        for tiro in self.tiros:
            tiro.ativo = False

        self.tiros.clear()

    def atualizar_tiros(self):
        if not self.vivo:
            self.limpar_tiros()
            return

        for tiro in self.tiros[:]:
            tiro.atualizar()

            if not tiro.ativo:
                self.tiros.remove(tiro)

    def atualizar(self):
        self._acompanhar_movimento()
        self.atualizar_tiros()

    def _acompanhar_movimento(self):
        """Descobre se andou desde a última atualização (para animar)."""
        self._movendo = abs(self.posx - self._x_anterior) > 0.01
        self._x_anterior = self.posx

    @staticmethod
    def _aproximar(valor, alvo, aceleracao, freio=None):
        freando = abs(alvo) < abs(valor) or valor * alvo < 0
        passo = freio if (freando and freio is not None) else aceleracao
        if valor < alvo:
            return min(valor + passo, alvo)
        return max(valor - passo, alvo)

    def _avancar_frame(self, total, intervalo_ms):
        agora = pygame.time.get_ticks()

        if agora - self._tempo_frame_sprite >= intervalo_ms:
            self.frame_sprite = (self.frame_sprite + 1) % max(1, total)
            self._tempo_frame_sprite = agora

    def _blit_sprite(self, tela, sprite, x, y, centralizar_y=False):
        """Desenha o sprite centrado na hitbox (x, y = canto na tela).
        Por padrão os pés ficam na base da hitbox."""
        px = x + self.largura // 2 - sprite.get_width() // 2

        if centralizar_y:
            py = y + self.altura // 2 - sprite.get_height() // 2
        else:
            py = y + self.altura - sprite.get_height()

        tela.blit(sprite, (px, py))

    def _desenhar_tiros(self, tela, camera_x, camera_y):
        if not self.vivo:
            return

        for tiro in self.tiros:
            if tiro.ativo:
                tiro.desenhar(tela, camera_x, camera_y)

    def _sprite_atual(self):
        """Quadro a desenhar agora, ou None para usar o desenho por formas."""
        return None

    def desenhar(self, tela, camera_x=0, camera_y=0):
        sprite = self._sprite_atual() if self.vivo else None

        if sprite is None:
            self._desenhar_formas(tela, camera_x, camera_y)
            return

        x = round(self.posx - camera_x)
        y = round(self.posy - camera_y + self.desloc_visual_y)

        self._blit_sprite(
            tela, sprite, x, y, centralizar_y=self.SPRITE_CENTRALIZADO
        )
        self._desenhar_tiros(tela, camera_x, camera_y)

    def _desenhar_formas(self, tela, camera_x=0, camera_y=0):
        if self.vivo:
            ret = self.get_rect()
            ret.move_ip(-camera_x, -camera_y)

            pygame.draw.rect(tela, (180, 55, 55), ret, border_radius=5)
            pygame.draw.rect(tela, (255, 190, 100), ret, 2, border_radius=5)

        self._desenhar_tiros(tela, camera_x, camera_y)


class InimigoTerrestre(Inimigo):
    NOME = "Robô Terrestre"
    DICA = "Robôs terrestres atiram de longe: pule os disparos e avance."
    CLASSE_TIRO = MissilTerrestre
    ALTURA_SPRITE = 92

    def __init__(self, x, y, chao_y=610, largura_mapa=10000):
        super().__init__(x, y, chao_y, largura_mapa)

        self.largura = 60
        self.altura = 80
        self.vida = 2
        self.velocidade = 3
        self.alcance_ataque = 420
        self.cooldown_tiro = 1800

        self.posy = self.chao_y - self.altura

    def atualizar(self):
        for tiro in self.tiros:
            if isinstance(tiro, MissilTerrestre):
                tiro.definir_alvo(
                    self._alvo_x,
                    self._alvo_y
                )

        super().atualizar()

        if self._movendo:
            self._avancar_frame(12, 80)

    def _sprite_atual(self):
        lado = "esq" if self.virado_esquerda else "dir"
        tipo = "andando" if self._movendo else "parado"
        lista = quadros(f"terrestre_{tipo}_{lado}", altura=self.ALTURA_SPRITE)

        if not lista:
            return None

        return lista[self.frame_sprite % len(lista)]

    def origem_tiro(self):
        # O míssil sai da boca do lançador, no alto do robô.
        sinal = -1 if self.virado_esquerda else 1
        return (
            self.posx + self.largura / 2 + sinal * self.ALTURA_SPRITE * 0.42,
            self.posy + self.altura - self.ALTURA_SPRITE * 0.8,
        )

    def mover(self, player_x, player_y):
        if not self.vivo:
            return

        distancia = player_x - (self.posx + self.largura / 2)

        if abs(distancia) > self.alcance_ataque * 0.65:
            direcao = 1 if distancia > 0 else -1
            self.posx += direcao * self.velocidade

        self.posx = max(
            0,
            min(self.posx, self.largura_mapa - self.largura)
        )

        self.posy = self.chao_y - self.altura

    def _desenhar_formas(self, tela, camera_x=0, camera_y=0):
        if self.vivo:
            x = round(self.posx - camera_x)
            y = round(self.posy - camera_y)

            # Pernas mecânicas
            pygame.draw.rect(tela, (75, 86, 99), (x + 9, y + 48, 13, 19))
            pygame.draw.rect(tela, (75, 86, 99), (x + 34, y + 48, 13, 19))

            # Corpo e cabeça
            pygame.draw.rect(
                tela, (126, 145, 160),
                (x + 5, y + 18, 46, 34), border_radius=5
            )
            pygame.draw.rect(
                tela, (190, 202, 211),
                (x + 9, y + 4, 38, 26), border_radius=5
            )

            # Visor
            pygame.draw.rect(
                tela, (30, 42, 53),
                (x + 13, y + 11, 30, 11), border_radius=3
            )
            pygame.draw.circle(tela, (255, 220, 65), (x + 21, y + 16), 3)
            pygame.draw.circle(tela, (255, 220, 65), (x + 35, y + 16), 3)

            # Detalhes do corpo
            pygame.draw.rect(tela, (45, 55, 67), (x + 18, y + 34, 20, 8))
            pygame.draw.line(tela, (255, 180, 55), (x + 20, y + 38), (x + 36, y + 38), 2)

        self._desenhar_tiros(tela, camera_x, camera_y)


class InimigoAereo(Inimigo):
    VOA = True
    NOME = "Drone Aéreo"
    DICA = "Drones atacam de cima: segure W ou ↑ para atirar para cima."
    CLASSE_TIRO = TiroDrone
    SPRITE_CENTRALIZADO = True
    LARGURA_SPRITE = 100

    def __init__(self, x, y, chao_y=610, largura_mapa=10000):
        super().__init__(x, y, chao_y, largura_mapa)

        self.largura = 76
        self.altura = 48
        self.vida = 2
        self.velocidade = 2
        self.alcance_ataque = 500
        self.cooldown_tiro = 1600

        self.distancia_minima = 230
        self.distancia_vertical = 120
        self.altura_minima = 40
        self.altura_maxima = chao_y - 100

    def atualizar(self):
        super().atualizar()
        self._avancar_frame(8, 60)  # hélices sempre girando

    def _sprite_atual(self):
        nome = "drone_esq" if self.virado_esquerda else "drone_dir"
        lista = quadros(nome, largura=self.LARGURA_SPRITE)

        if not lista:
            return None

        return lista[self.frame_sprite % len(lista)]

    def mover(self, player_x, player_y):
        if not self.vivo:
            return

        centro_x = self.posx + self.largura / 2
        centro_y = self.posy + self.altura / 2

        dx = player_x - centro_x
        dy = player_y - centro_y

        # Aproxima-se até alcançar a distância de combate.
        if abs(dx) > self.distancia_minima:
            self.posx += self.velocidade if dx > 0 else -self.velocidade

        # Ajusta a altitude para acompanhar o jogador.
        if abs(dy) > self.distancia_vertical:
            self.posy += self.velocidade if dy > 0 else -self.velocidade

        self.posx = max(
            0,
            min(self.posx, self.largura_mapa - self.largura)
        )

        self.posy = max(
            self.altura_minima,
            min(self.posy, self.altura_maxima)
        )

    def _desenhar_formas(self, tela, camera_x=0, camera_y=0):
        if self.vivo:
            x = round(self.posx - camera_x)
            y = round(self.posy - camera_y)

            # Asas
            pygame.draw.polygon(
                tela, (66, 115, 139),
                [(x + 8, y + 20), (x - 2, y + 9),
                 (x + 21, y + 17), (x + 24, y + 32)]
            )
            pygame.draw.polygon(
                tela, (66, 115, 139),
                [(x + 62, y + 20), (x + 72, y + 9),
                 (x + 49, y + 17), (x + 46, y + 32)]
            )

            # Corpo do drone
            pygame.draw.ellipse(
                tela, (117, 157, 176),
                (x + 15, y + 8, 40, 34)
            )
            pygame.draw.ellipse(
                tela, (205, 226, 235),
                (x + 23, y + 12, 24, 17)
            )

            # Sensor e propulsores
            pygame.draw.circle(tela, (35, 50, 64), (x + 35, y + 21), 7)
            pygame.draw.circle(tela, (60, 225, 255), (x + 35, y + 21), 4)
            pygame.draw.circle(tela, (60, 225, 255), (x + 8, y + 11), 4)
            pygame.draw.circle(tela, (60, 225, 255), (x + 62, y + 11), 4)

            pygame.draw.line(
                tela, (60, 225, 255),
                (x + 35, y + 42), (x + 35, y + 49), 3
            )

        self._desenhar_tiros(tela, camera_x, camera_y)


class InimigoBlindado(Inimigo):
    NOME = "Robô Blindado"
    DICA = "O blindado aguenta 8 tiros: recue e atire de longe."
    CLASSE_TIRO = Missil
    LARGURA_SPRITE = 124

    def __init__(self, x, y, chao_y=610, largura_mapa=10000):
        super().__init__(x, y, chao_y, largura_mapa)

        self.largura = 120
        self.altura = 56
        self.vida = 8
        self.velocidade = 1.2
        self.alcance_ataque = 600
        self.cooldown_tiro = 2800

        self.posy = self.chao_y - self.altura
        self.tempo_ultimo_frame = pygame.time.get_ticks()
        self.frame_atual = 0
        self.velocidade_animacao = 150
        self.andando = False

    def mover(self, player_x, player_y):
        if not self.vivo:
            return

        distancia = player_x - (self.posx + self.largura / 2)
        self.andando = abs(distancia) > self.alcance_ataque

        if self.andando:
            self.posx += self.velocidade if distancia > 0 else -self.velocidade

        self.posx = max(
            0,
            min(self.posx, self.largura_mapa - self.largura)
        )

        self.posy = self.chao_y - self.altura

    def atualizar_animacao(self):
        agora = pygame.time.get_ticks()

        if agora - self.tempo_ultimo_frame >= self.velocidade_animacao:
            self.frame_atual = (self.frame_atual + 1) % 2
            self.tempo_ultimo_frame = agora

    def atualizar(self):
        self._acompanhar_movimento()
        self.atualizar_animacao()

        if self.andando:
            self._avancar_frame(11, 90)  # esteiras rodando

        self.atualizar_tiros()

    def _sprite_atual(self):
        # tank.png olha para a esquerda; para a direita usamos o espelho.
        if self.virado_esquerda:
            lista = quadros("blindado_esq", largura=self.LARGURA_SPRITE)
        else:
            lista = quadros_espelhados("blindado_esq", largura=self.LARGURA_SPRITE)

        if not lista:
            return None

        return lista[self.frame_sprite % len(lista)]

    def origem_tiro(self):
        # O míssil sai da ponta do canhão.
        sinal = -1 if self.virado_esquerda else 1
        return (
            self.posx + self.largura / 2 + sinal * self.LARGURA_SPRITE * 0.45,
            self.posy + self.altura - 40,
        )

    def _desenhar_formas(self, tela, camera_x=0, camera_y=0):
        if self.vivo:
            x = round(self.posx - camera_x)
            y = round(self.posy - camera_y)

            # Esteiras
            pygame.draw.rect(
                tela, (37, 43, 50),
                (x + 4, y + 49, 102, 22), border_radius=7
            )

            for roda_x in range(x + 15, x + 101, 17):
                pygame.draw.circle(tela, (115, 126, 135), (roda_x, y + 60), 6)
                pygame.draw.circle(tela, (45, 51, 58), (roda_x, y + 60), 3)

            # Blindagem
            pygame.draw.polygon(
                tela, (87, 105, 119),
                [(x + 7, y + 49), (x + 14, y + 26),
                 (x + 39, y + 17), (x + 84, y + 17),
                 (x + 101, y + 34), (x + 105, y + 49)]
            )

            pygame.draw.rect(
                tela, (145, 160, 171),
                (x + 30, y + 10, 38, 22), border_radius=4
            )

            # Canhão
            pygame.draw.rect(
                tela, (177, 188, 197),
                (x + 57, y + 15, 43, 8), border_radius=2
            )

            # Luz de alerta
            cor_luz = (255, 100, 55) if self.frame_atual == 0 else (255, 190, 55)
            pygame.draw.circle(tela, cor_luz, (x + 43, y + 21), 5)

            # Placas de blindagem
            pygame.draw.line(
                tela, (222, 170, 65),
                (x + 20, y + 36), (x + 91, y + 36), 3
            )

        self._desenhar_tiros(tela, camera_x, camera_y)


class InimigoExplosivo(Inimigo):
    NOME = "Robô Explosivo"
    DICA = "O explosivo corre quando atingido: derrube-o à distância."
    ALTURA_SPRITE = 76

    def __init__(self, x, y, chao_y=610, largura_mapa=10000):
        super().__init__(x, y, chao_y, largura_mapa)

        self.largura = 64
        self.altura = 84
        self.vida = 2
        self._fase_balanco = random.uniform(0, math.tau)

        self.velocidade = 1
        self.velocidade_correndo = 6
        self.alcance_ataque = 90

        self.correndo = False
        self.explodiu = False
        self.raio_explosao = 80

        self.posy = self.chao_y - self.altura

    def mover(self, player_x, player_y):
        if not self.vivo:
            return

        centro_x = self.posx + self.largura / 2
        distancia = player_x - centro_x

        velocidade = (
            self.velocidade_correndo
            if self.correndo
            else self.velocidade
        )

        # Zona morta: colado no jogador não fica trocando de lado a cada quadro.
        if abs(distancia) > 6:
            sinal = 1 if distancia > 0 else -1
            # Chegando perto, reduz a velocidade alvo (sem passar direto).
            alvo = sinal * min(velocidade, abs(distancia) * 0.12)
        else:
            alvo = 0.0

        # Ao começar a correr acelera forte (a "arrancada"), mas não de uma vez.
        self.velocidade_x = self._aproximar(self.velocidade_x, alvo, 0.12, 0.3)
        self.posx += self.velocidade_x

        self.posx = max(
            0,
            min(self.posx, self.largura_mapa - self.largura)
        )

        self.posy = self.chao_y - self.altura

        # Paira: sobe e desce com o empuxo dos propulsores (só o desenho).
        t = pygame.time.get_ticks() / 1000
        rapido = abs(self.velocidade_x) > 0.6
        self.desloc_visual_y = -round(
            10 + math.sin(t * (9 if rapido else 4.5) + self._fase_balanco) * (2 if rapido else 3)
        )

    def atirar(self):
        # Este inimigo persegue o jogador em vez de disparar projéteis.
        return

    ESCALA_SPRITE = 0.26      # folha do robô voador (342x368 -> ~89x96)

    def _sprite_atual(self):
        # Robô voador: cinza normalmente, vermelho quando em alerta.
        # A arte original olha para a DIREITA (espelha quando vai à esquerda).
        conjunto = "explosivo_alerta" if self.correndo else "explosivo_normal"
        # Alerta: propulsores mais rápidos.
        ritmo = 55 if self.correndo else 90
        lista = (quadros_espelhados if self.virado_esquerda else quadros)(
            conjunto, escala=self.ESCALA_SPRITE
        )

        if not lista:
            return self._sprite_antigo()

        sprite = lista[(pygame.time.get_ticks() // ritmo) % len(lista)]
        angulo = max(-8, min(8, -self.velocidade_x * 1.5))

        if abs(angulo) >= 2:
            sprite = rotacionado(sprite, angulo)

        return sprite

    def _sprite_antigo(self):
        # robo.png é pixel art: escala sem suavizar para manter os pixels.
        lista = quadros("explosivo", altura=76, pixel_art=True)
        return lista[0] if lista else None

    def desenhar(self, tela, camera_x=0, camera_y=0):
        # Aura pulsante quando começa a correr, por trás do sprite.
        if self.vivo and self.correndo and self._sprite_atual() is not None:
            x = round(self.posx - camera_x)
            y = round(self.posy - camera_y)
            pulso = int(pygame.time.get_ticks() / 70) % 8
            pygame.draw.circle(
                tela, (255, 80, 45),
                (x + self.largura // 2, y + self.altura // 2), 36 + pulso, 3
            )

        super().desenhar(tela, camera_x, camera_y)

    def receber_dano(self):
        if not self.vivo:
            return

        self.vida -= 1
        self.correndo = True
        self._flash_ate = pygame.time.get_ticks() + self.FLASH_MS

        if self.vida <= 0:
            self.vivo = False
            self.limpar_tiros()
            self.explodiu = True
            self._morte_ms = pygame.time.get_ticks()

    def _desenhar_formas(self, tela, camera_x=0, camera_y=0):
        if self.vivo:
            x = round(self.posx - camera_x)
            y = round(self.posy - camera_y)

            centro = (x + self.largura // 2, y + self.altura // 2)

            # Efeito pulsante quando o robô começa a correr.
            if self.correndo:
                pulso = int(pygame.time.get_ticks() / 70) % 8
                pygame.draw.circle(
                    tela, (255, 80, 45),
                    centro, 36 + pulso, 3
                )

            # Pernas
            pygame.draw.rect(tela, (90, 58, 48), (x + 8, y + 48, 13, 18))
            pygame.draw.rect(tela, (90, 58, 48), (x + 35, y + 48, 13, 18))

            # Corpo danificado
            pygame.draw.polygon(
                tela, (176, 71, 43),
                [(x + 9, y + 24), (x + 17, y + 12),
                 (x + 39, y + 12), (x + 49, y + 26),
                 (x + 45, y + 52), (x + 12, y + 52)]
            )

            pygame.draw.rect(
                tela, (235, 110, 58),
                (x + 13, y + 7, 30, 23), border_radius=4
            )

            cor_sensor = (255, 70, 45) if self.correndo else (255, 210, 70)
            pygame.draw.circle(tela, cor_sensor, (x + 22, y + 17), 4)
            pygame.draw.circle(tela, cor_sensor, (x + 35, y + 17), 4)

            # Núcleo de energia
            pygame.draw.circle(tela, (70, 36, 30), (x + 28, y + 39), 9)
            pygame.draw.circle(tela, (255, 165, 60), (x + 28, y + 39), 5)

            if self.correndo:
                pygame.draw.line(tela, (255, 230, 120), (x + 25, y + 35), (x + 31, y + 43), 2)
                pygame.draw.line(tela, (255, 230, 120), (x + 31, y + 35), (x + 25, y + 43), 2)

        self._desenhar_tiros(tela, camera_x, camera_y)

