import os  # biblioteca padrão

import cv2  # opencv-contrib-python
import numpy as np  # numpy
from PIL import Image, ImageDraw, ImageFont  # pillow

COR_ALVO = (0, 200, 0)
COR_RECONHECIDO = (200, 140, 0)
COR_DESCONHECIDO = (0, 0, 255)
COR_REC = (0, 0, 230)
FONTES = ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
          "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def carregar_fonte(tamanho):
    for caminho in FONTES:
        if os.path.exists(caminho):
            return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default(size=tamanho)


def montar_caixas(rostos, rosto_alvo):
    caixas = []
    for rosto in rostos:
        if rosto is rosto_alvo:
            caixas.append((rosto["caixa"], f"[ALVO] {rosto['nome'] or 'alvo'}", COR_ALVO))
        elif rosto["nome"] is not None:
            caixas.append((rosto["caixa"], f"{rosto['nome']} {rosto['certeza']}%", COR_RECONHECIDO))
        else:
            caixas.append((rosto["caixa"], "Desconhecido", COR_DESCONHECIDO))
    return caixas


def desenhar(frame, caixas, fonte, gravando):
    for (esquerda, topo, direita, baixo), _, cor in caixas:
        cv2.rectangle(frame, (esquerda, topo), (direita, baixo), cor, 2)
        cv2.rectangle(frame, (esquerda, baixo - 35), (direita, baixo), cor, cv2.FILLED)
    if gravando:
        cv2.circle(frame, (30, 30), 10, COR_REC, cv2.FILLED)
        cv2.putText(frame, "REC", (48, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.8, COR_REC, 2, cv2.LINE_AA)
    if not caixas:
        return frame

    # O cv2.putText não desenha acentos, por isso os nomes vão pelo Pillow
    imagem = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    desenho = ImageDraw.Draw(imagem)
    for (esquerda, _, _, baixo), texto, _ in caixas:
        desenho.text((esquerda + 6, baixo - 31), texto, font=fonte, fill=(255, 255, 255))
    return cv2.cvtColor(np.array(imagem), cv2.COLOR_RGB2BGR)
