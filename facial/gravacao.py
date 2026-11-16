import os  # biblioteca padrão
import queue  # biblioteca padrão
import shutil  # biblioteca padrão
import threading  # biblioteca padrão
import time  # biblioteca padrão
from datetime import datetime  # biblioteca padrão

import cv2  # opencv-contrib-python

import arquivos  # arquivo do projeto
import banco  # arquivo do projeto
from transcricao import Transcricao  # arquivo do projeto

PASTA_TEMP = os.path.join(os.path.dirname(
    os.path.abspath(__file__)), "gravacoes_temp")
PASTA_VIDEOS = os.environ.get(
    "VIDEOS_OFICINAS", r"C:\Users\eduar\OneDrive\Documentos\videosOficinas")

FPS = 15
CODECS = (
    *(((cv2.CAP_MSMF, "avc1", ".mp4"),) if os.name == "nt" else ()),
    (cv2.CAP_ANY, "avc1", ".mp4"),
    (cv2.CAP_ANY, "VP80", ".webm"),
)
TAMANHO_FILA = 60

TEMPO_FIM_GRAVACAO = 60.0
TEMPO_MINIMO_PROFESSOR = 5.0
CONSULTAR_PROFESSOR_A_CADA = 30.0
LER_QUADRO_A_CADA = 2.0
CONFIANCA_MINIMA_OCR = 0.4


def hora():
    return f"{datetime.now():%H:%M:%S}"


class Video:
    def __init__(self, caminho_sem_extensao, tamanho):
        for api, codec, extensao in CODECS:
            self.caminho = caminho_sem_extensao + extensao
            self.escritor = cv2.VideoWriter(
                self.caminho, api, cv2.VideoWriter_fourcc(*codec), FPS, tamanho)
            if self.escritor.isOpened():
                break
            self.escritor.release()
        else:
            raise RuntimeError(
                "o OpenCV não conseguiu abrir nenhum codec de vídeo (H.264 ou VP8)")

        self.tamanho = tamanho
        self.fila = queue.Queue(maxsize=TAMANHO_FILA)
        self.frames_escritos = 0
        self.ultimo_frame = None
        self.thread = threading.Thread(target=self.escrever, daemon=True)
        self.thread.start()

    def adicionar(self, frame, instante):
        try:
            self.fila.put_nowait((frame, instante))
        except queue.Full:
            pass

    def completar_ate(self, indice, frame):
        while self.frames_escritos < indice:
            self.escritor.write(frame)
            self.frames_escritos += 1

    def escrever(self):
        while (item := self.fila.get()) is not None:
            frame, instante = item
            if (frame.shape[1], frame.shape[0]) != self.tamanho:
                frame = cv2.resize(frame, self.tamanho)
            # Repete o frame anterior quando o laço atrasa, para o vídeo seguir o relógio
            indice = int(instante * FPS)
            self.completar_ate(
                indice, self.ultimo_frame if self.ultimo_frame is not None else frame)
            self.completar_ate(indice + 1, frame)
            self.ultimo_frame = frame

    def finalizar(self, duracao):
        self.fila.put(None)
        self.thread.join()
        if self.ultimo_frame is not None:
            self.completar_ate(int(duracao * FPS), self.ultimo_frame)
        self.escritor.release()
        return self.frames_escritos / FPS


