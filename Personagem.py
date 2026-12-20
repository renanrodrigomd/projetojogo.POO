import pygame
import audio
from tiros import TiroPlayer


class Personagem:

    def __init__(self, x, y):
        self.posx = x
        self.posy = y

        self.largura = 40
        self.altura = 60

        self.direcao_olhar = "d"

        self.tiros = []

        # O cooldown é definido em milissegundos.
        self.cooldown_tiro = 500
        self.ultimo_tiro = 0

    def origem_tiro(self, dx, dy):
        """Origem padrão do disparo; subclasses podem ajustar a posição."""
        return self.posx + self.largura // 2, self.posy + self.altura // 2

    def ao_atirar(self, x, y):
        """Gancho visual chamado depois de criar o projétil."""
        pass

    def atirar(self):
        agora = pygame.time.get_ticks()

        if agora - self.ultimo_tiro < self.cooldown_tiro:
            return

        self.ultimo_tiro = agora

        vetores = {
            "a": (-1, 0),
            "d": (1, 0),
            "aw": (-1, -1),
            "dw": (1, -1),
            "w": (0, -1)
        }

        dx, dy = vetores[self.direcao_olhar]

        x, y = self.origem_tiro(dx, dy)

        tiro = TiroPlayer(x, y, dx, dy)
        self.tiros.append(tiro)
        audio.tocar("tiro_player")
        self.ao_atirar(x, y)

    def atualizar_tiros(self):
        for tiro in self.tiros[:]:
            tiro.atualizar()

            if not tiro.ativo:
                self.tiros.remove(tiro)

    def get_rect(self):
        return pygame.Rect(
            self.posx,
            self.posy,
            self.largura,
            self.altura
        )