"""Chefe final: Romero Merito (fim da fase 3).

* Levita: paira acima do chão (sobe e desce), com anel de energia sob os pés
  e sombra que acompanha a altura.
* Três ataques: RAIO DE FOGO (bola grande e lenta), RAIO DE GELO (rajada de
  três lascas rápidas) e ESCUDO (fica invulnerável por alguns segundos e
  bloqueia os tiros do jogador).
* Abaixo de 50% de vida entra em FÚRIA: anda mais rápido, descansa menos e
  ataca em dobro.
* O canhão de plasma não mata o chefe de uma vez: tira metade da vida dele
  (e ignora o escudo). Ajuste em DANO_PLASMA.

Imagens em assets/boss (geradas por tools/preparar_boss.py). Se faltarem, o
chefe é desenhado com formas simples e o jogo continua funcionando.
"""

import functools
import json
import math
import random

import pygame

from caminhos import asset
from Inimigos import Inimigo
from sprites_inimigos import brilho, rotacionado, sombra
from tiros import Tiro

ALTURA_CORPO = 120       # px do boss em jogo (dos pés ao topo dos tentáculos); o jogador tem 76
K = ALTURA_CORPO / 176   # fator de proporção usado nas medidas abaixo
VIDA = 30                # tiros do jogador para derrotá-lo
DANO_PLASMA = 0.5        # fração da vida máxima que o canhão de plasma tira
ATIVA_A = 950            # distância (px) em que ele acorda
ALTURA_VOO = 34          # px entre os pés e o chão (média)
DISTANCIA_IDEAL = 440    # distância horizontal que tenta manter do jogador

# Linha do tempo dos ataques (ms desde o início do ataque)
CARGA_MS = (120, 240, 380)        # troca dos quadros 1, 2 e 3 do braço
LANCAMENTO_MS = 440               # quadro 4: o projétil sai
FOGO_FIM_MS = 700
GELO_TIRO_MS = (440, 600, 760)    # rajada de três
GELO_FIM_MS = 1000
ESCUDO_SOBE_MS = 380              # escudo termina de aparecer
ESCUDO_DURACAO_MS = 3000
ESCUDO_DESCE_MS = 260


