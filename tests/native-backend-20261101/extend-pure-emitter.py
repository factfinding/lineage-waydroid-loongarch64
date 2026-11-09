from pathlib import Path
p=Path(__file__).parent/'source/lite_translator/arm64_to_loongarch64/unified_native.cc'
s=p.read_text().replace('            as_.LdBU(dst, A::t0, 0);','            if (n.signed_load) as_.LdB(dst, A::t0, 0);\n            else as_.LdBU(dst, A::t0, 0);').replace('            as_.LdHU(dst, A::t0, 0);','            if (n.signed_load) as_.LdH(dst, A::t0, 0);\n            else as_.LdHU(dst, A::t0, 0);').replace('            as_.LdWU(dst, A::t0, 0);','            if (n.signed_load) as_.LdW(dst, A::t0, 0);\n            else as_.LdWU(dst, A::t0, 0);')
a=s.index('    } else {\n      R lhs = Input(n.inputs[0]');z=s.index('    if (output) {',a)
s=s[:a]+'''    } else if (n.op == Op::kNot || n.op == Op::kSignExtend) {
      R input = Input(n.inputs[0], A::t0);
      if (n.op == Op::kNot) as_.Nor(dst, input, A::zero);
      else if (n.immediate == 64) as_.Move(dst, input);
      else {
        as_.SlliD(dst, input, 64 - n.immediate);
        as_.SraiD(dst, dst, 64 - n.immediate);
      }
    } else {
      R lhs = Input(n.inputs[0], A::t0);
      const auto& right = *plan_.locations[n.inputs[1]];
      const bool immediate = right.kind == LocationKind::kConstant;
      const int64_t delta = static_cast<int64_t>(n.op == Op::kSub ? uint64_t{0} - right.constant.low
                                                                  : right.constant.low);
      if ((n.op == Op::kAdd || n.op == Op::kSub) && immediate && delta >= -2048 && delta <= 2047) {
        as_.AddiD(dst, lhs, delta);
      } else if ((n.op == Op::kAnd || n.op == Op::kOr || n.op == Op::kXor) && immediate && right.constant.low < 4096) {
        if (n.op == Op::kAnd) as_.Andi(dst, lhs, right.constant.low);
        if (n.op == Op::kOr) as_.Ori(dst, lhs, right.constant.low);
        if (n.op == Op::kXor) as_.Xori(dst, lhs, right.constant.low);
      } else if (n.op == Op::kShl || n.op == Op::kLsr || n.op == Op::kAsr || n.op == Op::kRor) {
        if (immediate) {
          unsigned amount = right.constant.low & (n.width - 1);
          if (n.width == 64) {
            if (n.op == Op::kShl) as_.SlliD(dst, lhs, amount);
            if (n.op == Op::kLsr) as_.SrliD(dst, lhs, amount);
            if (n.op == Op::kAsr) as_.SraiD(dst, lhs, amount);
            if (n.op == Op::kRor) as_.RotriD(dst, lhs, amount);
          } else {
            if (n.op == Op::kShl) as_.SlliW(dst, lhs, amount);
            if (n.op == Op::kLsr) as_.SrliW(dst, lhs, amount);
            if (n.op == Op::kAsr) as_.SraiW(dst, lhs, amount);
            if (n.op == Op::kRor) as_.RotriW(dst, lhs, amount);
          }
        } else {
          R rhs = Input(n.inputs[1], A::t1);
          if (n.width == 64) {
            if (n.op == Op::kShl) as_.SllD(dst, lhs, rhs);
            if (n.op == Op::kLsr) as_.SrlD(dst, lhs, rhs);
            if (n.op == Op::kAsr) as_.SraD(dst, lhs, rhs);
            if (n.op == Op::kRor) as_.RotrD(dst, lhs, rhs);
          } else {
            if (n.op == Op::kShl) as_.SllW(dst, lhs, rhs);
            if (n.op == Op::kLsr) as_.SrlW(dst, lhs, rhs);
            if (n.op == Op::kAsr) as_.SraW(dst, lhs, rhs);
            if (n.op == Op::kRor) as_.RotrW(dst, lhs, rhs);
          }
        }
      } else {
        R rhs = Input(n.inputs[1], A::t1);
        switch (n.op) {
          case Op::kAdd: as_.AddD(dst, lhs, rhs); break;
          case Op::kSub: as_.SubD(dst, lhs, rhs); break;
          case Op::kAnd: as_.And(dst, lhs, rhs); break;
          case Op::kOr: as_.Or(dst, lhs, rhs); break;
          case Op::kXor: as_.Xor(dst, lhs, rhs); break;
          case Op::kMul: as_.MulD(dst, lhs, rhs); break;
          default: UNREACHABLE();
        }
      }
    }
''' +s[z:]
p.write_text(s)
