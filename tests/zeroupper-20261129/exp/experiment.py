import sys
p = sys.argv[1]
s = open(p, encoding="utf-8", newline="").read()
def rep(old, new):
    global s
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)
rep("""                                       : A::vr3;
    switch (op) {
      case FpOperation::kAdd:""", """                                       : A::vr3;
    static const bool kBreakDependence = getenv("BERBERIS_EXPERIMENT_BREAK_DEP") != nullptr;  // EXPERIMENT
    if (lazy_result && kBreakDependence && d != a && d != b && (!fused || d != c)) as_.VxorV(d, d, d);
    switch (op) {
      case FpOperation::kAdd:""")
rep("""        RecoveryPoint(n);
        as_.FldD(vector, base, disp);""", """        static const bool kBreakLoad = getenv("BERBERIS_EXPERIMENT_BREAK_DEP") != nullptr;  // EXPERIMENT
        if (kBreakLoad && DirtyBits(n.output)) as_.VxorV(vector, vector, vector);
        RecoveryPoint(n);
        as_.FldD(vector, base, disp);""")
rep("""        RecoveryPoint(n);
        as_.FldS(vector, base, disp);""", """        static const bool kBreakLoadS = getenv("BERBERIS_EXPERIMENT_BREAK_DEP") != nullptr;  // EXPERIMENT
        if (kBreakLoadS) as_.VxorV(vector, vector, vector);
        RecoveryPoint(n);
        as_.FldS(vector, base, disp);""")
open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")
