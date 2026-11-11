// vftintrz.wu.s / vftintrz.lu.d behaviour vs ARM FCVTZU.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static uint32_t fb(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }
static float bf(uint32_t u) { float f; memcpy(&f, &u, 4); return f; }
int main(void) {
  float in[] = {0.5f, 1.5f, 1.0f, 2147483520.0f, 2147483648.0f, 3000000000.5f, 3e9f, 4294967040.0f, 4294967296.0f, 5e9f, bf(0x7fc00000), bf(0x7f800000), bf(0x00000001)};
  for (unsigned i = 0; i < sizeof in / sizeof in[0]; ++i) {
    uint32_t out[4], fcsr; float v[4] = {in[i], 0, 0, 0};
    __asm__ volatile("movgr2fcsr $fcsr0, $zero\n vld $vr0, %2, 0\n vftintrz.wu.s $vr1, $vr0\n vst $vr1, %1, 0\n movfcsr2gr %0, $fcsr0"
                     : "=r"(fcsr) : "r"(out), "r"(v) : "memory", "$vr0", "$vr1");
    printf("in=%08x (%g) -> %08x flags(IUOZV)=%02x\n", fb(in[i]), in[i], out[0], (fcsr >> 16) & 0x1f);
  }
  return 0;
}
