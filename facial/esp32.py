import time  # biblioteca padrão

import serial  # pyserial
from serial.tools import list_ports  # pyserial

BAUD = 115200
NOMES_PORTA = ("CP210", "CH340", "CH910", "CH343", "USB SERIAL", "USB-SERIAL", "UART")


def montar_comando(alvo, rosto, largura, altura):
    if rosto is not None:
        erro_x = (rosto["centro"][0] - largura / 2) / (largura / 2)
        erro_y = (rosto["centro"][1] - altura / 2) / (altura / 2)
        return f"T,{round(erro_x * 1000)},{round(erro_y * 1000)}"
    return "H" if alvo is not None else "N"


def achar_porta():
    for porta in list_ports.comports():
        descricao = f"{porta.description} {porta.manufacturer or ''}".upper()
        if any(nome in descricao for nome in NOMES_PORTA):
            return porta.device
    return None


class Esp32:
    def __init__(self, porta=None):
        self.conexao = None
        self.recebido = b""
        porta = porta or achar_porta()
        if porta is None:
            print("[AVISO] ESP32 não encontrado. Rodando só o reconhecimento (use --porta COMx).")
            return

        try:
            conexao = serial.Serial()
            conexao.port = porta
            conexao.baudrate = BAUD
            conexao.timeout = 0
            conexao.write_timeout = 0.1
            # DTR/RTS desligados antes de abrir para a porta não reiniciar a placa
            conexao.dtr = False
            conexao.rts = False
            conexao.open()
        except serial.SerialException as e:
            print(f"[AVISO] Não foi possível abrir {porta}: {e}")
            print("Solução: Feche o Monitor Serial do Arduino IDE. Rodando só o reconhecimento.")
            return

        time.sleep(2)
        conexao.reset_input_buffer()
        self.conexao = conexao
        print(f"[INFO] ESP32 conectado em {porta}.")

    def enviar(self, comando):
        if self.conexao is None:
            return
        try:
            self.conexao.write((comando + "\n").encode("ascii"))
            self.recebido += self.conexao.read(self.conexao.in_waiting or 1)
        except serial.SerialException as e:
            print(f"[ERRO] Conexão com o ESP32 caiu: {e}")
            self.fechar()
            return

        *linhas, self.recebido = self.recebido.split(b"\n")
        for linha in linhas:
            print(f"[ESP32] {linha.decode('ascii', 'replace').strip()}")

    def fechar(self):
        if self.conexao is not None:
            self.conexao.close()
            self.conexao = None
