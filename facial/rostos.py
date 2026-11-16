import io  # biblioteca padrão
import os  # biblioteca padrão
import urllib.request  # biblioteca padrão

import cv2  # opencv-contrib-python
import numpy as np  # numpy
from PIL import Image, ImageOps  # pillow

PASTA_MODELOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "modelos")
URL_MODELOS = "https://github.com/opencv/opencv_zoo/raw/main/models"
MODELO_DETECTOR = "face_detection_yunet/face_detection_yunet_2023mar.onnx"
MODELO_RECONHECEDOR = "face_recognition_sface/face_recognition_sface_2021dec.onnx"

ESCALA_DETECCAO = 0.5
CONFIANCA_DETECCAO = 0.7
TAMANHOS_FOTO = (480, 960, 1280)

SIMILARIDADE_MINIMA = 0.42
SIMILARIDADE_FORTE = 0.70
MARGEM_ENTRE_PESSOAS = 0.05


def baixar_modelo(modelo):
    caminho = os.path.join(PASTA_MODELOS, os.path.basename(modelo))
    if not os.path.exists(caminho):
        os.makedirs(PASTA_MODELOS, exist_ok=True)
        print(f"[INFO] Baixando modelo '{os.path.basename(modelo)}' (só acontece uma vez)...")
        urllib.request.urlretrieve(f"{URL_MODELOS}/{modelo}", caminho + ".part")
        os.replace(caminho + ".part", caminho)
    return caminho


def abrir_foto(foto):
    with Image.open(io.BytesIO(foto)) as imagem:
        imagem = ImageOps.exif_transpose(imagem).convert("RGB")
        return cv2.cvtColor(np.array(imagem), cv2.COLOR_RGB2BGR)


def calcular_certeza(similaridade):
    proporcao = (similaridade - SIMILARIDADE_MINIMA) / (SIMILARIDADE_FORTE - SIMILARIDADE_MINIMA)
    return int(round(50 + 50 * min(max(proporcao, 0.0), 1.0)))


class Reconhecedor:
    def __init__(self):
        self.detector = cv2.FaceDetectorYN.create(
            baixar_modelo(MODELO_DETECTOR), "", (320, 320), CONFIANCA_DETECCAO)
        self.sface = cv2.FaceRecognizerSF.create(baixar_modelo(MODELO_RECONHECEDOR), "")
        self.professores = []
        self.matriz = None

    def detectar(self, imagem):
        altura, largura = imagem.shape[:2]
        self.detector.setInputSize((largura, altura))
        _, rostos = self.detector.detect(imagem)
        return rostos if rostos is not None else []

    def encoding(self, imagem, rosto):
        vetor = self.sface.feature(self.sface.alignCrop(imagem, rosto)).flatten()
        return vetor / np.linalg.norm(vetor)

    def encoding_da_foto(self, foto):
        imagem = abrir_foto(foto)
        melhor = None
        for tamanho in TAMANHOS_FOTO:
            escala = min(1.0, tamanho / max(imagem.shape[:2]))
            reduzida = cv2.resize(imagem, (0, 0), fx=escala, fy=escala, interpolation=cv2.INTER_AREA)
            rostos = self.detectar(reduzida)
            if len(rostos) == 0:
                continue
            maior = max(rostos, key=lambda r: r[2] * r[3])
            if melhor is None or maior[14] > melhor[1][14]:
                melhor = (reduzida, maior, len(rostos))

        if melhor is None:
            return None, 0
        reduzida, rosto, quantidade = melhor
        return self.encoding(reduzida, rosto), quantidade

    def cadastrar(self, fotos):
        encodings, nomes, donos = {}, {}, {}
        for professor_id, nome, hash_foto, foto in fotos:
            nome = nome.strip()
            nomes[professor_id] = nome
            dono = donos.setdefault(hash_foto, professor_id)
            if dono != professor_id:
                print(f"[AVISO] '{nome}' usa a mesma foto de '{nomes[dono]}'. Foto ignorada.")
                continue
            try:
                encoding, quantidade = self.encoding_da_foto(bytes(foto))
            except Exception as e:
                print(f"[ERRO] Falha ao processar a foto de '{nome}': {e}")
                continue
            if encoding is None:
                print(f"[AVISO] Nenhum rosto detectado na foto de '{nome}'. Ignorando.")
                continue
            if quantidade > 1:
                print(f"[AVISO] Mais de um rosto na foto de '{nome}'. Usando o maior rosto.")
            encodings.setdefault(professor_id, []).append(encoding)

        if not encodings:
            return False
        self.professores = [(professor_id, nomes[professor_id]) for professor_id in encodings]
        matriz = np.array([np.mean(encodings[professor_id], axis=0) for professor_id, _ in self.professores])
        self.matriz = matriz / np.linalg.norm(matriz, axis=1, keepdims=True)
        print(f"[INFO] {len(self.professores)} professor(es) prontos: "
              f"{', '.join(nome for _, nome in self.professores)}\n")
        return True

    def identificar(self, encoding):
        similaridades = self.matriz @ encoding
        ordem = np.argsort(similaridades)[::-1]
        melhor = similaridades[ordem[0]]
        segundo = similaridades[ordem[1]] if len(ordem) > 1 else -1.0
        if melhor < SIMILARIDADE_MINIMA or melhor - segundo < MARGEM_ENTRE_PESSOAS:
            return None, None, 0
        professor_id, nome = self.professores[ordem[0]]
        return professor_id, nome, calcular_certeza(melhor)

    def analisar(self, frame):
        pequeno = cv2.resize(frame, (0, 0), fx=ESCALA_DETECCAO, fy=ESCALA_DETECCAO)
        rostos = []
        for rosto in self.detectar(pequeno):
            rosto = rosto.copy()
            rosto[:14] /= ESCALA_DETECCAO
            x, y, largura, altura = rosto[:4].astype(int)
            professor_id, nome, certeza = self.identificar(self.encoding(frame, rosto))
            rostos.append({
                "caixa": (x, y, x + largura, y + altura),
                "centro": (x + largura / 2, y + altura / 2),
                "largura": largura,
                "professor_id": professor_id,
                "nome": nome,
                "certeza": certeza,
            })
        return rostos
