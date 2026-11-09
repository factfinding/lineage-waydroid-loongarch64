from pathlib import Path
b=Path(__file__).resolve().parent
p=b/'source/optimizing_translator/native_allocation.cc';s=p.read_text();mark='''      for (auto v : active)
        if (r.values[v].type == r.values[id].type) {
          conflict[v].push_back(id);
          conflict[id].push_back(v);
        }''';assert mark in s
s=s.replace(mark,'''      // These scalar lowerings consume every source before publishing their
      // single result, and cannot fault. Reusing a dying operand at this exact
      // position is safe; memory/vector multi-step operations stay conservative.
      const Node* defining = point >= 0 ? &b.nodes[point] : nullptr;
      const bool delayed_load = defining && defining->output == id &&
          (defining->op == Op::kLoad || defining->op == Op::kVectorLoad ||
           defining->op == Op::kAtomic || defining->op == Op::kStoreExclusive);
      bool can_reuse = false;
      if (defining && defining->output == id && defining->snapshot == kInvalid) {
        switch (defining->op) {
          case Op::kFloat:
          case Op::kAdd: case Op::kSub: case Op::kAnd: case Op::kOr: case Op::kXor:
          case Op::kMul: case Op::kMulHighSigned: case Op::kMulHighUnsigned:
          case Op::kShl: case Op::kLsr: case Op::kAsr: case Op::kRor:
          case Op::kNot: case Op::kSignExtend: case Op::kInsert16:
          case Op::kEqual: case Op::kUlt: case Op::kSelect: case Op::kCondition:
          case Op::kSignedDivide: case Op::kUnsignedDivide:
            can_reuse = true; break;
          default: break;
        }
      }
      for (auto v : active)
        if (r.values[v].type == r.values[id].type) {
          bool reused = delayed_load && out.last_use[v] == point;
          if (can_reuse && out.last_use[v] == point) {
            for (auto input : Inputs(*defining)) if (input == v) reused = true;
          }
          if (reused) {
            affinity[v].push_back(id); affinity[id].push_back(v);
          } else {
            conflict[v].push_back(id);
            conflict[id].push_back(v);
          }
        }''');p.write_text(s)
p=b/'source/optimizing_translator/include/berberis/optimizing_translator/region_ir.h';p.write_text(p.read_text().replace('kSemanticVersion = 46','kSemanticVersion = 47'))
