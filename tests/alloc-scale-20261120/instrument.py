import sys
p = sys.argv[1] + '/optimizing_translator/native_allocation.cc'
s = open(p, encoding='utf-8').read()
BS = chr(92)


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


header = """#include <set>
#include <time.h>
#include <cstdio>
namespace berberis::opt {
namespace {
uint64_t g_phase[9], g_calls;
struct CallPhases {
  uint64_t ns[9];
  uint64_t values, candidates, edges, copies;
};
std::vector<CallPhases> g_call_log;
CallPhases g_current;
uint64_t PhaseNow() {
  timespec ts;
  clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts);
  return uint64_t(ts.tv_sec) * 1000000000 + ts.tv_nsec;
}
struct PhaseDump {
  ~PhaseDump() {
    fprintf(stderr, "alloc-phases calls=%llu", (unsigned long long)g_calls);
    const char* names[] = {"verify", "liveness", "conflicts", "graph", "coalesce",
                           "simplify", "select", "spillslots", "final"};
    for (int i = 0; i < 9; ++i) fprintf(stderr, " %s=%.1fms", names[i], g_phase[i] / 1e6);
    fprintf(stderr, "NEWLINE");
    std::sort(g_call_log.begin(), g_call_log.end(), [](const auto& a, const auto& b) {
      uint64_t x = 0, y = 0;
      for (int i = 0; i < 9; ++i) x += a.ns[i], y += b.ns[i];
      return x > y;
    });
    for (size_t c = 0; c < g_call_log.size() && c < 20; ++c) {
      const auto& e = g_call_log[c];
      uint64_t t = 0;
      for (int i = 0; i < 9; ++i) t += e.ns[i];
      fprintf(stderr, "slow-call total=%.2fms values=%llu cand=%llu edges=%llu copies=%llu", t / 1e6,
              (unsigned long long)e.values, (unsigned long long)e.candidates,
              (unsigned long long)e.edges, (unsigned long long)e.copies);
      for (int i = 0; i < 9; ++i) fprintf(stderr, " %s=%.2f", names[i], e.ns[i] / 1e6);
      fprintf(stderr, "NEWLINE");
    }
  }
} g_phase_dump;
}  // namespace
#define PHASE(i) do { uint64_t now_ = PhaseNow(); g_phase[i] += now_ - phase_start; g_current.ns[i] = now_ - phase_start; phase_start = now_; } while (0)
""".replace("NEWLINE", BS + "n")
rep("""#include <set>
namespace berberis::opt {
""", header)
rep("""  if (Verify(r) || regs.empty()) return std::nullopt;""",
    """  uint64_t phase_start = PhaseNow();
  ++g_calls;
  g_current = {};
  if (Verify(r) || regs.empty()) return std::nullopt;
  PHASE(0);""")
rep("""  std::vector<unsigned> weight(count, 1), clobbers(count);""",
    """  PHASE(1);
  std::vector<unsigned> weight(count, 1), clobbers(count);""")
rep("""  // Edge arguments are parallel copies, so predecessor and successor values""",
    """  PHASE(2);
  // Edge arguments are parallel copies, so predecessor and successor values""")
rep("""  std::map<std::pair<ValueId, ValueId>, unsigned> copy_weights;""",
    """  PHASE(3);
  std::map<std::pair<ValueId, ValueId>, unsigned> copy_weights;""")
rep("""  std::vector<bool> remaining = candidate;""",
    """  PHASE(4);
  g_current.values = count;
  g_current.copies = copies.size();
  for (ValueId v = 0; v < count; ++v)
    if (candidate[v]) ++g_current.candidates, g_current.edges += conflict[v].size();
  std::vector<bool> remaining = candidate;""")
rep("""  uint32_t scalar_spill_bytes = 0, vector_spill_bytes = 0;""",
    """  PHASE(5);
  uint32_t scalar_spill_bytes = 0, vector_spill_bytes = 0;""")
rep("""  if (options.coalesce_spill_slots) {
    // Spilled roots""", """  PHASE(6);
  if (options.coalesce_spill_slots) {
    // Spilled roots""")
rep("""  out.spilled_values = 0;
  for (ValueId v = 0; v < count; ++v)""", """  PHASE(7);
  out.spilled_values = 0;
  for (ValueId v = 0; v < count; ++v)""")
rep("""  out.spill_bytes = vector_base + vector_spill_bytes;
  return out;""", """  out.spill_bytes = vector_base + vector_spill_bytes;
  PHASE(8);
  g_call_log.push_back(g_current);
  return out;""")
open(p, 'w', encoding='utf-8', newline='').write(s)
print('instrumented')
