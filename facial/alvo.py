from datetime import datetime  # biblioteca padrão

import numpy as np  # numpy

TEMPO_PERDER_ALVO = 2.5
TEMPO_SEM_CONFIRMAR = 3.0
DISTANCIA_MAXIMA = 1.5


class Alvo:
    def __init__(self, rosto, agora):
        self.professor_id = rosto["professor_id"]
        self.nome = rosto["nome"]
        self.confirmado_em = agora
        self.atualizar(rosto, agora)

    def atualizar(self, rosto, agora):
        self.centro = rosto["centro"]
        self.largura = rosto["largura"]
        self.visto_em = agora

    def distancia(self, rosto):
        return np.hypot(rosto["centro"][0] - self.centro[0], rosto["centro"][1] - self.centro[1])

    def achar(self, rostos, agora):
        for rosto in rostos:
            if rosto["professor_id"] == self.professor_id:
                self.confirmado_em = agora
                return rosto

        sem_nome = [r for r in rostos if r["professor_id"] is None]
        if not sem_nome or agora - self.confirmado_em > TEMPO_SEM_CONFIRMAR:
            return None
        mais_perto = min(sem_nome, key=self.distancia)
        if self.distancia(mais_perto) <= DISTANCIA_MAXIMA * self.largura:
            return mais_perto
        return None


def seguir(alvo, rostos, agora):
    if alvo is not None:
        rosto = alvo.achar(rostos, agora)
        if rosto is not None:
            alvo.atualizar(rosto, agora)
            return alvo, rosto
        if agora - alvo.visto_em <= TEMPO_PERDER_ALVO:
            return alvo, None
        print(f"[{datetime.now():%H:%M:%S}] Alvo perdido: {alvo.nome}")

    reconhecidos = [r for r in rostos if r["professor_id"] is not None]
    if not reconhecidos:
        return None, None
    rosto = max(reconhecidos, key=lambda r: r["largura"])
    alvo = Alvo(rosto, agora)
    print(f"[{datetime.now():%H:%M:%S}] Alvo travado: {alvo.nome}")
    return alvo, rosto
