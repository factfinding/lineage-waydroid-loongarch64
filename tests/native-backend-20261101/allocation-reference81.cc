// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
#include "berberis/optimizing_translator/native_allocation.h"
#include <algorithm>
#include <map>
#include <numeric>
#include <set>
namespace berberis::opt {
std::optional<NativeAllocation> AllocateNativeReference(const Region& r,
                                               std::span<const unsigned> regs,
                                               std::span<const unsigned> vector_regs) {
  if (Verify(r) || regs.empty()) return std::nullopt;
  std::set<unsigned> unique;
  for (auto reg : regs)
    if (reg >= 32 || !unique.insert(reg).second) return std::nullopt;
  unique.clear();
  for (auto reg : vector_regs)
    if (reg >= 32 || !unique.insert(reg).second) return std::nullopt;
  NativeAllocation out;
  const unsigned count = r.values.size();
  out.locations.resize(count);
  out.last_use.assign(count, -1);
  std::vector<bool> live(count), candidate(count);
  auto root = [&](ValueId v) {
    if (v != kInvalid) live[v] = true;
  };
  for (const auto& b : r.blocks) {
    root(b.condition);
    root(b.dynamic_target);
    root(b.runtime_operand);
    for (const auto& e : b.successors)
      for (unsigned s = 0; s < kStateSlots; ++s) root(e.arguments[s]);
    for (const auto& n : b.nodes)
      if (n.snapshot != kInvalid)
        for (unsigned s = 0; s < kStateSlots; ++s) root(r.snapshots[n.snapshot].values[s]);
  }
  auto observable = [&](const Node& n) {
    return HasMemoryEffect(n.op) || (n.output != kInvalid && live[n.output]) ||
           (n.fpsr_out != kInvalid && live[n.fpsr_out]);
  };
  for (const auto& b : r.blocks)
    for (auto i = b.nodes.rbegin(); i != b.nodes.rend(); ++i)
      if (observable(*i))
        for (auto v : Inputs(*i)) root(v);
  std::vector<int> parameter_slot(count, -1);
  for (const auto& b : r.blocks)
    for (unsigned s = 0; s < kStateSlots; ++s) parameter_slot[b.parameters[s]] = s;
  std::array<unsigned, kStateSlots> scores{};
  auto score = [&](ValueId v) {
    if (v != kInvalid && parameter_slot[v] >= 0) ++scores[parameter_slot[v]];
  };
  for (const auto& b : r.blocks) {
    score(b.condition);
    score(b.dynamic_target);
    score(b.runtime_operand);
    for (const auto& n : b.nodes)
      if (observable(n))
        for (auto v : Inputs(n)) score(v);
  }
  // A changed architectural value can be needed only by a later fault or
  // signal snapshot. Keeping it in a register across internal edges avoids
  // an unconditional home store on every iteration, even without a normal use.
  for (const auto& b : r.blocks)
    for (const auto& e : b.successors)
      if (e.target != kInvalid)
        for (unsigned s = 0; s < kStateSlots; ++s)
          if (r.values[e.arguments[s]].definition >= 0) ++scores[s];
  std::vector<unsigned> weight(count, 1), clobbers(count);
  std::vector<std::vector<ValueId>> conflict(count), affinity(count);
  for (unsigned bi = 0; bi < r.blocks.size(); ++bi) {
    const auto& b = r.blocks[bi];
    unsigned loop_weight = 1;
    for (const auto& edge : b.successors)
      if (edge.target != kInvalid && edge.target <= bi) loop_weight = 8;
    auto use = [&](ValueId v, int point, unsigned profit = 1) {
      if (v != kInvalid) {
        out.last_use[v] = std::max(out.last_use[v], point);
        weight[v] += profit * loop_weight;
      }
    };
    auto state = [&](const StateValues& s, int point) {
      for (unsigned i = 0; i < kStateSlots; ++i) use(s[i], point, 0);
    };
    for (unsigned i = 0; i < b.nodes.size(); ++i) {
      const auto& n = b.nodes[i];
      if (!observable(n)) continue;
      for (auto v : Inputs(n)) use(v, i);
      if (n.snapshot != kInvalid) state(r.snapshots[n.snapshot].values, i);
    }
    use(b.condition, b.nodes.size());
    use(b.dynamic_target, b.nodes.size());
    use(b.runtime_operand, b.nodes.size());
    for (const auto& e : b.successors) state(e.arguments, b.nodes.size());
    std::vector<ValueId> ordered;
    for (unsigned s = 0; s < kStateSlots; ++s) {
      auto id = b.parameters[s];
      out.locations[id] = ValueLocation{LocationKind::kHome, SlotType(s), s, {}};
      // Only parameters actually used by computations merit a location. Merely
      // forwarding an untouched architectural register keeps its existing home.
      // There is no fixed half-bank reservation; pressure decides which values spill.
      if (bi && scores[s] && out.last_use[id] >= 0) {
        candidate[id] = true;
        ordered.push_back(id);
      }
    }
    for (unsigned i = 0; i < b.nodes.size(); ++i) {
      const auto& n = b.nodes[i];
      if (n.output != kInvalid && n.op == Op::kConstant)
        out.locations[n.output] =
            ValueLocation{LocationKind::kConstant,
                          Type::kI64,
                          0,
                          {n.immediate & (n.width == 32 ? UINT32_MAX : UINT64_MAX), 0}};
      for (auto id : {n.fpsr_out, n.output})
        if (id != kInvalid && out.last_use[id] >= 0 && !(id == n.output && n.op == Op::kConstant)) {
          candidate[id] = true;
          ordered.push_back(id);
        }
    }
    std::vector<ValueId> active;
    for (auto id : ordered) {
      const int point = r.values[id].definition;
      active.erase(
          std::remove_if(
              active.begin(), active.end(), [&](auto v) { return out.last_use[v] < point; }),
          active.end());
      // These scalar lowerings consume every source before publishing their
      // single result, and cannot fault. Reusing a dying operand at this exact
      // position is safe; memory/vector multi-step operations stay conservative.
      const Node* defining = point >= 0 ? &b.nodes[point] : nullptr;
      const bool delayed_load =
          defining && defining->output == id &&
          (defining->op == Op::kLoad || defining->op == Op::kVectorLoad ||
           defining->op == Op::kAtomic || defining->op == Op::kStoreExclusive);
      bool can_reuse = false;
      if (defining && defining->output == id && defining->snapshot == kInvalid) {
        switch (defining->op) {
          case Op::kFloat:
          case Op::kAdd:
          case Op::kSub:
          case Op::kAnd:
          case Op::kOr:
          case Op::kXor:
          case Op::kMul:
          case Op::kMulHighSigned:
          case Op::kMulHighUnsigned:
          case Op::kShl:
          case Op::kLsr:
          case Op::kAsr:
          case Op::kRor:
          case Op::kNot:
          case Op::kSignExtend:
          case Op::kInsert16:
          case Op::kEqual:
          case Op::kUlt:
          case Op::kSelect:
          case Op::kCondition:
          case Op::kSignedDivide:
          case Op::kUnsignedDivide:
            can_reuse = true;
            break;
          default:
            break;
        }
      }
      for (auto v : active)
        if (r.values[v].type == r.values[id].type) {
          bool reused = delayed_load && out.last_use[v] == point;
          // FP lowerings stage/consume the incoming sticky status before
          // publishing it, including the general-integer result fast paths.
          if (defining && defining->op == Op::kFloat && id == defining->fpsr_out &&
              v == defining->fpsr_in && out.last_use[v] == point)
            reused = true;
          if (can_reuse && out.last_use[v] == point) {
            for (auto input : Inputs(*defining))
              if (input == v) reused = true;
          }
          if (reused) {
            affinity[v].push_back(id);
            affinity[id].push_back(v);
          } else {
            conflict[v].push_back(id);
            conflict[id].push_back(v);
          }
        }
      active.push_back(id);
      for (int i = std::max(0, point + 1); i < out.last_use[id] && i < int(b.nodes.size()); ++i)
        if (b.nodes[i].op == Op::kFloat || b.nodes[i].op == Op::kAtomic ||
            b.nodes[i].op == Op::kStoreExclusive)
          clobbers[id] += loop_weight;
    }
  }
  // Edge arguments are parallel copies, so predecessor and successor values
  // may share locations when they do not interfere. Keep these preferences
  // across the entire CFG, including back edges and join parameters.
  for (const auto& b : r.blocks)
    for (const auto& e : b.successors)
      if (e.target != kInvalid)
        for (unsigned s = 0; s < kStateSlots; ++s) {
          auto a = e.arguments[s], z = r.blocks[e.target].parameters[s];
          if (a != z && candidate[a] && candidate[z]) {
            affinity[a].push_back(z);
            affinity[z].push_back(a);
          }
        }
  // Coalesce copy-connected values before coloring. A color preference alone
  // cannot reconcile already-colored cliques on opposite sides of a CFG edge.
  // The conservative high-degree-neighbor test avoids introducing spills into
  // an otherwise colorable graph. Recovery interference is never removed.
  std::vector<ValueId> representative(count);
  std::iota(representative.begin(), representative.end(), 0);
  const auto original_candidate = candidate;
  auto root_of = [&](ValueId v) {
    while (representative[v] != v) {
      representative[v] = representative[representative[v]];
      v = representative[v];
    }
    return v;
  };
  std::vector<std::set<ValueId>> graph(count);
  for (ValueId v = 0; v < count; ++v) graph[v].insert(conflict[v].begin(), conflict[v].end());
  std::map<std::pair<ValueId, ValueId>, unsigned> copy_weights;
  auto prefer = [&](ValueId a, ValueId z, unsigned score) {
    if (a != z && candidate[a] && candidate[z]) copy_weights[std::minmax(a, z)] += score;
  };
  for (ValueId v = 0; v < count; ++v)
    for (auto z : affinity[v])
      if (v < z) prefer(v, z, 1);
  for (unsigned bi = 1; bi < r.blocks.size(); ++bi)
    for (const auto& e : r.blocks[bi].successors)
      if (e.target != kInvalid)
        for (unsigned s = 0; s < kStateSlots; ++s)
          prefer(e.arguments[s], r.blocks[e.target].parameters[s], e.target <= bi ? 128 : 64);
  std::vector<std::pair<unsigned, std::pair<ValueId, ValueId>>> copies;
  for (auto [pair, score] : copy_weights) copies.push_back({score, pair});
  std::sort(copies.rbegin(), copies.rend());
  for (const auto& [score, pair] : copies) {
    auto a = root_of(pair.first), z = root_of(pair.second);
    if (a == z || graph[a].count(z)) continue;
    const unsigned k = r.values[a].type == Type::kV128 ? vector_regs.size() : regs.size();
    std::set<ValueId> neighbors = graph[a];
    neighbors.insert(graph[z].begin(), graph[z].end());
    unsigned high = 0;
    for (auto v : neighbors)
      if (graph[v].size() >= k) ++high;
    if (high >= k) continue;
    representative[z] = a;
    candidate[z] = false;
    weight[a] += weight[z];
    clobbers[a] += clobbers[z];
    for (auto v : graph[z]) {
      graph[v].erase(z);
      graph[v].insert(a);
    }
    graph[a] = std::move(neighbors);
    graph[z].clear();
  }
  for (ValueId v = 0; v < count; ++v) {
    conflict[v].assign(graph[v].begin(), graph[v].end());
    affinity[v].clear();
  }
  for (auto [pair, score] : copy_weights) {
    auto a = root_of(pair.first), z = root_of(pair.second);
    if (a != z) {
      affinity[a].push_back(z);
      affinity[z].push_back(a);
    }
  }
  // Color the region interference graph. Simplification prioritizes values
  // with inexpensive spills; reverse selection preserves hot values. Types
  // have independent register/spill banks, including at CFG joins.
  std::vector<bool> remaining = candidate;
  std::vector<unsigned> degree(count);
  std::vector<ValueId> stack;
  for (unsigned i = 0; i < count; ++i) degree[i] = conflict[i].size();
  unsigned left = std::count(candidate.begin(), candidate.end(), true);
  while (left) {
    ValueId pick = kInvalid;
    bool low = false;
    for (ValueId v = 0; v < count; ++v)
      if (remaining[v]) {
        unsigned k = r.values[v].type == Type::kV128 ? vector_regs.size() : regs.size();
        bool easy = degree[v] < k;
        if (pick == kInvalid || (easy && !low) ||
            (easy == low &&
             uint64_t(weight[v]) * (degree[pick] + 1) < uint64_t(weight[pick]) * (degree[v] + 1))) {
          pick = v;
          low = easy;
        }
      }
    remaining[pick] = false;
    --left;
    stack.push_back(pick);
    for (auto v : conflict[pick])
      if (remaining[v]) --degree[v];
  }
  uint32_t scalar_spill_bytes = 0, vector_spill_bytes = 0;
  for (auto it = stack.rbegin(); it != stack.rend(); ++it) {
    auto id = *it;
    const auto type = r.values[id].type;
    const bool vector = type == Type::kV128;
    auto bank = vector ? vector_regs : regs;
    const auto kind = vector ? LocationKind::kVector : LocationKind::kGpr;
    std::set<unsigned> unavailable, unavailable_spills;
    for (auto v : conflict[id])
      if (out.locations[v]) {
        auto loc = *out.locations[v];
        if (loc.kind == kind) unavailable.insert(loc.index);
        if (loc.kind == LocationKind::kSpill) unavailable_spills.insert(loc.index);
      }
    unsigned selected = 32, best = 0;
    for (auto reg : bank)
      if (!unavailable.count(reg)) {
        unsigned score = 1;
        // The shared precise FP body clobbers t2..t8 and vr9..vr16.
        // Prefer registers preserved by those bodies for values spanning calls.
        if (vector ? reg >= 17 : reg < 14) score += clobbers[id] * 4;
        for (auto v : affinity[id])
          if (out.locations[v] && out.locations[v]->kind == kind && out.locations[v]->index == reg)
            score += 16;
        if (selected == 32 || score > best) {
          selected = reg;
          best = score;
        }
      }
    if (selected != 32)
      out.locations[id] = ValueLocation{kind, type, selected, {}};
    else {
      unsigned bytes = vector ? 16 : 8, slot = 0;
      // Prefer the same spill location on edges, subject to interference.
      bool chosen = false;
      for (auto v : affinity[id])
        if (out.locations[v] && out.locations[v]->kind == LocationKind::kSpill &&
            !unavailable_spills.count(out.locations[v]->index)) {
          slot = out.locations[v]->index;
          chosen = true;
          break;
        }
      if (!chosen)
        while (unavailable_spills.count(slot)) slot += bytes;
      out.locations[id] = ValueLocation{LocationKind::kSpill, type, slot, {}};
      ++out.spilled_values;
      auto& total = vector ? vector_spill_bytes : scalar_spill_bytes;
      total = std::max(total, slot + bytes);
    }
  }
  out.spilled_values = 0;
  for (ValueId v = 0; v < count; ++v)
    if (original_candidate[v]) {
      out.locations[v] = out.locations[root_of(v)];
      if (out.locations[v]->kind == LocationKind::kSpill) ++out.spilled_values;
    }
  uint32_t vector_base = (scalar_spill_bytes + 15) & ~15u;
  for (auto& loc : out.locations)
    if (loc && loc->kind == LocationKind::kSpill && loc->type == Type::kV128)
      loc->index += vector_base;
  out.spill_bytes = vector_base + vector_spill_bytes;
  return out;
}
}  // namespace berberis::opt
