"""Progresso da campanha entre as fases (tempos das fases já vencidas).

Regra do easter egg: o canhão de plasma só aparece na fase 3 se o jogador
venceu as DUAS primeiras fases (em sequência, na mesma partida) com a SOMA
dos tempos menor que LIMITE_EASTER_EGG segundos. Partida nova (menu) zera.
"""

LIMITE_EASTER_EGG = 40.0   # segundos, somando as fases exigidas
FASES_EXIGIDAS = (0, 1)    # índices das fases que contam (fase 1 e fase 2)


class Progressao:

    def __init__(self):
        self._tempos = {}

    def reiniciar(self):
        """Partida nova."""
        self._tempos.clear()

    def iniciar_fase(self, indice_fase):
        """Ao começar (ou recomeçar) uma fase, apaga o que veio dela em diante,
        assim tempos de uma partida antiga nunca valem na nova."""
        for i in [i for i in self._tempos if i >= indice_fase]:
            del self._tempos[i]

    def registrar_vitoria(self, indice_fase, tempo):
        """Guarda o tempo da vitória. Só vale em sequência: a fase 2 só conta
        se a fase 1 desta mesma partida foi vencida."""
        anteriores = [i for i in FASES_EXIGIDAS if i < indice_fase]

        if all(i in self._tempos for i in anteriores):
            self._tempos[indice_fase] = tempo

    def tempo_acumulado(self):
        """Soma dos tempos das fases exigidas (None se faltar alguma)."""
        if not all(i in self._tempos for i in FASES_EXIGIDAS):
            return None

        return sum(self._tempos[i] for i in FASES_EXIGIDAS)

    def easter_egg_liberado(self):
        total = self.tempo_acumulado()
        return total is not None and total < LIMITE_EASTER_EGG


# Instância única usada pelo jogo inteiro
progressao = Progressao()
