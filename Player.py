import math
import pygame

from Personagem import Personagem
from animacao_player import (
    AnimadorPlayer, BOCA_DX, BOCA_ALTURA
)

# --- "Game feel" do movimento (valores por quadro, a 60 FPS) ----------------
ACEL_CHAO = 0.85        # ganho de velocidade andando no chão (~6 quadros p/ máx.)
ATRITO_CHAO = 0.65      # freio ao soltar a tecla
VIRADA_CHAO = 1.5       # freio extra ao inverter a direção (derrapada curta)
ACEL_AR = 0.5           # controle no ar: um pouco menor que no chão
ATRITO_AR = 0.12        # quase não freia no ar (conserva o impulso)
GRAVIDADE_QUEDA = 0.8   # cai mais rápido do que sobe: pulo "pesado" e preciso
FATOR_APICE = 0.6       # no topo do pulo a gravidade diminui (breve flutuada)
VELOCIDADE_QUEDA_MAX = 15
CORTE_PULO = 5.0        # soltar o botão cedo limita a subida a esta velocidade
QUADROS_COYOTE = 6      # ainda pode pular ~0,1 s depois de sair da borda
QUADROS_BUFFER = 7      # pulo apertado um pouco antes de pousar é lembrado
SUAVIDADE_EMPURRAO = 0.28  # fração do recuo aplicada por quadro (ease-out)


