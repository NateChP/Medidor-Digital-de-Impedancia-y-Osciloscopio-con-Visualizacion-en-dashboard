#include <Arduino.h>
#include <math.h>

const int PIN_VA = 34;      // Nodo A (entrada a Rref)
const int PIN_VB = 35;      // Nodo B (buffer salida pin 7 MCP6002)
const int PIN_BOTON = 25;   // Pulsador a GND (INPUT_PULLUP)

const float R_REF = 1000.0;       // Resistencia de referencia 1k ohm
const float V_ADC_MAX = 3.3;

// ---------------- Temporización: 40 lecturas por segundo ----------------
const unsigned long FRAME_US = 25000;   // 25 ms por lectura = 40 Hz
const int N_MAX = 450;                  // máximo de muestras por lectura
const int N_MIN = 150;                  // mínimo de muestras por lectura
const unsigned long MARGEN_US = 1500;   // holgura para que la lectura no se pase de 25 ms
// N se calcula solo en cada lectura: lo que quede de los 25 ms después del cálculo y el envío.

// ---------------- Corrección fina de fase ----------------
// Con una resistencia pura el desfase debe dar 0°. Si sobra un ángulo θ (en grados) a la
// frecuencia f, pon SKEW_TRIM_US = θ / (360 * f) * 1e6  (θ positivo: sube el valor).
const float SKEW_TRIM_US = 0.0;

// ---------------- Osciloscopio ----------------
const int N_ONDA = 120;                 // Puntos de onda enviados al dashboard
const int FRAMES_POR_ONDA = 4;          // La onda se envía 1 de cada 4 lecturas (10 Hz)

// ---------------- Detección de señal recortada (ADC crudo 0-4095) ----------------
const int ADC_RAW_ALTO = 3700;          // ~2.98 V: arriba de esto el ADC del ESP32 ya no es lineal
const int ADC_RAW_BAJO = 100;           // ~0.08 V: abajo de esto el ADC se pega a 0

// Variables de Tara (puesta a cero con puntas en corto al presionar D25)
float taraR = 0.0;
float taraX = 0.0;

void setup() {
  Serial.setTxBufferSize(4096);   // buffer grande: Serial.write ya no bloquea el loop
  Serial.begin(460800);           // el dashboard debe usar 460800
  pinMode(PIN_BOTON, INPUT_PULLUP);
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_VA, ADC_11db);
  analogSetPinAttenuation(PIN_VB, ADC_11db);
}

// Voltaje con 2 decimales sin usar printf de float (mucho más rápido)
static int fmtV(char* p, int cap, float v) {
  int x = (int)(v * 100.0f + 0.5f);
  if (x < 0) x = 0;
  return snprintf(p, cap, "%d.%02d", x / 100, x % 100);
}

