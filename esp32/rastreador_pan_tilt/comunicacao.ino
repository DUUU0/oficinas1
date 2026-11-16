char mensagem[32];
int tamanhoMensagem = 0;

void lerSerial(unsigned long agora) {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      mensagem[tamanhoMensagem] = '\0';
      if (tamanhoMensagem > 0) processarMensagem(mensagem, agora);
      tamanhoMensagem = 0;
    } else if (tamanhoMensagem < (int)sizeof(mensagem) - 1) {
      mensagem[tamanhoMensagem++] = c;
    }
  }
}

void processarMensagem(const char *texto, unsigned long agora) {
  int a, b;
  if (texto[0] == 'T' && sscanf(texto, "T,%d,%d", &a, &b) == 2) {
    ultimaMensagemMs = agora;
    receberMedida(a, b, agora);
  } else if (strcmp(texto, "H") == 0) {
    ultimaMensagemMs = agora;
    mudarEstado(TRAVADO);
    zerarPID();
    pararEixos();
  } else if (strcmp(texto, "N") == 0) {
    ultimaMensagemMs = agora;
    mudarEstado(SEM_ALVO);
  } else if (sscanf(texto, "%d,%d", &a, &b) == 2) {
    manualPan = constrain(a, PAN_MIN, PAN_MAX);
    manualTilt = constrain(b, TILT_MIN, TILT_MAX);
    mudarEstado(MANUAL);
    Serial.printf("Movendo para -> pan: %.0f | tilt: %.0f\n", manualPan, manualTilt);
  } else {
    Serial.println("Comando desconhecido.");
  }
}
