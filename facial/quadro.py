import re  # biblioteca padrão
import sys  # biblioteca padrão

import cv2  # opencv-contrib-python
import easyocr  # easyocr
import numpy as np  # numpy

PARAMETROS_OCR = {"mag_ratio": 0.5, "width_ths": 2.0, "decoder": "beamsearch"}
TROCAS = str.maketrans({"0": "O", "1": "I", "2": "Z", "5": "S", "8": "B", "&": "R"})

leitor = None


def carregar_leitor():
    global leitor
    if leitor is None:
        leitor = easyocr.Reader(["pt", "en"], gpu=False, verbose=False)
    return leitor


def tratar_imagem(imagem):
    cinza = cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY)
    fundo = cv2.medianBlur(cv2.dilate(cinza, np.ones((7, 7), np.uint8)), 31)
    return cv2.divide(cinza, fundo, scale=255)


def juntar_em_linhas(resultados, confianca_minima):
    trechos = []
    for caixa, texto, confianca in resultados:
        if confianca < confianca_minima:
            continue
        xs = [ponto[0] for ponto in caixa]
        ys = [ponto[1] for ponto in caixa]
        trechos.append({"y": (min(ys) + max(ys)) / 2, "altura": max(ys) - min(ys),
                        "x": min(xs), "texto": texto})

    linhas = []
    for trecho in sorted(trechos, key=lambda t: t["y"]):
        if linhas:
            anterior = linhas[-1][-1]
            if abs(trecho["y"] - anterior["y"]) < 0.5 * max(trecho["altura"], anterior["altura"]):
                linhas[-1].append(trecho)
                continue
        linhas.append([trecho])
    return [" ".join(t["texto"] for t in sorted(linha, key=lambda t: t["x"])) for linha in linhas]


def corrigir(texto):
    palavras = [p.translate(TROCAS) if re.search(r"[A-Za-zÀ-ÿ]", p) else p for p in texto.split()]
    texto = " ".join(palavras)
    if sum(c.isupper() for c in texto) > sum(c.islower() for c in texto):
        texto = texto.upper()
    return texto


def ler_quadro(imagem, confianca_minima=0.0):
    resultados = carregar_leitor().readtext(tratar_imagem(imagem), **PARAMETROS_OCR)
    linhas = (corrigir(linha) for linha in juntar_em_linhas(resultados, confianca_minima))
    return [linha for linha in linhas if linha]


if __name__ == "__main__":
    print("\n".join(ler_quadro(cv2.imread(sys.argv[1]))))
