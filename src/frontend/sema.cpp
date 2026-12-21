#include "optilearn/sema.hpp"

#include <string_view>
#include <unordered_map>

namespace optilearn {
namespace {

constexpr std::uint32_t minInt = 2147483648u;

std::int64_t signedValue(std::uint32_t bits) {
  return bits < minInt ? bits : static_cast<std::int64_t>(bits) - (1ll << 32);
}

std::uint32_t evaluate(Operator op, std::uint32_t left, std::uint32_t right) {
  switch (op) {
  case Operator::Add:
    return left + right;
  case Operator::Subtract:
    return left - right;
  case Operator::Multiply:
    return left * right;
  case Operator::Divide:
    return static_cast<std::uint32_t>(signedValue(left) / signedValue(right));
  case Operator::Remainder:
    return static_cast<std::uint32_t>(signedValue(left) % signedValue(right));
  case Operator::Equal:
    return left == right;
  case Operator::NotEqual:
    return left != right;
  case Operator::Less:
    return signedValue(left) < signedValue(right);
  case Operator::LessEqual:
    return signedValue(left) <= signedValue(right);
  case Operator::Greater:
    return signedValue(left) > signedValue(right);
  case Operator::GreaterEqual:
    return signedValue(left) >= signedValue(right);
  }
  std::abort();
}

class Scopes {
public:
  void enter() { scopes_.emplace_back(); }
  void leave() { scopes_.pop_back(); }

  bool declare(const Binding &binding) {
    return scopes_.back().emplace(binding.name, &binding).second;
  }

  const Binding *lookup(std::string_view name) const {
    for (auto scope = scopes_.rbegin(); scope != scopes_.rend(); ++scope) {
      const auto found = scope->find(name);
      if (found != scope->end()) {
        return found->second;
      }
    }
    return nullptr;
  }

private:
  std::vector<std::unordered_map<std::string_view, const Binding *>> scopes_;
};

class Analyzer {
public:
  explicit Analyzer(std::vector<Diagnostic> &diagnostics) : diagnostics_(diagnostics) {}

  void run(Program &program) {
    for (const auto &function : program) {
      const auto &binding = function.binding;
      if (!functions_.emplace(binding.name, &function).second) {
        error(binding.range, "duplicate function '" + binding.name + "'");
      }
    }
    const auto main = functions_.find("main");
    if (main == functions_.end()) {
      error({}, "expected an int main() definition");
    } else if (!main->second->parameters.empty()) {
      error(main->second->binding.range, "main must have no parameters");
    }

    for (auto &function : program) {
      scopes_.enter();
      for (const auto &parameter : function.parameters) {
        declare(parameter);
      }
      if (!block(std::get<Block>(function.body->node))) {
        error(function.binding.range,
              "function '" + function.binding.name + "' does not return on every path");
      }
      scopes_.leave();
    }
  }

private:
  void error(SourceRange range, std::string message) {
    diagnostics_.push_back({range, std::move(message)});
  }

  void declare(const Binding &binding) {
    if (!scopes_.declare(binding)) {
      error(binding.range, "duplicate declaration of '" + binding.name + "'");
    }
  }

  void resolve(Name &name, SourceRange range) {
    name.binding = scopes_.lookup(name.text);
    if (!name.binding) {
      error(range, "undeclared variable '" + name.text + "'");
    }
  }

  void expression(Expr &expr) {
    expr.constant.reset();
    std::visit([&](auto &node) { check(node, expr); }, expr.node);
  }

  void check(Literal &node, Expr &expr) {
    if (node.magnitude >= minInt) {
      error(expr.range, "integer literal is out of range without unary minus");
    } else {
      expr.constant = node.magnitude;
    }
  }

  void check(Name &node, Expr &expr) {
    resolve(node, expr.range);
    if (node.binding && node.binding->arraySize) {
      error(expr.range, "array '" + node.text + "' requires an index");
    }
  }

  void check(Index &node, Expr &expr) {
    resolve(node.array, expr.range);
    expression(*node.index);
    if (const auto *binding = node.array.binding) {
      if (!binding->arraySize) {
        error(expr.range, "cannot index scalar '" + binding->name + "'");
      } else if (node.index->constant && *node.index->constant >= *binding->arraySize) {
        error(node.index->range, "array index is out of bounds for '" + binding->name + "'");
      }
    }
  }

