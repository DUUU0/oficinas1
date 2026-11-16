import argparse  # biblioteca padrão
import sys  # biblioteca padrão
import time  # biblioteca padrão

import cv2  # opencv-contrib-python

import banco  # arquivo do projeto
import tela  # arquivo do projeto
from alvo import seguir  # arquivo do projeto
from esp32 import Esp32, montar_comando  # arquivo do projeto
from gravacao import Gravador  # arquivo do projeto
from rostos import Reconhecedor  # arquivo do projeto

LARGURA_CAMERA = 1280
ALTURA_CAMERA = 720
ANALISAR_A_CADA = 2
RECARREGAR_BANCO = 30
TITULO_JANELA = "Reconhecimento Facial em Tempo Real"


def sair(erro, solucao):
    print(f"\n[ERRO] {erro}\nSolução: {solucao}")
    sys.exit(1)


def abrir_camera(indice):
    camera = cv2.VideoCapture(indice, cv2.CAP_DSHOW)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, LARGURA_CAMERA)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, ALTURA_CAMERA)
    camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    if not camera.isOpened():
        sair("Não foi possível acessar a câmera.",
             "Verifique se a webcam está conectada e livre, ou tente outro índice (--camera 1).")
    return camera


def atualizar_cadastro(reconhecedor, assinatura):
    try:
        nova = banco.assinatura_fotos()
        if nova != assinatura:
            print("[INFO] Cadastro alterado no site, atualizando...")
            reconhecedor.cadastrar(banco.buscar_fotos())
        return nova
    except banco.ErroBanco as e:
        print(f"[AVISO] Falha ao consultar o banco, mantendo o cadastro atual: {e}")
        return assinatura


def rodar(camera, reconhecedor, esp, gravador, assinatura):
    fonte = tela.carregar_fonte(20)
    caixas, alvo = [], None
    ultima_recarga = time.monotonic()
    contador = 0

    while True:
        ok, frame = camera.read()
        if not ok:
            print("[ERRO] Falha ao capturar imagem da câmera.")
            break
        agora = time.monotonic()

        if contador % ANALISAR_A_CADA == 0:
            if agora - ultima_recarga >= RECARREGAR_BANCO:
                ultima_recarga = agora
                assinatura = atualizar_cadastro(reconhecedor, assinatura)
            rostos = reconhecedor.analisar(frame)
            alvo, rosto_alvo = seguir(alvo, rostos, agora)
            altura, largura = frame.shape[:2]
            esp.enviar(montar_comando(alvo, rosto_alvo, largura, altura))
            caixas = tela.montar_caixas(rostos, rosto_alvo)
        contador += 1

        gravador.atualizar(alvo, frame, agora)
        cv2.imshow(TITULO_JANELA, tela.desenhar(frame, caixas, fonte, gravador.gravando))
        if (cv2.waitKey(1) & 0xFF) in (ord("q"), 27):
            break


def main():
    parser = argparse.ArgumentParser(description="Reconhecimento facial com Pan-Tilt.")
    parser.add_argument("--camera", type=int, default=0, help="índice da câmera (padrão: 0)")
    parser.add_argument("--porta", help="porta do ESP32, ex: COM3 (padrão: detecta sozinho)")
    argumentos = parser.parse_args()

    try:
        reconhecedor = Reconhecedor()
    except Exception as e:
        sair(f"Não foi possível carregar os modelos de rosto: {e}",
             "Verifique a internet na primeira execução, ou apague a pasta 'modelos' e tente de novo.")

    print("[INFO] Carregando os professores do banco de dados...")
    try:
        assinatura = banco.assinatura_fotos()
        cadastrou = reconhecedor.cadastrar(banco.buscar_fotos())
    except banco.ErroBanco as e:
        sair(f"Não foi possível ler o banco: {e}",
             "Verifique se o PostgreSQL está rodando e se o backend já criou as tabelas.")
    if not cadastrou:
        sair("Nenhum professor com foto válida no banco.",
             "Cadastre professores com uma foto nítida do rosto pelo site.")

    esp = Esp32(argumentos.porta)
    gravador = Gravador()
    camera = abrir_camera(argumentos.camera)
    print("[INFO] Câmera ligada. Pressione 'Q' ou 'ESC' para sair.")
    try:
        rodar(camera, reconhecedor, esp, gravador, assinatura)
    finally:
        camera.release()
        cv2.destroyAllWindows()
        gravador.fechar()
        esp.fechar()
    print("[INFO] Programa encerrado corretamente.")


if __name__ == "__main__":
    main()
