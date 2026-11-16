void zerarPID() {
  pan.integral = tilt.integral = 0;
  pan.erroAnterior = tilt.erroAnterior = 0;
  temMedidaAnterior = false;
}

void pararEixos() {
  pan.velocidadeAlvo = 0;
  tilt.velocidadeAlvo = 0;
}

void mudarEstado(Estado novo) {
  if (novo == estado) return;
  if (novo != TRAVADO) zerarPID();
  pararEixos();
  estado = novo;
  Serial.println(NOMES_ESTADO[novo]);
}

float calcularPID(Eixo &eixo, float erroMedido, float dt, bool primeira, unsigned long agora) {
  eixo.erroFiltrado = primeira ? erroMedido : eixo.erroFiltrado + ALFA_FILTRO * (erroMedido - eixo.erroFiltrado);
  float erro = eixo.erroFiltrado;

  if (eixo.seguindo && fabs(erro) < ZONA_PARADA) {
    eixo.seguindo = false;
    eixo.integral = 0;
    eixo.pausaAteMs = agora + PAUSA_CENTRALIZADO_MS;
  }
  if (!eixo.seguindo && fabs(erro) >= ZONA_PARTIDA && (long)(agora - eixo.pausaAteMs) >= 0) {
    eixo.seguindo = true;
  }
  if (!eixo.seguindo) {
    eixo.erroAnterior = erro;
    return 0;
  }

  eixo.integral = constrain(eixo.integral + erro * dt, -LIMITE_INTEGRAL, LIMITE_INTEGRAL);
  float derivada = primeira ? 0 : (erro - eixo.erroAnterior) / dt;
  eixo.erroAnterior = erro;
  return KP * erro + KI * eixo.integral + KD * derivada;
}

void receberMedida(int erroX, int erroY, unsigned long agora) {
  mudarEstado(TRAVADO);

  float dt = constrain((agora - ultimaMedidaMs) / 1000.0, 0.02, 0.25);
  float erroPan = constrain(erroX, -1000, 1000) / 1000.0 * (FOV_HORIZONTAL / 2.0);
  float erroTilt = constrain(erroY, -1000, 1000) / 1000.0 * (FOV_VERTICAL / 2.0);

  float saidaPan = calcularPID(pan, erroPan, dt, !temMedidaAnterior, agora);
  float saidaTilt = calcularPID(tilt, erroTilt, dt, !temMedidaAnterior, agora);
  temMedidaAnterior = true;
  ultimaMedidaMs = agora;

  pan.velocidadeAlvo = constrain(SINAL_PAN * saidaPan, -VEL_MAX_TRAVADO, VEL_MAX_TRAVADO);
  tilt.velocidadeAlvo = constrain(SINAL_TILT * saidaTilt, -VEL_MAX_TRAVADO, VEL_MAX_TRAVADO);
}

void irParaPonto(float pontoPan, float pontoTilt, float velocidade) {
  pan.velocidadeAlvo = constrain((pontoPan - pan.posicao) * GANHO_POSICAO, -velocidade, velocidade);
  tilt.velocidadeAlvo = constrain((pontoTilt - tilt.posicao) * GANHO_POSICAO, -velocidade, velocidade);
}

void moverEixo(Eixo &eixo, float dt) {
  float variacaoMax = ACELERACAO_MAX * dt;
  eixo.velocidade += constrain(eixo.velocidadeAlvo - eixo.velocidade, -variacaoMax, variacaoMax);
  eixo.posicao += eixo.velocidade * dt;

  if (eixo.posicao <= eixo.minimo || eixo.posicao >= eixo.maximo) {
    eixo.posicao = constrain(eixo.posicao, eixo.minimo, eixo.maximo);
    eixo.velocidade = 0;
    eixo.integral = 0;
  }
}