class LeitorQuadro:
    def __init__(self):
        self.condicao = threading.Condition()
        self.pendente = None
        self.lendo = None
        self.desligado = False
        threading.Thread(target=self.rodar, daemon=True).start()

    def enviar(self, frame, transcricao, instante):
        with self.condicao:
            if not self.desligado:
                self.pendente = (frame, transcricao, instante)
                self.condicao.notify_all()

    def esperar(self, transcricao):
        def terminou():
            pendente = self.pendente is not None and self.pendente[1] is transcricao
            return not pendente and self.lendo is not transcricao

        with self.condicao:
            self.condicao.wait_for(terminou)

    def rodar(self):
        try:
            import torch  # torch
            import quadro  # arquivo do projeto

            torch.set_num_threads(max(1, (os.cpu_count() or 2) // 2))
            quadro.carregar_leitor()
        except Exception as e:
            print(
                f"[AVISO] OCR do quadro desligado, as aulas serão gravadas sem legenda: {e}")
            with self.condicao:
                self.desligado = True
                self.pendente = None
                self.condicao.notify_all()
            return

        print("[INFO] OCR do quadro pronto.")
        while True:
            with self.condicao:
                self.condicao.wait_for(lambda: self.pendente is not None)
                frame, transcricao, instante = self.pendente
                self.pendente = None
                self.lendo = transcricao
            try:
                transcricao.registrar(instante, quadro.ler_quadro(
                    frame, CONFIANCA_MINIMA_OCR))
            except Exception as e:
                print(f"[ERRO] Falha ao ler o quadro: {e}")
            finally:
                with self.condicao:
                    self.lendo = None
                    self.condicao.notify_all()


class Aula:
    def __init__(self, alvo, tamanho, agora):
        self.professor_id = alvo.professor_id
        self.nome = alvo.nome
        self.inicio = agora
        self.visto_em = agora
        self.ultima_leitura = None
        self.data = datetime.now()
        self.arquivo = f"aula_prof{self.professor_id}_{self.data:%Y%m%d_%H%M%S}"
        self.transcricao = Transcricao()
        os.makedirs(PASTA_TEMP, exist_ok=True)
        self.video = Video(os.path.join(PASTA_TEMP, self.arquivo), tamanho)


class Gravador:
    def __init__(self):
        self.leitor = LeitorQuadro()
        self.aula = None
        self.permissoes = {}
        self.salvando = []

    @property
    def gravando(self):
        return self.aula is not None

    def atualizar(self, alvo, frame, agora):
        if self.aula is not None:
            if alvo is not None and alvo.professor_id == self.aula.professor_id:
                self.aula.visto_em = agora
            elif agora - self.aula.visto_em > TEMPO_FIM_GRAVACAO:
                self.parar(agora)

        if self.aula is None and alvo is not None and self.pode_gravar(alvo.professor_id, agora):
            self.comecar(alvo, frame, agora)
        if self.aula is None:
            return

        instante = agora - self.aula.inicio
        copia = frame.copy()
        self.aula.video.adicionar(copia, instante)
        if self.aula.ultima_leitura is None or instante - self.aula.ultima_leitura >= LER_QUADRO_A_CADA:
            self.aula.ultima_leitura = instante
            self.leitor.enviar(copia, self.aula.transcricao, instante)

    def pode_gravar(self, professor_id, agora):
        salvo = self.permissoes.get(professor_id)
        if salvo is not None and agora - salvo[1] < CONSULTAR_PROFESSOR_A_CADA:
            return salvo[0]
        try:
            permite = banco.gravacao_automatica(professor_id)
        except banco.ErroBanco as e:
            print(
                f"[AVISO] Não foi possível consultar o professor, gravando mesmo assim: {e}")
            permite = True
        if not permite and (salvo is None or salvo[0]):
            print(
                f"[{hora()}] Gravação automática desligada para o professor {professor_id}.")
        self.permissoes[professor_id] = (permite, agora)
        return permite

    def comecar(self, alvo, frame, agora):
        altura, largura = frame.shape[:2]
        try:
            self.aula = Aula(alvo, (largura, altura), agora)
            print(f"[{hora()}] Gravando aula de {alvo.nome}...")
        except Exception as e:
            print(f"[ERRO] Não foi possível iniciar a gravação: {e}")
            self.permissoes[alvo.professor_id] = (False, agora)

    def parar(self, agora=None):
        aula, self.aula = self.aula, None
        if aula is None:
            return
        duracao = (time.monotonic() if agora is None else agora) - aula.inicio
        print(f"[{hora()}] Gravação de {aula.nome} encerrada ({arquivos.formatar_tempo(duracao)}). Salvando...")
        thread = threading.Thread(target=self.salvar, args=(aula, duracao))
        thread.start()
        self.salvando = [t for t in self.salvando if t.is_alive()] + [thread]

    def fechar(self):
        self.parar()
        if any(t.is_alive() for t in self.salvando):
            print("[INFO] Esperando as gravações terminarem de ser salvas...")
        for thread in self.salvando:
            thread.join()

    def salvar(self, aula, duracao):
        try:
            duracao = aula.video.finalizar(duracao)
            tempo_professor = aula.visto_em - aula.inicio
            if tempo_professor < TEMPO_MINIMO_PROFESSOR:
                os.remove(aula.video.caminho)
                print(
                    f"[{hora()}] Gravação de {aula.nome} descartada: professor apareceu só {tempo_professor:.1f}s.")
                return

            self.leitor.esperar(aula.transcricao)
            url_video = self.salvar_arquivos(aula, duracao)
            try:
                gravacao_id = banco.salvar_gravacao(
                    f"Aula de {aula.data:%d/%m/%Y} às {aula.data:%H:%M}", aula.professor_id,
                    url_video, aula.arquivo + ".pdf", aula.arquivo + ".vtt", aula.data)
            except banco.ErroBanco as e:
                raise RuntimeError(
                    f"os arquivos estão em '{PASTA_VIDEOS}', mas não entraram no banco: {e}")
            print(f"[{hora()}] Aula de {aula.nome} salva (gravação {gravacao_id}, "
                  f"{arquivos.formatar_tempo(duracao)}, {len(aula.transcricao.linhas())} linha(s) do quadro).")
        except Exception as e:
            print(f"[ERRO] Falha ao salvar a gravação de {aula.nome}: {e}")

    def salvar_arquivos(self, aula, duracao):
        os.makedirs(PASTA_VIDEOS, exist_ok=True)
        caminho = os.path.join(PASTA_VIDEOS, aula.arquivo)
        titulo = f"Aula de {aula.nome}"
        subtitulo = (f"Gravada em {aula.data:%d/%m/%Y} às {aula.data:%H:%M}"
                     f" · duração {arquivos.formatar_tempo(duracao)}")
        linhas = aula.transcricao.linhas()

        arquivos.salvar_legenda(
            caminho + ".vtt", aula.transcricao.legendas(), duracao)
        arquivos.salvar_texto(caminho + ".txt", titulo, subtitulo, linhas)
        arquivos.salvar_pdf(caminho + ".pdf", titulo, subtitulo, linhas)

        url_video = os.path.basename(aula.video.caminho)
        shutil.move(aula.video.caminho, os.path.join(PASTA_VIDEOS, url_video))
        return url_video
