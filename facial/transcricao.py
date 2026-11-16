import re  # biblioteca padrão
import threading  # biblioteca padrão
import unicodedata  # biblioteca padrão
from difflib import SequenceMatcher  # biblioteca padrão

LEITURAS_PARA_CONFIRMAR = 2
SEMELHANCA_MINIMA = 0.75
MINIMO_CARACTERES = 2


def normalizar(texto):
    sem_acento = unicodedata.normalize("NFKD", texto.upper()).encode("ascii", "ignore").decode()
    return re.sub(r"[^0-9A-Z]", "", sem_acento)


def parecidas(a, b):
    return SequenceMatcher(None, a, b).ratio() >= SEMELHANCA_MINIMA


def comparar(conhecida, lida):
    a, b = normalizar(conhecida), normalizar(lida)
    if not a or not b:
        return None
    if len(b) > len(a) and parecidas(a, b[:len(a)]):
        return "continua"
    if b in a or parecidas(a, b):
        return "igual"
    return None


class Transcricao:
    def __init__(self):
        self.trava = threading.Lock()
        self.confirmadas = []
        self.candidatas = []
        self.lista_legendas = []

    def registrar(self, instante, linhas_lidas):
        with self.trava:
            for texto in linhas_lidas:
                if len(normalizar(texto)) >= MINIMO_CARACTERES:
                    self.considerar(texto.strip(), instante)

    def considerar(self, texto, instante):
        substitui = None
        for linha in self.confirmadas:
            relacao = comparar(linha["texto"], texto)
            if relacao == "igual":
                return
            if relacao == "continua":
                substitui = linha
                break

        for candidata in self.candidatas:
            if comparar(candidata["texto"], texto) is not None:
                candidata["vezes"] += 1
                candidata["substitui"] = candidata["substitui"] or substitui
                if len(normalizar(texto)) > len(normalizar(candidata["texto"])):
                    candidata["texto"] = texto
                if candidata["vezes"] >= LEITURAS_PARA_CONFIRMAR:
                    self.candidatas.remove(candidata)
                    self.confirmar(candidata)
                return

        self.candidatas.append({"texto": texto, "inicio": instante, "vezes": 1, "substitui": substitui})

    def confirmar(self, candidata):
        self.lista_legendas.append((candidata["inicio"], candidata["texto"]))
        if candidata["substitui"] in self.confirmadas:
            candidata["substitui"]["texto"] = candidata["texto"]
        else:
            self.confirmadas.append({"texto": candidata["texto"], "inicio": candidata["inicio"]})

    def linhas(self):
        with self.trava:
            return sorted(((l["inicio"], l["texto"]) for l in self.confirmadas), key=lambda l: l[0])

    def legendas(self):
        with self.trava:
            return sorted(self.lista_legendas, key=lambda l: l[0])
