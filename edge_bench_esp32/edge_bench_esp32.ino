/*
 * Edge metrics for the wet-to-dry model on the ESP32 (edge_ai.md items 11 and 12).
 * Times wetToDry() and prints latency per call, the model's constant size and free heap.
 * No sensors needed: upload to any ESP32 and open the Serial Monitor at 115200 baud.
 *
 * First generate the model next to this sketch (gitignored, made from allbardata.csv):
 *   python wet_dry.py --export poly3 --header edge_bench_esp32/wet_dry_model.h
 * Compile check: arduino-cli compile --fqbn esp32:esp32:esp32 edge_bench_esp32
 */
#include "wet_dry_model.h"

void setup() {
  Serial.begin(115200);
  delay(1500);
  const int N = 10000;
  volatile float sink = 0;
  float out[3];
  uint32_t heapBefore = ESP.getFreeHeap();
  uint32_t t0 = micros();
  for (int i = 0; i < N; i++) {
    float wl = 30.0f + (i % 50), wa = -20.0f + (i % 60), wb = -30.0f + (i % 80);   // inputs vary so nothing is cached
    wetToDry(wl, wa, wb, 1.0f, out);
    sink += out[0] + out[1] + out[2];
  }
  uint32_t dt = micros() - t0;
  Serial.printf("wetToDry: %.2f us per call (%d calls)\n", dt / (float)N, N);
  Serial.printf("model constants: %u bytes\n",
                (unsigned)(sizeof(WD_MEAN) + sizeof(WD_SCALE) + sizeof(WD_POW) + sizeof(WD_COEF) + sizeof(WD_ICPT)));
  Serial.printf("free heap: %u bytes (change during run: %d)\n", ESP.getFreeHeap(), (int)heapBefore - (int)ESP.getFreeHeap());
  wetToDry(60.0f, 30.0f, 20.0f, 1.0f, out);
  Serial.printf("check: wet 60/30/20 at pressure 1 -> dry %.2f %.2f %.2f\n", out[0], out[1], out[2]);
  (void)sink;
}

void loop() {}
