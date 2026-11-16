#include <ESP32Servo.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

const int PINO_PAN = 27;
const int PINO_TILT = 25;
const int PINO_TILT_ESPELHADO = 32;
const int PULSO_MIN_US = 500;
const int PULSO_MAX_US = 2400;

const float PAN_MIN = 0, PAN_MAX = 180;
const float TILT_MIN = 0, TILT_MAX = 50;

// Se a câmera fugir do rosto, troque o sinal do eixo errado.
const float SINAL_PAN = -1.0;
const float SINAL_TILT = 1.0;

const float FOV_HORIZONTAL = 70.0;
const float FOV_VERTICAL = 43.0;

const float KP = 0.8;
const float KI = 0.05;
const float KD = 0.0;
const float LIMITE_INTEGRAL = 5.0;
const float ALFA_FILTRO = 0.4;

const float ZONA_PARTIDA = 5.0;
const float ZONA_PARADA = 1.5;
const unsigned long PAUSA_CENTRALIZADO_MS = 600;

const float VEL_MAX_TRAVADO = 20.0;
const float ACELERACAO_MAX = 60.0;

const float PAN_ORIGEM = 90;
const float TILT_ORIGEM = 25;
const unsigned long TEMPO_VOLTAR_ORIGEM_MS = 10000;
const float VEL_RETORNO = 20.0;
const float GANHO_POSICAO = 4.0;

const unsigned long TICK_MS = 20;
const unsigned long MEDIDA_VALIDA_MS = 300;
const unsigned long TIMEOUT_PC_MS = 2000;

enum Estado { ESPERANDO_PC, SEM_ALVO, TRAVADO, MANUAL };
const char *NOMES_ESTADO[] = { "AGUARDANDO PC", "SEM ALVO", "TRAVADO", "MANUAL" };

struct Eixo {
  float posicao;
  float velocidade;
  float velocidadeAlvo;
  float minimo;
  float maximo;
  float integral;
  float erroAnterior;
  float erroFiltrado;
  bool seguindo;
  unsigned long pausaAteMs;
};

Servo servoPan, servoTilt, servoTiltEspelhado;
Estado estado = ESPERANDO_PC;
Eixo pan = { PAN_ORIGEM, 0, 0, PAN_MIN, PAN_MAX, 0, 0, 0, false, 0 };
Eixo tilt = { TILT_ORIGEM, 0, 0, TILT_MIN, TILT_MAX, 0, 0, 0, false, 0 };

float manualPan = PAN_ORIGEM;
float manualTilt = TILT_ORIGEM;
bool temMedidaAnterior = false;
unsigned long ultimaMedidaMs = 0;
unsigned long ultimaMensagemMs = 0;
unsigned long ultimoTickMs = 0;

int grausParaPulso(float graus) {
  return (int)lround(PULSO_MIN_US + graus * (PULSO_MAX_US - PULSO_MIN_US) / 180.0);
}

void escreverServos() {
  servoPan.writeMicroseconds(grausParaPulso(pan.posicao));
  servoTilt.writeMicroseconds(grausParaPulso(tilt.posicao));
  servoTiltEspelhado.writeMicroseconds(grausParaPulso(TILT_MAX - tilt.posicao));
}

void setup() {
  for (int timer = 0; timer < 4; timer++) ESP32PWM::allocateTimer(timer);

  Servo *servos[] = { &servoPan, &servoTilt, &servoTiltEspelhado };
  const int pinos[] = { PINO_PAN, PINO_TILT, PINO_TILT_ESPELHADO };
  for (int i = 0; i < 3; i++) {
    servos[i]->setPeriodHertz(50);
    servos[i]->attach(pinos[i], PULSO_MIN_US, PULSO_MAX_US);
  }
  escreverServos();

  Serial.begin(115200);
  delay(500);
  Serial.println("ESP32 pronto.");
  Serial.println(NOMES_ESTADO[estado]);
  ultimoTickMs = millis();
}

void loop() {
  unsigned long agora = millis();
  lerSerial(agora);

  if (agora - ultimoTickMs < TICK_MS) return;
  float dt = (agora - ultimoTickMs) / 1000.0;
  ultimoTickMs = agora;

  if ((estado == SEM_ALVO || estado == TRAVADO) && agora - ultimaMensagemMs > TIMEOUT_PC_MS) {
    mudarEstado(ESPERANDO_PC);
  }

  if (estado == SEM_ALVO) {
    if (agora - ultimaMedidaMs >= TEMPO_VOLTAR_ORIGEM_MS) irParaPonto(PAN_ORIGEM, TILT_ORIGEM, VEL_RETORNO);
    else pararEixos();
  }
  else if (estado == TRAVADO && agora - ultimaMedidaMs > MEDIDA_VALIDA_MS) pararEixos();
  else if (estado == MANUAL) irParaPonto(manualPan, manualTilt, VEL_RETORNO);
  else if (estado == ESPERANDO_PC) pararEixos();

  moverEixo(pan, dt);
  moverEixo(tilt, dt);
  escreverServos();
}