@functools.lru_cache(maxsize=None)
def _meta():
    try:
        with open(asset("boss", "meta.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, KeyError):
        return None


def _escala():
    meta = _meta()
    return ALTURA_CORPO / (meta["pes_y"] - meta["topo_y"]) if meta else 1.0


@functools.lru_cache(maxsize=None)
def _quadros(nome):
    """Lista de (normal, espelhado) já na escala do jogo. () se não houver."""
    pasta = asset("boss", nome)

    try:
        arquivos = sorted(pasta.glob("*.png"))
        resultado = []
        esc = _escala()

        for arq in arquivos:
            img = pygame.image.load(arq).convert_alpha()
            tam = (round(img.get_width() * esc), round(img.get_height() * esc))
            img = pygame.transform.smoothscale(img, tam)
            resultado.append((img, pygame.transform.flip(img, True, False)))

        return tuple(resultado)

    except (FileNotFoundError, pygame.error, OSError):
        return ()


@functools.lru_cache(maxsize=None)
def _imagem_proj(chave, largura):
    try:
        img = pygame.image.load(asset("boss", "projeteis", f"{chave}.png")).convert_alpha()
        altura = max(1, round(img.get_height() * largura / img.get_width()))
        return pygame.transform.smoothscale(img, (largura, altura))
    except (FileNotFoundError, pygame.error, OSError):
        return None


@functools.lru_cache(maxsize=None)
def _imagem_escudo(altura):
    try:
        img = pygame.image.load(asset("boss", "projeteis", "escudo.png")).convert_alpha()
        largura = max(1, round(img.get_width() * altura / img.get_height()))
        normal = pygame.transform.smoothscale(img, (largura, altura))
        return normal, pygame.transform.flip(normal, True, False)
    except (FileNotFoundError, pygame.error, OSError):
        return None


# --------------------------------------------------------------------------
# Projéteis
# --------------------------------------------------------------------------

class TiroBoss(Tiro):
    CHAVE = "fogo"
    LARGURA = 150
    VELOCIDADE = 6.2
    RAIO = 14                 # meia-largura da hitbox (na "cabeça" do tiro)
    COR = (255, 150, 60)

    def __init__(self, x, y, dx, dy):
        super().__init__(x, y, dx, dy)
        self.velocidade = self.VELOCIDADE
        self.sprite = _imagem_proj(self.CHAVE, self.LARGURA)
        self._imagem = None

        if self.sprite is not None:
            angulo = math.degrees(math.atan2(self.dy, self.dx))
            self._imagem = pygame.transform.rotate(self.sprite, -angulo)

    def atualizar(self):
        super().atualizar()

        if self.posy > 625 or self.tempo_vida > 5000:   # chão / tempo
            self.ativo = False

    def get_rect(self):
        return pygame.Rect(
            round(self.posx - self.RAIO), round(self.posy - self.RAIO),
            self.RAIO * 2, self.RAIO * 2
        )

    def desenhar(self, tela, camera_x=0, camera_y=0):
        if not self.ativo:
            return

        x = round(self.posx - camera_x)
        y = round(self.posy - camera_y)

        if self._imagem is None:
            pygame.draw.circle(tela, self.COR, (x, y), self.RAIO)
            pygame.draw.circle(tela, (255, 255, 255), (x, y), self.RAIO // 2)
            return

        # a "cabeça" brilhante fica no ponto de colisão; a cauda vai atrás
        recuo = self.sprite.get_width() * 0.36
        tela.blit(self._imagem, self._imagem.get_rect(
            center=(round(x - self.dx * recuo), round(y - self.dy * recuo))))


class TiroFogoBoss(TiroBoss):
    CHAVE, LARGURA, VELOCIDADE, RAIO = "fogo", round(150 * K), 6.2, round(15 * K) + 1
    COR = (255, 140, 40)


class TiroGeloBoss(TiroBoss):
    CHAVE, LARGURA, VELOCIDADE, RAIO = "gelo", round(128 * K), 9.5, round(11 * K) + 1
    COR = (120, 200, 255)


# --------------------------------------------------------------------------
# O chefe
# --------------------------------------------------------------------------

class Boss(Inimigo):
    NOME = "Romero Merito"
    DICA = "Pule os raios e atire quando o escudo cair."
    VOA = True
    EH_BOSS = True
    MORTE_MS = 1800
    FLASH_MS = 90

    def __init__(self, x, y, chao_y=610, largura_mapa=10000):
        super().__init__(x, y, chao_y, largura_mapa)

        self.largura = round(80 * K)
        self.altura = round(150 * K)
        self.vida = VIDA
        self.velocidade = 2.0

        # arena: do ponto onde nasce até um pouco antes do fim do mapa
        self._arena = (x - 700, min(largura_mapa - 160, x + 450))

        self.estado = "dormente"     # dormente, surgindo, ocioso, ataque, escudo
        self.ativo = False           # já acordou (a barra de vida aparece)
        self.furia = False
        self.ataque = None           # "fogo", "gelo" ou "escudo"

        self._ms = 0.0               # relógio próprio (não corre na pausa)
        self._t_estado = 0.0
        self._espera = 900.0
        self._ultimo_ataque = None
        self._disparos = 0
        self._escudo_t = None        # ms desde que o escudo começou
        self._escudo_acertou = -9999
        self._eventos = []
        self._alvo = (0.0, 0.0)
        self._voo = 0.0              # altura atual dos pés acima do chão
        self._fase_voo = random.uniform(0, math.tau)
        self._anel = None

        self._atualizar_voo()

    # ----- leitura -------------------------------------------------------

    @property
    def vida_max_boss(self):
        return self.vida_max

    @property
    def mostra_barra(self):
        return self.ativo and self.vivo

    def consumir_eventos(self):
        eventos, self._eventos = self._eventos, []
        return eventos

    def _centro_x(self):
        return self.posx + self.largura / 2

    def _pes_y(self):
        return self.posy + self.altura

    @property
    def escudo_alfa(self):
        """0..1: quanto o escudo já apareceu (0 = sem escudo)."""
        if self._escudo_t is None:
            return 0.0

        t = self._escudo_t
        total = ESCUDO_SOBE_MS + self._duracao_escudo()

        if t < ESCUDO_SOBE_MS:
            return max(0.0, (t - 120) / (ESCUDO_SOBE_MS - 120))

        if t > total:
            return max(0.0, 1 - (t - total) / ESCUDO_DESCE_MS)

        return 1.0

    def _duracao_escudo(self):
        return ESCUDO_DURACAO_MS * (1.25 if self.furia else 1.0)

    def invulneravel(self):
        return self.escudo_alfa > 0.5

    def _mao(self, chave):
        """Ponto do mundo onde fica a mão/orbe do ataque `chave`."""
        meta = _meta()

        if meta is None:
            return self._centro_x() + (-1 if self.virado_esquerda else 1) * 70 * K, \
                self._pes_y() - self.altura * 0.6

        esc = _escala()
        dx = (meta[chave][0] - meta["centro_x"]) * esc
        dy = (meta[chave][1] - meta["pes_y"]) * esc

        if self.virado_esquerda:
            dx = -dx

        return self._centro_x() + dx, self._pes_y() + dy

    def _rect_escudo(self):
        hx, hy = self._mao("escudo")
        lado = -1 if self.virado_esquerda else 1
        x = hx + lado * 18 * K
        largura = round(64 * K)
        altura = round(168 * K)
        return pygame.Rect(round(x - largura / 2), round(hy - altura / 2), largura, altura)

    def get_rect(self):
        corpo = super().get_rect()

        if self.escudo_alfa > 0.5:
            return corpo.union(self._rect_escudo())

        return corpo

    # ----- vida ----------------------------------------------------------

    def _checar_furia(self):
        if not self.furia and self.vivo and self.vida <= self.vida_max / 2:
            self.furia = True
            self.velocidade = 2.8
            self._eventos.append("furia")

    def receber_dano(self):
        if not self.vivo:
            return

        if self.invulneravel():
            self._escudo_acertou = self._ms
            self._eventos.append("bloqueou")
            return

        super().receber_dano()
        self.ativo = True

        if not self.vivo:
            self._eventos.append("morreu")
            return

        self._checar_furia()

    def eliminar(self):
        """Canhão de plasma: tira metade da vida (e atravessa o escudo)."""
        if not self.vivo:
            return

        dano = max(1, math.ceil(self.vida_max * DANO_PLASMA))
        self.vida = self.vida - dano
        self._flash_ate = pygame.time.get_ticks() + 400

        if self.vida <= 0:
            self.vivo = False
            self.limpar_tiros()
            self._morte_ms = pygame.time.get_ticks()
            self._eventos.append("morreu")
            return

        # atordoado: cancela o ataque e o escudo
        self.ativo = True
        self._escudo_t = None
        self.ataque = None
        self.estado = "ocioso"
        self._espera = 1600.0
        self._eventos.append("plasma")
        self._checar_furia()

    # ----- movimento e comportamento ------------------------------------

    def _atualizar_voo(self):
        t = self._ms / 1000
        bob = math.sin(t * math.tau / 2.6 + self._fase_voo) * 7 \
            + math.sin(t * math.tau / 1.3 + self._fase_voo) * 1.5
        self._voo = ALTURA_VOO + bob
        self.posy = self.chao_y - self._voo - self.altura

    def mover(self, player_x, player_y):
        if not self.vivo:
            return

        self._ms += 1000 / 60
        self._t_estado += 1000 / 60
        self._alvo = (player_x, player_y)
        self._atualizar_voo()

        dx = player_x - self._centro_x()

        if self.estado == "dormente":
            self._deslizar(0)

            if abs(dx) < ATIVA_A:
                self.estado = "surgindo"
                self._t_estado = 0
                self.ativo = True
                self._eventos.append("ativou")
            return

        if self.estado == "surgindo":
            self._deslizar(0)

            if self._t_estado >= 1100:
                self._voltar_ocioso(600)
            return

        if self.estado == "ataque":
            self._deslizar(0)
            self._passo_ataque()
            return

        # ocioso: mantém distância e espera a hora de atacar
        self._espera -= 1000 / 60
        self._perseguir(dx)

        if self._espera <= 0:
            self._comecar_ataque()

    def _deslizar(self, alvo):
        self.velocidade_x = self._aproximar(self.velocidade_x, alvo, 0.12, 0.2)
        self._aplicar_velocidade()

    def _aplicar_velocidade(self):
        novo = self.posx + self.velocidade_x
        esq, dire = self._arena
        self.posx = max(esq, min(dire, novo))

    def _perseguir(self, dx):
        """Fica a ~DISTANCIA_IDEAL do jogador (avança ou recua)."""
        dist = abs(dx)
        sinal = 1 if dx > 0 else -1

        if dist > DISTANCIA_IDEAL + 90:
            alvo = sinal * self.velocidade
        elif dist < DISTANCIA_IDEAL - 110:
            alvo = -sinal * self.velocidade * 0.8
        else:
            alvo = 0.0

        self.velocidade_x = self._aproximar(self.velocidade_x, alvo, 0.1, 0.18)
        self._aplicar_velocidade()

    def _voltar_ocioso(self, espera=None):
        self.estado = "ocioso"
        self.ataque = None
        self._t_estado = 0
        base = random.uniform(1100, 1700)
        self._espera = espera if espera is not None else base * (0.62 if self.furia else 1.0)

    def _comecar_ataque(self):
        pesos = {"fogo": 40, "gelo": 40, "escudo": 20 if not self.furia else 25}

        if self._ultimo_ataque in pesos:
            pesos[self._ultimo_ataque] *= 0.25   # quase nunca repete

        escolha = random.choices(list(pesos), weights=list(pesos.values()))[0]
        self.iniciar_ataque(escolha)

    def iniciar_ataque(self, nome):
        self.estado = "ataque"
        self.ataque = nome
        self._ultimo_ataque = nome
        self._t_estado = 0
        self._disparos = 0

        if nome == "escudo":
            self._escudo_t = 0.0

    def _passo_ataque(self):
        t = self._t_estado

        if self.ataque == "fogo":
            horarios = (LANCAMENTO_MS, LANCAMENTO_MS + 280) if self.furia else (LANCAMENTO_MS,)

            if self._disparos < len(horarios) and t >= horarios[self._disparos]:
                self._lancar("fogo", TiroFogoBoss, desvio=(0, 7)[self._disparos])
                self._disparos += 1

            if t >= FOGO_FIM_MS + (280 if self.furia else 0):
                self._voltar_ocioso()

        elif self.ataque == "gelo":
            horarios = GELO_TIRO_MS + ((920, 1080) if self.furia else ())

            if self._disparos < len(horarios) and t >= horarios[self._disparos]:
                self._lancar("gelo", TiroGeloBoss, desvio=(0, -5, 4, -3, 5)[self._disparos % 5])
                self._disparos += 1

            if t >= GELO_FIM_MS + (320 if self.furia else 0):
                self._voltar_ocioso()

        elif self.ataque == "escudo":
            self._escudo_t = t
            fim = ESCUDO_SOBE_MS + self._duracao_escudo() + ESCUDO_DESCE_MS

            if t >= fim:
                self._escudo_t = None
                self._voltar_ocioso()

    def _lancar(self, chave, classe, desvio=0):
        x, y = self._mao(chave)
        px, py = self._alvo
        alvo_y = py + 20                       # mira no peito do jogador
        angulo = math.atan2(alvo_y - y, px - x) + math.radians(desvio)
        dx, dy = math.cos(angulo), math.sin(angulo)

        # sempre sai para o lado em que ele olha
        if (dx < 0) != self.virado_esquerda:
            dx = -dx if abs(dx) > 0.2 else (-0.2 if self.virado_esquerda else 0.2)

        norma = math.hypot(dx, dy) or 1.0
        # nasce um pouco à frente da mão para a cauda não cobrir o braço
        self.tiros.append(classe(x + dx / norma * 56 * K, y + dy / norma * 56 * K, dx, dy))
        self.ao_atirar(x, y)

    def pode_atacar(self, player_x, player_y):
        return False      # o chefe ataca pela própria máquina de estados

    def atirar(self):
        pass

    # ----- desenho -------------------------------------------------------

    def _nome_quadro(self):
        """(conjunto, índice) do quadro atual."""
        t = self._t_estado

        if self.estado != "ataque":
            return "idle", 0

        if self.ataque == "escudo":
            t = self._escudo_t or 0.0
            fim = ESCUDO_SOBE_MS + self._duracao_escudo()

            if t >= fim:                            # recolhendo
                return "escudo", 2 if t < fim + ESCUDO_DESCE_MS / 2 else 1

            return "escudo", 1 if t < 140 else 2 if t < 260 else 3

        conjunto = self.ataque
        recuperando = t >= (FOGO_FIM_MS if conjunto == "fogo" else GELO_FIM_MS) - 120

        if t < CARGA_MS[0]:
            return conjunto, 1
        if t < CARGA_MS[1]:
            return conjunto, 2
        if t < CARGA_MS[2]:
            return conjunto, 3
        if t < LANCAMENTO_MS + 40 or not recuperando:
            return conjunto, 4

        return conjunto, 2

    def _sprite(self):
        conjunto, i = self._nome_quadro()
        lista = _quadros(conjunto)

        if not lista:
            return None

        normal, espelhado = lista[min(i, len(lista) - 1)]
        return espelhado if self.virado_esquerda else normal

    def _ancora(self, sprite):
        """Canto (x, y) do sprite para os pés ficarem na base da hitbox."""
        meta = _meta()
        esc = _escala()
        cx = meta["centro_x"] * esc
        pes = meta["pes_y"] * esc

        if self.virado_esquerda:
            cx = sprite.get_width() - cx

        return (round(self._centro_x() - cx + self.desloc_visual_x),
                round(self._pes_y() - pes))

    def desenhar(self, tela, camera_x=0, camera_y=0):
        if not self.vivo and self._morte_ms is None:
            return

        morrendo = not self.vivo
        agora = pygame.time.get_ticks()
        x = round(self.posx - camera_x)
        y = round(self.posy - camera_y)

        if morrendo and agora - self._morte_ms > self.MORTE_MS:
            return

        self._desenhar_sombra_e_anel(tela, camera_x, camera_y, morrendo, agora)

        sprite = self._sprite() if _meta() else None

        if sprite is None:
            self._desenhar_formas_boss(tela, x, y)
            self._desenhar_tiros(tela, camera_x, camera_y)
            return

        tombo = 0
        tremor = 0
        alfa = 255
        base = sprite                      # para recentrar se girar
        girou = False

        if morrendo:
            dt = agora - self._morte_ms
            tombo = min(self._voo, dt * 0.06)          # cai até o chão
            tremor = round(math.sin(dt * 0.09) * 4)
            alfa = int(255 * max(0.0, 1 - max(0, dt - self.MORTE_MS * 0.5) / (self.MORTE_MS * 0.5)))
        else:
            # inclina um pouco para o lado em que flutua
            angulo = max(-5, min(5, -self.velocidade_x * 2.0))
            if abs(angulo) >= 2:
                sprite = rotacionado(sprite, angulo)
                girou = True

        if agora < self._flash_ate or (morrendo and (agora // 80) % 2 == 0):
            sprite = brilho(sprite)

        if alfa < 255:
            sprite = sprite.copy()
            sprite.set_alpha(alfa)

        if girou:
            bx, by = self._ancora(base)     # mesmo centro do quadro sem girar
            pos = sprite.get_rect(
                center=(bx + base.get_width() // 2, by + base.get_height() // 2)
            ).topleft
        else:
            pos = self._ancora(sprite)

        px = pos[0] - round(camera_x) + tremor
        py = pos[1] - round(camera_y) + round(tombo)
        tela.blit(sprite, (px, py))

        self._ult_sprite = sprite

        if not morrendo:
            self._desenhar_escudo(tela, camera_x, camera_y, agora)
            self._desenhar_clarao(tela, camera_x, camera_y, agora)
        else:
            self._desenhar_explosoes(tela, x, y, agora - self._morte_ms)

        self._desenhar_tiros(tela, camera_x, camera_y)

    def _desenhar_sombra_e_anel(self, tela, camera_x, camera_y, morrendo, agora):
        cx = round(self._centro_x() - camera_x)
        chao = round(self.chao_y - camera_y)

        # sombra: menor e mais fraca quanto mais alto
        altura = self._voo if not morrendo else max(0, self._voo - (agora - self._morte_ms) * 0.06)
        largura = max(30, round((130 - altura * 0.8) * K))
        s = sombra(largura, alpha=max(40, round(120 - altura)), altura=14)
        tela.blit(s, (cx - s.get_width() // 2, chao - 4))

        if morrendo:
            return

        # anel de energia sob os pés (cianos; vermelho na fúria)
        pulso = 0.55 + 0.45 * math.sin(self._ms / 180)
        cor = (255, 90, 70) if self.furia else (90, 210, 255)
        pes = round(self._pes_y() - camera_y)
        lar = round(150 * K) + round(8 * pulso)
        alt = round(34 * K)
        anel = pygame.Surface((lar, alt), pygame.SRCALPHA)
        pygame.draw.ellipse(anel, (*cor, 40), (0, 0, lar, alt))
        pygame.draw.ellipse(anel, (*cor, int(90 + 110 * pulso)), (0, 0, lar, alt), 3)
        pygame.draw.ellipse(anel, (*cor, 120), (lar * 0.2, alt * 0.2, lar * 0.6, alt * 0.6), 2)
        tela.blit(anel, (cx - lar // 2, pes - alt // 2))

        # fagulhas subindo entre o chão e os pés
        for i in range(5):
            f = ((self._ms / 900) + i / 5) % 1.0
            fx = cx + round(math.sin(i * 2.4 + self._ms / 500) * 34 * K)
            fy = round(chao - 6 - f * max(10, altura))
            pygame.draw.circle(tela, cor, (fx, fy), max(1, round(3 * (1 - f))))

    def _desenhar_escudo(self, tela, camera_x, camera_y, agora):
        alfa = self.escudo_alfa

        if alfa <= 0:
            return

        imagens = _imagem_escudo(round(168 * K))
        r = self._rect_escudo()
        r = pygame.Rect(r.x - round(camera_x), r.y - round(camera_y), r.width, r.height)

        if imagens is None:
            cor = (110, 200, 255)
            pygame.draw.ellipse(tela, cor, r, 4)
            return

        img = imagens[1 if self.virado_esquerda else 0]

        # pisca nos últimos instantes para avisar que vai cair
        total = ESCUDO_SOBE_MS + self._duracao_escudo()
        t = self._escudo_t or 0
        valor = alfa

        if total - 700 < t < total:
            valor *= 0.55 + 0.45 * (math.sin(t / 45) > 0)

        # reação a tiro bloqueado
        brilho_bloqueio = max(0.0, 1 - (self._ms - self._escudo_acertou) / 180)
        img = img.copy()
        img.set_alpha(int(255 * valor))
        tela.blit(img, img.get_rect(center=r.center))

        if brilho_bloqueio > 0:
            clarao = brilho(img)
            clarao.set_alpha(int(200 * brilho_bloqueio * valor))
            tela.blit(clarao, clarao.get_rect(center=r.center))

    def _desenhar_clarao(self, tela, camera_x, camera_y, agora):
        """Clarão na mão logo que o projétil sai."""
        if not self._boca:
            return

        bx, by, ms = self._boca
        idade = agora - ms

        if idade > 160:
            return

        raio = round(26 * (1 - idade / 160)) + 6
        cor = (255, 200, 120) if self._ultimo_ataque == "fogo" else (190, 235, 255)
        pygame.draw.circle(tela, cor, (round(bx - camera_x), round(by - camera_y)), raio)

    def _desenhar_explosoes(self, tela, x, y, dt):
        for i in range(8):
            ini = i * 170
            if not ini < dt < ini + 420:
                continue
            k = (dt - ini) / 420
            ex = x + self.largura // 2 + round(math.sin(i * 2.1) * 55)
            ey = y + round(30 + (i * 37) % 110)
            raio = round(10 + 46 * math.sin(k * math.pi))
            pygame.draw.circle(tela, (255, 210, 90), (ex, ey), raio)
            pygame.draw.circle(tela, (255, 120, 40), (ex, ey), raio, 4)

    def _desenhar_formas_boss(self, tela, x, y):
        """Sem imagens: corpo simples para o jogo não quebrar."""
        pygame.draw.rect(tela, (60, 60, 90), (x, y, self.largura, self.altura),
                         border_radius=8)
        pygame.draw.rect(tela, (105, 210, 255), (x, y, self.largura, self.altura), 3,
                         border_radius=8)
        olho_x = x + (14 if self.virado_esquerda else self.largura - 26)
        pygame.draw.rect(tela, (105, 210, 255), (olho_x, y + 24, 12, 8))