void loop() {
  static float va[N_MAX];
  static float vb[N_MAX];
  static char  buf[1800];
  static unsigned long contFrames = 0;
  static unsigned long frames = 0, tFps = millis();
  static float dtMuestraUs = 75.0f;      // tiempo por muestra (3 lecturas), se actualiza solo
  static float overheadUs = 6000.0f;     // tiempo de cálculo + envío, se actualiza solo
  static unsigned long tAcqUs = 0, tCalcUs = 0, tTxUs = 0;
  static int nUsado = N_MAX;

  unsigned long tFrame = micros();

  // 0. Cuántas muestras caben en esta lectura
  int N = (int)((FRAME_US - MARGEN_US - overheadUs) / dtMuestraUs);
  if (N < N_MIN) N = N_MIN;
  if (N > N_MAX) N = N_MAX;
  nUsado = N;

  float sumaA = 0.0, sumaB = 0.0;
  int maxA = 0, maxB = 0, minA = 4095, minB = 4095;

  // 1. Adquisición A - B - A: VA se mide justo antes y justo después de VB.
  //    El promedio de las dos lecturas de VA cae exactamente en el instante de VB,
  //    así desaparece el desfase falso que causa leer los canales uno tras otro.
  unsigned long tInicio = micros();
  for (int i = 0; i < N; i++) {
    int a0 = analogRead(PIN_VA);
    int b  = analogRead(PIN_VB);
    int a2 = analogRead(PIN_VA);

    if (a0 > maxA) maxA = a0;
    if (a0 < minA) minA = a0;
    if (a2 > maxA) maxA = a2;
    if (a2 < minA) minA = a2;
    if (b  > maxB) maxB = b;
    if (b  < minB) minB = b;

    va[i] = ((a0 + a2) * 0.5f / 4095.0f) * V_ADC_MAX;
    vb[i] = (b / 4095.0f) * V_ADC_MAX;
    sumaA += va[i];
    sumaB += vb[i];
  }
  unsigned long tFin = micros();
  tAcqUs = tFin - tInicio;
  float dtReal = (tAcqUs / (float)N) * 1e-6f;   // segundos por muestra
  float tLect = dtReal / 3.0f;                  // segundos entre dos lecturas del ADC
  dtMuestraUs = dtReal * 1e6f;

  int sat = (maxA >= ADC_RAW_ALTO || minA <= ADC_RAW_BAJO ||
             maxB >= ADC_RAW_ALTO || minB <= ADC_RAW_BAJO) ? 1 : 0;

  float vbiasA = sumaA / N;
  float vbiasB = sumaB / N;

  // 2. Detectar cruces por cero ascendentes para frecuencia y ciclos enteros
  int primerCruce = -1, ultimoCruce = -1, cruces = 0;
  bool bajoCero = (va[0] - vbiasA) < 0.0;
  for (int i = 1; i < N; i++) {
    float currA = va[i] - vbiasA;
    if (bajoCero && currA >= 0.015) {
      if (primerCruce == -1) primerCruce = i;
      ultimoCruce = i;
      cruces++;
      bajoCero = false;
    } else if (currA < -0.015) {
      bajoCero = true;
    }
  }

  float freq = 0.0;
  int idxInicio = 0, idxFin = N;
  int numCiclos = 1;

  if (cruces >= 2 && ultimoCruce > primerCruce) {
    numCiclos = cruces - 1;
    freq = (float)numCiclos / ((ultimoCruce - primerCruce) * dtReal);
    idxInicio = primerCruce;
    idxFin = ultimoCruce;
  } else if (sat == 0) {
    sat = 2;   // la ventana no contiene un ciclo completo: el dashboard descarta la lectura
  }

  // 3. DFT en la frecuencia fundamental sobre ciclos enteros
  //    (el seno y coseno se obtienen girando un fasor: sin llamar cos/sin en cada muestra)
  int M = idxFin - idxInicio;
  float reA = 0.0, imA = 0.0, reB = 0.0, imB = 0.0;

  float dth = 2.0f * PI * numCiclos / (float)M;
  float cd = cosf(dth), sd = sinf(dth);
  float c = 1.0f, s = 0.0f;

  for (int k = 0; k < M; k++) {
    float acA = va[idxInicio + k] - vbiasA;
    float acB = vb[idxInicio + k] - vbiasB;

    reA += acA * c;
    imA -= acA * s;
    reB += acB * c;
    imB -= acB * s;

    float cn = c * cd - s * sd;
    s = s * cd + c * sd;
    c = cn;
  }

  float magA = sqrt(reA * reA + imA * imA) * (2.0 / M);
  float magB = sqrt(reB * reB + imB * imB) * (2.0 / M);
  float va_vpp = magA * 2.0;
  float vb_vpp = magB * 2.0;

  // El promedio de las dos lecturas de VA atenúa la amplitud en cos(w*T): se compensa
  if (freq > 0.0f) {
    float ca = cosf(2.0f * PI * freq * tLect);
    if (ca > 0.5f) va_vpp /= ca;
  }

  float faseA = atan2(imA, reA);
  float faseB = atan2(imB, reB);
  float fase_rad = faseB - faseA;
  fase_rad -= 2.0f * PI * freq * SKEW_TRIM_US * 1e-6f;

  while (fase_rad > PI) fase_rad -= 2.0 * PI;
  while (fase_rad < -PI) fase_rad += 2.0 * PI;

  int boton = digitalRead(PIN_BOTON);

  float r_dut = 0.0, x_dut = 0.0, z_mag = 0.0;
  float fase_deg = fase_rad * (180.0 / PI);
  float c_uf = 0.0, l_mh = 0.0;

  // 4. Detección de Circuito Abierto (sin DUT conectado)
  if (va_vpp < 0.15 || (vb_vpp >= va_vpp * 0.96 && fabs(fase_deg) < 5.0)) {
    z_mag = 999999.0;
    r_dut = 0.0;
    x_dut = 0.0;
    fase_deg = 0.0;
  }
  else {
    // 5. Cálculo de Impedancia Compleja Cruda Z_cruda = R_ref * VB / (VA - VB)
    float vb_re = vb_vpp * cos(fase_rad);
    float vb_im = vb_vpp * sin(fase_rad);
    float diff_re = va_vpp - vb_re;
    float diff_im = -vb_im;
    float den = diff_re * diff_re + diff_im * diff_im;

    float r_cruda = 0.0, x_cruda = 0.0;
    if (den > 1e-6) {
      r_cruda = R_REF * ((vb_re * diff_re + vb_im * diff_im) / den);
      x_cruda = R_REF * ((vb_im * diff_re - vb_re * diff_im) / den);
    }

    // 6. TARA A 0 OHMIOS
    if (boton == LOW) {
      taraR = r_cruda;
      taraX = x_cruda;
    }

    r_dut = r_cruda - taraR;
    x_dut = x_cruda - taraX;

    if (fabs(r_dut) < 1.5) r_dut = 0.0;
    if (fabs(x_dut) < 1.5) x_dut = 0.0;
    if (r_dut < 0.0) r_dut = 0.0;

    z_mag = sqrt(r_dut * r_dut + x_dut * x_dut);

    if (z_mag > 0.5) {
      fase_deg = atan2(x_dut, r_dut) * (180.0 / PI);
    } else {
      fase_deg = 0.0;
    }

    // 7. C equivalente (uF) o L equivalente (mH)
    if (freq > 5.0) {
      float omega = 2.0 * PI * freq;
      if (x_dut < -1.5) {
        c_uf = (1.0 / (omega * fabs(x_dut))) * 1e6;
      } else if (x_dut > 1.5) {
        l_mh = (x_dut / omega) * 1e3;
      }
    }
  }
  unsigned long tCalcFin = micros();
  tCalcUs = tCalcFin - tFin;

  // 8. Armar la línea completa en un buffer y enviarla de una sola vez
  //    freq,va_vpp,vb_vpp,fase,z,r,x,c_uf,l_mh,vbias,boton,sat,dt_us | va:vb;va:vb;...
  //    sat: 0 = bien, 1 = señal recortada, 2 = ventana sin ciclo completo
  int n = snprintf(buf, sizeof(buf), "%.2f,%.4f,%.4f,%.2f,%.2f,%.2f,%.2f,%.4f,%.4f,%.3f,%d,%d,%d|",
                   freq, va_vpp, vb_vpp, fase_deg, z_mag, r_dut, x_dut, c_uf, l_mh,
                   vbiasB, boton, sat, (int)(dtMuestraUs + 0.5f));   // dt_us: tiempo entre puntos de la onda

  if (contFrames % FRAMES_POR_ONDA == 0) {
    int inicioOnda = (primerCruce > 0 && primerCruce + N_ONDA < N) ? primerCruce : 0;
    if (inicioOnda + N_ONDA > N) inicioOnda = 0;
    for (int i = 0; i < N_ONDA && n < (int)sizeof(buf) - 24; i++) {
      n += fmtV(buf + n, sizeof(buf) - n, va[inicioOnda + i]);
      buf[n++] = ':';
      n += fmtV(buf + n, sizeof(buf) - n, vb[inicioOnda + i]);
      if (i < N_ONDA - 1) buf[n++] = ';';
    }
  }
  buf[n++] = '\n';
  Serial.write((const uint8_t*)buf, n);
  contFrames++;
  tTxUs = micros() - tCalcFin;

  // El próximo N se calcula con lo que costó el cálculo + envío de esta lectura
  overheadUs = 0.9f * overheadUs + 0.1f * (float)(tCalcUs + tTxUs);

  // 9. Informe cada 2 s: lecturas/s, ms de adquisición, cálculo y envío, y N usado
  frames++;
  if (millis() - tFps >= 2000) {
    Serial.printf("#fps,%.1f,%lu,%lu,%lu,%d\n", frames * 1000.0 / (millis() - tFps),
                  tAcqUs, tCalcUs, tTxUs, nUsado);
    frames = 0;
    tFps = millis();
  }

  // 10. Esperar hasta completar los 25 ms de la lectura
  while (micros() - tFrame < FRAME_US) {}
}