class Player(Personagem):
    def __init__(self, x=100, y=550, chao_y=610, largura_mapa=10000):
        super().__init__(x, y)

        self.largura = 40
        self.altura = 60

        self.ultima_horizontal = "d"
        self.velocidade = 5

        self.velocidade_x = 0.0
        self.velocidade_y = 0
        self.gravidade = 0.5
        self.forca_pulo = -12

        self._pulando = False       # True durante um pulo comandado pelo jogador
        self._coyote = 0            # quadros restantes de tolerância após sair do chão
        self._buffer_pulo = 0       # quadros restantes do pulo pedido antes de pousar
        self._botao_pulo = False    # botão de pulo ainda apertado?
        self._empurrao = 0.0        # distância de recuo (px) ainda a aplicar
        self._x_previsto = self.posx
        self._x_ini_frame = self.posx
        self._direcao_input = 0

        # Para a animação: pouso (detectado depois das colisões) e tremor.
        self._vy_pre = 0.0          # velocidade vertical antes das colisões
        self._ar_anterior = False   # estava no ar no quadro anterior?
        self._pouso_forte = False

        self.no_chao = False
        self.chao_y = chao_y

        self._vida_max = 3
        self._vida = self._vida_max
        self.invulneravel = False
        self.tempo_invulnerabilidade = 0
        self.duracao_invulnerabilidade = 1000
        self._escudo_restante = 0  # ms (conta só enquanto a partida roda)

        self.cooldown_tiro = 500
        self.largura_mapa = largura_mapa

        self.movendo = False
        self.tempo_animacao = 0
        self.velocidade_animacao = 70  # ms por quadro
        self.frame_atual = 0
        self._anim = AnimadorPlayer()
        self._sprites = self._anim.sprites   # None => desenho por formas
        self._total_frames = 2               # só para o desenho por formas

    @property
    def vida(self):
        return self._vida

    @property
    def vida_max(self):
        return self._vida_max

    @property
    def esta_vivo(self):
        return self._vida > 0

    @property
    def escudo_ativo(self):
        return self._escudo_restante > 0

    @property
    def escudo_restante(self):
        """Segundos de escudo que ainda restam."""
        return self._escudo_restante / 1000

    def ativar_escudo(self, duracao_ms):
        self._escudo_restante = max(self._escudo_restante, duracao_ms)

    def atualizar_escudo(self, dt):
        self._escudo_restante = max(0, self._escudo_restante - dt)

    def restaurar_vida(self):
        self._vida = self._vida_max
        self.invulneravel = False

    def curar(self, quantidade=1):
        self._vida = min(self._vida_max, self._vida + quantidade)

    def receber_dano(self):
        if self.invulneravel or self.escudo_ativo:
            return

        self._vida = max(0, self._vida - 1)
        self.invulneravel = True
        self.tempo_invulnerabilidade = pygame.time.get_ticks()

    @staticmethod
    def _aproximar(valor, alvo, passo):
        """Move `valor` em direção a `alvo` sem passar dele."""
        if valor < alvo:
            return min(valor + passo, alvo)
        return max(valor - passo, alvo)

    def mover(self):
        self._x_ini_frame = self.posx
        teclas = pygame.key.get_pressed()

        esquerda = teclas[pygame.K_a] or teclas[pygame.K_LEFT]
        direita = teclas[pygame.K_d] or teclas[pygame.K_RIGHT]
        cima = teclas[pygame.K_w] or teclas[pygame.K_UP]

        # Se uma parede (ou outra colisão) nos empurrou de volta no quadro
        # anterior, a velocidade acumulada não vale mais: sem "patinar".
        if abs(self.posx - self._x_previsto) > 0.01:
            self.velocidade_x = 0.0

        no_ar = not self.no_chao
        direcao = (1 if direita else 0) - (1 if esquerda else 0)
        self._direcao_input = direcao

        if direcao != 0:
            self.ultima_horizontal = "d" if direcao > 0 else "a"
            alvo = direcao * self.velocidade
            inverteu = self.velocidade_x * direcao < 0

            if inverteu:
                passo = (ACEL_AR if no_ar else ACEL_CHAO) * VIRADA_CHAO
            else:
                passo = ACEL_AR if no_ar else ACEL_CHAO
        else:
            alvo = 0.0
            passo = ATRITO_AR if no_ar else ATRITO_CHAO

        self.velocidade_x = self._aproximar(self.velocidade_x, alvo, passo)
        self.movendo = abs(self.velocidade_x) > 0.5

        self.posx += self.velocidade_x

        # Recuo ao levar dano: desliza em poucos quadros em vez de teleportar.
        if self._empurrao:
            passo_empurrao = self._empurrao * SUAVIDADE_EMPURRAO

            if abs(self._empurrao) < 1:
                passo_empurrao = self._empurrao
                self._empurrao = 0.0
            else:
                self._empurrao -= passo_empurrao

            self.posx += passo_empurrao

        if esquerda and cima:
            self.direcao_olhar = "aw"
        elif direita and cima:
            self.direcao_olhar = "dw"
        elif cima:
            self.direcao_olhar = "w"
        elif esquerda:
            self.direcao_olhar = "a"
        elif direita:
            self.direcao_olhar = "d"
        else:
            self.direcao_olhar = self.ultima_horizontal

        limitado = max(0, min(self.posx, self.largura_mapa - self.largura))

        if limitado != self.posx:  # bateu na borda do mapa
            self.velocidade_x = 0.0
            self._empurrao = 0.0

        self.posx = limitado
        self._x_previsto = self.posx

    def empurrar(self, direcao, distancia=55):
        """Recuo suave (direcao: -1 esquerda, +1 direita)."""
        self._empurrao = float(direcao * distancia)
        self.velocidade_x *= 0.3

    def pedir_pulo(self):
        """Chamado ao apertar o botão de pulo. O pedido fica guardado por
        alguns quadros, então apertar um instante antes de pousar funciona."""
        self._buffer_pulo = QUADROS_BUFFER
        self._botao_pulo = True

    def soltar_pulo(self):
        """Chamado ao soltar o botão: pulo curto se soltar cedo. Se o toque
        foi tão rápido que o pulo ainda nem saiu, ele sai curto (não some)."""
        self._botao_pulo = False

        if self._pulando and self.velocidade_y < -CORTE_PULO:
            self.velocidade_y = -CORTE_PULO

    def pular(self):
        teclas = pygame.key.get_pressed()

        if teclas[pygame.K_SPACE]:
            self.pedir_pulo()

    def _aplicar_fisica_vertical(self):
        if self.no_chao:
            self._coyote = QUADROS_COYOTE
            self._pulando = False
        elif self._coyote > 0:
            self._coyote -= 1

        if self._buffer_pulo > 0:
            self._buffer_pulo -= 1

            if self._coyote > 0:
                self.velocidade_y = (
                    self.forca_pulo if self._botao_pulo else -CORTE_PULO
                )
                self.no_chao = False
                self._pulando = True
                self._coyote = 0
                self._buffer_pulo = 0
                self._anim.ao_decolar(
                    self.posx + self.largura / 2, self.posy + self.altura
                )

        if self.velocidade_y > 0:
            gravidade = GRAVIDADE_QUEDA
        elif self._pulando and abs(self.velocidade_y) < 1.2:
            gravidade = self.gravidade * FATOR_APICE
        else:
            gravidade = self.gravidade

        self.velocidade_y = min(
            self.velocidade_y + gravidade, VELOCIDADE_QUEDA_MAX
        )
        self.posy += self.velocidade_y
        self._vy_pre = self.velocidade_y  # o pouso usa isto (antes de zerar)

    def atualizar(self):
        agora = pygame.time.get_ticks()

        if self.invulneravel:
            if agora - self.tempo_invulnerabilidade >= self.duracao_invulnerabilidade:
                self.invulneravel = False

        # Física do salto e da queda.
        self._aplicar_fisica_vertical()

        if self.posy + self.altura >= self.chao_y:
            self.posy = self.chao_y - self.altura
            self.velocidade_y = 0
            self.no_chao = True
        else:
            self.no_chao = False

        # Desenho por formas (reserva): alterna duas poses enquanto anda.
        if not self._sprites:
            if self.movendo and self.no_chao:
                if agora - self.tempo_animacao >= self.velocidade_animacao:
                    self.frame_atual = (self.frame_atual + 1) % self._total_frames
                    self.tempo_animacao = agora
            else:
                self.frame_atual = 0

        self.atualizar_tiros()

    def pos_colisao(self):
        """Chamado pela tela DEPOIS de resolver colisões com o mundo.

        Só aqui sabemos o que realmente aconteceu: se pousou, se a parede
        segurou o passo, quanto andou de fato. A animação usa isso.
        """
        # Parede segurou o passo: a velocidade acumulada não vale mais.
        if abs(self.posx - self._x_previsto) > 0.01:
            self.velocidade_x = 0.0
            self.movendo = False

        x_pes = self.posx + self.largura / 2
        y_pes = self.posy + self.altura
        no_ar = not self.no_chao

        if self._ar_anterior and not no_ar:
            impacto = self._vy_pre
            self._anim.ao_pousar(impacto, x_pes, y_pes)

            if impacto >= 13:
                self._pouso_forte = True

        self._ar_anterior = no_ar

        self._anim.atualizar(
            x_pes, y_pes, self.no_chao, self.velocidade_y,
            self.velocidade_x, self.posx - self._x_ini_frame,
            self._direcao_input, empurrado=abs(self._empurrao) > 0.5,
        )

    def consumir_pouso_forte(self):
        """True uma única vez após uma queda forte (a tela treme a câmera)."""
        forte, self._pouso_forte = self._pouso_forte, False
        return forte

    @property
    def olhando_esquerda(self):
        """Lado do sprite. Usa o último lado horizontal: mirar para cima
        (W) não faz o personagem virar de costas."""
        return self.ultima_horizontal == "a"

    def origem_tiro(self, dx, dy):
        """O tiro sai da boca da arma, não do meio do corpo. Mirando para
        cima a origem sobe para perto do ombro."""
        sinal = -1 if self.olhando_esquerda else 1
        modulo = math.hypot(dx, dy) or 1
        t = abs(dy) / modulo  # 0 = horizontal ... 1 = vertical

        frente = BOCA_DX + (6 - BOCA_DX) * t
        altura = BOCA_ALTURA + 16 * t

        return (
            self.posx + self.largura / 2 + sinal * frente,
            self.posy + self.altura - altura,
        )

    def ao_atirar(self, x, y):
        self._anim.ao_atirar(x, y)

    def desenhar(self, tela, camera_x=0, camera_y=0):
        agora = pygame.time.get_ticks()

        x = round(self.posx - camera_x)
        y = round(self.posy - camera_y)

        if self._sprites:
            alpha, flash = 255, False

            if self.invulneravel:
                decorrido = agora - self.tempo_invulnerabilidade

                if decorrido < 110:
                    flash = True          # clarão branco ao levar dano
                elif (agora // 90) % 2 == 0:
                    alpha = 70            # depois pisca, mas continua visível

            self._anim.desenhar(
                tela, x, y, self.largura, self.altura,
                self.olhando_esquerda, camera_x, camera_y, alpha, flash,
            )

            for tiro in self.tiros:
                tiro.desenhar(tela, camera_x, camera_y)
            return

        # Desenho por formas (reserva): pisca sumindo, como antes.
        if self.invulneravel and (agora // 100) % 2 == 0:
            for tiro in self.tiros:
                tiro.desenhar(tela, camera_x, camera_y)
            return

        centro_x = x + self.largura // 2

        # Direção horizontal: direita ou esquerda.
        olhando_esquerda = self.direcao_olhar in ("a", "aw")
        olhando_cima = self.direcao_olhar in ("w", "aw", "dw")

        # Pernas: alternam para simular caminhada.
        deslocamento_perna = 0
        if self.movendo and self.no_chao:
            deslocamento_perna = 4 if self.frame_atual == 0 else -4

        cor_armadura = (65, 83, 105)
        cor_clara = (135, 157, 177)
        cor_detalhe = (245, 190, 65)

        pygame.draw.line(
            tela, cor_armadura,
            (centro_x - 8, y + 42),
            (centro_x - 10 - deslocamento_perna, y + 58),
            7
        )
        pygame.draw.line(
            tela, cor_armadura,
            (centro_x + 8, y + 42),
            (centro_x + 10 + deslocamento_perna, y + 58),
            7
        )

        # Botas.
        pygame.draw.rect(
            tela, (37, 43, 53),
            (centro_x - 17 - deslocamento_perna, y + 54, 12, 6),
            border_radius=2
        )
        pygame.draw.rect(
            tela, (37, 43, 53),
            (centro_x + 5 + deslocamento_perna, y + 54, 12, 6),
            border_radius=2
        )

        # Tronco.
        pygame.draw.rect(
            tela, cor_armadura,
            (centro_x - 13, y + 25, 26, 23),
            border_radius=5
        )
        pygame.draw.rect(
            tela, cor_clara,
            (centro_x - 9, y + 29, 18, 12),
            border_radius=3
        )
        pygame.draw.line(
            tela, cor_detalhe,
            (centro_x - 6, y + 35),
            (centro_x + 6, y + 35),
            3
        )

        # Braços.
        pygame.draw.line(
            tela, cor_armadura,
            (centro_x - 12, y + 29),
            (centro_x - 17, y + 42),
            6
        )
        pygame.draw.line(
            tela, cor_armadura,
            (centro_x + 12, y + 29),
            (centro_x + 17, y + 42),
            6
        )

        # Cabeça e visor.
        pygame.draw.rect(
            tela, cor_clara,
            (centro_x - 11, y + 5, 22, 21),
            border_radius=5
        )
        pygame.draw.rect(
            tela, (27, 38, 49),
            (centro_x - 8, y + 11, 16, 7),
            border_radius=2
        )

        visor_x = centro_x - 5 if olhando_esquerda else centro_x + 5
        pygame.draw.circle(
            tela, (70, 225, 255),
            (visor_x, y + 14), 2
        )

        # Antena.
        pygame.draw.line(
            tela, cor_armadura,
            (centro_x, y + 5),
            (centro_x, y),
            2
        )
        pygame.draw.circle(
            tela, cor_detalhe,
            (centro_x, y), 2
        )

        # Arma simples apontada na direção escolhida.
        vetores = {
            "a": (-1, 0),
            "d": (1, 0),
            "aw": (-1, -1),
            "dw": (1, -1),
            "w": (0, -1)
        }

        dx, dy = vetores.get(self.direcao_olhar, (1, 0))
        magnitude = math.hypot(dx, dy)
        dx /= magnitude
        dy /= magnitude

        origem = (centro_x, y + 34)
        ponta = (
            round(origem[0] + dx * 19),
            round(origem[1] + dy * 19)
        )

        pygame.draw.line(
            tela, (36, 43, 52), origem, ponta, 5
        )
        pygame.draw.circle(
            tela, cor_detalhe, ponta, 3
        )

        for tiro in self.tiros:
            tiro.desenhar(tela, camera_x, camera_y)