  void check(Call &node, Expr &expr) {
    const auto target = functions_.find(node.name);
    std::optional<std::size_t> arity;
    node.target = nullptr;
    node.builtin = Builtin::None;
    if (target != functions_.end()) {
      node.target = target->second;
      arity = node.target->parameters.size();
    } else if (node.name == "read_int") {
      node.builtin = Builtin::ReadInt;
      arity = 0;
    } else if (node.name == "print_int") {
      node.builtin = Builtin::PrintInt;
      arity = 1;
    } else if (node.name == "print_char") {
      node.builtin = Builtin::PrintChar;
      arity = 1;
    } else {
      error(expr.range, "undeclared function '" + node.name + "'");
    }
    if (arity && node.arguments.size() != *arity) {
      error(expr.range, "wrong argument count for '" + node.name + "'");
    }
    for (const auto &argument : node.arguments) {
      expression(*argument);
    }
  }

  void check(Unary &node, Expr &expr) {
    const auto *literal = std::get_if<Literal>(&node.operand->node);
    if (node.op == Operator::Subtract && literal && literal->magnitude == minInt) {
      expr.constant = minInt;
      return;
    }
    expression(*node.operand);
    if (const auto value = node.operand->constant) {
      expr.constant = node.op == Operator::Subtract ? 0u - *value : *value;
    }
  }

  void check(Binary &node, Expr &expr) {
    expression(*node.left);
    expression(*node.right);
    const auto left = node.left->constant;
    const auto right = node.right->constant;
    if (node.op == Operator::Divide || node.op == Operator::Remainder) {
      if (right && *right == 0u) {
        error(node.right->range, "division or remainder by zero");
        return;
      }
      if (left && right && *left == minInt && *right == UINT32_MAX) {
        error(expr.range, "signed division or remainder overflows");
        return;
      }
    }
    if (left && right) {
      expr.constant = evaluate(node.op, *left, *right);
    }
  }

  bool block(Block &body) {
    bool returns = false;
    for (const auto &statement : body.statements) {
      if (checkStatement(*statement)) {
        returns = true;
      }
    }
    return returns;
  }

  bool scoped(Stmt &statement) {
    scopes_.enter();
    auto *body = std::get_if<Block>(&statement.node);
    const bool returns = body ? block(*body) : checkStatement(statement);
    scopes_.leave();
    return returns;
  }

  bool checkStatement(Stmt &statement) {
    return std::visit([&](auto &node) { return check(node, statement); }, statement.node);
  }

  bool check(Block &, Stmt &statement) { return scoped(statement); }

  bool check(Declaration &node, Stmt &) {
    if (node.initializer) {
      expression(*node.initializer);
    } else if (*node.binding.arraySize == 0 || *node.binding.arraySize >= minInt) {
      error(node.binding.range, "array length must be between 1 and 2147483647");
    }
    declare(node.binding);
    return false;
  }

  bool check(Assignment &node, Stmt &) {
    expression(*node.target);
    expression(*node.value);
    return false;
  }

  bool check(CallStatement &node, Stmt &) {
    expression(*node.call);
    return false;
  }

  bool check(If &node, Stmt &) {
    expression(*node.condition);
    const bool thenReturns = scoped(*node.thenBranch);
    const bool elseReturns = node.elseBranch && scoped(*node.elseBranch);
    return thenReturns && elseReturns;
  }

  void loopBody(Stmt &statement) {
    ++loopDepth_;
    scoped(statement);
    --loopDepth_;
  }

  bool check(While &node, Stmt &) {
    expression(*node.condition);
    loopBody(*node.body);
    return false;
  }

  bool check(For &node, Stmt &) {
    scopes_.enter();
    if (node.initializer) {
      checkStatement(*node.initializer);
    }
    if (node.condition) {
      expression(*node.condition);
    }
    if (node.step) {
      checkStatement(*node.step);
    }
    loopBody(*node.body);
    scopes_.leave();
    return false;
  }

  bool check(Break &, Stmt &statement) {
    if (loopDepth_ == 0) {
      error(statement.range, "break must be inside a loop");
    }
    return false;
  }

  bool check(Continue &, Stmt &statement) {
    if (loopDepth_ == 0) {
      error(statement.range, "continue must be inside a loop");
    }
    return false;
  }

  bool check(Return &node, Stmt &) {
    expression(*node.value);
    return true;
  }

  std::vector<Diagnostic> &diagnostics_;
  Scopes scopes_;
  unsigned loopDepth_ = 0;
  std::unordered_map<std::string_view, const Function *> functions_;
};

} // namespace

bool analyze(Program &program, std::vector<Diagnostic> &diagnostics) {
  Analyzer(diagnostics).run(program);
  return diagnostics.empty();
}

} // namespace optilearn
